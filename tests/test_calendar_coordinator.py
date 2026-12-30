"""Tests for the regular retrieval of the calendar and its place in the setup."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import aiohttp
import pytest
from homeassistant.components import webhook
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util.aiohttp import MockRequest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ff_agent.const import DOMAIN
from custom_components.ff_agent.diagnostics import async_get_config_entry_diagnostics
from custom_components.ff_agent.models import ReplyAction
from custom_components.ff_agent.reply import async_send_reply

from .common import async_setup_entry, entry_with_calendar, make_feed, mission
from .const import (
    ACCEPT_URL,
    CALENDAR_ID,
    CALENDAR_PASSWORD,
    CALENDAR_URL,
    CALENDAR_USERNAME,
    WEBHOOK_ID,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

KEYWORD = "Invented-Keyword-Secret"
PLACE = "Invented-Place-Secret"
FEED = make_feed(mission("20261014T170000Z", f"{KEYWORD}, {PLACE}"))
SECRETS = (CALENDAR_ID, CALENDAR_USERNAME, CALENDAR_PASSWORD, KEYWORD, PLACE)
# Answers that are not a usable calendar, with the value of "last_error".
FAILURES: list[tuple[dict[str, Any], int | str]] = [
    ({"status": 401, "text": FEED}, 401),
    ({"status": 404, "text": FEED}, 404),
    ({"status": 500, "text": FEED}, 500),
    ({"exc": TimeoutError(CALENDAR_URL)}, "TimeoutError"),
    ({"exc": aiohttp.ClientConnectionError(CALENDAR_URL)}, "ClientConnectionError"),
    ({"text": FEED[:-20]}, "CalendarFormatError"),
]


@pytest.fixture
def entry(mock_config_entry: MockConfigEntry) -> MockConfigEntry:
    """Return an entry with a calendar."""
    return entry_with_calendar(mock_config_entry)


async def _finish(hass: HomeAssistant) -> None:
    """Wait for the retrieval in the background as well."""
    await hass.async_block_till_done(wait_background_tasks=True)


async def _wait(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, **delta: int
) -> None:
    """Let time pass."""
    freezer.tick(timedelta(**delta))
    async_fire_time_changed(hass)
    await _finish(hass)


def _calendar_calls(aioclient_mock: AiohttpClientMocker) -> int:
    """Return how often the calendar was retrieved."""
    return sum(str(call[1]) == CALENDAR_URL for call in aioclient_mock.mock_calls)


async def _assert_alarm_and_reply_work(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    """Receive an alarm and accept it."""
    assert entry.state is ConfigEntryState.LOADED
    aioclient_mock.get(ACCEPT_URL)
    response = await webhook.async_handle_webhook(
        hass, WEBHOOK_ID, MockRequest(content=b"", mock_source="test", method="POST")
    )
    assert response.status == HTTPStatus.OK
    assert entry.runtime_data.alarm.active
    assert (await async_send_reply(hass, entry, ReplyAction.ACCEPT)).success


async def test_regular_retrieval(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
) -> None:
    """Once after the setup, then every six hours, and never after unloading."""
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    await async_setup_entry(hass, entry)
    await _finish(hass)
    assert _calendar_calls(aioclient_mock) == 1
    assert len(entry.runtime_data.calendar.data.missions) == 1

    await _wait(hass, freezer, hours=5)
    assert _calendar_calls(aioclient_mock) == 1
    await _wait(hass, freezer, hours=1, minutes=1)
    assert _calendar_calls(aioclient_mock) == 2

    assert await hass.config_entries.async_unload(entry.entry_id)
    await _wait(hass, freezer, hours=7)
    assert _calendar_calls(aioclient_mock) == 2


async def test_a_slow_calendar_does_not_hold_up_the_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    """The entry works while the answer is still missing."""
    started = asyncio.Event()

    async def never(*args: Any) -> None:
        started.set()
        await asyncio.Event().wait()

    aioclient_mock.get(CALENDAR_URL, side_effect=never)
    await async_setup_entry(hass, entry)
    await started.wait()

    await _assert_alarm_and_reply_work(hass, aioclient_mock, entry)
    assert entry.runtime_data.calendar.last_success is None
    # Unloading cancels the retrieval.
    assert await hass.config_entries.async_unload(entry.entry_id)
    await _finish(hass)


@pytest.mark.parametrize(("answer", "last_error"), FAILURES)
async def test_a_failing_calendar_changes_nothing_else_and_leaks_nothing(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    answer: dict[str, Any],
    last_error: int | str,
) -> None:
    """Alarm and reply work; log, diagnostics, store and states have no secret."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(CALENDAR_URL, **answer)
    await async_setup_entry(hass, entry)
    await _finish(hass)

    calendar = entry.runtime_data.calendar
    assert (calendar.last_error, calendar.last_success) == (last_error, None)
    assert calendar.auth_failed is (last_error in (401, 404))
    await _assert_alarm_and_reply_work(hass, aioclient_mock, entry)

    # The reply causes a retrieval. It recovers, unless the access was refused.
    aioclient_mock.clear_requests()
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    await _wait(hass, freezer, minutes=1)
    assert _calendar_calls(aioclient_mock) == (0 if calendar.auth_failed else 1)
    assert calendar.last_error == (last_error if calendar.auth_failed else None)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    states = [
        state.as_dict()
        for registry_entry in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if (state := hass.states.get(registry_entry.entity_id))
    ]
    await _wait(hass, freezer, minutes=1)  # the store writes with a delay
    stored = {key: hass_storage[key] for key in hass_storage if key.startswith(DOMAIN)}
    assert stored
    log = "\n".join(
        f"{record.getMessage()}\n{record.exc_text or ''}"
        for record in caplog.records
        if record.name.startswith("custom_components.ff_agent")
        or record.levelno >= logging.WARNING
    )
    assert "FF Agent calendar" in log
    dumped = json.dumps([diagnostics, states, stored], default=str, ensure_ascii=False)
    for secret in SECRETS:
        assert secret not in log
        assert secret not in dumped


async def test_a_refused_access_starts_one_reauthentication(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
) -> None:
    """The retrieval rests until the user has entered new credentials."""
    aioclient_mock.get(CALENDAR_URL, status=401)
    await async_setup_entry(hass, entry)
    await _finish(hass)

    for _ in range(3):
        await _wait(hass, freezer, hours=7)
    assert _calendar_calls(aioclient_mock) == 1
    (flow,) = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flow["context"]["source"] == SOURCE_REAUTH
    assert flow["step_id"] == "reauth_confirm"
    assert entry.state is ConfigEntryState.LOADED


async def test_retry_after_replaces_the_interval(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
) -> None:
    """The pause that the server asks for applies once."""
    aioclient_mock.get(CALENDAR_URL, status=429, headers={"Retry-After": "600"})
    await async_setup_entry(hass, entry)
    await _finish(hass)
    await _wait(hass, freezer, minutes=9)
    assert _calendar_calls(aioclient_mock) == 1
    await _wait(hass, freezer, minutes=2)
    assert _calendar_calls(aioclient_mock) == 2


async def test_an_unexpected_error_is_only_named(
    hass: HomeAssistant, entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    """Even a mistake in the client does not put the address into the log."""
    caplog.set_level(logging.DEBUG)
    with patch(
        "custom_components.ff_agent.coordinator.CalendarClient.async_fetch",
        side_effect=RuntimeError(CALENDAR_URL),
    ):
        await async_setup_entry(hass, entry)
        await _finish(hass)
    assert entry.runtime_data.calendar.last_error == "RuntimeError"
    assert "Error fetching FF Agent calendar data: RuntimeError" in caplog.text
    ours = [record for record in caplog.records if record.name.endswith("coordinator")]
    assert ours
    for record in ours:
        assert CALENDAR_ID not in f"{record.getMessage()}{record.exc_text}"


async def test_entries_without_a_calendar_stay_as_they_are(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """No request, no coordinator, no change of the entry."""
    data = dict(mock_config_entry.data)
    options = dict(mock_config_entry.options)
    await async_setup_entry(hass, mock_config_entry)
    await _wait(hass, freezer, hours=7)

    assert aioclient_mock.call_count == 0
    assert mock_config_entry.runtime_data.calendar is None
    assert (mock_config_entry.data, mock_config_entry.options) == (data, options)


async def test_the_calendar_enables_one_entity(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """The entities are the same with and without a calendar, but one is disabled."""
    aioclient_mock.get(CALENDAR_URL, text=FEED)
    await async_setup_entry(hass, entry)
    await async_setup_entry(hass, other_entry)
    await _finish(hass)
    registry = er.async_get(hass)
    with_calendar, without = (
        {
            (item.domain, item.unique_id.removeprefix(one.entry_id)): item.disabled_by
            for item in er.async_entries_for_config_entry(registry, one.entry_id)
        }
        for one in (entry, other_entry)
    )
    key = ("binary_sensor", "_last_mission_accepted")
    assert with_calendar.pop(key) is None
    assert without.pop(key) is er.RegistryEntryDisabler.INTEGRATION
    assert with_calendar == without
