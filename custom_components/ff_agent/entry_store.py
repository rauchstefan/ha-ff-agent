# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What one config entry has to remember across a reload and a restart.

If the number of calls in a running window got lost, a real alarm after the test calls
would count as a test. So it is stored, together with the schedules that were set up
at the last start (needed to notice a change, which enables or disables entities).
The chosen mode of transport is kept here as well, because it has no time limit, and so
are the numbers of real alarms and of the accepted ones: in total and in the last day,
month and year with one.

With a personal calendar (ADR 0004) it also keeps the times of the last real alarms,
whether their missions are in the calendar, and the times of the last acceptances.
Without one nothing of that is stored.
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Mapping
from datetime import date, datetime
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .const import (
    ALARM_PERIODS,
    CALENDAR_ALARM_MAX_AGE,
    CALENDAR_MAX_ALARMS,
    CALENDAR_MISSES,
    CALENDAR_REJECT_MAX_AGE,
    DOMAIN,
    PERIOD_DAY,
    PERIOD_YEAR,
    SCHEDULE_SLOTS,
    TRANSPORTS,
)
from .models import CountedAlarm, TransportChoice

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY_SECONDS = 1

DATA_STORES: HassKey[dict[str, EntryStore]] = HassKey(f"{DOMAIN}_stores")


def period_start(period: str) -> date:
    """Return the first day of the current period in the time zone of Home Assistant."""
    today = dt_util.now().date()
    if period == PERIOD_DAY:
        return today
    if period == PERIOD_YEAR:
        return today.replace(month=1, day=1)
    return today.replace(day=1)


def _parse_transport(data: Any) -> TransportChoice | None:
    """Return the stored choice; None without one or if it is not valid."""
    if not isinstance(data, Mapping):
        return None
    value, default = data.get("value"), data.get("default")
    if value not in TRANSPORTS or default not in TRANSPORTS:
        return None
    return TransportChoice(value, default)


def _parse_time(value: Any) -> datetime | None:
    """Return a stored time in UTC; None if it is not valid."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return None if parsed.tzinfo is None else dt_util.as_utc(parsed)
    except ValueError, OverflowError:
        return None


def _parse_number(value: Any) -> int:
    """Return a stored number; 0 if it is not valid."""
    return value if type(value) is int and value > 0 else 0


def _parse_alarm(data: Any) -> CountedAlarm | None:
    """Return a stored alarm; None if it cannot be used."""
    if not isinstance(data, Mapping):
        return None
    received_at = _parse_time(data.get("received_at"))
    stored = data.get("periods")
    if received_at is None or not isinstance(stored, Mapping):
        return None
    try:
        periods = {
            period: date.fromisoformat(str(stored.get(period)))
            for period in ALARM_PERIODS
        }
    except ValueError:
        return None
    listed = data.get("listed")
    after = data.get("listed_after_minutes")
    return CountedAlarm(
        periods,
        received_at,
        accepted=data.get("accepted") is True,
        hold=data.get("hold") is True,
        listed=listed if isinstance(listed, bool) else None,
        misses=_parse_number(data.get("misses")),
        mission_start=_parse_time(data.get("mission_start")),
        listed_after_minutes=None if after is None else _parse_number(after),
    )


def _alarm_as_dict(alarm: CountedAlarm) -> dict[str, Any]:
    """Return an alarm for the file."""
    start = alarm.mission_start
    return {
        "received_at": alarm.received_at.isoformat(),
        "periods": {key: day.isoformat() for key, day in alarm.periods.items()},
        "accepted": alarm.accepted,
        "hold": alarm.hold,
        "listed": alarm.listed,
        "misses": alarm.misses,
        "mission_start": start.isoformat() if start else None,
        "listed_after_minutes": alarm.listed_after_minutes,
    }


class CalendarMemory:
    """What has to be remembered to compare the calendar with the alarms."""

    def __init__(self) -> None:
        """Start without any alarm."""
        # The last real alarms, the latest one at the end.
        self.alarms: list[CountedAlarm] = []
        # The number of missions in the last calendar that had any.
        self.missions = 0
        # The check of the filter: so many missions were before this time.
        self.cutoff: datetime | None = None
        self.count = 0
        self.filter_suspected = False
        # The start of the latest mission in the last calendar that could be trusted.
        self.last_mission: datetime | None = None
        # Retrievals in a row with an empty calendar. Not stored: after a restart the
        # value just stays one retrieval longer.
        self.empty = 0
        # When the last acceptances through Home Assistant were sent, at most one for
        # each alarm. The one before the latest is needed if that is taken back.
        self.acceptances: list[datetime] = []

    @property
    def accepted_at(self) -> datetime | None:
        """Return the last acceptance through Home Assistant, unless it is outdated.

        A later mission in the calendar was accepted after it.
        """
        if not self.acceptances:
            return None
        latest = self.acceptances[-1]
        if self.last_mission is not None and self.last_mission > latest:
            return None
        return latest

    @property
    def last_acceptance(self) -> datetime | None:
        """Return the later one: the acceptance here or the mission in the calendar."""
        if (accepted_at := self.accepted_at) is not None:
            return accepted_at
        return None if self.filter_suspected else self.last_mission

    @property
    def source(self) -> str | None:
        """Return where the last acceptance comes from, for the diagnostics."""
        if self.last_acceptance is None:
            return None
        return "home_assistant" if self.accepted_at is not None else "calendar"

    def note_calendar(
        self, missions: Collection[datetime], last_mission: datetime | None
    ) -> None:
        """Take over the latest mission of a calendar that can be trusted.

        It must be called before the number of missions is updated. If several are gone
        at once, a setting was changed. A single one may have been taken back, but one
        empty answer is not enough for that.
        """
        if missions:
            self.empty = 0
            self.last_mission = last_mission
        elif self.missions <= 1:
            self.empty += 1
            if self.empty >= CALENDAR_MISSES:
                self.last_mission = None

    def alarm_for(self, sent_at: datetime) -> CountedAlarm | None:
        """Return the alarm that a reply belongs to: the latest one before it.

        Everything since the latest alarm belongs to that alarm, so this also works
        after a restart and after the end of "mission active".
        """
        return max(
            (alarm for alarm in self.alarms if alarm.received_at <= sent_at),
            key=lambda alarm: alarm.received_at,
            default=None,
        )

    def note_reply(
        self, accepted: bool, sent_at: datetime, *, active: bool = False
    ) -> CountedAlarm | None:
        """Remember an acceptance; any reply replaces the one to the same alarm.

        Returns the alarm that the reply belongs to. ``active`` is True if the alarm was
        active when the reply was sent.
        """
        alarm = self.alarm_for(sent_at)
        if alarm is not None and not accepted and not active:
            end = alarm.received_at + CALENDAR_REJECT_MAX_AGE
            if sent_at > end:
                # Probably for something else, like a scheduled test that is over. It
                # only takes back what was accepted after the time of the alarm.
                self.acceptances = [at for at in self.acceptances if at <= end]
                return None
        kept = [
            at
            for at in self.acceptances
            if alarm is not None and at < alarm.received_at
        ]
        self.acceptances = [*kept, sent_at][-2:] if accepted else kept
        if alarm is not None:
            alarm.hold = not accepted
            alarm.rejected_at = None if accepted else sent_at
            if accepted:
                # What was missing before says nothing about the new acceptance.
                alarm.misses = 0
        return alarm

    def accepted_since(self, alarm: CountedAlarm, requested_at: datetime) -> bool:
        """Return whether the alarm was accepted here during this retrieval."""
        if not self.acceptances or self.acceptances[-1] < requested_at:
            return False
        return self.alarm_for(self.acceptances[-1]) is alarm

    def withdraw(self, alarm: CountedAlarm) -> None:
        """Forget the acceptance of an alarm whose mission left the calendar."""
        end = min(
            (a.received_at for a in self.alarms if a.received_at > alarm.received_at),
            default=None,
        )
        self.acceptances = [
            at
            for at in self.acceptances
            if at < alarm.received_at or (end is not None and at >= end)
        ]

    def add(self, alarm: CountedAlarm) -> None:
        """Remember an alarm and forget the old ones."""
        self.alarms.append(alarm)
        self.prune()

    def prune(self) -> None:
        """Drop the old alarms, but never the latest one."""
        oldest = dt_util.utcnow() - CALENDAR_ALARM_MAX_AGE
        recent = [alarm for alarm in self.alarms[:-1] if alarm.received_at >= oldest]
        self.alarms = [*recent, *self.alarms[-1:]][-CALENDAR_MAX_ALARMS:]

    def reset_filter(self) -> None:
        """Forget the last calendar, which may be another one; the next counts anew."""
        self.last_mission = None
        self.empty = 0
        self.missions = 0
        self.cutoff = None
        self.count = 0
        self.filter_suspected = False

    def parse(self, data: Mapping[str, Any]) -> None:
        """Take over the valid parts of the file."""
        stored = data.get("alarms")
        if isinstance(stored, list):
            alarms = (_parse_alarm(item) for item in stored)
            self.alarms = [alarm for alarm in alarms if alarm is not None]
            self.prune()
        self.missions = _parse_number(data.get("missions"))
        self.cutoff = _parse_time(data.get("cutoff"))
        self.count = _parse_number(data.get("count"))
        self.filter_suspected = data.get("filter_suspected") is True
        self.last_mission = _parse_time(data.get("last_mission"))
        stored = data.get("acceptances")
        if isinstance(stored, list):
            times = (_parse_time(item) for item in stored)
            self.acceptances = sorted(at for at in times if at is not None)[-2:]

    def as_dict(self) -> dict[str, Any]:
        """Return the content for the file."""
        return {
            "alarms": [_alarm_as_dict(alarm) for alarm in self.alarms],
            "missions": self.missions,
            "cutoff": self.cutoff.isoformat() if self.cutoff else None,
            "count": self.count,
            "filter_suspected": self.filter_suspected,
            "last_mission": (
                self.last_mission.isoformat() if self.last_mission else None
            ),
            "acceptances": [at.isoformat() for at in self.acceptances],
        }


class PeriodCounter:
    """A number in total and in the last day, month and year with something to count."""

    def __init__(self) -> None:
        """Start at 0."""
        self.total = 0
        # First day of the last period with a number, and that number.
        self._periods: dict[str, tuple[date, int]] = {}

    def current(self, period: str) -> int:
        """Return the number in the current day, month or year."""
        return self._count(period, period_start(period))

    def _count(self, period: str, start: date) -> int:
        """Return the number in the period that starts on this day."""
        stored, count = self._periods.get(period, (None, 0))
        return count if stored == start else 0

    def add(self, periods: Mapping[str, date]) -> None:
        """Count one in total and in each of these periods.

        An acceptance can arrive late, for an alarm of a period that is over: it must
        not replace the number of a later one. The current period always counts, even
        if a later one is stored: the time zone or a wrong clock may have changed.
        """
        self.total += 1
        for period, start in periods.items():
            stored = self._periods.get(period)
            if stored and start < stored[0] and start != period_start(period):
                continue
            self._periods[period] = (start, self._count(period, start) + 1)

    def remove(self, periods: Mapping[str, date]) -> None:
        """Take one back; a period that is over and replaced stays as it is."""
        self.total = max(0, self.total - 1)
        for period, start in periods.items():
            if (count := self._count(period, start)) > 1:
                self._periods[period] = (start, count - 1)
            elif count:
                del self._periods[period]

    def parse(self, data: Any) -> None:
        """Take over the valid numbers of the file; older files have none."""
        if not isinstance(data, Mapping):
            return
        total = data.get("total")
        if type(total) is int and total > 0:
            self.total = total
        periods = data.get("periods")
        if not isinstance(periods, Mapping):
            return
        for period in ALARM_PERIODS:
            stored = periods.get(period)
            if not isinstance(stored, Mapping):
                continue
            start = dt_util.parse_date(str(stored.get("start")))
            count = stored.get("count")
            if start is not None and type(count) is int and count > 0:
                self._periods[period] = (start, count)

    def as_dict(self) -> dict[str, Any]:
        """Return the numbers for the file."""
        return {
            "total": self.total,
            "periods": {
                period: {"start": start.isoformat(), "count": count}
                for period, (start, count) in self._periods.items()
            },
        }


class EntryStore:
    """The stored data of one config entry; it lives as long as Home Assistant runs."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize an empty store; nothing is read yet."""
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}"
        )
        self._loaded = False
        self._removed = False
        # Start (UTC) of the last window with a call, and the number of its calls.
        self._windows: dict[int, tuple[datetime, int]] = {}
        self._configured: frozenset[int] | None = None
        self._transport: TransportChoice | None = None
        self.alarms = PeriodCounter()
        self.accepted = PeriodCounter()
        # None as long as no personal calendar is set up.
        self.calendar: CalendarMemory | None = None

    async def async_load(self) -> None:
        """Read the file once; a broken one must never stop the alarms."""
        if self._loaded:
            return
        try:
            data = await self._store.async_load()
        except Exception as err:
            _LOGGER.warning(
                "Cannot read the stored data (%s), starting empty",
                type(err).__name__,
            )
            data = None
        self._loaded = True
        if isinstance(data, Mapping):
            self._parse(data)

    def _parse(self, data: Mapping[str, Any]) -> None:
        """Take over the valid parts of the file."""
        self._transport = _parse_transport(data.get("transport"))
        self.alarms.parse(data.get("alarms"))
        self.accepted.parse(data.get("accepted"))
        calendar = data.get("calendar")
        if isinstance(calendar, Mapping):
            self.calendar = CalendarMemory()
            self.calendar.parse(calendar)
        configured = data.get("configured")
        if isinstance(configured, list):
            self._configured = frozenset(s for s in SCHEDULE_SLOTS if s in configured)
        windows = data.get("windows")
        if not isinstance(windows, Mapping):
            return
        for slot in SCHEDULE_SLOTS:
            window = windows.get(str(slot))
            if not isinstance(window, Mapping):
                continue
            start = dt_util.parse_datetime(str(window.get("start")))
            calls = window.get("calls")
            if start is None or start.tzinfo is None:
                continue
            if type(calls) is not int or calls < 1:
                continue
            self._windows[slot] = (dt_util.as_utc(start), calls)

    @property
    def configured(self) -> frozenset[int] | None:
        """Return the schedules that were set up last time; None if unknown."""
        return self._configured

    @callback
    def async_set_configured(self, slots: Collection[int]) -> None:
        """Remember which schedules are set up now."""
        before = self._configured
        self._configured = frozenset(slots)
        # An entry that never had a schedule needs no file.
        if self._configured != before and (before or self._configured):
            self._async_save()

    def count(self, slot: int) -> int | None:
        """Return the calls in the last window with a call; None without any."""
        return self._windows[slot][1] if slot in self._windows else None

    def window_start(self, slot: int) -> datetime | None:
        """Return the start of the last window with a call."""
        return self._windows[slot][0] if slot in self._windows else None

    @callback
    def async_add(self, slot: int, start: datetime) -> int:
        """Count a call in the window and return its number; a new window gives 1."""
        calls = 1
        if slot in self._windows and self._windows[slot][0] == start:
            calls += self._windows[slot][1]
        self._windows[slot] = (start, calls)
        self._async_save()
        return calls

    @callback
    def async_forget(self, slots: Collection[int]) -> None:
        """Drop the counts of deleted schedules."""
        known = [slot for slot in slots if slot in self._windows]
        for slot in known:
            del self._windows[slot]
        if known:
            self._async_save()

    @property
    def transport_choice(self) -> TransportChoice | None:
        """Return the chosen mode of transport; None if there is no choice."""
        return self._transport

    @callback
    def async_set_transport_choice(self, choice: TransportChoice | None) -> None:
        """Remember the chosen mode of transport; None forgets it."""
        if choice != self._transport:
            self._transport = choice
            self._async_save()

    @callback
    def async_set_calendar(self, enabled: bool) -> bool:
        """Remember whether a calendar is set up; return whether it was before.

        Without a calendar the remembered alarms are deleted.
        """
        before = self.calendar is not None
        if enabled is not before:
            self.calendar = CalendarMemory() if enabled else None
            self._async_save()
        return before

    @callback
    def async_confirm_calendar(self) -> None:
        """Start the check of the filter anew: the user has checked the missions."""
        if self.calendar is not None:
            self.calendar.reset_filter()
            self._async_save()

    @callback
    def async_save_calendar(self) -> None:
        """Save a change of the calendar memory."""
        self._async_save()

    @callback
    def async_note_reply(
        self, accepted: bool, sent_at: datetime, *, active: bool
    ) -> CountedAlarm | None:
        """Remember when an acceptance was sent and return the alarm it belongs to.

        Without a calendar nothing is kept.
        """
        if self.calendar is None:
            return None
        alarm = self.calendar.note_reply(
            accepted, dt_util.as_utc(sent_at), active=active
        )
        self._async_save()
        return alarm

    @callback
    def async_count_alarm(self, received_at: datetime | None = None) -> CountedAlarm:
        """Count a real alarm in total and in every current period."""
        alarm = CountedAlarm(
            {period: period_start(period) for period in ALARM_PERIODS},
            dt_util.as_utc(received_at or dt_util.utcnow()),
        )
        self.alarms.add(alarm.periods)
        if self.calendar is not None:
            self.calendar.add(alarm)
        self._async_save()
        return alarm

    @callback
    def async_set_accepted(self, alarm: CountedAlarm, accepted: bool) -> bool:
        """Count the alarm as accepted or take that back; return whether it changed.

        It counts in the periods of the alarm, not in the ones of the reply.
        """
        if alarm.accepted is accepted:
            return False
        alarm.accepted = accepted
        if accepted:
            self.accepted.add(alarm.periods)
        else:
            self.accepted.remove(alarm.periods)
        self._async_save()
        return True

    async def async_remove(self) -> None:
        """Delete the file of a removed entry."""
        self._removed = True
        await self._store.async_remove()

    @callback
    def _async_save(self) -> None:
        """Save soon, and in any case when Home Assistant stops."""
        if self._removed:
            # The answer to a reply can arrive after its entry was removed.
            return
        self._store.async_delay_save(self._as_dict, SAVE_DELAY_SECONDS)

    @callback
    def _as_dict(self) -> dict[str, Any]:
        """Return the content of the file."""
        data: dict[str, Any] = {
            "configured": (
                None if self._configured is None else sorted(self._configured)
            ),
            "windows": {
                str(slot): {"start": start.isoformat(), "calls": calls}
                for slot, (start, calls) in self._windows.items()
            },
        }
        if self._transport is not None:
            data["transport"] = {
                "value": self._transport.value,
                "default": self._transport.default,
            }
        if self.alarms.total:
            data["alarms"] = self.alarms.as_dict()
        if self.accepted.total:
            data["accepted"] = self.accepted.as_dict()
        if self.calendar is not None:
            data["calendar"] = self.calendar.as_dict()
        return data


@callback
def async_get_entry_store(hass: HomeAssistant, entry_id: str) -> EntryStore:
    """Return the store of an entry; it stays in memory across a reload."""
    stores = hass.data.setdefault(DATA_STORES, {})
    if entry_id not in stores:
        stores[entry_id] = EntryStore(hass, entry_id)
    return stores[entry_id]


async def async_remove_entry_store(hass: HomeAssistant, entry_id: str) -> None:
    """Delete everything stored for an entry, even if it was never loaded."""
    await async_get_entry_store(hass, entry_id).async_remove()
    del hass.data[DATA_STORES][entry_id]
