# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Base entity of the FF Agent integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .alarm import AlarmManager
from .const import DOMAIN, MANUFACTURER, MODEL
from .models import FFAgentConfigEntry


class FFAgentEntity(Entity):
    """An entity of one config entry (one person), belonging to the service device.

    The unique ID is built from the entry ID and the key. It never contains the reply
    ID, so it stays the same if the person renews that ID.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        entry: FFAgentConfigEntry,
        key: str,
        *,
        visible: bool = True,
        enabled: bool = True,
    ) -> None:
        """Initialize the entity; the key is also its translation key.

        An entity of a function that is not set up is created disabled (enabled=False)
        or hidden (visible=False). Neither has an effect on an existing entity:
        __init__.py and alarm_path.py follow later changes.
        """
        self._entry_id = entry.entry_id
        self._manager: AlarmManager = entry.runtime_data.alarm
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_entity_registry_enabled_default = enabled
        self._attr_entity_registry_visible_default = visible
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=MODEL,
            entry_type=DeviceEntryType.SERVICE,
            # An explicit None clears the link of devices created by earlier versions;
            # leaving the field out would keep the stored value.
            configuration_url=None,
        )
