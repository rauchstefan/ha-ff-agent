"""Coordinator of the personal calendar (ADR 0004).

It exists only with a configured calendar. Its failures never reach the setup of the
entry, the alarm or the replies.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .calendar_feed import (
    CalendarAccess,
    CalendarAuthError,
    CalendarClient,
    CalendarError,
    CalendarFeed,
    CalendarHttpError,
)
from .const import CALENDAR_IDLE_INTERVAL

if TYPE_CHECKING:
    from .models import FFAgentConfigEntry

_LOGGER = logging.getLogger(__name__)


class CalendarCoordinator(DataUpdateCoordinator[CalendarFeed]):
    """Retrieves the calendar regularly; ``data`` is None before the first success."""

    def __init__(
        self, hass: HomeAssistant, entry: FFAgentConfigEntry, access: CalendarAccess
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            # Shows up in the log, so it is never the title (the name of a person).
            name="FF Agent calendar",
            update_interval=CALENDAR_IDLE_INTERVAL,
        )
        self._client = CalendarClient(hass, access)
        self.last_success: datetime | None = None
        # HTTP status or type of the error of the last retrieval, None if it worked.
        self.last_error: int | str | None = None
        self.auth_failed = False

    async def _async_update_data(self) -> CalendarFeed:
        """Retrieve the calendar.

        No other exception may leave this method: the base class logs the text of an
        aiohttp error, and that contains the address.
        """
        failure: Exception
        try:
            feed = await self._client.async_fetch()
        except CalendarAuthError as err:
            self.auth_failed = True
            self.last_error = err.reason
            # Starts the reauthentication; the retrieval rests until then.
            failure = ConfigEntryAuthFailed(str(err))
        except CalendarHttpError as err:
            self.last_error = err.reason
            failure = UpdateFailed(str(err), retry_after=err.retry_after)
        except CalendarError as err:
            self.last_error = err.reason
            failure = UpdateFailed(str(err.reason))
        except Exception as err:
            self.last_error = type(err).__name__
            failure = UpdateFailed(type(err).__name__)
        else:
            self.auth_failed = False
            self.last_error = None
            self.last_success = dt_util.utcnow()
            return feed
        # Outside of the except blocks, so that no traceback contains the original.
        raise failure

    def as_diagnostics(self) -> dict[str, Any]:
        """Return the state without an address and without times of the calendar."""
        interval = self.update_interval
        feed: CalendarFeed | None = self.data
        return {
            "last_success": (
                self.last_success.isoformat() if self.last_success else None
            ),
            "last_error": self.last_error,
            "auth_failed": self.auth_failed,
            "update_interval_minutes": (
                int(interval.total_seconds() // 60) if interval else None
            ),
            "events_total": feed.events_total if feed else None,
            "missions": len(feed.missions) if feed else None,
            "skipped": feed.skipped if feed else None,
        }
