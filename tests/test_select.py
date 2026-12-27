"""Tests of the select "mode of transport" and of what an acceptance sends with it."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from homeassistant.components import webhook
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util.aiohttp import MockRequest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.ff_agent import select
from custom_components.ff_agent.const import (
    CONF_DEFAULT_TRANSPORT,
    CONF_RESET_MINUTES,
    DOMAIN,
    TRANSPORT_API_VALUES,
)
from custom_components.ff_agent.diagnostics import async_get_config_entry_diagnostics
from custom_components.ff_agent.entry_store import DATA_STORES

from .common import async_setup_entry, entry_with_schedules
from .const import (
    ACCEPT_URL,
    OTHER_ACCEPT_URL,
    REJECT_URL,
    TEST_START,
    WEBHOOK_ID,
    WEEKLY,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )


def _entity_id(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    platform: str = "select",
    key: str = "transport",
) -> str:
    """Return the entity ID of an entity of the entry, looked up by its unique ID."""
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert entity_id is not None
    return entity_id


def _state(hass: HomeAssistant, entry: MockConfigEntry) -> State:
    state = hass.states.get(_entity_id(hass, entry))
    assert state is not None
    return state


async def _select(hass: HomeAssistant, entry: MockConfigEntry, option: str) -> None:
    """Choose a mode of transport in the user interface."""
    await hass.services.async_call(
        "select",
        "select_option",
        {ATTR_ENTITY_ID: _entity_id(hass, entry), "option": option},
        blocking=True,
    )


async def _press(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> None:
    """Press one of the buttons of the entry."""
    await hass.services.async_call(
        "button",
        "press",
        {ATTR_ENTITY_ID: _entity_id(hass, entry, "button", key)},
        blocking=True,
    )


async def _accept(hass: HomeAssistant, entry: MockConfigEntry, **data: Any) -> None:
    """Call the action "accept"."""
    await hass.services.async_call(
        DOMAIN, "accept", {"config_entry_id": entry.entry_id, **data}, blocking=True
    )


def _queries(aioclient_mock: AiohttpClientMocker) -> list[dict[str, str]]:
    """Return the queries of all requests."""
    return [dict(request[1].query) for request in aioclient_mock.mock_calls]


async def _change_options(
    hass: HomeAssistant, entry: MockConfigEntry, **options: Any
) -> None:
    """Save other options, as the options flow does (it reloads the entry)."""
    hass.config_entries.async_update_entry(entry, options={**entry.options, **options})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def _write_file(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Let the delayed save run."""
    freezer.tick(timedelta(seconds=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def _restart(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, entry: MockConfigEntry
) -> None:
    """Write the file, forget the memory and load the entry again."""
    await _write_file(hass, freezer)
    assert await hass.config_entries.async_unload(entry.entry_id)
    del hass.data[DATA_STORES]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# --- The entity -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("default", "expected"),
    [
        ("car", "car"),
        ("feet", "feet"),
        ("bicycle", "bicycle"),
        ("CAR", "car"),
        ("BIKE", "car"),
        (None, "car"),
    ],
)
async def test_without_a_choice_it_shows_the_default(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    default: str | None,
    expected: str,
) -> None:
    """The option is the starting value, also the old spelling or an invalid one."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry,
        options={**mock_config_entry.options, CONF_DEFAULT_TRANSPORT: default},
    )
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    state = _state(hass, mock_config_entry)
    assert state.state == expected
    assert state.attributes["options"] == ["car", "feet", "bicycle"]


async def test_it_is_visible_and_has_no_category(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """It stands next to "accept", also without a test time or an alarm path."""
    await async_setup_entry(hass, mock_config_entry)

    entity = er.async_get(hass).async_get(_entity_id(hass, mock_config_entry))
    assert entity is not None
    assert entity.hidden_by is None
    assert entity.disabled_by is None
    assert entity.entity_category is None
    assert select.PARALLEL_UPDATES == 0


async def test_an_unknown_option_is_refused(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Home Assistant refuses it and nothing changes."""
    await async_setup_entry(hass, mock_config_entry)
    await _select(hass, mock_config_entry, "feet")

    with pytest.raises(ServiceValidationError):
        await _select(hass, mock_config_entry, "helicopter")

    assert _state(hass, mock_config_entry).state == "feet"


# --- What is sent ---------------------------------------------------------------


@pytest.mark.parametrize("option", ["car", "feet", "bicycle"])
async def test_button_and_action_send_the_choice(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    option: str,
) -> None:
    """The choice alone sends nothing and reloads nothing; then it applies to both."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    options = dict(mock_config_entry.options)

    with patch.object(hass.config_entries, "async_reload") as reload:
        await _select(hass, mock_config_entry, option)
        await hass.async_block_till_done()
    assert _state(hass, mock_config_entry).state == option
    assert aioclient_mock.call_count == 0
    assert dict(mock_config_entry.options) == options
    reload.assert_not_called()

    await _press(hass, mock_config_entry, "accept")
    freezer.tick(timedelta(seconds=11))
    await _accept(hass, mock_config_entry)

    expected = {"transport": TRANSPORT_API_VALUES[option]}
    assert _queries(aioclient_mock) == [expected, expected]


async def test_an_explicit_transport_wins_and_keeps_the_choice(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The value of the action is used once."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    await _select(hass, mock_config_entry, "bicycle")

    await _accept(hass, mock_config_entry, transport="feet")

    assert _queries(aioclient_mock) == [{"transport": "FEET"}]
    assert _state(hass, mock_config_entry).state == "bicycle"


async def test_a_rejection_sends_no_transport(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The choice does not leak into a rejection."""
    aioclient_mock.get(REJECT_URL)
    await async_setup_entry(hass, mock_config_entry)
    await _select(hass, mock_config_entry, "bicycle")

    await _press(hass, mock_config_entry, "reject")

    assert _queries(aioclient_mock) == [{}]


async def test_a_corrected_choice_is_sent_right_away(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Accept, choose another one, accept again: both are sent, a double click not."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)

    await _press(hass, mock_config_entry, "accept")
    await _select(hass, mock_config_entry, "bicycle")
    await _press(hass, mock_config_entry, "accept")
    await _press(hass, mock_config_entry, "accept")

    assert _queries(aioclient_mock) == [{"transport": "CAR"}, {"transport": "BICYCLE"}]


@pytest.mark.parametrize("option", [None, "feet"])
async def test_a_disabled_entity_does_not_change_what_is_sent(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    option: str | None,
) -> None:
    """The value does not depend on the entity being loaded."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    if option:
        await _select(hass, mock_config_entry, option)
    entity_id = _entity_id(hass, mock_config_entry)
    er.async_get(hass).async_update_entity(
        entity_id, disabled_by=er.RegistryEntryDisabler.USER
    )
    assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id) is None

    await _press(hass, mock_config_entry, "accept")

    assert _queries(aioclient_mock) == [
        {"transport": TRANSPORT_API_VALUES[option or "car"]}
    ]


async def test_two_persons_choose_separately(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """A choice belongs to one entry."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(OTHER_ACCEPT_URL)
    mock_config_entry.add_to_hass(hass)
    await async_setup_entry(hass, other_entry)

    await _select(hass, mock_config_entry, "bicycle")

    assert _state(hass, other_entry).state == "car"
    await _press(hass, mock_config_entry, "accept")
    await _press(hass, other_entry, "accept")
    assert _queries(aioclient_mock) == [{"transport": "BICYCLE"}, {"transport": "CAR"}]


async def test_the_transport_is_fixed_when_accept_is_pressed(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A change while the acceptance waits for its turn does not alter it."""
    started, release = asyncio.Event(), asyncio.Event()

    async def _hold(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        started.set()
        await release.wait()
        return AiohttpClientMockResponse(method, url)

    aioclient_mock.get(REJECT_URL, side_effect=_hold)
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)

    rejection = asyncio.create_task(_press(hass, mock_config_entry, "reject"))
    await started.wait()
    acceptance = asyncio.create_task(_accept(hass, mock_config_entry))
    for _ in range(20):
        await asyncio.sleep(0)
    await _select(hass, mock_config_entry, "bicycle")
    release.set()
    await asyncio.gather(rejection, acceptance)

    assert _queries(aioclient_mock)[-1] == {"transport": "CAR"}


# --- How long a choice applies --------------------------------------------------


async def test_the_choice_has_no_time_limit(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Weeks and an accepted mission later it still applies to the next mission."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    await _select(hass, mock_config_entry, "bicycle")
    await _press(hass, mock_config_entry, "accept")

    freezer.tick(timedelta(days=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert _state(hass, mock_config_entry).state == "bicycle"
    await _press(hass, mock_config_entry, "accept")
    assert _queries(aioclient_mock) == [{"transport": "BICYCLE"}] * 2


async def test_alarms_and_resets_do_not_change_the_choice(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A real alarm, a reset and the end of a mission keep it."""
    await async_setup_entry(hass, mock_config_entry)
    await _select(hass, mock_config_entry, "feet")

    for reset in (True, False):
        freezer.tick(timedelta(minutes=5))
        response = await webhook.async_handle_webhook(
            hass, WEBHOOK_ID, MockRequest(b"", "test", method="POST")
        )
        assert response.status == 200
        assert mock_config_entry.runtime_data.alarm.active is True
        if reset:
            await _press(hass, mock_config_entry, "reset_alarm")
        else:
            freezer.tick(timedelta(minutes=31))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()
        assert mock_config_entry.runtime_data.alarm.active is False
        assert _state(hass, mock_config_entry).state == "feet"


async def test_choosing_during_a_simulated_alarm(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Choosing works, accepting is locked; the choice applies after the test."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    await _press(hass, mock_config_entry, "simulate_alarm")

    await _select(hass, mock_config_entry, "bicycle")
    with pytest.raises(ServiceValidationError):
        await _press(hass, mock_config_entry, "accept")
    assert aioclient_mock.call_count == 0

    await _press(hass, mock_config_entry, "reset_alarm")
    await _press(hass, mock_config_entry, "accept")
    assert _queries(aioclient_mock) == [{"transport": "BICYCLE"}]


@pytest.mark.parametrize("restart", [False, True])
async def test_the_choice_survives(
    hass: HomeAssistant,
    storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    restart: bool,
) -> None:
    """A reload and a restart keep it; without test times it creates the file."""
    entry = mock_config_entry
    key = f"{DOMAIN}.{entry.entry_id}"
    await async_setup_entry(hass, entry)
    await _write_file(hass, freezer)
    assert key not in storage
    await _select(hass, entry, "bicycle")

    if restart:
        await _restart(hass, freezer, entry)
        assert storage[key]["data"]["transport"] == {
            "value": "bicycle",
            "default": "car",
        }
    else:
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert _state(hass, entry).state == "bicycle"

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in storage


async def test_choosing_the_default_ends_the_deviation(
    hass: HomeAssistant,
    storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Then nothing is stored any more."""
    await async_setup_entry(hass, mock_config_entry)
    await _select(hass, mock_config_entry, "bicycle")
    await _select(hass, mock_config_entry, "car")
    await _write_file(hass, freezer)

    assert _state(hass, mock_config_entry).state == "car"
    assert "transport" not in storage[f"{DOMAIN}.{mock_config_entry.entry_id}"]["data"]


async def test_another_default_replaces_the_choice(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The new default applies at once; the old choice does not come back."""
    aioclient_mock.get(ACCEPT_URL)
    entry = mock_config_entry
    await async_setup_entry(hass, entry)
    await _select(hass, entry, "bicycle")

    # Another option keeps the choice.
    await _change_options(hass, entry, **{CONF_RESET_MINUTES: 45})
    assert _state(hass, entry).state == "bicycle"

    await _change_options(hass, entry, **{CONF_DEFAULT_TRANSPORT: "feet"})
    assert _state(hass, entry).state == "feet"
    await _press(hass, entry, "accept")
    assert _queries(aioclient_mock) == [{"transport": "FEET"}]

    await _change_options(hass, entry, **{CONF_DEFAULT_TRANSPORT: "car"})
    assert _state(hass, entry).state == "car"


@pytest.mark.parametrize(
    "stored",
    [
        {},  # the file of version 1.0.0
        {"transport": None},
        {"transport": "bicycle"},
        {"transport": {"value": "bicycle"}},
        {"transport": {"default": "car"}},
        {"transport": {"value": "BIKE", "default": "car"}},
        {"transport": {"value": ["bicycle"], "default": "car"}},
        {"transport": {"value": "bicycle", "default": 5}},
        {"transport": {"value": "bicycle", "default": "feet"}},
    ],
)
async def test_a_file_without_a_valid_choice(
    hass: HomeAssistant,
    storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    stored: dict[str, Any],
) -> None:
    """The default applies, and the test calls are not lost."""
    freezer.move_to(TEST_START)
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "data": {
            "configured": [1],
            "windows": {"1": {"start": TEST_START.isoformat(), "calls": 3}},
            **stored,
        },
    }

    await async_setup_entry(hass, entry)

    assert _state(hass, entry).state == "car"
    store = entry.runtime_data.store
    assert store.configured == {1}
    assert store.count(1) == 3


async def test_a_file_without_windows_keeps_the_choice(
    hass: HomeAssistant, storage: dict[str, Any], mock_config_entry: MockConfigEntry
) -> None:
    """The parts of the file are read independently."""
    storage[f"{DOMAIN}.{mock_config_entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "data": {"transport": {"value": "feet", "default": "car"}},
    }

    await async_setup_entry(hass, mock_config_entry)

    assert _state(hass, mock_config_entry).state == "feet"


# --- Privacy --------------------------------------------------------------------


async def test_the_choice_is_neither_logged_nor_in_the_diagnostics(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The diagnostics only say whether a choice replaces the default."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    assert diagnostics["reply"]["transport_selected"] is False

    await _select(hass, mock_config_entry, "bicycle")
    await _press(hass, mock_config_entry, "accept")

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    assert diagnostics["reply"]["transport_selected"] is True
    assert "bicycle" not in str(diagnostics).lower()
    messages = [
        record.getMessage().lower()
        for record in caplog.records
        if record.name.startswith("custom_components.ff_agent")
    ]
    assert messages
    assert not any("bicycle" in message for message in messages)
