"""Tests for the dialogs of the calendar in the options and the reauth flow."""

from __future__ import annotations

import base64
import logging
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
import voluptuous as vol__tmp
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult, FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ff_agent.const import CALENDAR_IMAGE_URL, CALENDAR_KEYS

from .common import (
    async_setup_entry,
    entry_with_calendar,
    make_feed,
    mission,
    open_options,
)
from .const import (
    CALENDAR_DATA,
    CALENDAR_ID,
    CALENDAR_INPUT,
    CALENDAR_PASSWORD,
    CALENDAR_QUERY,
    CALENDAR_URL,
    CALENDAR_USERNAME,
    OTHER_CALENDAR_INPUT,
    OTHER_CALENDAR_URL,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

FEED = make_feed(mission("20261014T170000Z"), mission("20260901T100000Z"))
OTHER_DATA = {**CALENDAR_DATA, "calendar_url": OTHER_CALENDAR_URL}

FULL_URL = CALENDAR_INPUT["calendar_url"]

# Wrong input or a wrong answer: address, answer, errors.
MISTAKES: list[tuple[str, dict[str, Any], dict[str, str]]] = [
    (
        f"https://example.com/app2/ical/x{CALENDAR_QUERY}",
        {},
        {"calendar_url": "invalid_calendar_url"},
    ),
    (
        CALENDAR_URL.replace("https://", "https://a:hidden@"),
        {},
        {"calendar_url": "invalid_calendar_url"},
    ),
    # The address of the basic authentication.
    (CALENDAR_URL, {}, {"calendar_url": "calendar_credentials_missing"}),
    (FULL_URL, {"status": 401}, {"base": "calendar_auth_failed"}),
    (FULL_URL, {"status": 404}, {"base": "calendar_auth_failed"}),
    (FULL_URL, {"status": 500}, {"base": "calendar_unreachable"}),
    (FULL_URL, {"exc": TimeoutError()}, {"base": "calendar_unreachable"}),
    (FULL_URL, {"text": "<html></html>"}, {"base": "calendar_invalid"}),
]


async def _submit(
    hass: HomeAssistant, flow: FlowResult, values: dict[str, Any]
) -> FlowResult:
    result = await hass.config_entries.options.async_configure(flow["flow_id"], values)
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def _choose(hass: HomeAssistant, flow: FlowResult, step: str) -> FlowResult:
    return await _submit(hass, flow, {"next_step_id": step})


def _assert_empty_form(form: FlowResult, step: str) -> None:
    """One hidden field without any value, neither a stored nor an entered one.

    The picture is there every time, also after a mistake.
    """
    assert (form["type"], form["step_id"]) == (FlowResultType.FORM, step)
    ((key, selector),) = form["data_schema"].schema.items()
    assert key == "calendar_url"
    assert key.description is None
    assert isinstance(key.default, vol.Undefined)
    assert selector.config["type"] == "password"
    assert form["description_placeholders"]["calendar_image_url"] == CALENDAR_IMAGE_URL


def _stored(entry: MockConfigEntry) -> dict[str, Any]:
    return {key: entry.data[key] for key in CALENDAR_KEYS if key in entry.data}


async def test_set_up(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Form, trial retrieval, confirmation, one reload; the options stay."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    await async_setup_entry(hass, mock_config_entry)
    data, options = dict(mock_config_entry.data), dict(mock_config_entry.options)

    form = await open_options(hass, mock_config_entry, "calendar")
    _assert_empty_form(form, "calendar_setup")
    menu = await _submit(
        hass, form, {"calendar_url": f"{CALENDAR_URL}?user=na%40me&pw=w%26%2Brd"}
    )
    assert (menu["type"], menu["step_id"]) == (FlowResultType.MENU, "calendar_confirm")
    assert menu["menu_options"] == ["calendar_save", "calendar_setup"]
    assert menu["description_placeholders"] == {
        "count": "2",
        "last": "2026-10-14 19:00",
    }
    assert mock_config_entry.data == data

    with patch.object(
        hass.config_entries, "async_reload", wraps=hass.config_entries.async_reload
    ) as reload:
        result = await _choose(hass, menu, "calendar_save")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert reload.call_count == 1
    assert mock_config_entry.data == {
        **data,
        "calendar_url": CALENDAR_URL,
        "calendar_username": "na@me",
        "calendar_password": "w&+rd",
        "known_features": ["calendar"],
    }
    assert mock_config_entry.options == options
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert len(mock_config_entry.runtime_data.calendar.data.missions) == 2


@pytest.mark.parametrize(("url", "answer", "errors"), MISTAKES)
async def test_mistakes_can_be_corrected(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    url: str,
    answer: dict[str, Any],
    errors: dict[str, str],
) -> None:
    """Every error shows the empty form again, nothing of the address is repeated."""
    aioclient_mock.get(CALENDAR_URL, **answer)
    await async_setup_entry(hass, mock_config_entry)
    form = await open_options(hass, mock_config_entry, "calendar")

    form = await _submit(hass, form, {"calendar_url": url})
    _assert_empty_form(form, "calendar_setup")
    assert form["errors"] == errors
    assert set(form["description_placeholders"]) == {"calendar_image_url"}
    assert _stored(mock_config_entry) == {}

    aioclient_mock.clear_requests()
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    menu = await _submit(hass, form, CALENDAR_INPUT)
    await _choose(hass, menu, "calendar_save")
    assert _stored(mock_config_entry) == CALENDAR_DATA


async def test_the_dialog_logs_no_part_of_the_address(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Trial retrieval and saving use basic authentication and log no secret."""
    caplog.set_level(logging.DEBUG)
    await async_setup_entry(hass, mock_config_entry)
    form = await open_options(hass, mock_config_entry, "calendar")
    for url, answer, _ in MISTAKES:
        aioclient_mock.clear_requests()
        aioclient_mock.get(CALENDAR_URL, **answer)
        form = await _submit(hass, form, {"calendar_url": url})

    aioclient_mock.clear_requests()
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    menu = await _submit(hass, form, CALENDAR_INPUT)
    ((_, url, _, headers),) = aioclient_mock.mock_calls
    assert str(url) == CALENDAR_URL
    credentials = f"{CALENDAR_USERNAME}:{CALENDAR_PASSWORD}".encode()
    token = base64.b64encode(credentials).decode("ascii")
    assert headers == {"Authorization": f"Basic {token}"}
    await _choose(hass, menu, "calendar_save")

    ours = "\n".join(
        f"{record.getMessage()} {record.exc_text}"
        for record in caplog.records
        if record.name.startswith("custom_components.ff_agent")
        or record.levelno >= logging.WARNING
    )
    secrets = (CALENDAR_ID, CALENDAR_USERNAME, CALENDAR_PASSWORD, CALENDAR_QUERY)
    for secret in (*secrets, token, "hidden"):
        assert secret not in ours


async def test_no_and_an_empty_calendar(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """No mission has its own question; "No" leads back to the form."""
    aioclient_mock.get(CALENDAR_URL, text=make_feed("SUMMARY:S: Shift"))
    await async_setup_entry(hass, mock_config_entry)
    form = await open_options(hass, mock_config_entry, "calendar")

    menu = await _submit(hass, form, CALENDAR_INPUT)
    assert menu["step_id"] == "calendar_confirm_empty"
    assert menu["menu_options"] == ["calendar_save", "calendar_setup"]
    form = await _choose(hass, menu, "calendar_setup")
    _assert_empty_form(form, "calendar_setup")
    assert _stored(mock_config_entry) == {}

    menu = await _submit(hass, form, CALENDAR_INPUT)
    await _choose(hass, menu, "calendar_save")
    assert _stored(mock_config_entry) == CALENDAR_DATA


async def test_replace_and_remove(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The stored values are never shown; removing stops the retrieval."""
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    aioclient_mock.get(OTHER_CALENDAR_URL, text=FEED)
    entry = entry_with_calendar(mock_config_entry)
    await async_setup_entry(hass, entry)

    menu = await open_options(hass, entry, "calendar")
    assert (menu["type"], menu["step_id"]) == (FlowResultType.MENU, "calendar")
    assert menu["menu_options"] == ["calendar_setup", "calendar_remove"]
    form = await _choose(hass, menu, "calendar_setup")
    _assert_empty_form(form, "calendar_setup")
    menu = await _submit(hass, form, OTHER_CALENDAR_INPUT)
    await _choose(hass, menu, "calendar_save")
    assert _stored(entry) == OTHER_DATA

    menu = await open_options(hass, entry, "calendar")
    form = await _choose(hass, menu, "calendar_remove")
    assert (form["type"], form["step_id"]) == (FlowResultType.FORM, "calendar_remove")
    assert _stored(entry) == OTHER_DATA
    aioclient_mock.clear_requests()
    result = await _submit(hass, form, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    # Its hint does not come back.
    known = {"known_features": ["calendar"]}
    assert entry.data == {**mock_config_entry.data, **known}
    assert entry.options == mock_config_entry.options
    assert entry.runtime_data.calendar is None
    assert aioclient_mock.call_count == 0


async def test_the_calendar_of_another_entry(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """Two persons cannot share a calendar; it is not even retrieved."""
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    await async_setup_entry(hass, entry_with_calendar(mock_config_entry))
    await async_setup_entry(hass, other_entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    calls = aioclient_mock.call_count

    form = await open_options(hass, other_entry, "calendar")
    form = await _submit(hass, form, CALENDAR_INPUT)
    assert form["errors"] == {"calendar_url": "calendar_in_use"}
    assert aioclient_mock.call_count == calls


# --- Reauthentication -----------------------


async def test_reauth(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The refused access is replaced; the retrieval goes on."""
    aioclient_mock.get(CALENDAR_URL, status=401)
    aioclient_mock.get(OTHER_CALENDAR_URL, text=FEED)
    entry = entry_with_calendar(mock_config_entry)
    await async_setup_entry(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)

    (flow,) = hass.config_entries.flow.async_progress()
    form = await hass.config_entries.flow.async_configure(flow["flow_id"])
    _assert_empty_form(form, "reauth_confirm")
    placeholders = form["description_placeholders"]
    assert placeholders["title"] == entry.title
    assert CALENDAR_ID not in str(placeholders)

    form = await hass.config_entries.flow.async_configure(
        flow["flow_id"], CALENDAR_INPUT
    )
    assert form["errors"] == {"base": "calendar_auth_failed"}
    _assert_empty_form(form, "reauth_confirm")

    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], OTHER_CALENDAR_INPUT
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    known = {"known_features": ["calendar"]}
    assert entry.data == {**mock_config_entry.data, **OTHER_DATA, **known}
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.calendar.auth_failed is False
    assert entry.runtime_data.calendar.last_success is not None
    assert hass.config_entries.flow.async_progress() == []


async def test_unencoded_special_characters_reach_the_header_only(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A pasted "+", "&" or "#" stays; address and log never contain it."""
    caplog.set_level(logging.DEBUG)
    password = "se+cr&et#pw?x"
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    await async_setup_entry(hass, mock_config_entry)
    form = await open_options(hass, mock_config_entry, "calendar")

    menu = await _submit(
        hass,
        form,
        {"calendar_url": f"{CALENDAR_URL}?user={CALENDAR_USERNAME}&pw={password}"},
    )
    await _choose(hass, menu, "calendar_save")

    assert _stored(mock_config_entry) == {
        **CALENDAR_DATA,
        "calendar_password": password,
    }
    token = base64.b64encode(f"{CALENDAR_USERNAME}:{password}".encode()).decode()
    # The trial retrieval and the one after the reload.
    assert len(aioclient_mock.mock_calls) >= 2
    for _, url, _, headers in aioclient_mock.mock_calls:
        assert str(url) == CALENDAR_URL
        assert headers["Authorization"] == f"Basic {token}"
    for record in caplog.records:
        if (
            record.name.startswith("custom_components.ff_agent")
            or record.levelno >= logging.WARNING
        ):
            text = f"{record.getMessage()}{record.exc_text}"
            for secret in (password, token, CALENDAR_ID, CALENDAR_USERNAME):
                assert secret not in text


@pytest.mark.parametrize(
    ("starts", "last"),
    [
        # A few minutes ahead still count, later entries do not.
        (
            ("20260901T100000Z", "20261014T170400Z", "20261224T180000Z"),
            "2026-10-14 19:04",
        ),
        (("20260901T100000Z", "20261224T180000Z"), "2026-09-01 12:00"),
        # Only future entries: the latest of them, so that the user can check them.
        (("20261218T180000Z", "20261224T180000Z"), "2026-12-24 19:00"),
    ],
)
async def test_the_confirmation_with_future_missions(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    starts: tuple[str, ...],
    last: str,
) -> None:
    """The dialog shows the time that the sensor will show."""
    freezer.move_to("2026-10-14 17:00:00+00:00")
    await hass.config.async_set_time_zone("Europe/Berlin")
    aioclient_mock.get(CALENDAR_URL, text=make_feed(*(mission(s) for s in starts)))
    await async_setup_entry(hass, mock_config_entry)
    form = await open_options(hass, mock_config_entry, "calendar")

    menu = await _submit(hass, form, CALENDAR_INPUT)
    assert menu["step_id"] == "calendar_confirm"
    assert menu["description_placeholders"] == {
        "count": str(len(starts)),
        "last": last,
    }
