"""What one config entry has to remember across a reload and a restart.

If the number of calls in a running window got lost, a real alarm after the test calls
would count as a test. So it is stored, together with the schedules that were set up
at the last start (needed to notice a change, see the visibility of the entities).
The chosen mode of transport is kept here as well, because it has no time limit.
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Mapping
from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN, SCHEDULE_SLOTS, TRANSPORTS
from .models import TransportChoice

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY_SECONDS = 1

DATA_STORES: HassKey[dict[str, EntryStore]] = HassKey(f"{DOMAIN}_stores")


def _parse_transport(data: Any) -> TransportChoice | None:
    """Return the stored choice; None without one or if it is not valid."""
    if not isinstance(data, Mapping):
        return None
    value, default = data.get("value"), data.get("default")
    if value not in TRANSPORTS or default not in TRANSPORTS:
        return None
    return TransportChoice(value, default)


class EntryStore:
    """The stored data of one config entry; it lives as long as Home Assistant runs."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize an empty store; nothing is read yet."""
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}"
        )
        self._loaded = False
        # Start (UTC) of the last window with a call, and the number of its calls.
        self._windows: dict[int, tuple[datetime, int]] = {}
        self._configured: frozenset[int] | None = None
        self._transport: TransportChoice | None = None

    async def async_load(self) -> None:
        """Read the file once; a broken one must never stop the alarms."""
        if self._loaded:
            return
        try:
            data = await self._store.async_load()
        except Exception as err:
            _LOGGER.warning(
                "Cannot read the stored test calls (%s), starting empty",
                type(err).__name__,
            )
            data = None
        self._loaded = True
        if isinstance(data, Mapping):
            self._parse(data)

    def _parse(self, data: Mapping[str, Any]) -> None:
        """Take over the valid parts of the file."""
        self._transport = _parse_transport(data.get("transport"))
        configured = data.get("configured")
        if isinstance(configured, list):
            self._configured = frozenset(s for s in SCHEDULE_SLOTS if s in configured)
        windows = data.get("windows")
        if not isinstance(windows, Mapping):
            return
        for slot in SCHEDULE_SLOTS:
            window = windows.get(str(slot))
            if not isinstance(window, Mapping):
                continue
            start = dt_util.parse_datetime(str(window.get("start")))
            calls = window.get("calls")
            if start is None or start.tzinfo is None:
                continue
            if type(calls) is not int or calls < 1:
                continue
            self._windows[slot] = (dt_util.as_utc(start), calls)

    @property
    def configured(self) -> frozenset[int] | None:
        """Return the schedules that were set up last time; None if unknown."""
        return self._configured

    @callback
    def async_set_configured(self, slots: Collection[int]) -> None:
        """Remember which schedules are set up now."""
        before = self._configured
        self._configured = frozenset(slots)
        # An entry that never had a schedule needs no file.
        if self._configured != before and (before or self._configured):
            self._async_save()

    def count(self, slot: int) -> int | None:
        """Return the calls in the last window with a call; None without any."""
        return self._windows[slot][1] if slot in self._windows else None

    def window_start(self, slot: int) -> datetime | None:
        """Return the start of the last window with a call."""
        return self._windows[slot][0] if slot in self._windows else None

    @callback
    def async_add(self, slot: int, start: datetime) -> int:
        """Count a call in the window and return its number; a new window gives 1."""
        calls = 1
        if slot in self._windows and self._windows[slot][0] == start:
            calls += self._windows[slot][1]
        self._windows[slot] = (start, calls)
        self._async_save()
        return calls

    @callback
    def async_forget(self, slots: Collection[int]) -> None:
        """Drop the counts of deleted schedules."""
        known = [slot for slot in slots if slot in self._windows]
        for slot in known:
            del self._windows[slot]
        if known:
            self._async_save()

    @property
    def transport_choice(self) -> TransportChoice | None:
        """Return the chosen mode of transport; None if there is no choice."""
        return self._transport

    @callback
    def async_set_transport_choice(self, choice: TransportChoice | None) -> None:
        """Remember the chosen mode of transport; None forgets it."""
        if choice != self._transport:
            self._transport = choice
            self._async_save()

    async def async_remove(self) -> None:
        """Delete the file of a removed entry."""
        await self._store.async_remove()

    @callback
    def _async_save(self) -> None:
        """Save soon, and in any case when Home Assistant stops."""
        self._store.async_delay_save(self._as_dict, SAVE_DELAY_SECONDS)

    @callback
    def _as_dict(self) -> dict[str, Any]:
        """Return the content of the file."""
        data: dict[str, Any] = {
            "configured": (
                None if self._configured is None else sorted(self._configured)
            ),
            "windows": {
                str(slot): {"start": start.isoformat(), "calls": calls}
                for slot, (start, calls) in self._windows.items()
            },
        }
        if self._transport is not None:
            data["transport"] = {
                "value": self._transport.value,
                "default": self._transport.default,
            }
        return data


@callback
def async_get_entry_store(hass: HomeAssistant, entry_id: str) -> EntryStore:
    """Return the store of an entry; it stays in memory across a reload."""
    stores = hass.data.setdefault(DATA_STORES, {})
    if entry_id not in stores:
        stores[entry_id] = EntryStore(hass, entry_id)
    return stores[entry_id]


async def async_remove_entry_store(hass: HomeAssistant, entry_id: str) -> None:
    """Delete everything stored for an entry, even if it was never loaded."""
    await async_get_entry_store(hass, entry_id).async_remove()
    del hass.data[DATA_STORES][entry_id]
