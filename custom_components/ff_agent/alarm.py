# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The alarm logic of the FF Agent integration.

The webhook hands every accepted call to the AlarmManager. The manager decides
whether the call is a new alarm or a repetition, keeps the state "alarm active" with
its reset timer and tells the entities through dispatcher signals. All of that is
synchronous and happens in memory only, so the webhook answers FF Agent fast.

There are two independent states. A call within a regular test time (schedule.py) is a
scheduled test and switches on "scheduled test active", every other call is a real
alarm and switches on "mission active". The number of calls that count as a test can be
limited, so that a further call in the same window is a real alarm.

A simulated alarm of either kind lets the user test automations. It exists in Home
Assistant only, FF Agent never learns about it, and a call of FF Agent always wins.

Nothing here knows mission data: neither the calls nor the alarms carry any.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta

from homeassistant.core import CALLBACK_TYPE, HassJob, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
)
from homeassistant.util import dt as dt_util

from .const import (
    DEDUP_SECONDS,
    DEFAULT_RESET_MINUTES,
    DOMAIN,
    MAX_RESET_MINUTES,
    MIN_RESET_MINUTES,
    SIGNAL_ACCEPTED_COUNT,
    SIGNAL_ALARM,
    SIGNAL_ALARM_COUNT,
    SIGNAL_ALARM_STATE,
    SIGNAL_SIMULATED_ALARM,
    SIGNAL_TEST_CALLS,
    SIMULATED_TEST_MINUTES,
)
from .entry_store import EntryStore
from .models import AlarmEvent, CountedAlarm, ReplyAction, WebhookCall
from .schedule import AlarmSchedule

_LOGGER = logging.getLogger(__name__)

ZERO = timedelta(0)
DEDUP_WINDOW = timedelta(seconds=DEDUP_SECONDS)
SIMULATED_TEST_DURATION = timedelta(minutes=SIMULATED_TEST_MINUTES)


def clamp_reset_minutes(value: float) -> float:
    """Return the reset time limited to the range the options allow."""
    return max(MIN_RESET_MINUTES, min(MAX_RESET_MINUTES, value))


class AlarmManager:
    """State and counters of the alarms of one config entry (one person).

    After a restart of Home Assistant the manager starts empty: both states are off
    and the deduplication window is closed. Only the timestamps are restored, by the
    sensors, and the numbers of alarms and of calls in a test window, by the entry
    store.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        reset_minutes: float = DEFAULT_RESET_MINUTES,
        schedules: Mapping[int, AlarmSchedule] | None = None,
        store: EntryStore | None = None,
        can_simulate_test: Callable[[], bool] = lambda: True,
    ) -> None:
        """Initialize the manager with the reset time and the regular test times.

        can_simulate_test tells whether a simulated scheduled test would reach any
        automation.
        """
        self._hass = hass
        self._signal_accepted = SIGNAL_ACCEPTED_COUNT.format(entry_id=entry_id)
        self._signal_alarm = SIGNAL_ALARM.format(entry_id=entry_id)
        self._signal_count = SIGNAL_ALARM_COUNT.format(entry_id=entry_id)
        self._signal_state = SIGNAL_ALARM_STATE.format(entry_id=entry_id)
        self._signal_simulated = SIGNAL_SIMULATED_ALARM.format(entry_id=entry_id)
        self._signal_test_calls = SIGNAL_TEST_CALLS.format(entry_id=entry_id)
        self._schedules = dict(schedules or {})
        self._store = store or EntryStore(hass, entry_id)
        self._can_simulate_test = can_simulate_test
        self._reset = timedelta(minutes=clamp_reset_minutes(reset_minutes))
        self._cancel_reset: CALLBACK_TYPE | None = None
        self._cancel_test_end: CALLBACK_TYPE | None = None
        self._closed = False
        # The timers are irrelevant once Home Assistant stops; unloading cancels them.
        self._reset_job = HassJob(
            self._async_reset, "ff_agent alarm reset", cancel_on_shutdown=True
        )
        self._test_end_job = HassJob(
            self._async_test_window_over,
            "ff_agent scheduled test end",
            cancel_on_shutdown=True,
        )
        # The last alarm that was reported was a scheduled test.
        self._last_was_test = False
        # The end of the window of the last scheduled test, for the deduplication.
        self._last_test_end: datetime | None = None

        # "Mission active".
        self.active = False
        self.active_until: datetime | None = None
        # The latest counted alarm while "mission active" is on because of it. A reply
        # belongs to this one. None during a simulation.
        self.counted_alarm: CountedAlarm | None = None
        # "Scheduled test active".
        self.test_active = False
        self.test_active_until: datetime | None = None
        # The one state that is on was started by the user, for either kind.
        self.simulated = False
        # Alarms of FF Agent only: the last real one and the last scheduled test.
        self.last_alarm: datetime | None = None
        self.last_scheduled_test: datetime | None = None
        # Changes with every new alarm of FF Agent of either kind, but neither with a
        # repetition nor with a simulation. The repeat guard of the replies uses it.
        self.alarm_number = 0
        self.calls_total = 0
        self.alarms_total = 0
        self.deduplicated_total = 0
        # Rejected calls (missing or wrong token) never become a WebhookCall, but they
        # belong to the same picture, so the manager counts them as well.
        self.rejected_total = 0
        self.last_call: WebhookCall | None = None

    @property
    def reset_minutes(self) -> float:
        """Return the reset time in minutes."""
        return self._reset.total_seconds() / 60

    @callback
    def async_handle_rejected(self) -> None:
        """Count a call that was rejected because of the additional token."""
        self.rejected_total += 1

    @callback
    def async_handle_call(self, call: WebhookCall) -> None:
        """Handle an accepted webhook call: a new alarm or a repetition."""
        if self._closed:
            # A call that was in flight while the entry unloaded: no timer may start.
            return

        self.calls_total += 1
        self.last_call = call
        self.async_handle_alarm(call.received_at)

    @callback
    def async_handle_alarm(self, received_at: datetime) -> bool:
        """Handle an alarm of any source: a new alarm or a repetition.

        Return True for a new alarm, False for a repetition or after the shutdown.
        """
        if self._closed:
            return False

        # Counts the call, even if it turns out to be a repetition.
        try:
            test_end = self._async_classify(received_at)
        except Exception as err:
            # An alarm must never get lost because of the test times.
            _LOGGER.error(
                "Checking the test times failed (%s), the alarm counts as real",
                type(err).__name__,
            )
            test_end = None
        # A call of FF Agent always wins over a simulation, so there is no check for a
        # repetition then: a reply to a running mission must never stay blocked.
        if not self.simulated and self._is_repetition(received_at, test_end):
            self.deduplicated_total += 1
            _LOGGER.debug("Alarm counted as a repetition of the last alarm")
            return False

        # Before the state and event signals: an automation may reply right away.
        self.alarm_number += 1
        if self.simulated:
            # Off and on again, so that automations on the binary sensor start as well.
            self._async_end()

        self._last_was_test = test_end is not None
        if test_end is not None:
            self.last_scheduled_test = received_at
            self._last_test_end = test_end
            self._async_activate_test(test_end, simulated=False)
            _LOGGER.debug("Scheduled test recognized")
        else:
            self.last_alarm = received_at
            self.alarms_total += 1
            # A reply must not count for the alarm before, even if counting fails.
            self.counted_alarm = None
            try:
                self.counted_alarm = self._store.async_count_alarm(received_at)
                async_dispatcher_send(self._hass, self._signal_count)
            except Exception as err:
                # An alarm must never get lost because of the counters.
                _LOGGER.error(
                    "Counting the alarm failed (%s), the alarm itself is not affected",
                    type(err).__name__,
                )
            self._async_activate(simulated=False)
            _LOGGER.debug("Alarm recognized, active for %s minutes", self.reset_minutes)

        # The event goes first, so that its attributes are right when the state changes.
        async_dispatcher_send(
            self._hass,
            self._signal_alarm,
            AlarmEvent(received_at, scheduled_test=test_end is not None),
        )
        async_dispatcher_send(self._hass, self._signal_state)
        return True

    @callback
    def async_handle_reply(
        self, alarm: CountedAlarm | None, action: ReplyAction, sent_at: datetime
    ) -> None:
        """Count a successful reply to an alarm; the last one decides.

        The alarm is the one that was active when the reply was sent. It may be over by
        now and the entry may be unloaded. Without one an acceptance is not counted, but
        its time is remembered, unless it belongs to a scheduled test. A rejection takes
        the last alarm back if the calendar memory knows it and it is not too old.
        """
        accepted = action is ReplyAction.ACCEPT
        try:
            if alarm is not None or not self.test_active:
                noted = self._store.async_note_reply(
                    accepted, sent_at, active=alarm is not None
                )
                if alarm is None and not accepted:
                    # With a calendar the alarm is known after its end as well. An
                    # acceptance then counts as soon as its mission is in there.
                    alarm = noted
            if alarm is not None and self._store.async_set_accepted(alarm, accepted):
                async_dispatcher_send(self._hass, self._signal_accepted)
        except Exception as err:
            # The reply was sent, so it must not look like a failure.
            _LOGGER.error(
                "Counting the reply failed (%s), the reply itself is not affected",
                type(err).__name__,
            )

    @callback
    def _async_classify(self, received_at: datetime) -> datetime | None:
        """Count the call in all matching test windows and tell what it is.

        Return the end of the (latest) window for a scheduled test and None for a real
        alarm. If only one of the windows is over its limit, the alarm is real.
        """
        test_end: datetime | None = None
        over_limit = False
        for slot, schedule in self._schedules.items():
            if (window := schedule.window(received_at)) is None:
                continue
            start, end = window
            calls = self._store.async_add(slot, start)
            if schedule.test_calls is not None and calls > schedule.test_calls:
                over_limit = True
            test_end = end if test_end is None else max(test_end, end)
        if test_end is not None:
            async_dispatcher_send(self._hass, self._signal_test_calls)
        return None if over_limit else test_end

    def _is_repetition(self, received_at: datetime, test_end: datetime | None) -> bool:
        """Return True if the call repeats the last alarm of the same kind.

        A real alarm is never a repetition of a scheduled test. A test of a window that
        ends later is a new one, otherwise its window would be lost.
        """
        if test_end is None:
            last = None if self._last_was_test else self.last_alarm
        elif self._last_test_end is not None and test_end > self._last_test_end:
            last = None
        else:
            last = self.last_scheduled_test
        # A negative difference means the clock jumped back: that is a new alarm, not a
        # repetition.
        return last is not None and ZERO <= received_at - last < DEDUP_WINDOW

    @callback
    def async_simulate(self, *, scheduled_test: bool = False) -> None:
        """Start a simulated mission or a simulated scheduled test.

        It changes neither a "last ..." time nor a counter. Raises
        ServiceValidationError while an alarm of FF Agent is active: a simulation
        blocks the replies, and there may be a real mission to reply to. The same goes
        for a scheduled test whose event is disabled because no test time is set up: no
        automation would start, but the replies would be blocked.
        """
        if self._closed:
            return
        if not self.simulated and (self.active or self.test_active):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=(
                    "real_alarm_active" if self.active else "scheduled_test_active"
                ),
            )
        if scheduled_test and not self._can_simulate_test():
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="scheduled_test_not_set_up",
            )

        if self.simulated and self.test_active != scheduled_test:
            # Only one simulation at a time: the other kind ends first.
            self._async_end()
        if scheduled_test:
            self._async_activate_test(
                dt_util.utcnow() + SIMULATED_TEST_DURATION, simulated=True
            )
        else:
            self._async_activate(simulated=True)
        _LOGGER.debug("Simulated alarm, scheduled test: %s", scheduled_test)
        async_dispatcher_send(self._hass, self._signal_simulated, scheduled_test)
        async_dispatcher_send(self._hass, self._signal_state)

    @callback
    def _async_activate_test(self, until: datetime, *, simulated: bool) -> None:
        """Switch "scheduled test active" on until the given time."""
        self.test_active = True
        self.simulated = simulated
        self.test_active_until = until
        self._async_cancel_test_end()
        self._cancel_test_end = async_track_point_in_utc_time(
            self._hass, self._test_end_job, until
        )

    @callback
    def _async_activate(self, *, simulated: bool) -> None:
        """Switch "mission active" on and restart the reset time."""
        self.active = True
        self.simulated = simulated
        self.active_until = dt_util.utcnow() + self._reset
        self._async_cancel_reset()
        self._cancel_reset = async_call_later(
            self._hass, self._reset.total_seconds(), self._reset_job
        )

    @callback
    def _async_end(self) -> None:
        """End the running simulation of either kind, otherwise the real alarm."""
        if self.simulated and self.test_active:
            self._async_end_test()
            return
        self._async_cancel_reset()
        self.active = False
        self.simulated = False
        self.active_until = None
        self.counted_alarm = None
        async_dispatcher_send(self._hass, self._signal_state)

    @callback
    def _async_end_test(self) -> None:
        """Switch "scheduled test active" off."""
        self._async_cancel_test_end()
        self.test_active = False
        self.simulated = False
        self.test_active_until = None
        async_dispatcher_send(self._hass, self._signal_state)

    @callback
    def _async_test_window_over(self, _now: datetime) -> None:
        """Switch "scheduled test active" off at the end of the window."""
        self._cancel_test_end = None
        _LOGGER.debug("Scheduled test ended")
        self._async_end_test()

    @callback
    def _async_reset(self, _now: datetime) -> None:
        """Switch "mission active" off when the reset time is over."""
        self._cancel_reset = None
        _LOGGER.debug("Alarm reset after the reset time")
        self._async_end()

    @callback
    def async_reset(self) -> bool:
        """Switch "mission active" off by hand; return False if it was not on.

        The timestamp of the last alarm stays, so the window against double alarms
        is not touched: a repetition of the same alarm does not switch it on again, a
        new alarm after the window does. "Scheduled test active" stays as it is.
        """
        if self._closed or not self.active:
            return False
        _LOGGER.debug("Alarm reset by hand")
        self._async_end()
        return True

    @callback
    def async_reset_test(self) -> bool:
        """Switch "scheduled test active" off by hand; return False if it was not on.

        The calls of the window stay counted, and "mission active" stays as it is.
        """
        if self._closed or not self.test_active:
            return False
        _LOGGER.debug("Scheduled test reset by hand")
        self._async_end_test()
        return True

    @callback
    def _async_cancel_test_end(self) -> None:
        """Cancel the timer for the end of the scheduled test, if one is running."""
        if self._cancel_test_end is not None:
            self._cancel_test_end()
            self._cancel_test_end = None

    @callback
    def _async_cancel_reset(self) -> None:
        """Cancel the reset timer, if one is running."""
        if self._cancel_reset is not None:
            self._cancel_reset()
            self._cancel_reset = None

    @callback
    def async_shutdown(self) -> None:
        """Cancel the timers when the config entry is unloaded."""
        self._closed = True
        self.counted_alarm = None
        self._async_cancel_reset()
        self._async_cancel_test_end()
