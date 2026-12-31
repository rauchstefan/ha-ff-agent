# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Select of the FF Agent integration: the mode of transport of an acceptance."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KEY_TRANSPORT, TRANSPORTS
from .entity import FFAgentEntity
from .models import FFAgentConfigEntry

# A choice is only stored in Home Assistant, so there is nothing to serialize.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FFAgentConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the select of a config entry."""
    async_add_entities([TransportSelect(entry)])


class TransportSelect(FFAgentEntity, SelectEntity):
    """Chooses what "accept" sends. The choice itself sends nothing to FF Agent."""

    _attr_options = list(TRANSPORTS)

    def __init__(self, entry: FFAgentConfigEntry) -> None:
        """Initialize the select."""
        super().__init__(entry, KEY_TRANSPORT)
        self._selection = entry.runtime_data.transport

    @property
    def current_option(self) -> str:
        """Return the mode of transport for the next acceptance."""
        return self._selection.current

    async def async_select_option(self, option: str) -> None:
        """Remember the choice until the next one."""
        self._selection.async_select(option)
        self.async_write_ha_state()
