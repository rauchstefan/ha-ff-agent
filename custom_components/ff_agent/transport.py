# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The mode of transport that an acceptance sends if the call names none.

The user chooses it with the select entity. The logic lives here and not in the entity,
because the reply needs the value even if the entity is disabled.
"""

from __future__ import annotations

from homeassistant.core import callback

from .const import CONF_DEFAULT_TRANSPORT
from .entry_store import EntryStore
from .models import FFAgentConfigEntry, TransportChoice
from .reply import configured_transport


class TransportSelection:
    """The chosen mode of transport of one config entry.

    A choice has no time limit: it stays until the next one, also across a reload and a
    restart. Only another default in the options replaces it. The value is never logged.
    """

    def __init__(self, entry: FFAgentConfigEntry, store: EntryStore) -> None:
        """Initialize the selection and drop a choice that no longer applies."""
        self._entry = entry
        self._store = store
        if not self.selected:
            store.async_set_transport_choice(None)

    @property
    def _default(self) -> str:
        """Return the default of the options."""
        return configured_transport(self._entry.options.get(CONF_DEFAULT_TRANSPORT))

    @property
    def _choice(self) -> TransportChoice | None:
        """Return the choice that applies.

        A choice made under another default is void: the option was changed later.
        """
        choice = self._store.transport_choice
        if choice is None or choice.default != self._default:
            return None
        return choice

    @property
    def selected(self) -> bool:
        """Return whether a choice replaces the default."""
        return self._choice is not None

    @property
    def current(self) -> str:
        """Return the mode of transport for the next acceptance."""
        choice = self._choice
        return self._default if choice is None else choice.value

    @callback
    def async_select(self, value: str) -> None:
        """Remember the choice; choosing the default needs no entry in the store."""
        default = self._default
        self._store.async_set_transport_choice(
            None if value == default else TransportChoice(value, default)
        )
