# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The regular test times of one config entry: pure logic without any state.

A schedule names a day (every week, or the n-th or last weekday of a month), a local
time and a length. Calls of FF Agent within that window count as a scheduled test.
"""

from __future__ import annotations

import logging
from calendar import monthrange
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from homeassistant.const import WEEKDAYS
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DURATION,
    CONF_FREQUENCY,
    CONF_TEST_CALLS,
    CONF_TEST_SCHEDULES,
    CONF_TIME,
    CONF_WEEKDAY,
    FREQUENCIES,
    FREQUENCY_LAST,
    FREQUENCY_WEEKLY,
    MAX_DURATION_MINUTES,
    MAX_TEST_CALLS,
    MIN_DURATION_MINUTES,
    MIN_TEST_CALLS,
    MONTHLY_ORDINALS,
    SCHEDULE_SLOTS,
)

_LOGGER = logging.getLogger(__name__)

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class AlarmSchedule:
    """One regular test time."""

    frequency: str
    weekday: int  # 0 is Monday
    start: time  # local time
    duration: timedelta
    # So many calls in a window count as a test; None: all of them.
    test_calls: int | None = None

    def window(self, instant: datetime) -> tuple[datetime, datetime] | None:
        """Return start and end (UTC) of the window that contains the instant.

        The start belongs to the window, the end does not. The start is a local time
        in the time zone of Home Assistant, the length is counted in UTC. In the hour
        that is skipped in spring the window starts one hour later, in the doubled
        hour in autumn only the first pass counts (both follow from fold=0).
        """
        time_zone = dt_util.get_default_time_zone()
        today = instant.astimezone(time_zone).date()
        # A window belongs to the day of its start, so it can reach into today.
        for day in (today, today - ONE_DAY):
            if not self._is_on(day):
                continue
            start = datetime.combine(day, self.start, tzinfo=time_zone).astimezone(UTC)
            end = start + self.duration
            if start <= instant < end:
                return start, end
        return None

    def _is_on(self, day: date) -> bool:
        """Return True if the schedule has a window that starts on this day."""
        if day.weekday() != self.weekday:
            return False
        if self.frequency == FREQUENCY_WEEKLY:
            return True
        if self.frequency == FREQUENCY_LAST:
            return day.day + 7 > monthrange(day.year, day.month)[1]
        return (day.day - 1) // 7 + 1 == MONTHLY_ORDINALS[self.frequency]


def _parse_int(value: Any, minimum: int, maximum: int) -> int:
    """Return a stored number; raise ValueError if it is none or out of range."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError
    if not minimum <= value <= maximum:
        raise ValueError
    return value


def _parse_schedule(data: Mapping[str, Any]) -> AlarmSchedule:
    """Return a stored schedule; raise an error if it is invalid."""
    if (frequency := data[CONF_FREQUENCY]) not in FREQUENCIES:
        raise ValueError
    if (start := dt_util.parse_time(data[CONF_TIME])) is None:
        raise ValueError
    test_calls = data.get(CONF_TEST_CALLS)
    if test_calls is not None:
        test_calls = _parse_int(test_calls, MIN_TEST_CALLS, MAX_TEST_CALLS)
    return AlarmSchedule(
        frequency=frequency,
        weekday=WEEKDAYS.index(data[CONF_WEEKDAY]),
        start=start,
        duration=timedelta(
            minutes=_parse_int(
                data[CONF_DURATION], MIN_DURATION_MINUTES, MAX_DURATION_MINUTES
            )
        ),
        test_calls=test_calls,
    )


def parse_schedules(options: Mapping[str, Any]) -> dict[int, AlarmSchedule]:
    """Return the schedules of the options by their number.

    Invalid ones are skipped: their alarms count as real then, which is the safe
    direction. This never raises, so a broken option cannot stop the alarms.
    """
    stored = options.get(CONF_TEST_SCHEDULES)
    if not isinstance(stored, Mapping):
        return {}
    schedules: dict[int, AlarmSchedule] = {}
    for slot in SCHEDULE_SLOTS:
        if (data := stored.get(str(slot))) is None:
            continue
        try:
            schedules[slot] = _parse_schedule(data)
        except AttributeError, KeyError, TypeError, ValueError:
            continue
    if invalid := len(stored) - len(schedules):
        _LOGGER.warning("Ignored %s invalid scheduled test time(s)", invalid)
    return schedules
