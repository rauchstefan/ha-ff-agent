"""Tests for the dialogs of the calendar in the options and the reauth flow."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult, FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ff_agent.const import CALENDAR_KEYS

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
    CALENDAR_PASSWORD,
    CALENDAR_URL,
    CALENDAR_USERNAME,
    OTHER_CALENDAR_URL,
)

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

FEED = make_feed(mission("20261014T170000Z"), mission("20260901T100000Z"))
OTHER_DATA = {**CALENDAR_DATA, "calendar_url": OTHER_CALENDAR_URL}

# Wrong input or a wrong answer: changed input, answer, errors.
MISTAKES: list[tuple[dict[str, Any], dict[str, Any], dict[str, str]]] = [
    (
        {"calendar_url": "https://example.com/app2/ical/x"},
        {},
        {"calendar_url": "invalid_calendar_url"},
    ),
    ({"calendar_password": ""}, {}, {"base": "calendar_credentials_missing"}),
    ({}, {"status": 401}, {"base": "calendar_auth_failed"}),
    ({}, {"status": 404}, {"base": "calendar_auth_failed"}),
    ({}, {"status": 500}, {"base": "calendar_unreachable"}),
    ({}, {"exc": TimeoutError()}, {"base": "calendar_unreachable"}),
    ({}, {"text": "<html></html>"}, {"base": "calendar_invalid"}),
]


async def _submit(
    hass: HomeAssistant, flow: FlowResult, values: dict[str, Any]
) -> FlowResult:
    result = await hass.config_entries.options.async_configure(flow["flow_id"], values)
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def _choose(hass: HomeAssistant, flow: FlowResult, step: str) -> FlowResult:
    return await _submit(hass, flow, {"next_step_id": step})


def _suggested(result: FlowResult) -> dict[str, Any]:
    return {
        str(key): key.description["suggested_value"]
        for key in result["data_schema"].schema
        if key.description
    }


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
    assert (form["type"], form["step_id"]) == (FlowResultType.FORM, "calendar_setup")
    assert _suggested(form) == {}
    # The address with the credentials, as FF Agent shows it, is enough.
    menu = await _submit(
        hass, form, {"calendar_url": f"{CALENDAR_URL}?user=name&pw=word"}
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
        "calendar_username": "name",
        "calendar_password": "word",
    }
    assert mock_config_entry.options == options
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert len(mock_config_entry.runtime_data.calendar.data.missions) == 2


@pytest.mark.parametrize(("change", "answer", "errors"), MISTAKES)
async def test_mistakes_can_be_corrected(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    change: dict[str, Any],
    answer: dict[str, Any],
    errors: dict[str, str],
) -> None:
    """Every error shows the form again, without the password."""
    aioclient_mock.get(CALENDAR_URL, **answer)
    await async_setup_entry(hass, mock_config_entry)
    form = await open_options(hass, mock_config_entry, "calendar")
    values = {**CALENDAR_DATA, **change}

    form = await _submit(hass, form, values)
    assert (form["type"], form["step_id"]) == (FlowResultType.FORM, "calendar_setup")
    assert form["errors"] == errors
    assert _suggested(form) == {
        "calendar_url": values["calendar_url"],
        "calendar_username": CALENDAR_USERNAME,
    }
    assert _stored(mock_config_entry) == {}

    aioclient_mock.clear_requests()
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    menu = await _submit(hass, form, CALENDAR_DATA)
    await _choose(hass, menu, "calendar_save")
    assert _stored(mock_config_entry) == CALENDAR_DATA


@pytest.mark.parametrize(
    ("url", "kept"),
    [
        (f"{CALENDAR_URL}/x?user=a&pw=hidden", {"calendar_url": f"{CALENDAR_URL}/x"}),
        (CALENDAR_URL.replace("https://", "https://a:hidden@"), {}),
    ],
)
async def test_a_password_in_the_address_is_not_shown_again(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, url: str, kept: dict
) -> None:
    """After a mistake the form does not repeat the password."""
    await async_setup_entry(hass, mock_config_entry)
    form = await open_options(hass, mock_config_entry, "calendar")
    form = await _submit(hass, form, {"calendar_url": url})
    assert form["errors"] == {"calendar_url": "invalid_calendar_url"}
    assert _suggested(form) == {**kept, "calendar_username": ""}


async def test_no_and_an_empty_calendar(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """No mission has its own question; "No" leads back to the form."""
    aioclient_mock.get(CALENDAR_URL, text=make_feed("SUMMARY:S: Shift"))
    await async_setup_entry(hass, mock_config_entry)
    form = await open_options(hass, mock_config_entry, "calendar")

    menu = await _submit(hass, form, CALENDAR_DATA)
    assert menu["step_id"] == "calendar_confirm_empty"
    assert menu["menu_options"] == ["calendar_save", "calendar_setup"]
    form = await _choose(hass, menu, "calendar_setup")
    assert (form["type"], form["step_id"]) == (FlowResultType.FORM, "calendar_setup")
    assert _stored(mock_config_entry) == {}

    menu = await _submit(hass, form, CALENDAR_DATA)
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
    assert _suggested(form) == {}
    menu = await _submit(hass, form, OTHER_DATA)
    await _choose(hass, menu, "calendar_save")
    assert _stored(entry) == OTHER_DATA

    menu = await open_options(hass, entry, "calendar")
    form = await _choose(hass, menu, "calendar_remove")
    assert (form["type"], form["step_id"]) == (FlowResultType.FORM, "calendar_remove")
    assert _stored(entry) == OTHER_DATA
    aioclient_mock.clear_requests()
    result = await _submit(hass, form, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.data == mock_config_entry.data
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
    form = await _submit(hass, form, CALENDAR_DATA)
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
    assert (form["type"], form["step_id"]) == (FlowResultType.FORM, "reauth_confirm")
    assert _suggested(form) == {}
    placeholders = form["description_placeholders"]
    assert placeholders["title"] == entry.title
    assert CALENDAR_ID not in str(placeholders)

    form = await hass.config_entries.flow.async_configure(
        flow["flow_id"], CALENDAR_DATA
    )
    assert form["errors"] == {"base": "calendar_auth_failed"}
    assert CALENDAR_PASSWORD not in _suggested(form).values()

    result = await hass.config_entries.flow.async_configure(flow["flow_id"], OTHER_DATA)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {**mock_config_entry.data, **OTHER_DATA}
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.calendar.auth_failed is False
    assert entry.runtime_data.calendar.last_success is not None
    assert hass.config_entries.flow.async_progress() == []
