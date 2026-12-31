# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Buttons of the FF Agent integration.

"accept" and "decline", a reset and a simulation for each of the two kinds of alarm.
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    KEY_SIMULATE_SCHEDULED_TEST,
    SERVICE_ACCEPT,
    SERVICE_REJECT,
    SERVICE_RESET_ALARM,
    SERVICE_RESET_SCHEDULED_TEST,
    SERVICE_SIMULATE_ALARM,
)
from .entity import FFAgentEntity
from .models import FFAgentConfigEntry, ReplyAction
from .reply import async_send_reply

# One reply at a time: a second press waits for the first one. The repeat guard of the
# reply client then skips it if the first one succeeded with the same action and
# mode of transport.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FFAgentConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the buttons of a config entry."""
    async_add_entities(
        [
            ReplyButton(entry, SERVICE_ACCEPT, ReplyAction.ACCEPT),
            ReplyButton(entry, SERVICE_REJECT, ReplyAction.REJECT),
            ResetAlarmButton(entry, SERVICE_RESET_ALARM),
            ResetScheduledTestButton(entry),
            SimulateAlarmButton(entry, SERVICE_SIMULATE_ALARM),
            SimulateScheduledTestButton(entry),
        ]
    )


class ReplyButton(FFAgentEntity, ButtonEntity):
    """Replies to the current mission with the settings of the entry.

    An acceptance uses the chosen mode of transport and the location of the chosen
    location source, if there is one. The state of a button is the time of the last
    press; it holds no information about the result, that is the job of the sensor
    "last reply".
    """

    def __init__(
        self, entry: FFAgentConfigEntry, key: str, action: ReplyAction
    ) -> None:
        """Initialize the button; the key is also its translation key."""
        super().__init__(entry, key)
        self._entry = entry
        self._action = action

    async def async_press(self) -> None:
        """Send the reply. An error is raised translated and shown by the frontend."""
        await async_send_reply(self.hass, self._entry, self._action)


class ResetAlarmButton(FFAgentEntity, ButtonEntity):
    """Switches "mission active" off by hand.

    Nothing is sent to FF Agent. Without an active alarm a press does nothing.
    """

    async def async_press(self) -> None:
        """Switch "mission active" off, if it is on."""
        self._manager.async_reset()


class ResetScheduledTestButton(FFAgentEntity, ButtonEntity):
    """Switches "scheduled test active" off by hand, before its window ends."""

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the button."""
        super().__init__(
            entry,
            SERVICE_RESET_SCHEDULED_TEST,
            enabled=bool(entry.runtime_data.schedules),
        )

    async def async_press(self) -> None:
        """Switch "scheduled test active" off, if it is on."""
        self._manager.async_reset_test()


class SimulateAlarmButton(FFAgentEntity, ButtonEntity):
    """Simulates a mission to test automations.

    Nothing is sent to FF Agent. It is a diagnostic entity, so that it stands apart
    from "accept" and "decline" and does not show up in generated dashboards.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_press(self) -> None:
        """Simulate a mission; refused while an alarm of FF Agent is active."""
        self._manager.async_simulate()


class SimulateScheduledTestButton(FFAgentEntity, ButtonEntity):
    """Simulates a scheduled test to test automations. Nothing is sent to FF Agent."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the button."""
        super().__init__(
            entry,
            KEY_SIMULATE_SCHEDULED_TEST,
            enabled=bool(entry.runtime_data.schedules),
        )

    async def async_press(self) -> None:
        """Simulate a test; refused while an alarm of FF Agent is active."""
        self._manager.async_simulate(scheduled_test=True)
