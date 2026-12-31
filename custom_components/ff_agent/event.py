# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Event entities "alarm" and "scheduled test" of the FF Agent integration."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    ATTR_SIMULATED,
    EVENT_TYPE_ALARM,
    EVENT_TYPE_SCHEDULED_TEST,
    KEY_SCHEDULED_TEST,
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
    """Set up the event entities of a config entry."""
    async_add_entities([AlarmEventEntity(entry), ScheduledTestEventEntity(entry)])


class ManagerEventEntity(FFAgentEntity, EventEntity):
    """Triggers once for every new alarm of its kind, after the deduplication.

    The two event entities are the primary triggers for automations. Every alarm, real
    or simulated, triggers exactly one of them. The attribute "simulated" tells that the
    user started it and that nothing goes to FF Agent. There is no mission data: it
    would be stored in core.restore_state, and there is none anyway.
    """

    _event_type: str
    _scheduled_test: bool  # the kind of alarm this entity reports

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
        self._async_trigger(alarm.scheduled_test, simulated=False)

    @callback
    def _handle_simulated_alarm(self, scheduled_test: bool) -> None:
        """Trigger the event for a simulated alarm."""
        self._async_trigger(scheduled_test, simulated=True)

    @callback
    def _async_trigger(self, scheduled_test: bool, *, simulated: bool) -> None:
        """Trigger the event, unless the alarm belongs to the other entity."""
        if scheduled_test is not self._scheduled_test:
            return
        self._trigger_event(self._event_type, {ATTR_SIMULATED: simulated})
        # The state is not written by the trigger itself.
        self.async_write_ha_state()


class AlarmEventEntity(ManagerEventEntity):
    """The event "alarm": a real or simulated mission."""

    _attr_event_types = [EVENT_TYPE_ALARM]
    _event_type = EVENT_TYPE_ALARM
    _scheduled_test = False

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the event entity."""
        super().__init__(entry, "alarm")


class ScheduledTestEventEntity(ManagerEventEntity):
    """The event "scheduled test": an alarm in a test window, or a simulated test.

    A real mission in the window is reported here as well, up to the number of calls.
    """

    _attr_event_types = [EVENT_TYPE_SCHEDULED_TEST]
    _event_type = EVENT_TYPE_SCHEDULED_TEST
    _scheduled_test = True

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the event entity."""
        super().__init__(
            entry, KEY_SCHEDULED_TEST, enabled=bool(entry.runtime_data.schedules)
        )
