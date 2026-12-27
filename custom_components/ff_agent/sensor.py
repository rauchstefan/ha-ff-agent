"""Sensors of the FF Agent integration.

"last alarm", "last scheduled test", "last reply" and the calls during the last test.
"""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    KEY_LAST_SCHEDULED_TEST,
    KEY_SCHEDULED_TEST_CALLS,
    REPLY_OPTIONS,
    REPLY_STATE_ACCEPTED,
    REPLY_STATE_FAILED,
    REPLY_STATE_REJECTED,
    SCHEDULE_SLOTS,
    SIGNAL_ALARM,
    SIGNAL_REPLY,
    SIGNAL_TEST_CALLS,
)
from .entity import FFAgentEntity
from .models import AlarmEvent, FFAgentConfigEntry, ReplyAction, ReplyResult

# The value only changes through a dispatcher signal, so nothing is ever updated in
# parallel.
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
            *(ScheduledTestCallsSensor(entry, slot) for slot in SCHEDULE_SLOTS),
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
            entry, KEY_LAST_SCHEDULED_TEST, visible=bool(entry.runtime_data.schedules)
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
            visible=slot in entry.runtime_data.schedules,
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


class LastReplySensor(FFAgentEntity, SensorEntity):
    """The result of the last reply: accepted, rejected or failed.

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
        if not result.success:
            self._attr_native_value = REPLY_STATE_FAILED
        elif result.action is ReplyAction.ACCEPT:
            self._attr_native_value = REPLY_STATE_ACCEPTED
        else:
            self._attr_native_value = REPLY_STATE_REJECTED
        self.async_write_ha_state()
