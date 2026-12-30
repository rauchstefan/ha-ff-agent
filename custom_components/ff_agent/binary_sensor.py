"""Binary sensors: mission and scheduled test active, alarm path, last mission."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .alarm_path import AlarmPathMonitor
from .const import (
    ATTR_ALARM_PATH,
    ATTR_REASON,
    KEY_ALARM_PATH_CONNECTED,
    KEY_LAST_MISSION_ACCEPTED,
    KEY_SCHEDULED_TEST,
    SIGNAL_ALARM_COUNT,
    SIGNAL_ALARM_PATH,
    SIGNAL_ALARM_STATE,
)
from .entity import FFAgentEntity
from .models import FFAgentConfigEntry

# The states change through dispatcher signals and the coordinator of the calendar, so
# nothing is ever updated in parallel.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FFAgentConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors of a config entry."""
    entities: list[BinarySensorEntity] = [
        AlarmBinarySensor(entry),
        ScheduledTestBinarySensor(entry),
        LastMissionAcceptedBinarySensor(entry),
    ]
    if (path := entry.runtime_data.path) is not None:
        entities.append(AlarmPathBinarySensor(entry, path))
    async_add_entities(entities)


class ManagerBinarySensor(FFAgentEntity, BinarySensorEntity):
    """Shows a state of the alarm manager. Has no attributes."""

    async def async_added_to_hass(self) -> None:
        """Follow the state signal of the alarm manager."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_ALARM_STATE.format(entry_id=self._entry_id),
                self.async_write_ha_state,
            )
        )


class AlarmBinarySensor(ManagerBinarySensor):
    """The state "mission active": on from a real alarm until the reset time is over."""

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the binary sensor."""
        super().__init__(entry, "alarm")

    @property
    def is_on(self) -> bool:
        """Return True while a real or simulated mission is active."""
        return self._manager.active


class ScheduledTestBinarySensor(ManagerBinarySensor):
    """The state "scheduled test active": on until the end of the test window."""

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the binary sensor."""
        super().__init__(
            entry, KEY_SCHEDULED_TEST, enabled=bool(entry.runtime_data.schedules)
        )

    @property
    def is_on(self) -> bool:
        """Return True while a scheduled or simulated test is active."""
        return self._manager.test_active


class LastMissionAcceptedBinarySensor(FFAgentEntity, BinarySensorEntity):
    """Whether the mission of the last real alarm is in the personal calendar.

    It does not matter how the person accepted. Off means "not (yet) accepted", not
    "declined"; unknown lasts until the first retrieval after an alarm. Has no
    attributes. Without a calendar it is disabled.
    """

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the binary sensor."""
        self._calendar = entry.runtime_data.calendar
        self._store = entry.runtime_data.store
        super().__init__(
            entry, KEY_LAST_MISSION_ACCEPTED, enabled=self._calendar is not None
        )

    async def async_added_to_hass(self) -> None:
        """Follow the calendar, and new alarms, which make the state unknown."""
        await super().async_added_to_hass()
        if self._calendar is None:
            return
        self.async_on_remove(
            self._calendar.async_add_listener(self.async_write_ha_state)
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_ALARM_COUNT.format(entry_id=self._entry_id),
                self.async_write_ha_state,
            )
        )

    @property
    def available(self) -> bool:
        """Return False after a failed retrieval."""
        return self._calendar is None or self._calendar.last_update_success

    @property
    def is_on(self) -> bool | None:
        """Return True if the calendar contains the mission."""
        memory = self._store.calendar
        return memory.last_accepted if memory is not None else None

    async def async_update(self) -> None:
        """Retrieve the calendar for homeassistant.update_entity.

        Not after a refused access and not during a pause that the server asked for.
        """
        if self._calendar is not None and not self._calendar.must_rest:
            await self._calendar.async_request_refresh()


class AlarmPathBinarySensor(FFAgentEntity, BinarySensorEntity):
    """Whether Home Assistant can receive an alarm on the path that is set up.

    Unknown if that cannot be checked. It says nothing about the setup in FF Agent.
    """

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: FFAgentConfigEntry, monitor: AlarmPathMonitor) -> None:
        """Initialize the binary sensor; hidden while no path is set up."""
        super().__init__(
            entry, KEY_ALARM_PATH_CONNECTED, visible=monitor.status.configured
        )
        self._monitor = monitor

    async def async_added_to_hass(self) -> None:
        """Follow the signal of the alarm path monitor."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_ALARM_PATH.format(entry_id=self._entry_id),
                self.async_write_ha_state,
            )
        )

    @property
    def is_on(self) -> bool | None:
        """Return the state of the path, None if it cannot be checked."""
        return self._monitor.status.connected

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Return the path and the reason, never an address or an identifier."""
        status = self._monitor.status
        return {
            ATTR_ALARM_PATH: status.path.value,
            ATTR_REASON: status.reason.value if status.reason else None,
        }
