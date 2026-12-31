# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The state of the alarm path: can Home Assistant receive an alarm right now?

Only what Home Assistant knows by itself is used. Nothing here makes a network request,
and nothing here knows whether FF Agent is set up correctly: "connected" only means that
the side of Home Assistant is ready.

Addresses, the webhook ID, the topic and the entity ID of ntfy are secrets. The status
carries none of them, and only the reason is logged.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from homeassistant.const import (
    CONF_WEBHOOK_ID,
    EVENT_CORE_CONFIG_UPDATE,
    STATE_UNAVAILABLE,
    Platform,
)
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event

from .const import (
    CONF_ALARM_SOURCE,
    CONF_CLOUDHOOK,
    CONF_CLOUDHOOK_URL,
    DOMAIN,
    KEY_ALARM_PATH_CONNECTED,
    SIGNAL_ALARM_PATH,
    SOURCE_NTFY,
)
from .models import FFAgentConfigEntry
from .webhook_url import async_cloudhook_lost, async_has_external_url

if TYPE_CHECKING:
    from homeassistant.components.cloud import CloudConnectionState

_LOGGER = logging.getLogger(__name__)


class AlarmPath(StrEnum):
    """The way an alarm reaches Home Assistant."""

    HOME_ASSISTANT_CLOUD = "home_assistant_cloud"
    OWN_ADDRESS = "own_address"
    NTFY = "ntfy"


class PathReason(StrEnum):
    """Why the path is not connected or cannot be checked."""

    CLOUD_DISCONNECTED = "cloud_disconnected"
    CLOUDHOOK_MISSING = "cloudhook_missing"
    NO_EXTERNAL_ADDRESS = "no_external_address"
    NOT_VERIFIABLE = "not_verifiable"
    NTFY_DISCONNECTED = "ntfy_disconnected"
    NTFY_ENTITY_MISSING = "ntfy_entity_missing"


@dataclass(frozen=True, slots=True)
class PathStatus:
    """The state of the alarm path. Contains no address and no identifier."""

    connected: bool | None  # None: cannot be checked
    path: AlarmPath
    reason: PathReason | None = None

    @property
    def configured(self) -> bool:
        """Return whether the user has set up an alarm path at all."""
        return self.reason is not PathReason.NO_EXTERNAL_ADDRESS

    def as_diagnostics(self) -> dict[str, Any]:
        """Return the status as JSON-serializable data for the diagnostics."""
        return {
            "connected": self.connected,
            "path": str(self.path),
            "reason": str(self.reason) if self.reason else None,
        }


class AlarmPathMonitor:
    """Follow the alarm path of one entry through events, without polling.

    A change of the path reloads the entry, so a monitor only ever knows one path.
    """

    def __init__(self, hass: HomeAssistant, entry: FFAgentConfigEntry) -> None:
        """Initialize the monitor for the path that is set up now."""
        self._hass = hass
        self._entry = entry
        self._webhook_id: str = entry.data[CONF_WEBHOOK_ID]
        self._unsubs: list[CALLBACK_TYPE] = []
        self._cloud_connected = False
        self._cloudhook_lost = async_cloudhook_lost(entry)
        if entry.data.get(CONF_ALARM_SOURCE) == SOURCE_NTFY:
            self._path = AlarmPath.NTFY
        elif entry.data.get(CONF_CLOUDHOOK):
            self._path = AlarmPath.HOME_ASSISTANT_CLOUD
        else:
            self._path = AlarmPath.OWN_ADDRESS
        self._status = self._evaluate()

    @property
    def status(self) -> PathStatus:
        """Return the current status."""
        return self._status

    @callback
    def async_start(self) -> None:
        """Start following the path and determine the first status."""
        if self._path is AlarmPath.HOME_ASSISTANT_CLOUD:
            self._async_follow_cloud()
        elif self._path is AlarmPath.OWN_ADDRESS:
            self._unsubs.append(
                self._hass.bus.async_listen(
                    EVENT_CORE_CONFIG_UPDATE, self._async_handle_event
                )
            )
        elif (source := self._entry.runtime_data.source) is not None:
            self._unsubs.append(
                async_track_state_change_event(
                    self._hass, [source.entity_id], self._async_handle_event
                )
            )
        self._status = self._evaluate()
        self._async_show_entity()

    @callback
    def async_stop(self) -> None:
        """Stop following the path. Calling it twice is no error."""
        while self._unsubs:
            self._unsubs.pop()()

    @callback
    def async_refresh(self) -> None:
        """Determine the status again and report a change."""
        status = self._evaluate()
        if status == self._status:
            return
        self._status = status
        _LOGGER.debug("Alarm path changed, reason: %s", status.reason)
        self._async_show_entity()
        async_dispatcher_send(
            self._hass, SIGNAL_ALARM_PATH.format(entry_id=self._entry.entry_id)
        )

    @callback
    def _async_handle_event(self, event: Event[Any]) -> None:
        """Check again after a change of the configuration or of the ntfy entity."""
        self.async_refresh()

    @callback
    def _async_follow_cloud(self) -> None:
        """Follow the connection of the cloud and the cloudhook of the entry."""
        if "cloud" not in self._hass.config.components:
            return
        # Lazy import: the cloud integration is only an optional (after) dependency.
        from homeassistant.components import cloud

        @callback
        def _async_connection_changed(state: CloudConnectionState) -> None:
            """Take over the reported state.

            The signal comes before the cloud library changes its own state, so
            async_is_connected would still return the old value here.
            """
            self._cloud_connected = state is cloud.CloudConnectionState.CLOUD_CONNECTED
            self.async_refresh()

        # Subscribe first, then read: no change can be missed in between.
        self._unsubs.append(
            cloud.async_listen_connection_change(self._hass, _async_connection_changed)
        )
        self._unsubs.append(
            cloud.async_listen_cloudhook_change(
                self._hass, self._webhook_id, self._async_cloudhook_changed
            )
        )
        self._cloud_connected = cloud.async_is_connected(self._hass)

    @callback
    def _async_cloudhook_changed(self, cloudhook: dict[str, Any] | None) -> None:
        """Remember in the entry that the address FF Agent knows is gone.

        A new cloudhook always has another address, and Home Assistant drops calls to
        the old one silently. "cloudhook" without a URL means "lost" and survives a
        restart. The reconfigure flow deletes the old cloudhook while this monitor is
        still running, so an entry that has moved on must not be touched.
        """
        data = self._entry.data
        url = data.get(CONF_CLOUDHOOK_URL)
        if (
            not url
            or not data.get(CONF_CLOUDHOOK)
            or data[CONF_WEBHOOK_ID] != self._webhook_id
            or (cloudhook is not None and cloudhook.get("cloudhook_url") == url)
        ):
            return
        self._cloudhook_lost = True
        self._hass.config_entries.async_update_entry(
            self._entry, data={**data, CONF_CLOUDHOOK_URL: None}
        )
        self.async_refresh()

    @callback
    def _evaluate(self) -> PathStatus:
        """Return the status as far as Home Assistant knows it."""
        reason: PathReason | None = None
        if self._path is AlarmPath.HOME_ASSISTANT_CLOUD:
            # The lost address comes first: only there the user has to act.
            if self._cloudhook_lost:
                reason = PathReason.CLOUDHOOK_MISSING
            elif not self._cloud_connected:
                reason = PathReason.CLOUD_DISCONNECTED
        elif self._path is AlarmPath.OWN_ADDRESS:
            if async_has_external_url(self._hass):
                # Never "connected": whether the address works from the internet
                # cannot be seen from the inside.
                return PathStatus(None, self._path, PathReason.NOT_VERIFIABLE)
            reason = PathReason.NO_EXTERNAL_ADDRESS
        else:
            reason = self._ntfy_reason()
        return PathStatus(reason is None, self._path, reason)

    @callback
    def _ntfy_reason(self) -> PathReason | None:
        """Return why ntfy does not deliver, None if it does."""
        source = self._entry.runtime_data.source
        if source is None or not source.running:
            return PathReason.NTFY_ENTITY_MISSING
        state = self._hass.states.get(source.entity_id)
        # "unknown" only means that there was no message yet.
        if state is None or state.state == STATE_UNAVAILABLE:
            return PathReason.NTFY_DISCONNECTED
        return None

    @callback
    def _async_show_entity(self) -> None:
        """Show the entity once a path is set up; it is never hidden again.

        What the user has hidden stays hidden.
        """
        if not self._status.configured:
            return
        registry = er.async_get(self._hass)
        entity_id = registry.async_get_entity_id(
            Platform.BINARY_SENSOR,
            DOMAIN,
            f"{self._entry.entry_id}_{KEY_ALARM_PATH_CONNECTED}",
        )
        registry_entry = registry.async_get(entity_id) if entity_id else None
        if (
            registry_entry is not None
            and registry_entry.hidden_by is er.RegistryEntryHider.INTEGRATION
        ):
            registry.async_update_entity(registry_entry.entity_id, hidden_by=None)
