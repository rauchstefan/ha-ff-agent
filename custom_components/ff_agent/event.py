"""Event entity "alarm" of the FF Agent integration."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    ATTR_SCHEDULED_TEST,
    ATTR_SIMULATED,
    EVENT_TYPE_ALARM,
    SIGNAL_ALARM,
    SIGNAL_SIMULATED_ALARM,
)
from .entity import FFAgentEntity
from .models import AlarmEvent, FFAgentConfigEntry

# The event is triggered by a dispatcher signal, so nothing is ever updated in parallel.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FFAgentConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the event entity of a config entry."""
    async_add_entities([AlarmEventEntity(entry)])


class AlarmEventEntity(FFAgentEntity, EventEntity):
    """Triggers once for every new alarm, after the deduplication, or a simulated one.

    This is the primary trigger for automations. The event has two independent
    attributes: "simulated" (started by the user, nothing goes to FF Agent) and
    "scheduled_test" (to be treated as a regular test). There is no mission data: it
    would be stored in core.restore_state, and there is none anyway.
    """

    _attr_event_types = [EVENT_TYPE_ALARM]

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the event entity."""
        super().__init__(entry, "alarm")

    async def async_added_to_hass(self) -> None:
        """Follow the alarm signals of the alarm manager."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_ALARM.format(entry_id=self._entry_id),
                self._handle_alarm,
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_SIMULATED_ALARM.format(entry_id=self._entry_id),
                self._handle_simulated_alarm,
            )
        )

    @callback
    def _handle_alarm(self, alarm: AlarmEvent) -> None:
        """Trigger the event for an alarm of FF Agent."""
        self._async_trigger(simulated=False, scheduled_test=alarm.scheduled_test)

    @callback
    def _handle_simulated_alarm(self, scheduled_test: bool) -> None:
        """Trigger the event for a simulated alarm."""
        self._async_trigger(simulated=True, scheduled_test=scheduled_test)

    @callback
    def _async_trigger(self, *, simulated: bool, scheduled_test: bool) -> None:
        """Trigger the event. The state is not written by the trigger itself."""
        self._trigger_event(
            EVENT_TYPE_ALARM,
            {ATTR_SIMULATED: simulated, ATTR_SCHEDULED_TEST: scheduled_test},
        )
        self.async_write_ha_state()
