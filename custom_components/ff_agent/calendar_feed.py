# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only client and parser for the personal iCal calendar (ADR 0004).

The address, the credentials and the content of the calendar are private. The parser
only returns the start times of the missions: of the title it looks at nothing but the
abbreviation in front of the first colon, and it never reads place, description or
UID. Nothing in this module logs, and no exception contains an address or content.

Not named calendar.py: that would be the name of a Home Assistant platform.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Any
from urllib.parse import unquote

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

from .const import (
    CALENDAR_MATCH_AFTER,
    CALENDAR_MAX_BYTES,
    CALENDAR_MAX_RETRY_AFTER_SECONDS,
    CALENDAR_MIN_RETRY_AFTER_SECONDS,
    CALENDAR_MISSION_PREFIX,
    CALENDAR_TIMEOUT_SECONDS,
    CONF_CALENDAR_PASSWORD,
    CONF_CALENDAR_URL,
    CONF_CALENDAR_USERNAME,
)
from .reply_url import is_ff_agent_url

_PATH_START = ("/", "app2", "ical")
_CHUNK_BYTES = 65536
# The calendar does not exist (anymore) or the credentials are wrong (ADR 0004, 7.).
_AUTH_STATUSES = (
    HTTPStatus.UNAUTHORIZED,
    HTTPStatus.FORBIDDEN,
    HTTPStatus.NOT_FOUND,
)

_LINE_BREAK = re.compile(r"\r?\n")
_FOLDING = re.compile(r"\r?\n[ \t]")
# Only the properties that are needed; all others never match. A parameter value in
# quotes may contain a colon.
_PROPERTY = re.compile(
    r'(BEGIN|END|SUMMARY|DTSTART)(?:;(?:"[^"]*"|[^":])*)?:(.*)',
    re.IGNORECASE | re.DOTALL,
)
_UTC_TIME = re.compile(r"[0-9]{8}T[0-9]{6}Z")


class InvalidCalendarUrl(ValueError):
    """The input is not the address of a personal calendar."""


class MissingCalendarCredentials(ValueError):
    """The address contains no user name or no password that can be used."""


class CalendarError(Exception):
    """Base class of all failures of a retrieval."""

    @property
    def reason(self) -> int | str:
        """Return the HTTP status or the type of the error, nothing private."""
        return type(self).__name__


class CalendarAuthError(CalendarError):
    """The calendar refused the credentials or does not know the address."""

    def __init__(self, status: int) -> None:
        """Keep the HTTP status."""
        super().__init__(f"HTTP status {status}")
        self.status = status

    @property
    def reason(self) -> int | str:
        """Return the HTTP status."""
        return self.status


class CalendarHttpError(CalendarError):
    """The calendar answered with an unexpected HTTP status."""

    def __init__(self, status: int, retry_after: int | None = None) -> None:
        """Keep the HTTP status and the requested pause in seconds."""
        super().__init__(f"HTTP status {status}")
        self.status = status
        self.retry_after = retry_after

    @property
    def reason(self) -> int | str:
        """Return the HTTP status."""
        return self.status


class CalendarConnectionError(CalendarError):
    """There was no complete answer."""

    def __init__(self, error_type: str) -> None:
        """Keep the class name of the error; its text may contain the address."""
        super().__init__(error_type)
        self.error_type = error_type

    @property
    def reason(self) -> int | str:
        """Return the class name of the error."""
        return self.error_type


class CalendarFormatError(CalendarError):
    """The answer is not a complete calendar."""


@dataclass(frozen=True, slots=True)
class CalendarAccess:
    """Address and credentials of a calendar; all of them are secrets."""

    url: str = field(repr=False)
    username: str = field(repr=False)
    password: str = field(repr=False)

    def as_entry_data(self) -> dict[str, str]:
        """Return the values as they are stored in the config entry."""
        return {
            CONF_CALENDAR_URL: self.url,
            CONF_CALENDAR_USERNAME: self.username,
            CONF_CALENDAR_PASSWORD: self.password,
        }


@dataclass(frozen=True, slots=True)
class CalendarFeed:
    """What is kept of a calendar: start times and numbers."""

    missions: tuple[datetime, ...]  # UTC, sorted, duplicates are kept
    events_total: int  # all entries, also trainings and shifts
    skipped: int  # missions without a usable start time
    requested_at: datetime | None = None  # when the retrieval began

    def last_mission(self, now: datetime) -> datetime | None:
        """Return the start of the latest mission that has begun.

        An entry in the future is a plan or a mistake, not an accepted mission. A few
        minutes are allowed, because the clocks may differ.
        """
        latest = now + CALENDAR_MATCH_AFTER
        return max((start for start in self.missions if start <= latest), default=None)


def calendar_access(data: Mapping[str, Any]) -> CalendarAccess | None:
    """Return the access stored in the entry data or None without a calendar."""
    url = data.get(CONF_CALENDAR_URL)
    username = data.get(CONF_CALENDAR_USERNAME)
    password = data.get(CONF_CALENDAR_PASSWORD)
    if not (url and username and password):
        return None
    return CalendarAccess(url, username, password)


def parse_calendar_input(url: str) -> CalendarAccess:
    """Split the address of the integrated authentication (``?user=..&pw=..``).

    The returned address has no query, so the credentials are only sent as basic
    authentication. They are split here and not by a URL parser: a password with an
    unencoded "&", "#" or "+" would be cut off or changed.
    """
    address, _, query = url.strip().partition("?")
    try:
        parsed = URL(address)
    except ValueError:
        raise InvalidCalendarUrl from None
    parts = parsed.raw_parts
    if (
        "#" in address  # a "?" behind it does not start a query
        or not is_ff_agent_url(parsed)
        or len(parts) != len(_PATH_START) + 1
        or parts[: len(_PATH_START)] != _PATH_START
        or not parts[-1]
    ):
        raise InvalidCalendarUrl

    user_part, _, password_part = query.partition("&pw=")
    if not user_part.startswith("user="):
        raise MissingCalendarCredentials
    # Only percent-encoding, and only once; a "+" stays a "+".
    username = unquote(user_part.removeprefix("user="))
    password = unquote(password_part)
    # Basic authentication separates both with a colon.
    if not username or not password or ":" in username:
        raise MissingCalendarCredentials
    return CalendarAccess(f"https://{parsed.host}{parsed.raw_path}", username, password)


def parse_feed(text: str) -> CalendarFeed:
    """Return the start times of the missions in an iCal text.

    An incomplete text raises CalendarFormatError, so that a cut-off answer never
    looks like a mission that has disappeared.
    """
    text = text.removeprefix("\ufeff").strip()
    lines = [
        line.rstrip() for line in _LINE_BREAK.split(_FOLDING.sub("", text)) if line
    ]
    if (
        not lines
        or lines[0].upper() != "BEGIN:VCALENDAR"
        or lines[-1].upper() != "END:VCALENDAR"
    ):
        raise CalendarFormatError

    missions: list[datetime] = []
    events_total = 0
    skipped = 0
    components: list[str] = []
    is_mission = False
    start: datetime | None = None
    for line in lines:
        if (match := _PROPERTY.fullmatch(line)) is None:
            continue
        name = match[1].upper()
        if name == "BEGIN":
            components.append(match[2].strip().upper())
            if components == ["VCALENDAR", "VEVENT"]:
                events_total += 1
                is_mission = False
                start = None
        elif name == "END":
            if not components or components[-1] != match[2].strip().upper():
                raise CalendarFormatError
            if components == ["VCALENDAR", "VEVENT"] and is_mission:
                if start is None:
                    skipped += 1
                else:
                    missions.append(start)
            components.pop()
        elif components != ["VCALENDAR", "VEVENT"]:
            continue  # e.g. the title of an alarm inside of the event
        elif name == "SUMMARY":
            is_mission = _is_mission(match[2])
        else:
            start = _parse_utc(match[2].strip())
    if components:
        raise CalendarFormatError
    return CalendarFeed(tuple(sorted(missions)), events_total, skipped)


def _is_mission(summary: str) -> bool:
    """Return whether the abbreviation in front of the first colon is a mission."""
    prefix, colon, _ = summary.partition(":")
    return bool(colon) and prefix.strip() == CALENDAR_MISSION_PREFIX


def _parse_utc(value: str) -> datetime | None:
    """Return a time like 20261014T170000Z; other formats give None."""
    if _UTC_TIME.fullmatch(value) is None:
        return None
    try:
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    except ValueError:
        return None


def _parse_retry_after(value: str | None) -> int | None:
    """Return the requested pause within the limits; dates are ignored."""
    if value is None or re.fullmatch(r"[0-9]{1,18}", value.strip()) is None:
        return None
    return min(
        max(int(value), CALENDAR_MIN_RETRY_AFTER_SECONDS),
        CALENDAR_MAX_RETRY_AFTER_SECONDS,
    )


class CalendarClient:
    """Retrieves the calendar with basic authentication; it never writes."""

    def __init__(self, hass: HomeAssistant, access: CalendarAccess) -> None:
        """Initialize the client."""
        self._hass = hass
        self._access = access

    async def async_fetch(self) -> CalendarFeed:
        """Retrieve and parse the calendar; every failure is a CalendarError."""
        error_type: str | None = None
        body = b""
        try:
            body = await self._async_read()
        except (TimeoutError, aiohttp.ClientError, OSError, ValueError) as err:
            # The text of the error may contain the address: keep the type only.
            error_type = type(err).__name__
        # Raised outside of the except block, so that no traceback has the original.
        if error_type is not None:
            raise CalendarConnectionError(error_type)
        # A large calendar must not hold up an alarm.
        return await self._hass.async_add_executor_job(
            parse_feed, body.decode("utf-8", errors="replace")
        )

    async def _async_read(self) -> bytes:
        """Return the body of the answer."""
        access = self._access
        # Built here: aiohttp.BasicAuth is deprecated, and its successor does not exist
        # in the aiohttp of the oldest supported Home Assistant.
        credentials = f"{access.username}:{access.password}".encode()
        token = base64.b64encode(credentials).decode("ascii")
        async with async_get_clientsession(self._hass).get(
            URL(access.url, encoded=True),
            headers={"Authorization": f"Basic {token}"},
            timeout=aiohttp.ClientTimeout(total=CALENDAR_TIMEOUT_SECONDS),
            # The credentials must never leave the checked host.
            allow_redirects=False,
        ) as response:
            if response.status in _AUTH_STATUSES:
                raise CalendarAuthError(response.status)
            if response.status != HTTPStatus.OK:
                raise CalendarHttpError(
                    response.status,
                    _parse_retry_after(response.headers.get("Retry-After")),
                )
            body = bytearray()
            async for chunk in response.content.iter_chunked(_CHUNK_BYTES):
                body += chunk
                if len(body) > CALENDAR_MAX_BYTES:
                    raise CalendarFormatError
            return bytes(body)
