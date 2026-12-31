# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reply client of the FF Agent integration: accept or decline a mission.

A reply is a GET request to the personal reply URL of the person. The ID in that URL is
the only credential, so it is a secret. Therefore nothing here may log or raise
anything that contains the URL, the ID or the query:

- aiohttp exceptions contain the URL. Only the name of their class is kept, and the
  errors raised from here are raised without the original exception (``from None``),
  so no traceback can show it either.
- Only the beginning of the response body is read, searched for one sentence ("no
  matching mission active") and forgotten; it is never logged. Any other answer is a
  success if the HTTP status is 2xx; FF Agent may answer 200 even if it did not record
  the reply (assumption A7).

The check of the reply URL (async_check_reply_url) sends a real rejection if a mission
is open, so only the config flow calls it, and only after the user has chosen it.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from http import HTTPStatus
from typing import Any

import aiohttp
from homeassistant.const import (
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    EVENT_HOMEASSISTANT_CLOSE,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey
from yarl import URL

from .const import (
    CONF_LOCATION_ENTITY,
    CONF_LOCATION_LATITUDE,
    CONF_LOCATION_LONGITUDE,
    CONF_LOCATION_SOURCE,
    DEFAULT_TRANSPORT,
    DOMAIN,
    LEGACY_TRANSPORTS,
    LOCATION_SOURCE_ENTITY,
    LOCATION_SOURCE_HOME,
    LOCATION_SOURCE_MANUAL,
    LOCATION_SOURCE_NONE,
    LOCATION_SOURCES,
    MAX_CONTENT_TYPE_CHARS,
    REPLY_CHECK_MAX_REDIRECTS,
    REPLY_MAX_BYTES,
    REPLY_NO_MISSION_TEXT,
    REPLY_PATH,
    REPLY_REPEAT_GUARD_SECONDS,
    REPLY_TIMEOUT_SECONDS,
    SIGNAL_REPLY,
    TRANSPORT_API_VALUES,
    TRANSPORTS,
)
from .models import CountedAlarm, FFAgentConfigEntry, ReplyAction, ReplyResult
from .reply_url import ReplyTarget, is_ff_agent_url

_LOGGER = logging.getLogger(__name__)

_DATA_SESSION: HassKey[aiohttp.ClientSession] = HassKey(f"{DOMAIN}_reply_session")

ZERO = timedelta(0)
REPEAT_GUARD = timedelta(seconds=REPLY_REPEAT_GUARD_SECONDS)

type Location = tuple[float, float]  # latitude, longitude


class ReplyError(Exception):
    """A reply could not be delivered. The text never contains the URL."""


class ReplyConnectionError(ReplyError):
    """There was no response: timeout, no connection, or another client error."""

    def __init__(self, error_type: str) -> None:
        """Keep only the class name of the underlying error."""
        super().__init__(f"No response from FF Agent ({error_type})")
        self.error_type = error_type


class ReplyHttpError(ReplyError):
    """FF Agent answered with a status outside of 2xx."""

    def __init__(self, status: int) -> None:
        """Keep the HTTP status."""
        super().__init__(f"FF Agent answered with HTTP status {status}")
        self.status = status


class ReplyNoMissionError(ReplyError):
    """FF Agent answered that no mission is open, so it recorded nothing."""


class ReplyBlockedError(ReplyError):
    """A simulated alarm is running, so the reply was not sent."""


class ReplyCheckError(ReplyError):
    """The check got an answer, but not the one of a call without an open mission."""

    def __init__(self, status: int) -> None:
        """Keep the HTTP status, never the text of the answer."""
        super().__init__(f"Unexpected answer from FF Agent (HTTP status {status})")
        self.status = status


def _reply_url(host: str, reply_id: str, action: ReplyAction) -> str:
    """Return the URL of a reply. It is a secret and must never be logged."""
    return f"https://{host}" + REPLY_PATH.format(reply_id=reply_id, action=action.value)


class ReplyClient:
    """Sends the replies of one config entry (one person).

    One request at a time: the lock makes a double click wait for the first request,
    and the repeat guard then skips the second one if the first one succeeded. A new
    alarm before the second click ends the guard, one while it waits does not.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        host: str,
        reply_id: str,
        is_blocked: Callable[[], bool] = lambda: False,
        current_alarm: Callable[[], CountedAlarm | None] = lambda: None,
        on_replied: (
            Callable[[CountedAlarm | None, ReplyAction, datetime], None] | None
        ) = None,
        alarm_number: Callable[[], int] = lambda: 0,
    ) -> None:
        """Initialize the client with the checked host and the reply ID.

        is_blocked says whether nothing may be sent right now (simulated alarm).
        current_alarm returns the active alarm. on_replied gets the one that was active
        when a successful reply was sent (None without one) and the time of sending; it
        must not raise. alarm_number returns a number that changes with every new alarm,
        which ends the repeat guard.
        """
        self._hass = hass
        self._is_blocked = is_blocked
        self._current_alarm = current_alarm
        self._on_replied = on_replied
        self._alarm_number = alarm_number
        self._signal = SIGNAL_REPLY.format(entry_id=entry_id)
        self._host = host
        self._reply_id = reply_id
        self._lock = asyncio.Lock()
        # Set only while the last request was a success: after accept, reject, accept
        # the third reply is not a repetition, because FF Agent holds the rejection by
        # then, or may hold it if that request failed.
        # The transport counts as well, so that a corrected one is sent.
        # The alarm number is the one at the time of sending: a success that arrives
        # after the next alarm must not protect against the reply to that alarm.
        self._last_success: tuple[ReplyAction, str | None, int, datetime] | None = None

        self.last_result: ReplyResult | None = None
        # Counters for the diagnostics. Only real requests count as attempts.
        self.attempts_total = 0
        self.succeeded_total = 0
        self.failed_total = 0
        self.no_mission_total = 0
        self.skipped_total = 0

    def _url(self, action: ReplyAction) -> str:
        """Return the URL of a reply. It is a secret and must never be logged."""
        return _reply_url(self._host, self._reply_id, action)

    async def async_send(
        self,
        action: ReplyAction,
        *,
        transport: str | None = None,
        location: Location | None = None,
    ) -> ReplyResult:
        """Send a reply and return the result.

        The transport and the location are only sent with an acceptance. The same
        reply right after the last successful one is skipped without a request; a
        different reply in between (accept, reject, accept) makes it a new reply, even
        if that one failed. An acceptance with another transport is a different reply,
        one with only another location is not. A reply that was requested after a
        new alarm is always sent; an alarm that arrives while a reply waits for its turn
        does not turn a double click into a reply to that alarm.

        Raises ReplyConnectionError if there was no response, ReplyNoMissionError if
        FF Agent answered that no mission is open (whatever the status is) and
        ReplyHttpError if the status is not 2xx. The result is stored in all these
        cases, and none of them keeps the next reply from being sent. Raises
        ReplyBlockedError without a request, a result or a counter if sending is
        blocked when it is this reply's turn.
        """
        if action is ReplyAction.REJECT:
            transport = location = None

        # Before the lock: a reply refers to the alarms that were there when it was
        # requested, not to one that arrives while it waits.
        requested_number = self._alarm_number()

        async with self._lock:
            # A simulated alarm may have started while this reply waited for the lock.
            # There must be no await between this check and the request.
            if self._is_blocked():
                raise ReplyBlockedError

            started = dt_util.utcnow()
            last = self._last_success
            # A repetition is the same action and transport as the last success, within
            # the window and requested without a new alarm since that one was sent.
            # A negative difference means the clock jumped back: not a repetition.
            if (
                last is not None
                and last[:2] == (action, transport)
                and requested_number <= last[2]
                and ZERO <= started - last[3] < REPEAT_GUARD
            ):
                self.skipped_total += 1
                _LOGGER.debug("Reply %s skipped: it was just sent", action.value)
                return ReplyResult(action, started, success=True, skipped=True)

            params: dict[str, str] = {}
            if transport is not None:
                params["transport"] = transport
            if location is not None:
                params["lat"] = f"{location[0]:.6f}"
                params["lng"] = f"{location[1]:.6f}"

            # From here on it is unknown what FF Agent holds: a request without a
            # response may have been processed. _record sets it again after a success,
            # so a failed or cancelled request leaves nothing to repeat.
            self._last_success = None
            # The answer may arrive after the end of the alarm or after the next one.
            alarm = self._current_alarm()
            alarm_number = self._alarm_number()

            _LOGGER.debug("Sending reply %s", action.value)
            status: int | None = None
            content_type: str | None = None
            error_type: str | None = None
            no_mission = False
            try:
                session = async_get_reply_session(self._hass)
                async with session.get(
                    self._url(action),
                    params=params,
                    timeout=aiohttp.ClientTimeout(total=REPLY_TIMEOUT_SECONDS),
                    # To be checked after the first real test (A6): whether FF Agent
                    # redirects at all, and to which host (TODO 261017-reply-redirects).
                    allow_redirects=True,
                ) as response:
                    status = response.status
                    content_type = response.content_type
                    no_mission = await _async_says_no_mission(response)
            except (TimeoutError, aiohttp.ClientError) as err:
                error_type = _error_type(err)

            success = (
                error_type is None
                and not no_mission
                and status is not None
                and HTTPStatus.OK <= status < HTTPStatus.MULTIPLE_CHOICES
            )
            media = content_type[:MAX_CONTENT_TYPE_CHARS] if content_type else None
            result = ReplyResult(
                action,
                dt_util.utcnow(),
                success=success,
                status=status,
                content_type=media,
                error_type=error_type,
                no_mission=no_mission,
            )
            if success and self._on_replied is not None:
                self._on_replied(alarm, action, started)
            self._record(result, transport, alarm_number)

            # Raised outside of the except block above and without a cause, so that
            # neither a traceback nor a log record can contain the URL.
            if error_type is not None:
                _LOGGER.warning("Reply %s: %s", action.value, error_type)
                raise ReplyConnectionError(error_type) from None
            if no_mission:
                _LOGGER.warning("Reply %s: no open mission", action.value)
                raise ReplyNoMissionError from None
            if not success:
                _LOGGER.warning("Reply %s: HTTP status %s", action.value, status)
                raise ReplyHttpError(status or 0) from None
            _LOGGER.debug("Reply %s sent: HTTP status %s", action.value, status)
            return result

    def _record(
        self, result: ReplyResult, transport: str | None, alarm_number: int
    ) -> None:
        """Count the result, remember it and tell the entities."""
        self.attempts_total += 1
        if result.success:
            self.succeeded_total += 1
            self._last_success = (
                result.action,
                transport,
                alarm_number,
                result.at,
            )
        elif result.no_mission:
            self.no_mission_total += 1
        else:
            self.failed_total += 1
        self.last_result = result
        async_dispatcher_send(self._hass, self._signal, result)


async def async_check_reply_url(hass: HomeAssistant, target: ReplyTarget) -> None:
    """Call the rejection URL once and check that FF Agent knows no open mission.

    With an open mission this is a REAL rejection. Never call it without an explicit
    choice of the user. It is no reply for Home Assistant: no result, no counter, no
    signal and no repeat guard, and it is never repeated.

    The check passes only with the known sentence in the answer, whatever the HTTP
    status is. Raises ReplyCheckError for any other answer and ReplyConnectionError if
    there was none or it broke off before the sentence.
    """
    error_type: str | None = None
    status = 0
    no_mission = False
    try:
        async with asyncio.timeout(REPLY_TIMEOUT_SECONDS):
            status, no_mission = await _async_request_check(hass, target)
    except (TimeoutError, aiohttp.ClientError, OSError, ValueError) as err:
        error_type = _error_type(err)

    # Raised outside of the except block, so that no traceback contains the URL.
    if error_type is not None:
        _LOGGER.debug("Check of the reply URL: %s", error_type)
        raise ReplyConnectionError(error_type)
    if not no_mission:
        _LOGGER.debug("Check of the reply URL failed: HTTP status %s", status)
        raise ReplyCheckError(status)
    _LOGGER.debug("Check of the reply URL passed")


class _BrokenConnectionError(aiohttp.ClientConnectionError):
    """A broken connection that aiohttp must not answer with a second request."""

    def __init__(self, error_type: str) -> None:
        """Keep the class name of the original error."""
        super().__init__(error_type)
        self.error_type = error_type


def _error_type(err: Exception) -> str:
    """Return the class name of an error. Its text contains the URL: never use it."""
    if isinstance(err, _BrokenConnectionError):
        return err.error_type
    return type(err).__name__


@callback
def async_get_reply_session(hass: HomeAssistant) -> aiohttp.ClientSession:
    """Return the session of all replies, which sends every request at most once.

    It is an own session, because a middleware of a single request would replace the
    one with which Home Assistant blocks redirects to itself. It lives as long as Home
    Assistant: a reply may still be under way while its entry is unloaded.
    """
    if (session := hass.data.get(_DATA_SESSION)) is not None:
        return session
    session = async_create_clientsession(
        hass, auto_cleanup=False, middlewares=(_async_no_second_attempt,)
    )
    hass.data[_DATA_SESSION] = session

    @callback
    def _detach(_event: Event) -> None:
        session.detach()

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_CLOSE, _detach)
    return session


async def _async_find_no_mission(response: aiohttp.ClientResponse) -> bool:
    """Return whether the beginning of the answer says that no mission is open.

    Every part is searched as soon as it arrives, so a connection that hangs or breaks
    after the sentence does not matter. One that does so before raises its error.
    """
    body = bytearray()
    async for chunk in response.content.iter_chunked(REPLY_MAX_BYTES):
        body += chunk[: REPLY_MAX_BYTES - len(body)]
        text = " ".join(body.decode("utf-8", errors="replace").split())
        if REPLY_NO_MISSION_TEXT.casefold() in text.casefold():
            return True
        if len(body) >= REPLY_MAX_BYTES:
            break
    return False


async def _async_says_no_mission(response: aiohttp.ClientResponse) -> bool:
    """Return whether the answer to a reply says that no mission is open.

    If the text breaks off before that, the HTTP status decides alone.
    """
    try:
        return await _async_find_no_mission(response)
    except (TimeoutError, aiohttp.ClientError) as err:
        _LOGGER.debug("The answer could not be read: %s", _error_type(err))
        return False


async def _async_no_second_attempt(
    request: aiohttp.ClientRequest, handler: aiohttp.ClientHandlerType
) -> aiohttp.ClientResponse:
    """Client middleware that keeps aiohttp from repeating a request.

    aiohttp sends a GET again on its own if the connection breaks before the answer.
    The first one may have arrived, so the repetition could be a second reply.
    aiohttp only repeats after the two errors caught here.
    """
    try:
        return await handler(request)
    except aiohttp.ClientConnectorError:
        # No connection at all; aiohttp does not repeat this one.
        raise
    except (aiohttp.ClientOSError, aiohttp.ServerDisconnectedError) as err:
        error_type = type(err).__name__
    raise _BrokenConnectionError(error_type)


def _may_follow(url: URL, visited: set[URL]) -> bool:
    """Return whether the check may follow a redirect to this URL.

    Another host must not get the reply ID. An address that was already called would be
    a second rejection, and an accept URL would be an acceptance.
    """
    return (
        len(visited) <= REPLY_CHECK_MAX_REDIRECTS
        and is_ff_agent_url(url)
        and _without_query(url) not in visited
        and not url.path.rstrip("/").casefold().endswith(f"/{ReplyAction.ACCEPT.value}")
    )


def _without_query(url: URL) -> URL:
    return url.with_query(None).with_fragment(None)


async def _async_request_check(
    hass: HomeAssistant, target: ReplyTarget
) -> tuple[int, bool]:
    """Return the status and whether the answer says that no mission is open.

    Follows redirects within FF Agent. A redirect that must not be followed is the
    final answer.
    """
    session = async_get_reply_session(hass)
    url = URL(_reply_url(target.host, target.reply_id, ReplyAction.REJECT))
    visited: set[URL] = set()
    while True:
        visited.add(_without_query(url))
        async with session.get(url, allow_redirects=False) as response:
            location = response.headers.get("Location")
            if 300 <= response.status < 400 and location:
                url = url.join(URL(location))
                if not _may_follow(url, visited):
                    return response.status, False
                continue
            return response.status, await _async_find_no_mission(response)


def resolve_location(hass: HomeAssistant, entity_id: str) -> Location | None:
    """Return the coordinates of an entity (person, device tracker) or None.

    The log never contains the entity or the coordinates: where a person is, is
    private.
    """
    state = hass.states.get(entity_id)
    if state is None:
        _LOGGER.debug("Location entity not found, replying without location")
        return None
    try:
        latitude = float(state.attributes[ATTR_LATITUDE])
        longitude = float(state.attributes[ATTR_LONGITUDE])
    except KeyError, TypeError, ValueError:
        _LOGGER.debug("Location entity has no coordinates, replying without them")
        return None
    # NaN and infinity fail these comparisons as well.
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        _LOGGER.debug("Location entity has invalid coordinates, not using them")
        return None
    return latitude, longitude


def valid_latitude(value: object) -> bool:
    """Return whether the value is a latitude (NaN and infinity are not)."""
    try:
        return -90 <= float(value) <= 90
    except TypeError, ValueError, OverflowError:
        return False


def valid_longitude(value: object) -> bool:
    """Return whether the value is a longitude (NaN and infinity are not)."""
    try:
        return -180 <= float(value) <= 180
    except TypeError, ValueError, OverflowError:
        return False


def home_position(hass: HomeAssistant) -> Location | None:
    """Return the home position of Home Assistant or None if it is not set.

    Home Assistant starts with 0, 0 until the user sets the position.
    """
    latitude = hass.config.latitude
    longitude = hass.config.longitude
    usable = valid_latitude(latitude) and valid_longitude(longitude)
    if not usable or (latitude, longitude) == (0, 0):
        return None
    return float(latitude), float(longitude)


def resolve_home_location(hass: HomeAssistant) -> Location | None:
    """Return the home position for an acceptance or None (send no location).

    Read from the core configuration every time, so a change of the home position
    applies to the next acceptance. The log never contains the coordinates.
    """
    location = home_position(hass)
    if location is None:
        _LOGGER.debug("Home position is not set, replying without location")
    return location


def resolve_manual_location(options: Mapping[str, Any]) -> Location | None:
    """Return the coordinates stored in the options or None if they are unusable.

    The log never contains the coordinates.
    """
    latitude = options.get(CONF_LOCATION_LATITUDE)
    longitude = options.get(CONF_LOCATION_LONGITUDE)
    if not (valid_latitude(latitude) and valid_longitude(longitude)):
        _LOGGER.debug("Manual location is missing or invalid, replying without it")
        return None
    return float(latitude), float(longitude)


def configured_location_source(options: Mapping[str, Any]) -> str:
    """Return the location source of the options.

    Options from before the source existed have none: a location entity means the
    source "entity", otherwise there is no location. Unknown values are treated the
    same way.
    """
    value = options.get(CONF_LOCATION_SOURCE)
    if isinstance(value, str) and value in LOCATION_SOURCES:
        return value
    if options.get(CONF_LOCATION_ENTITY):
        return LOCATION_SOURCE_ENTITY
    return LOCATION_SOURCE_NONE


def resolve_configured_location(
    hass: HomeAssistant, options: Mapping[str, Any]
) -> Location | None:
    """Return the location of the configured source or None (send no location)."""
    source = configured_location_source(options)
    if source == LOCATION_SOURCE_HOME:
        return resolve_home_location(hass)
    if source == LOCATION_SOURCE_MANUAL:
        return resolve_manual_location(options)
    if source == LOCATION_SOURCE_ENTITY:
        if entity_id := options.get(CONF_LOCATION_ENTITY):
            return resolve_location(hass, entity_id)
        _LOGGER.debug("No location entity chosen, replying without location")
    return None


def _simulated_alarm_error() -> ServiceValidationError:
    """Return the translated refusal of a reply during a simulated alarm."""
    return ServiceValidationError(
        translation_domain=DOMAIN, translation_key="simulated_alarm_active"
    )


def configured_transport(value: object) -> str:
    """Return the transport of the option; unknown values give the default."""
    if isinstance(value, str):
        if value in TRANSPORT_API_VALUES:
            return value
        if value in LEGACY_TRANSPORTS:
            return LEGACY_TRANSPORTS[value]
    return DEFAULT_TRANSPORT


async def async_send_reply(
    hass: HomeAssistant,
    entry: FFAgentConfigEntry,
    action: ReplyAction,
    transport: str | None = None,
    location: Location | None = None,
) -> ReplyResult:
    """Send a reply for an entry; the common path of the buttons and the actions.

    A missing transport is the one chosen with the select entity (transport.py), a
    missing location comes from the source ``location_source`` of the options (none,
    home position, manual coordinates or a location entity). Without a usable
    location none is sent. Explicit values win. A refusal contains no address and is
    translated.

    While a simulated alarm is running nothing is sent at all.
    """
    if entry.runtime_data.alarm.simulated:
        # Before any request: a test must never reach FF Agent. The client checks
        # again once the reply has its turn.
        raise _simulated_alarm_error()

    api_transport: str | None = None
    if action is ReplyAction.ACCEPT:
        if transport is None:
            transport = entry.runtime_data.transport.current
        elif transport not in TRANSPORTS:
            # Only the values named by FF Agent are sent (A9).
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_transport",
                translation_placeholders={"transport": transport},
            )
        api_transport = TRANSPORT_API_VALUES[transport]
        if location is None:
            location = resolve_configured_location(hass, entry.options)
    else:
        location = None

    try:
        return await entry.runtime_data.reply.async_send(
            action, transport=api_transport, location=location
        )
    except ReplyBlockedError:
        raise _simulated_alarm_error() from None
    except ReplyConnectionError:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="reply_connection_error"
        ) from None
    except ReplyNoMissionError:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="reply_no_mission"
        ) from None
    except ReplyHttpError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="reply_http_error",
            translation_placeholders={"status": str(err.status)},
        ) from None
