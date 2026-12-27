"""What one config entry has to remember across a reload and a restart.

If the number of calls in a running window got lost, a real alarm after the test calls
would count as a test. So it is stored, together with the schedules that were set up
at the last start (needed to notice a change, see the visibility of the entities).
The chosen mode of transport is kept here as well, because it has no time limit, and so
are the numbers of real alarms: in total and in the last day, month and year with one.
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Mapping
from datetime import date, datetime
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .const import (
    ALARM_PERIODS,
    DOMAIN,
    PERIOD_DAY,
    PERIOD_YEAR,
    SCHEDULE_SLOTS,
    TRANSPORTS,
)
from .models import TransportChoice

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY_SECONDS = 1

DATA_STORES: HassKey[dict[str, EntryStore]] = HassKey(f"{DOMAIN}_stores")


def period_start(period: str) -> date:
    """Return the first day of the current period in the time zone of Home Assistant."""
    today = dt_util.now().date()
    if period == PERIOD_DAY:
        return today
    if period == PERIOD_YEAR:
        return today.replace(month=1, day=1)
    return today.replace(day=1)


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
        self._alarms_total = 0
        # First day of the last period with an alarm, and the number of its alarms.
        self._alarm_periods: dict[str, tuple[date, int]] = {}

    async def async_load(self) -> None:
        """Read the file once; a broken one must never stop the alarms."""
        if self._loaded:
            return
        try:
            data = await self._store.async_load()
        except Exception as err:
            _LOGGER.warning(
                "Cannot read the stored data (%s), starting empty",
                type(err).__name__,
            )
            data = None
        self._loaded = True
        if isinstance(data, Mapping):
            self._parse(data)

    def _parse(self, data: Mapping[str, Any]) -> None:
        """Take over the valid parts of the file."""
        self._transport = _parse_transport(data.get("transport"))
        self._parse_alarms(data.get("alarms"))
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

    def _parse_alarms(self, data: Any) -> None:
        """Take over the valid numbers of alarms; older files have none."""
        if not isinstance(data, Mapping):
            return
        total = data.get("total")
        if type(total) is int and total > 0:
            self._alarms_total = total
        periods = data.get("periods")
        if not isinstance(periods, Mapping):
            return
        for period in ALARM_PERIODS:
            stored = periods.get(period)
            if not isinstance(stored, Mapping):
                continue
            start = dt_util.parse_date(str(stored.get("start")))
            count = stored.get("count")
            if start is not None and type(count) is int and count > 0:
                self._alarm_periods[period] = (start, count)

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

    @property
    def alarms_total(self) -> int:
        """Return the number of all real alarms."""
        return self._alarms_total

    def alarms_in(self, period: str) -> int:
        """Return the number of real alarms in the current day, month or year."""
        start, count = self._alarm_periods.get(period, (None, 0))
        return count if start == period_start(period) else 0

    @callback
    def async_count_alarm(self) -> None:
        """Count a real alarm in total and in every current period."""
        self._alarms_total += 1
        for period in ALARM_PERIODS:
            self._alarm_periods[period] = (
                period_start(period),
                self.alarms_in(period) + 1,
            )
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
        if self._alarms_total:
            data["alarms"] = {
                "total": self._alarms_total,
                "periods": {
                    period: {"start": start.isoformat(), "count": count}
                    for period, (start, count) in self._alarm_periods.items()
                },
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
