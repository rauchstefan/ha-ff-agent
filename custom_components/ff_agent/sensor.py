# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sensors of the FF Agent integration.

"last alarm", "last scheduled test", "last reply", "last acceptance", the calls during
the last test and the numbers of alarms and of accepted alarms.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE, EntityCategory
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    HassJob,
    HomeAssistant,
    callback,
)
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.util import dt as dt_util

from .const import (
    ALARM_PERIODS,
    KEY_ACCEPTED_PERIOD,
    KEY_ACCEPTED_TOTAL,
    KEY_ALARMS_PERIOD,
    KEY_ALARMS_TOTAL,
    KEY_LAST_ACCEPTANCE,
    KEY_LAST_SCHEDULED_TEST,
    KEY_SCHEDULED_TEST_CALLS,
    REPLY_OPTIONS,
    REPLY_STATE_ACCEPTED,
    REPLY_STATE_FAILED,
    REPLY_STATE_NO_MISSION,
    REPLY_STATE_REJECTED,
    SCHEDULE_SLOTS,
    SIGNAL_ACCEPTED_COUNT,
    SIGNAL_ALARM,
    SIGNAL_ALARM_COUNT,
    SIGNAL_REPLY,
    SIGNAL_TEST_CALLS,
)
from .entity import FFAgentEntity
from .entry_store import PeriodCounter, period_start
from .models import AlarmEvent, FFAgentConfigEntry, ReplyAction, ReplyResult

# The values only change through dispatcher signals, the coordinator of the calendar and
# at midnight, so nothing is ever updated in parallel.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FFAgentConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of a config entry."""
    async_add_entities(
        [
            LastAlarmSensor(entry),
            LastScheduledTestSensor(entry),
            LastReplySensor(entry),
            LastAcceptanceSensor(entry),
            *(ScheduledTestCallsSensor(entry, slot) for slot in SCHEDULE_SLOTS),
            AlarmsTotalSensor(entry),
            *(AlarmsPeriodSensor(entry, period) for period in ALARM_PERIODS),
            AcceptedTotalSensor(entry),
            *(AcceptedPeriodSensor(entry, period) for period in ALARM_PERIODS),
        ]
    )


class LastTimeSensor(FFAgentEntity, RestoreSensor):
    """The time of the last alarm of one kind. Has no attributes.

    The value survives a restart of Home Assistant. It is shown only; the alarm
    manager does not take it over, so the deduplication window stays volatile.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _scheduled_test: bool  # the kind of alarm this sensor shows

    @property
    def _last_time(self) -> datetime | None:
        """Return the last time the manager knows."""
        raise NotImplementedError

    async def async_added_to_hass(self) -> None:
        """Restore the last time and follow the alarm signal of the manager."""
        await super().async_added_to_hass()

        if self._last_time is not None:
            # An alarm arrived before this entity was added: that one is newer.
            self._attr_native_value = self._last_time
        elif (restored := await self._async_restored_time()) is not None:
            self._attr_native_value = restored

        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_ALARM.format(entry_id=self._entry_id),
                self._handle_alarm,
            )
        )

    async def _async_restored_time(self) -> datetime | None:
        """Return the restored time, if there is a valid one.

        A time without a time zone is ignored: it cannot be a timestamp.
        """
        data = await self.async_get_last_sensor_data()
        if (
            data is not None
            and isinstance(data.native_value, datetime)
            and data.native_value.tzinfo is not None
        ):
            return data.native_value
        return None

    @callback
    def _handle_alarm(self, alarm: AlarmEvent) -> None:
        """Show the time of a new alarm of this kind."""
        if alarm.scheduled_test is self._scheduled_test:
            self._attr_native_value = alarm.received_at
            self.async_write_ha_state()


class LastAlarmSensor(LastTimeSensor):
    """The time of the last real alarm, without scheduled tests."""

    _scheduled_test = False

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(entry, "last_alarm")

    @property
    def _last_time(self) -> datetime | None:
        """Return the last time the manager knows."""
        return self._manager.last_alarm


class LastScheduledTestSensor(LastTimeSensor):
    """The time of the last scheduled test of FF Agent, without simulated ones."""

    _scheduled_test = True

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(
            entry, KEY_LAST_SCHEDULED_TEST, enabled=bool(entry.runtime_data.schedules)
        )

    @property
    def _last_time(self) -> datetime | None:
        """Return the last time the manager knows."""
        return self._manager.last_scheduled_test


class ScheduledTestCallsSensor(FFAgentEntity, SensorEntity):
    """All calls in the last window of one schedule, also those over its limit.

    It helps to find the right limit, so it is a diagnostic entity. The value comes
    from the entry store, which counts even if this entity is disabled.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: FFAgentConfigEntry, slot: int) -> None:
        """Initialize the sensor of the schedule with this number."""
        super().__init__(
            entry,
            KEY_SCHEDULED_TEST_CALLS.format(slot=slot),
            enabled=slot in entry.runtime_data.schedules,
        )
        self._slot = slot
        self._store = entry.runtime_data.store

    @property
    def native_value(self) -> int | None:
        """Return the number of calls; unknown before the first one."""
        return self._store.count(self._slot)

    async def async_added_to_hass(self) -> None:
        """Follow the counter while a window is running."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_TEST_CALLS.format(entry_id=self._entry_id),
                self.async_write_ha_state,
            )
        )


class CountSensor(FFAgentEntity, SensorEntity):
    """A number of real alarms, without repetitions, simulations and scheduled tests.

    The value comes from the entry store, which counts even if this entity is disabled.
    """

    def __init__(
        self, entry: FFAgentConfigEntry, key: str, counter: PeriodCounter, signal: str
    ) -> None:
        """Initialize the sensor with its counter and the signal of a new number."""
        super().__init__(entry, key)
        self._counter = counter
        self._signal = signal

    async def async_added_to_hass(self) -> None:
        """Follow the counter."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                self._signal.format(entry_id=self._entry_id),
                self.async_write_ha_state,
            )
        )


class TotalSensor(CountSensor):
    """The number since the entry exists."""

    @property
    def native_value(self) -> int:
        """Return the number of alarms."""
        return self._counter.total


class AlarmsTotalSensor(TotalSensor):
    """All real alarms; the number never goes back."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(
            entry,
            KEY_ALARMS_TOTAL,
            entry.runtime_data.store.alarms,
            SIGNAL_ALARM_COUNT,
        )


class AcceptedTotalSensor(TotalSensor):
    """All real alarms that were accepted.

    Without a calendar only a reply through Home Assistant to the active alarm counts.

    A later rejection takes one back. With TOTAL_INCREASING the statistics would take
    the lower number for a new start and add all of it again.
    """

    _attr_state_class = SensorStateClass.TOTAL

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(
            entry,
            KEY_ACCEPTED_TOTAL,
            entry.runtime_data.store.accepted,
            SIGNAL_ACCEPTED_COUNT,
        )


class PeriodSensor(CountSensor):
    """The number of the current day, month or year.

    It starts at 0 with every period. last_reset tells the statistics so, instead of
    letting them guess from a falling value; it is only allowed with TOTAL.
    """

    _attr_state_class = SensorStateClass.TOTAL

    def __init__(
        self,
        entry: FFAgentConfigEntry,
        key: str,
        counter: PeriodCounter,
        signal: str,
        period: str,
    ) -> None:
        """Initialize the sensor of one kind of period."""
        super().__init__(entry, key.format(period=period), counter, signal)
        self._period = period
        self._cancel_midnight: CALLBACK_TYPE | None = None
        self._midnight_job = HassJob(
            self._async_midnight, "ff_agent alarm period", cancel_on_shutdown=True
        )

    @property
    def native_value(self) -> int:
        """Return the number of alarms in the current period."""
        return self._counter.current(self._period)

    @property
    def last_reset(self) -> datetime:
        """Return the start of the current period."""
        return dt_util.start_of_local_day(period_start(self._period))

    async def async_added_to_hass(self) -> None:
        """Follow the calendar as well."""
        await super().async_added_to_hass()
        self._async_schedule_midnight()
        self.async_on_remove(self._async_cancel_midnight)
        # Another time zone moves the limits of the periods.
        self.async_on_remove(
            self.hass.bus.async_listen(
                EVENT_CORE_CONFIG_UPDATE, self._async_config_updated
            )
        )

    @callback
    def _async_schedule_midnight(self) -> None:
        """Wait for the next local midnight; a day can have 23 or 25 hours."""
        self._async_cancel_midnight()
        tomorrow = dt_util.now().date() + timedelta(days=1)
        self._cancel_midnight = async_track_point_in_time(
            self.hass, self._midnight_job, dt_util.start_of_local_day(tomorrow)
        )

    @callback
    def _async_cancel_midnight(self) -> None:
        """Stop waiting."""
        if self._cancel_midnight is not None:
            self._cancel_midnight()
            self._cancel_midnight = None

    @callback
    def _async_midnight(self, _now: datetime) -> None:
        """Show the new period, without an alarm as well."""
        self._cancel_midnight = None
        self._async_schedule_midnight()
        self.async_write_ha_state()

    @callback
    def _async_config_updated(self, _event: Event) -> None:
        """Follow a new time zone."""
        self._async_schedule_midnight()
        self.async_write_ha_state()


class AlarmsPeriodSensor(PeriodSensor):
    """The real alarms of the current period."""

    def __init__(self, entry: FFAgentConfigEntry, period: str) -> None:
        """Initialize the sensor of one kind of period."""
        super().__init__(
            entry,
            KEY_ALARMS_PERIOD,
            entry.runtime_data.store.alarms,
            SIGNAL_ALARM_COUNT,
            period,
        )


class AcceptedPeriodSensor(PeriodSensor):
    """The accepted ones among the real alarms of the current period."""

    def __init__(self, entry: FFAgentConfigEntry, period: str) -> None:
        """Initialize the sensor of one kind of period."""
        super().__init__(
            entry,
            KEY_ACCEPTED_PERIOD,
            entry.runtime_data.store.accepted,
            SIGNAL_ACCEPTED_COUNT,
            period,
        )


class LastReplySensor(FFAgentEntity, SensorEntity):
    """The result of the last reply: accepted, rejected, failed or no open mission.

    "accepted" and "rejected" mean that FF Agent answered with an HTTP status 2xx, not
    that it recorded the reply (assumption A7). A reply that was skipped by the repeat
    guard does not change the value. The sensor has no attributes and is not restored:
    after a restart nothing is known about the last reply.
    """

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(REPLY_OPTIONS)

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(entry, "last_reply")

    async def async_added_to_hass(self) -> None:
        """Follow the reply signal of the reply client."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_REPLY.format(entry_id=self._entry_id),
                self._handle_reply,
            )
        )

    @callback
    def _handle_reply(self, result: ReplyResult) -> None:
        """Show the result of a reply."""
        if result.no_mission:
            self._attr_native_value = REPLY_STATE_NO_MISSION
        elif not result.success:
            self._attr_native_value = REPLY_STATE_FAILED
        elif result.action is ReplyAction.ACCEPT:
            self._attr_native_value = REPLY_STATE_ACCEPTED
        else:
            self._attr_native_value = REPLY_STATE_REJECTED
        self.async_write_ha_state()


class LastAcceptanceSensor(FFAgentEntity, SensorEntity):
    """When the person last accepted a mission, in the app or through Home Assistant.

    The later one of two times: the start of the latest mission in the personal
    calendar, which does not contain the time of the acceptance, and the last acceptance
    that FF Agent took from Home Assistant. Has no attributes. Without a calendar it is
    disabled.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the sensor."""
        self._calendar = entry.runtime_data.calendar
        self._store = entry.runtime_data.store
        super().__init__(entry, KEY_LAST_ACCEPTANCE, enabled=self._calendar is not None)

    async def async_added_to_hass(self) -> None:
        """Follow the calendar and the replies."""
        await super().async_added_to_hass()
        if self._calendar is None:
            return
        self.async_on_remove(
            self._calendar.async_add_listener(self.async_write_ha_state)
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_REPLY.format(entry_id=self._entry_id),
                self._handle_reply,
            )
        )

    @callback
    def _handle_reply(self, _result: ReplyResult) -> None:
        """Show the acceptance that the store has just noted or dropped."""
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Return False after a failed retrieval.

        An acceptance through Home Assistant that is later than every known mission is
        still right then.
        """
        if self._calendar is None or self._calendar.last_update_success:
            return True
        memory = self._store.calendar
        return memory is not None and memory.accepted_at is not None

    @property
    def native_value(self) -> datetime | None:
        """Return the time of the last acceptance."""
        memory = self._store.calendar
        return memory.last_acceptance if memory is not None else None

    async def async_update(self) -> None:
        """Retrieve the calendar for homeassistant.update_entity.

        Not after a refused access and not during a pause that the server asked for.
        """
        if self._calendar is not None and not self._calendar.must_rest:
            await self._calendar.async_request_refresh()
