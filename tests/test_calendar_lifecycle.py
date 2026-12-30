"""Tests for a running retrieval and a pending reauthentication when things change."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ff_agent.calendar_feed import parse_feed
from custom_components.ff_agent.const import CALENDAR_KEYS, CALENDAR_MAX_BYTES, DOMAIN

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

FEED = make_feed(mission("20261014T170000Z"))
OTHER_DATA = {**CALENDAR_DATA, "calendar_url": OTHER_CALENDAR_URL}


class Hanging:
    """A calendar that never answers; it notes whether it was given up."""

    def __init__(self) -> None:
        """Initialize the events."""
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()
        self.calls = 0

    async def __call__(self, *args: Any) -> None:
        """Wait until the request is cancelled."""
        self.calls += 1
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled.set()
            raise


async def _remove_calendar(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    menu = await open_options(hass, entry, "calendar")
    form = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "calendar_remove"}
    )
    result = await hass.config_entries.options.async_configure(form["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def _start_scheduled_retrieval(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
) -> Hanging:
    """Set up with a working calendar, then let the next retrieval hang."""
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    await async_setup_entry(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    hanging = Hanging()
    aioclient_mock.clear_requests()
    aioclient_mock.get(CALENDAR_URL, side_effect=hanging)
    freezer.tick(timedelta(hours=6, minutes=1))
    async_fire_time_changed(hass)
    await asyncio.wait_for(hanging.started.wait(), 5)
    return hanging


async def test_unload_gives_up_the_first_retrieval(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The request in the background does not survive the entry."""
    hanging = Hanging()
    aioclient_mock.get(CALENDAR_URL, side_effect=hanging)
    entry = entry_with_calendar(mock_config_entry)
    await async_setup_entry(hass, entry)
    await asyncio.wait_for(hanging.started.wait(), 5)

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hanging.cancelled.is_set()


@pytest.mark.parametrize("action", ["unload", "reload", "remove_calendar"])
async def test_a_running_scheduled_retrieval_is_given_up(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    action: str,
) -> None:
    """Also a later retrieval ends with the entry; no reauthentication follows."""
    entry = entry_with_calendar(mock_config_entry)
    hanging = await _start_scheduled_retrieval(hass, aioclient_mock, freezer, entry)
    aioclient_mock.clear_requests()
    aioclient_mock.get(CALENDAR_URL, text=FEED)

    if action == "unload":
        assert await hass.config_entries.async_unload(entry.entry_id)
    elif action == "reload":
        assert await hass.config_entries.async_reload(entry.entry_id)
    else:
        await _remove_calendar(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert hanging.cancelled.is_set()
    assert aioclient_mock.call_count == (1 if action == "reload" else 0)
    assert hass.config_entries.flow.async_progress() == []


@pytest.mark.parametrize("action", ["remove", "replace"])
async def test_the_options_end_a_pending_reauthentication(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    action: str,
) -> None:
    """A removed or replaced calendar leaves no dialog and no repair issue."""
    aioclient_mock.get(CALENDAR_URL, status=401)
    aioclient_mock.get(OTHER_CALENDAR_URL, text=FEED)
    entry = entry_with_calendar(mock_config_entry)
    await async_setup_entry(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    issues = ir.async_get(hass)
    issue_id = f"config_entry_reauth_{DOMAIN}_{entry.entry_id}"
    assert len(hass.config_entries.flow.async_progress()) == 1
    assert issues.async_get_issue("homeassistant", issue_id)

    if action == "remove":
        await _remove_calendar(hass, entry)
    else:
        menu = await open_options(hass, entry, "calendar")
        form = await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": "calendar_setup"}
        )
        menu = await hass.config_entries.options.async_configure(
            form["flow_id"], OTHER_CALENDAR_INPUT
        )
        await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": "calendar_save"}
        )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert hass.config_entries.flow.async_progress() == []
    assert issues.async_get_issue("homeassistant", issue_id) is None


async def test_reauth_refuses_the_calendar_of_another_entry_and_logs_nothing(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Also the reauthentication checks the address; the log has no credentials."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(CALENDAR_URL, status=401)
    aioclient_mock.get(OTHER_CALENDAR_URL, text=FEED)
    entry = entry_with_calendar(mock_config_entry)
    await async_setup_entry(hass, entry)
    other_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        other_entry, data={**other_entry.data, **OTHER_DATA}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    (flow,) = hass.config_entries.flow.async_progress()

    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], OTHER_CALENDAR_INPUT
    )

    assert result["errors"] == {"calendar_url": "calendar_in_use"}
    assert {key: entry.data[key] for key in CALENDAR_KEYS} == CALENDAR_DATA
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], CALENDAR_INPUT
    )
    assert result["errors"] == {"base": "calendar_auth_failed"}
    ours = "\n".join(
        f"{record.getMessage()}\n{record.exc_text or ''}"
        for record in caplog.records
        if record.name.startswith("custom_components.ff_agent")
        or record.levelno >= logging.WARNING
    )
    for secret in (CALENDAR_ID, CALENDAR_USERNAME, CALENDAR_PASSWORD, CALENDAR_QUERY):
        assert secret not in ours


def test_parser_tolerates_blank_lines_and_trailing_spaces() -> None:
    """Padding around the lines does not make a calendar incomplete."""
    text = make_feed(mission("20261014T170000Z")).replace("\r\n", "  \r\n\r\n")
    assert len(parse_feed(text).missions) == 1


async def test_an_answer_of_exactly_the_limit_is_read(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The size limit is inclusive."""
    content = FEED.encode()
    content += b"\n" * (CALENDAR_MAX_BYTES - len(content))
    aioclient_mock.get(CALENDAR_URL, content=content)
    entry = entry_with_calendar(mock_config_entry)
    await async_setup_entry(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert len(entry.runtime_data.calendar.data.missions) == 1
