# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Coordinator of the personal calendar (ADR 0004).

It retrieves often after an alarm and rarely otherwise: Home Assistant does not learn
when a mission ends, so the plan follows the age of the last real alarm.

It exists only with a configured calendar. Its failures never reach the setup of the
entry, the alarm or the replies.
"""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, HassJob, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .calendar_feed import (
    CalendarAccess,
    CalendarAuthError,
    CalendarClient,
    CalendarError,
    CalendarFeed,
    CalendarHttpError,
)
from .const import (
    CALENDAR_ALARM_DELAY_SECONDS,
    CALENDAR_ALARM_JITTER_SECONDS,
    CALENDAR_IDLE_INTERVAL,
    CALENDAR_INTERVALS,
    CALENDAR_REPLY_DELAY_SECONDS,
    SIGNAL_ALARM_COUNT,
    SIGNAL_REPLY,
)
from .entry_store import EntryStore

if TYPE_CHECKING:
    from .models import CountedAlarm, FFAgentConfigEntry
    from .reply import ReplyResult

_LOGGER = logging.getLogger(__name__)


def interval_after(age: timedelta | None) -> timedelta:
    """Return the time until the next retrieval for the age of the last alarm."""
    if age is not None:
        for limit, interval in CALENDAR_INTERVALS:
            if age < limit:
                return interval
    return CALENDAR_IDLE_INTERVAL


class CalendarCoordinator(DataUpdateCoordinator[CalendarFeed]):
    """Retrieves the calendar regularly; ``data`` is None before the first success."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: FFAgentConfigEntry,
        access: CalendarAccess,
        store: EntryStore,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            # Shows up in the log, so it is never the title (the name of a person).
            name="FF Agent calendar",
            update_interval=CALENDAR_IDLE_INTERVAL,
        )
        self._entry = entry
        self._client = CalendarClient(hass, access)
        self._store = store
        # One retrieval at a time, so that they are evaluated in their order.
        self._lock = asyncio.Lock()
        # The waiting additional retrievals by their reason.
        self._waiting: dict[str, CALLBACK_TYPE] = {}
        # The end of the pause that the server asked for.
        self._paused_until: datetime | None = None
        self.last_success: datetime | None = None
        # HTTP status or type of the error of the last retrieval, None if it worked.
        self.last_error: int | str | None = None
        self.auth_failed = False

    @property
    def must_rest(self) -> bool:
        """Return whether no additional retrieval is allowed at the moment.

        After a refused access until there are new credentials, and during the pause
        that the server asked for.
        """
        return self.auth_failed or (
            self._paused_until is not None and dt_util.utcnow() < self._paused_until
        )

    @callback
    def async_follow_alarms(self) -> None:
        """Retrieve soon after every real alarm and every reply, until the unload."""
        entry_id = self._entry.entry_id
        for signal, handler in (
            (SIGNAL_ALARM_COUNT, self._async_alarm_counted),
            (SIGNAL_REPLY, self._async_replied),
        ):
            self._entry.async_on_unload(
                async_dispatcher_connect(
                    self.hass, signal.format(entry_id=entry_id), handler
                )
            )
        self._entry.async_on_unload(self._async_cancel_waiting)

    @callback
    def _async_alarm_counted(self) -> None:
        """Plan the first retrieval after an alarm."""
        jitter = random.uniform(0, CALENDAR_ALARM_JITTER_SECONDS)
        self._async_plan("alarm", CALENDAR_ALARM_DELAY_SECONDS + jitter)

    @callback
    def _async_replied(self, result: ReplyResult) -> None:
        """Plan a retrieval after a reply that FF Agent took."""
        if result.success:
            self._async_plan("reply", CALENDAR_REPLY_DELAY_SECONDS)

    @callback
    def _async_plan(self, reason: str, delay: float) -> None:
        """Plan an additional retrieval; it replaces a waiting one of that reason."""

        @callback
        def _async_due(now: datetime) -> None:
            """Retrieve the calendar in the background, unless that has to rest."""
            del self._waiting[reason]
            if self.must_rest or self._entry.pref_disable_polling:
                return
            self._entry.async_create_background_task(
                self.hass, self.async_refresh(), f"ff_agent calendar after {reason}"
            )

        if (cancel := self._waiting.pop(reason, None)) is not None:
            cancel()
        self._waiting[reason] = async_call_later(
            self.hass,
            delay,
            HassJob(
                _async_due, f"ff_agent calendar after {reason}", cancel_on_shutdown=True
            ),
        )

    @callback
    def _async_cancel_waiting(self) -> None:
        """Cancel the additional retrievals that are still waiting."""
        for cancel in self._waiting.values():
            cancel()
        self._waiting.clear()

    async def _async_update_data(self) -> CalendarFeed:
        """Retrieve the calendar and choose the time of the next retrieval."""
        async with self._lock:
            requested_at = dt_util.utcnow()
            self._paused_until = None
            try:
                feed = await self._async_retrieve()
            finally:
                self.update_interval = interval_after(self._alarm_age())
            return replace(feed, requested_at=requested_at)

    def _alarm_age(self) -> timedelta | None:
        """Return the age of the last real alarm; None without one."""
        memory = self._store.calendar
        if memory is None or not memory.alarms:
            return None
        return dt_util.utcnow() - memory.alarms[-1].received_at

    async def _async_retrieve(self) -> CalendarFeed:
        """Retrieve the calendar.

        No other exception may leave this method: the base class logs the text of an
        aiohttp error, and that contains the address.
        """
        failure: Exception
        try:
            feed = await self._client.async_fetch()
        except CalendarAuthError as err:
            self.auth_failed = True
            self.last_error = err.reason
            # Starts the reauthentication; the retrieval rests until then.
            failure = ConfigEntryAuthFailed(str(err))
        except CalendarHttpError as err:
            self.last_error = err.reason
            if err.retry_after is not None:
                pause = timedelta(seconds=err.retry_after)
                self._paused_until = dt_util.utcnow() + pause
            failure = UpdateFailed(str(err), retry_after=err.retry_after)
        except CalendarError as err:
            self.last_error = err.reason
            failure = UpdateFailed(str(err.reason))
        except Exception as err:
            self.last_error = type(err).__name__
            failure = UpdateFailed(type(err).__name__)
        else:
            self.auth_failed = False
            self.last_error = None
            self.last_success = dt_util.utcnow()
            return feed
        # Outside of the except blocks, so that no traceback contains the original.
        raise failure

    def as_diagnostics(self) -> dict[str, Any]:
        """Return the state without an address and without times of the calendar."""
        interval = self.update_interval
        feed: CalendarFeed | None = self.data
        memory = self._store.calendar
        alarms = memory.alarms if memory else []
        return {
            "last_success": (
                self.last_success.isoformat() if self.last_success else None
            ),
            "last_error": self.last_error,
            "auth_failed": self.auth_failed,
            "update_interval_minutes": (
                int(interval.total_seconds() // 60) if interval else None
            ),
            "events_total": feed.events_total if feed else None,
            "missions": len(feed.missions) if feed else None,
            "skipped": feed.skipped if feed else None,
            "filter_suspected": memory.filter_suspected if memory else None,
            "last_acceptance_source": memory.source if memory else None,
            "alarms": [_alarm_diagnostics(alarm) for alarm in alarms],
        }


def _alarm_diagnostics(alarm: CountedAlarm) -> dict[str, Any]:
    """Return the age and the distances of an alarm, but no time of a mission."""
    age = dt_util.utcnow() - alarm.received_at
    start = alarm.mission_start
    return {
        "age_hours": round(age.total_seconds() / 3600, 1),
        "listed": alarm.listed,
        "hold": alarm.hold,
        "listed_after_minutes": alarm.listed_after_minutes,
        "mission_offset_seconds": (
            int((start - alarm.received_at).total_seconds()) if start else None
        ),
    }
