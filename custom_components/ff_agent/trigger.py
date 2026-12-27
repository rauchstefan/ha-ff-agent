"""Automation trigger "alarm received" of the FF Agent integration.

The trigger follows the event entities "alarm" and fires once per new alarm. A reload, a
restart or disabling an entity also changes its state, but is never an alarm.

The interface of Home Assistant for triggers is young. This module supports it as it is
in 2026.3 (the minimum version) and in the newer versions; both are tested in the CI.
"""

from __future__ import annotations

import inspect
from typing import Any

import voluptuous as vol
from homeassistant.components.event import ATTR_EVENT_TYPE
from homeassistant.components.event import DOMAIN as EVENT_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    CONF_OPTIONS,
    CONF_TARGET,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    HomeAssistant,
    State,
    callback,
    split_entity_id,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.target import (
    TargetStateChangedData,
    async_track_target_selector_state_change_event,
)
from homeassistant.helpers.trigger import Trigger, TriggerActionRunner, TriggerConfig
from homeassistant.helpers.typing import ConfigType

from .const import (
    ALARM_TYPE_ALL,
    ALARM_TYPES,
    ATTR_SCHEDULED_TEST,
    ATTR_SIMULATED,
    CONF_ALARM_TYPE,
    DOMAIN,
    EVENT_TYPE_ALARM,
    KIND_SCHEDULED_TEST,
    TRIGGER_ALARM_RECEIVED,
)

_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_TARGET): cv.TARGET_FIELDS,
        vol.Optional(CONF_OPTIONS, default=dict): {
            vol.Optional(CONF_ALARM_TYPE, default=ALARM_TYPE_ALL): vol.In(ALARM_TYPES)
        },
    }
)


def _is_new_alarm(from_state: State | None, to_state: State | None) -> bool:
    """Return True if the change of an event entity is a new alarm."""
    # One of the states is missing if the entity is added, removed or renamed.
    if from_state is None or to_state is None:
        return False
    # After a reload the entity returns from "unavailable" with the time of its last
    # event. "unknown" is fine: that is the state before the very first alarm.
    if from_state.state == STATE_UNAVAILABLE:
        return False
    if to_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return False
    # Only an attribute changed, for example the name.
    if from_state.state == to_state.state:
        return False
    return to_state.attributes.get(ATTR_EVENT_TYPE) == EVENT_TYPE_ALARM


class AlarmReceivedTrigger(Trigger):
    """Fires for every new alarm of the targeted alarm event entities."""

    @classmethod
    async def async_validate_config(
        cls, hass: HomeAssistant, config: ConfigType
    ) -> ConfigType:
        """Validate the target and the options."""
        return _SCHEMA(config)

    def __init__(self, hass: HomeAssistant, config: TriggerConfig) -> None:
        """Initialize the trigger with its validated config."""
        super().__init__(hass, config)
        self._target: dict[str, Any] = config.target or {}
        self._alarm_type: str = (config.options or {}).get(
            CONF_ALARM_TYPE, ALARM_TYPE_ALL
        )

    @callback
    def _entity_filter(self, entities: set[str]) -> set[str]:
        """Keep the alarm entities only: a device has buttons and sensors as well."""
        registry = er.async_get(self._hass)
        return {
            entity_id
            for entity_id in entities
            if split_entity_id(entity_id)[0] == EVENT_DOMAIN
            and (entry := registry.async_get(entity_id)) is not None
            and entry.platform == DOMAIN
        }

    def _matches_type(self, scheduled_test: bool) -> bool:
        """Return True if the trigger is meant for this kind of alarm."""
        if self._alarm_type == ALARM_TYPE_ALL:
            return True
        return scheduled_test == (self._alarm_type == KIND_SCHEDULED_TEST)

    # Newer versions of Home Assistant pass did_not_trigger, 2026.3 does not. Without
    # the parameter the trigger could not be attached there. Its type does not exist in
    # 2026.3.
    async def async_attach_runner(
        self, run_action: TriggerActionRunner, did_not_trigger: Any = None
    ) -> CALLBACK_TYPE:
        """Follow the targeted entities and run the action for a new alarm."""

        @callback
        def _state_changed(data: TargetStateChangedData) -> None:
            """Run the action if the change is a matching alarm."""
            event = data.state_change_event
            from_state = event.data["old_state"]
            to_state = event.data["new_state"]
            if to_state is None or not _is_new_alarm(from_state, to_state):
                return
            attributes = to_state.attributes
            # A missing attribute means a real alarm, so that none is ever left out.
            scheduled_test = bool(attributes.get(ATTR_SCHEDULED_TEST, False))
            if not self._matches_type(scheduled_test):
                return
            run_action(
                {
                    ATTR_ENTITY_ID: to_state.entity_id,
                    ATTR_SIMULATED: bool(attributes.get(ATTR_SIMULATED, False)),
                    ATTR_SCHEDULED_TEST: scheduled_test,
                    "from_state": from_state,
                    "to_state": to_state,
                },
                f"alarm of {to_state.entity_id}",
                event.context,
            )

        unsubscribe: Any = async_track_target_selector_state_change_event(
            self._hass, self._target, _state_changed, self._entity_filter
        )
        # A plain function in 2026.3, a coroutine function in newer versions.
        if inspect.isawaitable(unsubscribe):
            unsubscribe = await unsubscribe
        return unsubscribe


async def async_get_triggers(hass: HomeAssistant) -> dict[str, type[Trigger]]:
    """Return the triggers of the integration."""
    return {TRIGGER_ALARM_RECEIVED: AlarmReceivedTrigger}
