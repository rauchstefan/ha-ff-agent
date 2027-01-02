# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the person has accepted, according to the calendar (ADR 0004).

The calendar has no status: a mission that is in it counts as accepted. A missing one
only means "not (yet) accepted", never "declined". The latest mission is the last
acceptance, whether Home Assistant received its alarm or not. Assigning missions to
alarms is a second step: it counts the accepted alarms and notices when the mission of
one leaves the calendar again.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .calendar_feed import CalendarFeed
from .const import (
    CALENDAR_ALARM_MAX_AGE,
    CALENDAR_FILTER_LIMIT,
    CALENDAR_MATCH_AFTER,
    CALENDAR_MATCH_BEFORE,
    CALENDAR_MISSES,
    DOMAIN,
    ISSUE_CALENDAR_FILTER,
    SIGNAL_ACCEPTED_COUNT,
)
from .coordinator import CalendarCoordinator
from .entry_store import CalendarMemory, EntryStore
from .models import CountedAlarm, FFAgentConfigEntry

_LOGGER = logging.getLogger(__name__)


def match_missions(
    alarms: Sequence[CountedAlarm], missions: Sequence[datetime]
) -> dict[CountedAlarm, datetime]:
    """Assign missions to alarms, each of them at most once.

    An existing assignment comes first, then an alarm that counts as accepted, then the
    smallest distance.
    """
    pairs = sorted(
        (
            alarm.mission_start != start,
            not alarm.accepted,
            abs(start - alarm.received_at),
            alarm_index,
            mission_index,
        )
        for alarm_index, alarm in enumerate(alarms)
        for mission_index, start in enumerate(missions)
        if -CALENDAR_MATCH_BEFORE <= start - alarm.received_at <= CALENDAR_MATCH_AFTER
    )
    matches: dict[CountedAlarm, datetime] = {}
    used: set[int] = set()
    for *_, alarm_index, mission_index in pairs:
        alarm = alarms[alarm_index]
        if alarm not in matches and mission_index not in used:
            matches[alarm] = missions[mission_index]
            used.add(mission_index)
    return matches


@callback
def async_update_filter_issue(
    hass: HomeAssistant, entry: FFAgentConfigEntry, suspected: bool
) -> None:
    """Show or delete the hint that the calendar contains missions of others."""
    issue_id = ISSUE_CALENDAR_FILTER.format(entry_id=entry.entry_id)
    if not suspected:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="calendar_filter",
        translation_placeholders={"title": entry.title},
    )


class AcceptanceTracker:
    """Compares every retrieved calendar with the remembered alarms.

    It is the permanent listener of the coordinator and is registered before the
    entities, so they always show the result of the same retrieval.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: FFAgentConfigEntry,
        coordinator: CalendarCoordinator,
        store: EntryStore,
    ) -> None:
        """Initialize the tracker."""
        self._hass = hass
        self._entry = entry
        self._coordinator = coordinator
        self._store = store
        self._signal_accepted = SIGNAL_ACCEPTED_COUNT.format(entry_id=entry.entry_id)

    @callback
    def async_handle_update(self) -> None:
        """Evaluate a successful retrieval; a failed one changes nothing."""
        memory = self._store.calendar
        if not self._coordinator.last_update_success or memory is None:
            return
        try:
            self._async_evaluate(memory, self._coordinator.data)
        except Exception as err:
            # The other listeners must still be called.
            _LOGGER.error("Evaluating the calendar failed (%s)", type(err).__name__)

    @callback
    def _async_evaluate(self, memory: CalendarMemory, feed: CalendarFeed) -> None:
        """Check the filter, then update the alarms."""
        requested_at = feed.requested_at
        if requested_at is None:
            return
        # Also without a new alarm no time is kept longer than necessary.
        remembered = len(memory.alarms)
        memory.prune()
        suspected = (
            memory.cutoff is not None
            and _count_before(feed.missions, memory.cutoff)
            >= memory.count + CALENDAR_FILTER_LIMIT
        )
        changed = suspected != memory.filter_suspected
        if changed:
            memory.filter_suspected = suspected
            async_update_filter_issue(self._hass, self._entry, suspected)
        if changed or len(memory.alarms) != remembered:
            self._store.async_save_calendar()
        if suspected:
            return

        # An empty calendar after one with missions says nothing about the filter: the
        # same missions may come back.
        if feed.missions or memory.cutoff is None:
            memory.cutoff = requested_at - CALENDAR_ALARM_MAX_AGE
            memory.count = _count_before(feed.missions, memory.cutoff)
        memory.note_calendar(feed.missions, feed.last_mission(requested_at))
        changes = _update_alarms(memory, feed.missions, requested_at)
        if feed.missions:
            memory.missions = len(feed.missions)
        self._store.async_save_calendar()
        for alarm, accepted in changes:
            self._store.async_set_accepted(alarm, accepted)
        if changes:
            async_dispatcher_send(self._hass, self._signal_accepted)


def _count_before(missions: Sequence[datetime], cutoff: datetime) -> int:
    """Return the number of missions before a time."""
    return sum(start < cutoff for start in missions)


def _update_alarms(
    memory: CalendarMemory, missions: Sequence[datetime], requested_at: datetime
) -> list[tuple[CountedAlarm, bool]]:
    """Note for each alarm whether its mission is in the calendar.

    Returns the alarms that have to be counted as accepted (True) or taken back (False).
    """
    changes: list[tuple[CountedAlarm, bool]] = []
    # A later alarm cannot be in this answer yet.
    alarms = [alarm for alarm in memory.alarms if alarm.received_at < requested_at]
    matches = match_missions(alarms, missions)
    # Everything gone at once is a changed setting, not a number of rejections.
    all_gone = not missions and memory.missions > 1
    for alarm in alarms:
        if (start := matches.get(alarm)) is not None:
            if alarm.listed_after_minutes is None:
                delay = requested_at - alarm.received_at
                alarm.listed_after_minutes = int(delay.total_seconds() // 60)
            alarm.listed = True
            alarm.misses = 0
            alarm.mission_start = start
            if not alarm.accepted and not alarm.hold:
                changes.append((alarm, True))
            continue
        # An answer from before the rejection says nothing about what it caused.
        if not all_gone and (
            alarm.rejected_at is None or alarm.rejected_at < requested_at
        ):
            alarm.hold = False
            alarm.rejected_at = None
        if not alarm.listed:
            # Never there: an acceptance through Home Assistant stays.
            alarm.listed = False
        elif not all_gone and not memory.accepted_since(alarm, requested_at):
            # An acceptance during the retrieval cannot be in this answer yet.
            alarm.misses += 1
            if alarm.misses >= CALENDAR_MISSES:
                alarm.listed = False
                alarm.misses = 0
                alarm.mission_start = None
                memory.withdraw(alarm)
                if alarm.accepted:
                    changes.append((alarm, False))
    return changes
