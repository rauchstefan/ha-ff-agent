"""Tests of the numbers of real alarms: in total, today, this month and this year."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from homeassistant.components import webhook
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.util import dt as dt_util
from homeassistant.util.aiohttp import MockRequest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ff_agent import sensor
from custom_components.ff_agent.const import DOMAIN
from custom_components.ff_agent.entry_store import DATA_STORES

from .common import async_setup_entry, entry_with_schedules
from .const import OTHER_DAY, TEST_START, WEBHOOK_ID, WEEKLY

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory

pytestmark = pytest.mark.usefixtures("berlin")

KEYS = ("total", "day", "month", "year")


def _utc(*parts: int) -> datetime:
    return datetime(*parts, tzinfo=UTC)


def _entity_id(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_alarms_{key}"
    )
    assert entity_id is not None
    return entity_id


def _state(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> State:
    state = hass.states.get(_entity_id(hass, entry, key))
    assert state is not None
    return state


def _counts(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[int, ...]:
    """Return the states: total, day, month, year."""
    return tuple(int(_state(hass, entry, key).state) for key in KEYS)


def _last_reset(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> datetime:
    value = dt_util.parse_datetime(_state(hass, entry, key).attributes["last_reset"])
    assert value is not None
    return value


async def _alarm(
    hass: HomeAssistant, entry: MockConfigEntry, received_at: datetime | None = None
) -> bool:
    """Let an alarm arrive; return whether it is a new one."""
    new = entry.runtime_data.alarm.async_handle_alarm(received_at or dt_util.utcnow())
    await hass.async_block_till_done()
    return new


async def _go_to(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, when: datetime
) -> None:
    """Go to a time and fire the timers that are due."""
    freezer.move_to(when)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def _restart(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
    start_at: datetime | None = None,
) -> None:
    """Write the file, forget the memory and load the entry again, maybe later."""
    await _go_to(hass, freezer, dt_util.utcnow() + timedelta(seconds=2))
    assert await hass.config_entries.async_unload(entry.entry_id)
    del hass.data[DATA_STORES]
    if start_at is not None:
        freezer.move_to(start_at)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# --- What counts ----------------------------------------------------------------


async def test_the_sensors_start_at_zero(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """They are visible, have a value right away and are made for the statistics."""
    await async_setup_entry(hass, mock_config_entry)

    assert _counts(hass, mock_config_entry) == (0, 0, 0, 0)
    registry = er.async_get(hass)
    for key in KEYS:
        registry_entry = registry.async_get(_entity_id(hass, mock_config_entry, key))
        assert registry_entry is not None
        assert registry_entry.hidden_by is None
        assert registry_entry.disabled_by is None
        assert registry_entry.entity_category is None
    total = _state(hass, mock_config_entry, "total").attributes
    assert total["state_class"] == "total_increasing"
    assert "last_reset" not in total
    # TEST_START is a day in the time zone of Berlin.
    today = dt_util.now().date()
    for key, first in (
        ("day", today),
        ("month", today.replace(day=1)),
        ("year", today.replace(month=1, day=1)),
    ):
        attributes = _state(hass, mock_config_entry, key).attributes
        assert attributes["state_class"] == "total"
        reset = _last_reset(hass, mock_config_entry, key)
        assert reset == dt_util.start_of_local_day(first)


async def test_a_new_alarm_counts_and_a_repetition_does_not(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The window against double alarms applies, also through the webhook."""
    await async_setup_entry(hass, mock_config_entry)

    for _ in range(2):
        request = MockRequest(content=b"", mock_source="test", method="POST")
        await webhook.async_handle_webhook(hass, WEBHOOK_ID, request)
        await hass.async_block_till_done()
    assert _counts(hass, mock_config_entry) == (1, 1, 1, 1)

    freezer.tick(timedelta(seconds=31))
    assert await _alarm(hass, mock_config_entry)
    assert _counts(hass, mock_config_entry) == (2, 2, 2, 2)


@pytest.mark.parametrize("scheduled_test", [False, True])
async def test_simulations_do_not_count(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, scheduled_test: bool
) -> None:
    """A simulated alarm of either kind changes nothing, the real one after it does."""
    entry = entry_with_schedules(mock_config_entry, {"1": OTHER_DAY})
    await async_setup_entry(hass, entry)

    entry.runtime_data.alarm.async_simulate(scheduled_test=scheduled_test)
    await hass.async_block_till_done()
    assert _counts(hass, entry) == (0, 0, 0, 0)

    await _alarm(hass, entry)
    assert _counts(hass, entry) == (1, 1, 1, 1)


async def test_only_calls_over_the_limit_of_a_test_time_count(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Four calls are the scheduled test, the fifth is a mission, the sixth repeats."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)

    for second in range(4):
        await _alarm(hass, entry, TEST_START + timedelta(seconds=second))
    assert _counts(hass, entry) == (0, 0, 0, 0)

    assert await _alarm(hass, entry, TEST_START + timedelta(seconds=4))
    assert not await _alarm(hass, entry, TEST_START + timedelta(seconds=5))
    assert _counts(hass, entry) == (1, 1, 1, 1)


async def test_the_event_comes_after_the_new_count(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """An automation on the event entity already reads the new number."""
    await async_setup_entry(hass, mock_config_entry)
    event_id = er.async_get(hass).async_get_entity_id(
        "event", DOMAIN, f"{mock_config_entry.entry_id}_alarm"
    )
    seen: list[tuple[int, ...]] = []

    @callback
    def _on_state(event: Event) -> None:
        if event.data["entity_id"] == event_id:
            seen.append(_counts(hass, mock_config_entry))

    hass.bus.async_listen("state_changed", _on_state)
    await _alarm(hass, mock_config_entry)

    assert seen == [(1, 1, 1, 1)]


async def test_a_failing_count_never_swallows_the_alarm(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The alarm arrives with state and event; the log names the type only."""
    await async_setup_entry(hass, mock_config_entry)
    registry = er.async_get(hass)
    event_id = registry.async_get_entity_id(
        "event", DOMAIN, f"{mock_config_entry.entry_id}_alarm"
    )
    assert event_id is not None
    before = hass.states.get(event_id)
    assert before is not None
    assert before.state == "unknown"

    with patch.object(
        mock_config_entry.runtime_data.store,
        "async_count_alarm",
        side_effect=ValueError("secret detail"),
    ):
        assert await _alarm(hass, mock_config_entry)

    assert mock_config_entry.runtime_data.alarm.active
    after = hass.states.get(event_id)
    assert after is not None
    assert after.state != "unknown"
    assert _counts(hass, mock_config_entry) == (0, 0, 0, 0)
    assert "Counting the alarm failed (ValueError)" in caplog.text
    assert "secret detail" not in caplog.text


async def test_a_disabled_sensor_does_not_stop_the_counting(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The store counts, not the entity."""
    mock_config_entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        f"{mock_config_entry.entry_id}_alarms_total",
        config_entry=mock_config_entry,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await _alarm(hass, mock_config_entry)

    assert hass.states.get(_entity_id(hass, mock_config_entry, "total")) is None
    assert mock_config_entry.runtime_data.store.alarms.total == 1


# --- Midnight -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("before", "midnight", "expected", "reset"),
    [
        # An ordinary day.
        (
            _utc(2026, 12, 10, 12),
            _utc(2026, 12, 10, 23),
            (1, 0, 1, 1),
            {"day"},
        ),
        # The end of a month.
        (
            _utc(2026, 11, 30, 12),
            _utc(2026, 11, 30, 23),
            (1, 0, 0, 1),
            {"day", "month"},
        ),
        # The end of the year.
        (
            _utc(2026, 12, 31, 12),
            _utc(2026, 12, 31, 23),
            (1, 0, 0, 0),
            {"day", "month", "year"},
        ),
        # 25 hours: winter time starts. Midnight moves from 22:00 to 23:00 UTC.
        (
            _utc(2026, 10, 24, 22, 30),
            _utc(2026, 10, 25, 23),
            (1, 0, 1, 1),
            {"day"},
        ),
        # 23 hours: summer time starts. Midnight moves from 23:00 to 22:00 UTC.
        (
            _utc(2027, 3, 27, 23, 30),
            _utc(2027, 3, 28, 22),
            (1, 0, 1, 1),
            {"day"},
        ),
    ],
)
async def test_the_periods_end_at_midnight_without_an_alarm(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    before: datetime,
    midnight: datetime,
    expected: tuple[int, ...],
    reset: set[str],
) -> None:
    """Exactly the periods that are over go to 0, at the local midnight."""
    freezer.move_to(before)
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    await _go_to(hass, freezer, midnight - timedelta(seconds=1))
    assert _counts(hass, mock_config_entry) == (1, 1, 1, 1)

    await _go_to(hass, freezer, midnight + timedelta(seconds=1))
    assert _counts(hass, mock_config_entry) == expected
    for key in ("day", "month", "year"):
        is_new = _last_reset(hass, mock_config_entry, key) == midnight
        assert is_new is (key in reset)

    # The next period counts from 1, the others go on.
    await _alarm(hass, mock_config_entry)
    assert _counts(hass, mock_config_entry) == tuple(n + 1 for n in expected)


async def test_every_midnight_is_noticed(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The timer goes on after the first midnight."""
    freezer.move_to(_utc(2026, 12, 10, 12))
    await async_setup_entry(hass, mock_config_entry)

    for day in (10, 11, 12):
        await _alarm(hass, mock_config_entry)
        assert _counts(hass, mock_config_entry)[1] == 1
        await _go_to(hass, freezer, _utc(2026, 12, day, 23, 0, 1))
        assert _counts(hass, mock_config_entry)[1] == 0
    assert _counts(hass, mock_config_entry) == (3, 0, 3, 3)


async def test_another_time_zone_moves_the_day(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """In Auckland the next day has already started."""
    freezer.move_to(_utc(2026, 12, 10, 12))
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    await hass.config.async_update(time_zone="Pacific/Auckland")
    await hass.async_block_till_done()
    assert _counts(hass, mock_config_entry) == (1, 0, 1, 1)

    # The next midnight is the one of Auckland.
    await _alarm(hass, mock_config_entry, dt_util.utcnow() + timedelta(minutes=1))
    assert _counts(hass, mock_config_entry) == (2, 1, 2, 2)
    await _go_to(hass, freezer, _utc(2026, 12, 11, 11, 0, 1))
    assert _counts(hass, mock_config_entry) == (2, 0, 2, 2)


async def test_a_new_time_zone_with_an_earlier_midnight(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The timer moves as well; the one of the old time zone would come too late."""
    freezer.move_to(_utc(2026, 12, 10, 10))
    await async_setup_entry(hass, mock_config_entry)

    # 23:00 in Auckland: its midnight is 12 hours before the one of Berlin.
    await hass.config.async_update(time_zone="Pacific/Auckland")
    await hass.async_block_till_done()
    await _alarm(hass, mock_config_entry)
    assert _counts(hass, mock_config_entry) == (1, 1, 1, 1)

    await _go_to(hass, freezer, _utc(2026, 12, 10, 11, 0, 1))

    assert _counts(hass, mock_config_entry) == (1, 0, 1, 1)


async def test_no_timer_is_left_behind(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One timer per period sensor, also after a new time zone; none after unloading."""
    waiting: set[object] = set()

    def _track(*args: Any) -> CALLBACK_TYPE:
        cancel = async_track_point_in_time(*args)
        token = object()
        waiting.add(token)

        @callback
        def _cancel() -> None:
            waiting.discard(token)
            cancel()

        return _cancel

    monkeypatch.setattr(sensor, "async_track_point_in_time", _track)
    await async_setup_entry(hass, mock_config_entry)
    assert len(waiting) == 6

    await hass.config.async_update(time_zone="Pacific/Auckland")
    await hass.async_block_till_done()
    assert len(waiting) == 6

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert not waiting


# --- Reload, restart, file ------------------------------------------------------


@pytest.mark.parametrize("restart", [False, True])
async def test_the_counts_survive(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    restart: bool,
) -> None:
    """A reload and a restart keep all numbers, and counting goes on."""
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    if restart:
        await _restart(hass, freezer, mock_config_entry)
    else:
        assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
        await hass.async_block_till_done()
    assert _counts(hass, mock_config_entry) == (1, 1, 1, 1)

    await _alarm(hass, mock_config_entry)
    assert _counts(hass, mock_config_entry) == (2, 2, 2, 2)


@pytest.mark.parametrize(
    ("start_at", "expected"),
    [
        (_utc(2026, 11, 29, 8), (1, 0, 1, 1)),
        (_utc(2026, 12, 1, 8), (1, 0, 0, 1)),
        (_utc(2027, 1, 1, 8), (1, 0, 0, 0)),
        # The same day and month of another year is another period.
        (_utc(2027, 11, 28, 12), (1, 0, 0, 0)),
    ],
)
async def test_home_assistant_was_off_at_midnight(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    start_at: datetime,
    expected: tuple[int, ...],
) -> None:
    """After the start each sensor shows its current period."""
    freezer.move_to(_utc(2026, 11, 28, 12))
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)

    await _restart(hass, freezer, mock_config_entry, start_at)

    assert _counts(hass, mock_config_entry) == expected
    await _alarm(hass, mock_config_entry)
    assert _counts(hass, mock_config_entry) == tuple(n + 1 for n in expected)


async def test_the_file_holds_numbers_only_and_is_removed(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
) -> None:
    """No time of an alarm is stored; removing the entry deletes the numbers."""
    key = f"{DOMAIN}.{mock_config_entry.entry_id}"
    freezer.move_to(_utc(2026, 12, 10, 12))
    await async_setup_entry(hass, mock_config_entry)
    await _alarm(hass, mock_config_entry)
    await _go_to(hass, freezer, _utc(2026, 12, 10, 12, 0, 2))

    assert storage[key]["data"]["alarms"] == {
        "total": 1,
        "periods": {
            "day": {"start": "2026-12-10", "count": 1},
            "month": {"start": "2026-12-01", "count": 1},
            "year": {"start": "2026-01-01", "count": 1},
        },
    }

    assert await hass.config_entries.async_remove(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert key not in storage


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        ({}, (0, 0, 0, 0)),  # a file of an earlier version
        ({"alarms": None}, (0, 0, 0, 0)),
        ({"alarms": {"total": "7", "periods": []}}, (0, 0, 0, 0)),
        ({"alarms": {"total": True, "periods": {"day": 1}}}, (0, 0, 0, 0)),
        ({"alarms": {"total": -1}}, (0, 0, 0, 0)),
        (
            {
                "alarms": {
                    "total": 7,
                    "periods": {
                        "day": {"start": "yesterday", "count": 2},
                        "month": {"start": "2026-12-01", "count": 0},
                        "year": {"start": "2026-01-01", "count": 5},
                    },
                }
            },
            (7, 0, 0, 5),
        ),
    ],
)
async def test_files_without_valid_counts(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
    stored: dict[str, Any],
    expected: tuple[int, ...],
) -> None:
    """What is missing or broken counts as 0, the rest of the file stays valid."""
    freezer.move_to(_utc(2026, 12, 10, 12))
    storage[f"{DOMAIN}.{mock_config_entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "data": {"transport": {"value": "feet", "default": "car"}, **stored},
    }

    await async_setup_entry(hass, mock_config_entry)

    assert _counts(hass, mock_config_entry) == expected
    assert mock_config_entry.runtime_data.transport.current == "feet"
