"""Tests of the numbers of alarms that were accepted while they were active."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ff_agent.const import DOMAIN
from custom_components.ff_agent.entry_store import DATA_STORES
from custom_components.ff_agent.models import ReplyAction
from custom_components.ff_agent.reply import async_get_reply_session, async_send_reply

from .common import async_setup_entry, entry_with_schedules
from .const import ACCEPT_URL, OTHER_DAY, REJECT_URL, TEST_START, WEEKLY

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from pytest_homeassistant.test_util.aiohttp import (
        AiohttpClientMocker,
    )

pytestmark = pytest.mark.usefixtures("berlin")

KEYS = ("total", "day", "month", "year")
ACCEPT = ReplyAction.ACCEPT
REJECT = ReplyAction.REJECT


def _utc(*parts: int) -> datetime:
    return datetime(*parts, tzinfo=UTC)


@pytest.fixture(autouse=True)
def replies(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """Let every reply succeed."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(REJECT_URL)
    return aioclient_mock


def _fail(mock: AiohttpClientMocker, url: str, **kwargs: Any) -> None:
    """Let the replies fail from now on."""
    mock.clear_requests()
    mock.get(url, **kwargs)


def _state(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> State:
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return state


def _accepted(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[int, ...]:
    """Return the states: total, day, month, year."""
    return tuple(int(_state(hass, entry, f"accepted_{key}").state) for key in KEYS)


async def _alarm(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Let a new alarm arrive."""
    assert entry.runtime_data.alarm.async_handle_alarm(dt_util.utcnow())
    await hass.async_block_till_done()


async def _reply(
    hass: HomeAssistant, entry: MockConfigEntry, *actions: ReplyAction, **kwargs: Any
) -> None:
    """Send replies one after the other."""
    for action in actions:
        await async_send_reply(hass, entry, action, **kwargs)
        await hass.async_block_till_done()


async def _go_to(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, when: datetime
) -> None:
    """Go to a time and fire the timers that are due."""
    freezer.move_to(when)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


@asynccontextmanager
async def _in_flight(
    hass: HomeAssistant, entry: MockConfigEntry, action: ReplyAction
) -> AsyncGenerator[None]:
    """Send a reply whose answer arrives at the end of the block."""
    started = asyncio.Event()
    release = asyncio.Event()
    session = async_get_reply_session(hass)
    original = session._request

    async def _slow(*args: Any, **kwargs: Any) -> Any:
        started.set()
        await release.wait()
        return await original(*args, **kwargs)

    with patch.object(session, "_request", _slow):
        task = hass.async_create_task(async_send_reply(hass, entry, action))
        await started.wait()
        # async_block_till_done would wait for the task, so the block must not use it.
        yield
        release.set()
        await task
    await hass.async_block_till_done()


# --- What counts ----------------------------------------------------------------


async def test_the_sensors_start_at_zero(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """They are visible; the total can go back, so it is not total_increasing."""
    await async_setup_entry(hass, mock_config_entry)

    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)
    registry = er.async_get(hass)
    for key in KEYS:
        state = _state(hass, mock_config_entry, f"accepted_{key}")
        assert state.attributes["state_class"] == "total"
        assert ("last_reset" in state.attributes) is (key != "total")
        registry_entry = registry.async_get(state.entity_id)
        assert registry_entry is not None
        assert registry_entry.hidden_by is None
        assert registry_entry.disabled_by is None
        assert registry_entry.entity_category is None


@pytest.mark.parametrize("way", ["button", "action"])
async def test_button_and_action_count(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, way: str
) -> None:
    """Every way through Home Assistant counts; the alarm alone does not."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)

    if way == "button":
        entity_id = er.async_get(hass).async_get_entity_id(
            "button", DOMAIN, f"{mock_config_entry.entry_id}_accept"
        )
        await hass.services.async_call(
            "button", "press", {ATTR_ENTITY_ID: entity_id}, blocking=True
        )
    else:
        await hass.services.async_call(
            DOMAIN,
            "accept",
            {"config_entry_id": mock_config_entry.entry_id},
            blocking=True,
        )
    await hass.async_block_till_done()

    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


@pytest.mark.parametrize(
    ("actions", "expected"),
    [
        ([ACCEPT, ACCEPT], 1),
        ([REJECT], 0),
        ([ACCEPT, REJECT], 0),
        ([ACCEPT, REJECT, REJECT], 0),
        ([REJECT, ACCEPT], 1),
        ([ACCEPT, REJECT, ACCEPT], 1),
        ([ACCEPT, REJECT, ACCEPT, REJECT], 0),
    ],
)
async def test_the_last_reply_decides(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    actions: list[ReplyAction],
    expected: int,
) -> None:
    """An alarm counts at most once; a rejection takes back only its own count."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    freezer.tick(timedelta(seconds=31))
    await _alarm(hass, mock_config_entry)

    for action in actions:
        await _reply(hass, mock_config_entry, action)
        # Longer than the repeat guard, so that every reply is really sent.
        freezer.tick(timedelta(seconds=11))

    assert _accepted(hass, mock_config_entry) == (1 + expected,) * 4


async def test_another_transport_and_a_double_click_do_not_count_again(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
) -> None:
    """The first is sent again, the second is skipped."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    await _reply(hass, mock_config_entry, ACCEPT, ACCEPT, transport="car")
    await _reply(hass, mock_config_entry, ACCEPT, transport="feet")

    assert replies.call_count == 2
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_a_repetition_of_the_alarm_keeps_the_acceptance(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """It is the same alarm, so a rejection after it still takes the count back."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)

    manager = mock_config_entry.runtime_data.alarm
    assert not manager.async_handle_alarm(dt_util.utcnow())
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)

    await _reply(hass, mock_config_entry, REJECT)
    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)


# --- Failures -------------------------------------------------------------------


@pytest.mark.parametrize("failure", [{"status": 500}, {"exc": TimeoutError}])
async def test_a_failed_reply_changes_nothing(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
    failure: dict[str, Any],
) -> None:
    """Only what FF Agent confirmed counts, for both replies."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    _fail(replies, ACCEPT_URL, **failure)
    with pytest.raises(HomeAssistantError):
        await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)

    replies.clear_requests()
    replies.get(ACCEPT_URL)
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)

    _fail(replies, REJECT_URL, **failure)
    with pytest.raises(HomeAssistantError):
        await _reply(hass, mock_config_entry, REJECT)
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_a_failing_count_does_not_disturb_the_reply(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The reply is a success; the log names the type only."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    with patch.object(
        mock_config_entry.runtime_data.store,
        "async_set_accepted",
        side_effect=ValueError("secret detail"),
    ):
        await _reply(hass, mock_config_entry, ACCEPT)

    assert _state(hass, mock_config_entry, "last_reply").state == "accepted"
    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)
    assert "Counting the reply failed (ValueError)" in caplog.text
    assert "secret detail" not in caplog.text


async def test_a_reply_to_an_uncounted_alarm_does_not_reach_the_one_before(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """If counting the second alarm fails, its rejection leaves the first alone."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)

    freezer.tick(timedelta(seconds=31))
    with patch.object(
        mock_config_entry.runtime_data.store,
        "async_count_alarm",
        side_effect=ValueError,
    ):
        await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, REJECT)

    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


# --- Which alarm ----------------------------------------------------------------


@pytest.mark.parametrize("end", ["time", "reset", "reload"])
async def test_a_reply_after_the_end_changes_nothing(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    end: str,
) -> None:
    """Neither does it count nor does it take the count back."""
    await async_setup_entry(hass, mock_config_entry)
    # Without any alarm.
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)
    freezer.tick(timedelta(seconds=11))
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)

    if end == "time":
        await _go_to(hass, freezer, dt_util.utcnow() + timedelta(minutes=30, seconds=1))
    elif end == "reset":
        assert mock_config_entry.runtime_data.alarm.async_reset()
    else:
        assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
        await hass.async_block_till_done()
    assert not mock_config_entry.runtime_data.alarm.active

    await _reply(hass, mock_config_entry, REJECT)
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_an_answer_after_the_end_counts(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The alarm was active when the reply was sent."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    async with _in_flight(hass, mock_config_entry, ACCEPT):
        assert mock_config_entry.runtime_data.alarm.async_reset()

    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_an_answer_after_the_next_alarm_belongs_to_the_first(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The second alarm has its own count; its rejection leaves the first alone."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    first = mock_config_entry.runtime_data.alarm.counted_alarm

    async with _in_flight(hass, mock_config_entry, ACCEPT):
        freezer.tick(timedelta(seconds=31))
        manager = mock_config_entry.runtime_data.alarm
        assert manager.async_handle_alarm(dt_util.utcnow())

    assert first is not None
    assert first.accepted
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)
    await _reply(hass, mock_config_entry, REJECT)
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (2, 2, 2, 2)


async def test_an_answer_without_an_alarm_does_not_count_for_a_new_one(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """There was no alarm when the reply was sent."""
    await async_setup_entry(hass, mock_config_entry)

    async with _in_flight(hass, mock_config_entry, ACCEPT):
        manager = mock_config_entry.runtime_data.alarm
        assert manager.async_handle_alarm(dt_util.utcnow())

    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)


async def test_an_answer_after_the_unload_counts(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The store outlives a reload."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    async with _in_flight(hass, mock_config_entry, ACCEPT):
        assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_an_answer_after_the_removal_writes_no_file(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
) -> None:
    """The file of a removed entry must not come back."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    # Write the alarm now: the storage mock does not cancel a waiting write on removal.
    await _go_to(hass, freezer, dt_util.utcnow() + timedelta(seconds=2))

    async with _in_flight(hass, mock_config_entry, ACCEPT):
        assert await hass.config_entries.async_remove(mock_config_entry.entry_id)
    await _go_to(hass, freezer, dt_util.utcnow() + timedelta(seconds=2))

    assert f"{DOMAIN}.{mock_config_entry.entry_id}" not in storage


# --- Tests do not count ---------------------------------------------------------


@pytest.mark.parametrize("scheduled_test", [False, True])
async def test_simulations_do_not_count(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, scheduled_test: bool
) -> None:
    """The reply is blocked; the real alarm that ends the simulation counts."""
    entry = entry_with_schedules(mock_config_entry, {"1": OTHER_DAY})
    await async_setup_entry(hass, entry)
    entry.runtime_data.alarm.async_simulate(scheduled_test=scheduled_test)
    with pytest.raises(ServiceValidationError):
        await _reply(hass, entry, ACCEPT)
    assert _accepted(hass, entry) == (0, 0, 0, 0)

    await _alarm(hass, entry)
    await _reply(hass, entry, ACCEPT)
    assert _accepted(hass, entry) == (1, 1, 1, 1)


async def test_scheduled_tests_do_not_count(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A test alone has no count; one during a mission does not end the mission."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    freezer.move_to(TEST_START)
    await async_setup_entry(hass, entry)
    await _alarm(hass, entry)
    assert entry.runtime_data.alarm.test_active
    await _reply(hass, entry, ACCEPT)
    assert _accepted(hass, entry) == (0, 0, 0, 0)

    # Ten minutes before the next window a mission starts; then the test arrives.
    freezer.move_to(TEST_START + timedelta(days=7, minutes=-10))
    await _alarm(hass, entry)
    freezer.move_to(TEST_START + timedelta(days=7))
    await _alarm(hass, entry)
    assert entry.runtime_data.alarm.test_active
    await _reply(hass, entry, ACCEPT)
    assert _accepted(hass, entry) == (1, 1, 1, 1)


# --- Periods --------------------------------------------------------------------


async def test_a_reply_after_midnight_belongs_to_the_day_of_the_alarm(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The alarm of New Year's Eve never shows up in the new year."""
    freezer.move_to(_utc(2026, 12, 31, 22, 50))
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    await _go_to(hass, freezer, _utc(2026, 12, 31, 23, 5))
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (1, 0, 0, 0)
    await _reply(hass, mock_config_entry, REJECT)
    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)

    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_taking_back_after_midnight(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The month and the year still contain the alarm of yesterday, today does not."""
    freezer.move_to(_utc(2026, 12, 10, 12))
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    await _go_to(hass, freezer, _utc(2026, 12, 10, 22, 50))
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (2, 2, 2, 2)

    await _go_to(hass, freezer, _utc(2026, 12, 10, 23, 0, 1))
    assert _accepted(hass, mock_config_entry) == (2, 0, 2, 2)
    await _reply(hass, mock_config_entry, REJECT)
    assert _accepted(hass, mock_config_entry) == (1, 0, 1, 1)


async def test_a_late_rejection_leaves_the_new_day_alone(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The store already holds a number of the new day when the answer arrives."""
    freezer.move_to(_utc(2026, 12, 10, 22, 50))
    await async_setup_entry(hass, mock_config_entry)
    store = mock_config_entry.runtime_data.store
    yesterday = store.async_count_alarm()
    store.async_set_accepted(yesterday, True)
    freezer.move_to(_utc(2026, 12, 10, 23, 5))
    store.async_set_accepted(store.async_count_alarm(), True)

    store.async_set_accepted(yesterday, False)

    assert store.accepted.total == 1
    assert [store.accepted.current(key) for key in KEYS[1:]] == [1, 1, 1]


@pytest.mark.parametrize(
    ("alarm_at", "now", "expected"),
    [
        # Yesterday, in the same month.
        (_utc(2026, 12, 10, 22, 50), _utc(2026, 12, 10, 23, 5), (2, 1, 2, 2)),
        # Last month.
        (_utc(2026, 11, 30, 22, 50), _utc(2026, 11, 30, 23, 5), (2, 1, 1, 2)),
        # Last year.
        (_utc(2026, 12, 31, 22, 50), _utc(2026, 12, 31, 23, 5), (2, 1, 1, 1)),
    ],
)
async def test_a_late_acceptance_leaves_the_new_period_alone(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    alarm_at: datetime,
    now: datetime,
    expected: tuple[int, ...],
) -> None:
    """An older alarm never replaces the numbers of the current day, month or year."""
    freezer.move_to(alarm_at)
    await async_setup_entry(hass, mock_config_entry)
    store = mock_config_entry.runtime_data.store
    older = store.async_count_alarm()
    await _go_to(hass, freezer, now)
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)

    manager = mock_config_entry.runtime_data.alarm
    manager.async_handle_reply(older, ACCEPT, now)
    await hass.async_block_till_done()
    assert _accepted(hass, mock_config_entry) == expected

    # The file holds the same numbers.
    await _go_to(hass, freezer, now + timedelta(seconds=2))
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    del hass.data[DATA_STORES]
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert _accepted(hass, mock_config_entry) == expected

    # Taking it back leaves the numbers of the current alarm.
    mock_config_entry.runtime_data.alarm.async_handle_reply(older, REJECT, now)
    await hass.async_block_till_done()
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_the_current_day_replaces_a_later_one(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The date can go back: another time zone or a clock that was wrong."""
    freezer.move_to(_utc(2027, 1, 1, 12))
    await async_setup_entry(hass, mock_config_entry)
    store = mock_config_entry.runtime_data.store
    store.async_set_accepted(store.async_count_alarm(), True)

    freezer.move_to(_utc(2026, 12, 31, 12))
    store.async_set_accepted(store.async_count_alarm(), True)

    for counter in (store.alarms, store.accepted):
        assert counter.total == 2
        assert [counter.current(key) for key in KEYS[1:]] == [1, 1, 1]


# --- Order, reload, file --------------------------------------------------------


async def test_last_reply_comes_after_the_new_count(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """An automation on "last reply" already reads the new number."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    last_reply = _state(hass, mock_config_entry, "last_reply").entity_id
    seen: list[tuple[int, ...]] = []

    @callback
    def _on_state(event: Event) -> None:
        if event.data["entity_id"] == last_reply:
            seen.append(_accepted(hass, mock_config_entry))

    hass.bus.async_listen("state_changed", _on_state)
    await _reply(hass, mock_config_entry, ACCEPT, REJECT)

    assert seen == [(1, 1, 1, 1), (0, 0, 0, 0)]


async def test_the_counts_survive_a_restart(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
) -> None:
    """The file holds numbers and dates only; counting goes on after the start."""
    freezer.move_to(_utc(2026, 12, 10, 12))
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    await _go_to(hass, freezer, _utc(2026, 12, 10, 12, 0, 2))

    data = storage[f"{DOMAIN}.{mock_config_entry.entry_id}"]["data"]
    assert data["accepted"] == {
        "total": 1,
        "periods": {
            "day": {"start": "2026-12-10", "count": 1},
            "month": {"start": "2026-12-01", "count": 1},
            "year": {"start": "2026-01-01", "count": 1},
        },
    }

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    del hass.data[DATA_STORES]
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)

    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    assert _accepted(hass, mock_config_entry) == (2, 2, 2, 2)


@pytest.mark.parametrize("accepted", [None, [], {"total": "3"}, {"total": -1}])
async def test_files_without_valid_acceptances(
    hass: HomeAssistant,
    storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
    accepted: Any,
) -> None:
    """A file of the version before has alarms only; those stay."""
    data: dict[str, Any] = {"alarms": {"total": 7, "periods": {}}}
    if accepted is not None:
        data["accepted"] = accepted
    storage[f"{DOMAIN}.{mock_config_entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "data": data,
    }

    await async_setup_entry(hass, mock_config_entry)

    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)
    assert _state(hass, mock_config_entry, "alarms_total").state == "7"


async def test_each_change_is_written_on_its_own(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
) -> None:
    """The reply comes after the alarm was written; taking back to 0 stays too."""
    freezer.move_to(_utc(2026, 12, 10, 12))
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    await _go_to(hass, freezer, _utc(2026, 12, 10, 12, 0, 2))
    key = f"{DOMAIN}.{mock_config_entry.entry_id}"

    await _reply(hass, mock_config_entry, ACCEPT)
    await _go_to(hass, freezer, _utc(2026, 12, 10, 12, 0, 4))
    assert storage[key]["data"]["accepted"]["total"] == 1

    await _reply(hass, mock_config_entry, REJECT)
    await _go_to(hass, freezer, _utc(2026, 12, 10, 12, 0, 6))
    assert "accepted" not in storage[key]["data"]

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    del hass.data[DATA_STORES]
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert _accepted(hass, mock_config_entry) == (0, 0, 0, 0)


async def test_a_waiting_reply_belongs_to_the_alarm_when_it_is_sent(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A rejection waits for the acceptance; meanwhile the next alarm arrives."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    async with _in_flight(hass, mock_config_entry, ACCEPT):
        waiting = hass.async_create_task(
            async_send_reply(hass, mock_config_entry, REJECT)
        )
        # Let it reach the lock of the reply client.
        for _ in range(5):
            await asyncio.sleep(0)
        assert not waiting.done()
        freezer.tick(timedelta(seconds=31))
        manager = mock_config_entry.runtime_data.alarm
        assert manager.async_handle_alarm(dt_util.utcnow())
    await waiting
    await hass.async_block_till_done()

    # The rejection was sent for the second alarm, so the first stays accepted.
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


# --- Repeat guard ---------------------------------------------------------------


@pytest.mark.parametrize("action", [ACCEPT, REJECT])
async def test_a_new_alarm_ends_the_repeat_guard(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
    action: ReplyAction,
) -> None:
    """The same reply right after a new alarm is sent and counts for that alarm."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    # Late enough that the next alarm is not a repetition of the first one.
    freezer.tick(timedelta(seconds=28))
    await _reply(hass, mock_config_entry, action)
    freezer.tick(timedelta(seconds=3))
    await _alarm(hass, mock_config_entry)

    await _reply(hass, mock_config_entry, action)
    assert replies.call_count == 2
    assert _accepted(hass, mock_config_entry) == (2 if action is ACCEPT else 0,) * 4

    # The double click on the reply to the new alarm is still skipped.
    await _reply(hass, mock_config_entry, action)
    assert replies.call_count == 2


async def test_a_repeated_alarm_keeps_the_repeat_guard(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
) -> None:
    """A repetition is no new alarm, so the double click is skipped."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    manager = mock_config_entry.runtime_data.alarm
    assert not manager.async_handle_alarm(dt_util.utcnow())

    await _reply(hass, mock_config_entry, ACCEPT)

    assert replies.call_count == 1


async def test_a_scheduled_test_ends_the_repeat_guard(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
) -> None:
    """FF Agent may expect a reply to a scheduled test as well."""
    freezer.move_to(TEST_START - timedelta(seconds=2))
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    await _alarm(hass, entry)
    await _reply(hass, entry, ACCEPT)

    freezer.move_to(TEST_START)
    await _alarm(hass, entry)
    assert entry.runtime_data.alarm.test_active
    await _reply(hass, entry, ACCEPT)

    assert replies.call_count == 2


async def test_an_alarm_during_a_reply_ends_the_repeat_guard(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
) -> None:
    """The late success belongs to the time before the alarm and protects nothing."""
    await async_setup_entry(hass, mock_config_entry)
    async with _in_flight(hass, mock_config_entry, ACCEPT):
        manager = mock_config_entry.runtime_data.alarm
        assert manager.async_handle_alarm(dt_util.utcnow())
    assert replies.call_count == 1

    await _reply(hass, mock_config_entry, ACCEPT)

    assert replies.call_count == 2
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_a_reply_that_waits_during_an_alarm_is_sent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
) -> None:
    """It waits for the reply before the alarm and is not its repetition."""
    await async_setup_entry(hass, mock_config_entry)
    async with _in_flight(hass, mock_config_entry, ACCEPT):
        manager = mock_config_entry.runtime_data.alarm
        assert manager.async_handle_alarm(dt_util.utcnow())
        waiting = hass.async_create_task(
            async_send_reply(hass, mock_config_entry, ACCEPT)
        )
        await asyncio.sleep(0)
    result = await waiting

    assert not result.skipped
    assert replies.call_count == 2
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_a_double_click_before_an_alarm_is_no_reply_to_it(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
) -> None:
    """The second click waits when the alarm arrives, so it does not mean that alarm."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    manager = mock_config_entry.runtime_data.alarm
    async with _in_flight(hass, mock_config_entry, ACCEPT):
        waiting = hass.async_create_task(
            async_send_reply(hass, mock_config_entry, ACCEPT)
        )
        await asyncio.sleep(0)
        freezer.tick(timedelta(seconds=31))
        assert manager.async_handle_alarm(dt_util.utcnow())
    result = await waiting

    assert result.skipped
    assert replies.call_count == 1
    assert manager.counted_alarm is not None
    assert not manager.counted_alarm.accepted
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)

    # A click after the alarm is a reply to it.
    await _reply(hass, mock_config_entry, ACCEPT)
    assert replies.call_count == 2
    assert _accepted(hass, mock_config_entry) == (2, 2, 2, 2)


async def test_a_simulation_keeps_the_repeat_guard_and_a_real_alarm_ends_it(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
) -> None:
    """FF Agent knows nothing of a simulation, so the reply is still the same."""
    await async_setup_entry(hass, mock_config_entry)
    manager = mock_config_entry.runtime_data.alarm
    await _reply(hass, mock_config_entry, ACCEPT)

    manager.async_simulate()
    with pytest.raises(ServiceValidationError):
        await _reply(hass, mock_config_entry, ACCEPT)
    assert manager.async_reset()
    await _reply(hass, mock_config_entry, ACCEPT)
    assert replies.call_count == 1

    # An alarm of FF Agent replaces the simulation.
    manager.async_simulate()
    await _alarm(hass, mock_config_entry)
    await _reply(hass, mock_config_entry, ACCEPT)
    assert replies.call_count == 2
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)


async def test_a_second_alarm_during_a_reply_is_counted_on_its_own(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    replies: AiohttpClientMocker,
) -> None:
    """The late answer counts for the first alarm, the next reply for the second."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    async with _in_flight(hass, mock_config_entry, ACCEPT):
        freezer.tick(timedelta(seconds=31))
        manager = mock_config_entry.runtime_data.alarm
        assert manager.async_handle_alarm(dt_util.utcnow())

    await _reply(hass, mock_config_entry, ACCEPT)
    assert replies.call_count == 2
    assert _accepted(hass, mock_config_entry) == (2, 2, 2, 2)

    # A rejection takes back the acceptance of the second alarm only.
    await _reply(hass, mock_config_entry, REJECT)
    assert _accepted(hass, mock_config_entry) == (1, 1, 1, 1)
