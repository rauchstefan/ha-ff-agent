"""Tests of the regular test times: when is an instant within a window?"""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from homeassistant.util import dt as dt_util

from custom_components.ff_agent.schedule import AlarmSchedule, parse_schedules

from .const import WEEKLY

BERLIN = ZoneInfo("Europe/Berlin")


@pytest.fixture(autouse=True)
def berlin_time() -> Generator[None]:
    """Use the time zone of Berlin as the one of Home Assistant."""
    before = dt_util.get_default_time_zone()
    dt_util.set_default_time_zone(BERLIN)
    yield
    dt_util.set_default_time_zone(before)


def _schedule(**changes: Any) -> AlarmSchedule:
    schedules = parse_schedules({"test_schedules": {"1": {**WEEKLY, **changes}}})
    return schedules[1]


def _is_test(schedule: AlarmSchedule, *local: int) -> bool:
    """Tell if a local time in Berlin is within a window."""
    instant = datetime(*local, tzinfo=BERLIN).astimezone(UTC)
    return schedule.window(instant) is not None


@pytest.mark.parametrize(
    ("local", "expected"),
    [
        ((2026, 10, 14, 18, 59, 59), False),
        ((2026, 10, 14, 19, 0, 0), True),
        ((2026, 10, 14, 19, 4, 59), True),
        ((2026, 10, 14, 19, 5, 0), False),
        ((2026, 10, 15, 19, 0, 0), False),
        # In winter it is the same local time.
        ((2026, 12, 16, 19, 0, 0), True),
    ],
)
def test_weekly(local: tuple[int, ...], expected: bool) -> None:
    """The start belongs to the window, the end does not."""
    assert _is_test(_schedule(), *local) is expected


def test_window_has_start_and_end_in_utc() -> None:
    """The start identifies the window for the counter."""
    start = datetime(2026, 10, 14, 17, 0, tzinfo=UTC)
    window = _schedule().window(start + timedelta(minutes=2))
    assert window == (start, start + timedelta(minutes=5))


@pytest.mark.parametrize(
    ("month", "days"),
    [
        # Saturdays: five in October, four in November, four in a short February.
        ((2026, 10), [3, 10, 17, 24, 31]),
        ((2026, 11), [7, 14, 21, 28]),
        ((2026, 2), [7, 14, 21, 28]),
    ],
)
def test_monthly(month: tuple[int, int], days: list[int]) -> None:
    """The n-th and the last weekday, with four and with five of them."""
    expected = dict(zip(("first", "second", "third", "fourth"), days, strict=False))
    expected["last"] = days[-1]
    for frequency, day in expected.items():
        schedule = _schedule(frequency=frequency, weekday="sat", time="11:00:00")
        hits = [d for d in range(1, 29) if _is_test(schedule, *month, d, 11, 1)]
        if day > 28:
            assert hits == []
            assert _is_test(schedule, *month, day, 11, 1)
        else:
            assert hits == [day]


def test_window_across_midnight_and_the_end_of_the_year() -> None:
    """The day of the start counts: the last Thursday of 2026 is the 31st."""
    schedule = _schedule(frequency="last", weekday="thu", time="23:58:00")
    assert _is_test(schedule, 2026, 12, 31, 23, 58)
    assert _is_test(schedule, 2027, 1, 1, 0, 2, 59)
    assert not _is_test(schedule, 2027, 1, 1, 0, 3)
    assert not _is_test(schedule, 2027, 1, 1, 23, 58)


def test_skipped_hour_in_spring() -> None:
    """02:30 does not exist on that Sunday, the window starts at 03:30."""
    schedule = _schedule(weekday="sun", time="02:30:00")
    assert _is_test(schedule, 2026, 3, 29, 3, 30)
    assert not _is_test(schedule, 2026, 3, 29, 3, 35)
    assert not _is_test(schedule, 2026, 3, 29, 1, 59)


def test_doubled_hour_in_autumn() -> None:
    """02:30 happens twice on that Sunday, only the first pass counts."""
    schedule = _schedule(weekday="sun", time="02:30:00")
    first = datetime(2026, 10, 25, 0, 30, tzinfo=UTC)
    assert schedule.window(first) == (first, first + timedelta(minutes=5))
    assert schedule.window(first + timedelta(hours=1)) is None


def test_a_changed_time_zone_applies_at_once() -> None:
    """The time zone is read for every call."""
    schedule = _schedule()
    instant = datetime(2026, 10, 14, 19, 1, tzinfo=UTC)
    assert schedule.window(instant) is None
    dt_util.set_default_time_zone(UTC)
    assert schedule.window(instant) is not None


@pytest.mark.parametrize(
    "invalid",
    [
        {**WEEKLY, "frequency": "daily"},
        {**WEEKLY, "weekday": "xyz"},
        {**WEEKLY, "time": "25:00"},
        {**WEEKLY, "time": None},
        {**WEEKLY, "duration": 0},
        {**WEEKLY, "duration": 61},
        {**WEEKLY, "duration": "5"},
        {**WEEKLY, "duration": True},
        {**WEEKLY, "test_calls": 0},
        {**WEEKLY, "test_calls": 51},
        {},
        "text",
    ],
)
def test_invalid_schedules_are_skipped(
    caplog: pytest.LogCaptureFixture, invalid: Any
) -> None:
    """A broken one never raises, the others stay; only the number is logged."""
    options = {"test_schedules": {"1": invalid, "3": WEEKLY}}
    schedules = parse_schedules(options)
    assert list(schedules) == [3]
    assert schedules[3].test_calls == 4
    assert "Ignored 1 invalid" in caplog.text


@pytest.mark.parametrize("options", [{}, {"test_schedules": []}])
def test_no_schedules(options: dict[str, Any]) -> None:
    """Without the option, or with an unreadable one, there is no test time."""
    assert parse_schedules(options) == {}


def test_without_a_limit_test_calls_is_none() -> None:
    """Every call counts as a test then."""
    data = {key: value for key, value in WEEKLY.items() if key != "test_calls"}
    assert parse_schedules({"test_schedules": {"2": data}})[2].test_calls is None


def test_window_across_the_clock_change_keeps_its_length() -> None:
    """A window that starts before the doubled hour ends after real 5 minutes."""
    schedule = _schedule(weekday="sun", time="02:58:00")
    start = datetime(2026, 10, 25, 0, 58, tzinfo=UTC)
    assert schedule.window(start) == (start, start + timedelta(minutes=5))
    assert schedule.window(start + timedelta(minutes=4, seconds=59)) is not None
    assert schedule.window(start + timedelta(minutes=5)) is None
