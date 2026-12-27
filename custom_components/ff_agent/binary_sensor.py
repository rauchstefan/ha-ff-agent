"""Binary sensors "mission active" and "scheduled test active"."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KEY_SCHEDULED_TEST, SIGNAL_ALARM_STATE
from .entity import FFAgentEntity
from .models import FFAgentConfigEntry

# The state only changes through a dispatcher signal, so nothing is ever updated in
# parallel.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FFAgentConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors of a config entry."""
    async_add_entities([AlarmBinarySensor(entry), ScheduledTestBinarySensor(entry)])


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
            entry, KEY_SCHEDULED_TEST, visible=bool(entry.runtime_data.schedules)
        )

    @property
    def is_on(self) -> bool:
        """Return True while a scheduled or simulated test is active."""
        return self._manager.test_active
