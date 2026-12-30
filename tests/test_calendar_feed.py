"""Tests for the address, the parser and the retrieval of the personal calendar."""

from __future__ import annotations

import base64
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import aiohttp
import pytest
from homeassistant.core import HomeAssistant

from custom_components.ff_agent.calendar_feed import (
    CalendarAccess,
    CalendarAuthError,
    CalendarClient,
    CalendarConnectionError,
    CalendarFormatError,
    CalendarHttpError,
    InvalidCalendarUrl,
    MissingCalendarCredentials,
    calendar_access,
    parse_calendar_input,
    parse_feed,
)
from custom_components.ff_agent.const import CALENDAR_MAX_BYTES

from .common import make_feed, mission
from .const import (
    CALENDAR_DATA,
    CALENDAR_ID,
    CALENDAR_PASSWORD,
    CALENDAR_QUERY,
    CALENDAR_URL,
    CALENDAR_USERNAME,
)

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

ACCESS = CalendarAccess(CALENDAR_URL, CALENDAR_USERNAME, CALENDAR_PASSWORD)
START = datetime(2026, 10, 14, 17, 0, tzinfo=UTC)
LATER = datetime(2026, 10, 15, 3, 30, tzinfo=UTC)

# --- Parser -----------------------


@pytest.mark.parametrize("line_break", ["\r\n", "\n"])
def test_only_missions_count(line_break: str) -> None:
    """The abbreviation decides; the times are sorted and duplicates stay."""
    text = make_feed(
        mission("20261015T033000Z"),
        mission("20261014T170000Z"),
        mission("20261014T170000Z"),
        *(
            f"DTSTART:20261001T170000Z\r\nSUMMARY:{summary}"
            for summary in ("Ü: Training", "S: Shift", "N: News", "EX: Other", "E")
        ),
        "DTSTART:20261001T170000Z",
    )
    feed = parse_feed(text.replace("\r\n", line_break))

    assert feed.missions == (START, START, LATER)
    assert (feed.events_total, feed.skipped) == (9, 0)


@pytest.mark.parametrize(
    "event",
    [
        "DTSTART:20261014T170000Z\r\nSUM\r\n MARY:E\r\n : Invented\r\n  keyword",
        "DTSTART:2026101\r\n\t4T170000Z\r\nSUMMARY:E: Invented",
        "dtstart;VALUE=DATE-TIME:20261014T170000Z\r\nsummary;LANGUAGE=de: E : Invented",
        'DTSTART:20261014T170000Z\r\nSUMMARY;X-NOTE="a:b;c":E: Invented',
        # The fields of a nested component are not the ones of the event.
        "DTSTART:20261014T170000Z\r\nSUMMARY:E: Invented\r\nBEGIN:VALARM\r\n"
        "SUMMARY:S: Reminder\r\nDTSTART:20200101T000000Z\r\nEND:VALARM",
    ],
)
def test_forms_of_a_mission(event: str) -> None:
    """Folded lines, parameters, lower case names and nested components."""
    feed = parse_feed(make_feed(event))
    assert feed.missions == (START,)
    assert (feed.events_total, feed.skipped) == (1, 0)


@pytest.mark.parametrize(
    "start",
    [
        "DTSTART;TZID=Europe/Berlin:20261014T190000\r\n",
        "DTSTART;VALUE=DATE:20261014\r\n",
        "DTSTART:20261014T190000\r\n",
        "DTSTART:20261314T170000Z\r\n",
        "",
    ],
)
def test_unusable_start_times_are_skipped(start: str) -> None:
    """Only a UTC time is used, everything else is counted."""
    feed = parse_feed(
        make_feed(f"{start}SUMMARY:E: Invented", mission("20261014T170000Z"))
    )
    assert feed.missions == (START,)
    assert feed.skipped == 1


@pytest.mark.parametrize("prefix", ["", "\ufeff", "\ufeff\r\n", "\n  "])
def test_an_empty_calendar_is_valid(prefix: str) -> None:
    """No entry at all, also behind a byte order mark or blank lines."""
    feed = parse_feed(prefix + make_feed())
    assert (feed.missions, feed.events_total, feed.skipped) == ((), 0, 0)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "<html><body>Login</body></html>",
        make_feed(mission("20261014T170000Z")).removesuffix("END:VCALENDAR\r\n"),
        make_feed(mission("20261014T170000Z"))[:-20],
        # A part in the middle is missing.
        make_feed(mission("20261014T170000Z")).replace("END:VEVENT\r\n", ""),
        "BEGIN:VCALENDAR\nBEGIN:VCALENDAR\nEND:VCALENDAR",
        "BEGIN:VCALENDAR\nEND:VCALENDAR\nEND:VCALENDAR",
    ],
)
def test_incomplete_calendars_are_refused(text: str) -> None:
    """A cut-off answer is an error, never a calendar without the mission."""
    with pytest.raises(CalendarFormatError):
        parse_feed(text)


# --- Address -----------------------


@pytest.mark.parametrize(
    "url",
    [
        f"{CALENDAR_URL}{CALENDAR_QUERY}",
        f"  {CALENDAR_URL}{CALENDAR_QUERY}\n",
        f"https://API.FF-Agent.com:443/app2/ical/{CALENDAR_ID}{CALENDAR_QUERY}",
    ],
)
def test_the_address_is_split(url: str) -> None:
    """The stored address is normalized and has no query."""
    access = parse_calendar_input(url)
    assert access == ACCESS
    assert access.as_entry_data() == CALENDAR_DATA


@pytest.mark.parametrize(
    ("query", "username", "password"),
    [
        ("user=us%40er&pw=p%26%3A%2B%C3%A4", "us@er", "p&:+ä"),
        ("user=a%2Bb%26c&pw=%23%3F%2F%3D%25", "a+b&c", "#?/=%"),
        # Decoded once only.
        ("user=name&pw=%2541", "name", "%41"),
        # An encoded space at the end belongs to the password.
        ("user=first%20last&pw=a%20b%20", "first last", "a b "),
        # Not encoded: everything behind the first "&pw=" is the password.
        ("user=us@er&pw=p:ä=$!", "us@er", "p:ä=$!"),
        ("user=a+b&pw=c+d&e#f?g/h@i", "a+b", "c+d&e#f?g/h@i"),
        ("user=a&b#c?d&pw=#&+", "a&b#c?d", "#&+"),
        ("user=name&pw=x&pw=y&user=z", "name", "x&pw=y&user=z"),
        ("user=name&pw=100%&5%zz", "name", "100%&5%zz"),
        # An encoded separator does not separate.
        ("user=a%26pw%3Db&pw=c", "a&pw=b", "c"),
    ],
)
def test_special_characters_are_decoded(
    query: str, username: str, password: str
) -> None:
    """The credentials are used as they are, without their encoding."""
    access = parse_calendar_input(f"{CALENDAR_URL}?{query}")
    assert access.url == CALENDAR_URL
    assert (access.username, access.password) == (username, password)


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not an address",
        "https://[",
        CALENDAR_URL.replace("https", "http"),
        CALENDAR_URL.replace("https", "webcal"),
        CALENDAR_URL.replace("api.ff-agent.com", "example.com"),
        CALENDAR_URL.replace("api.ff-agent.com", "api.ff-agent.com.example.com"),
        CALENDAR_URL.replace("api.ff-agent.com", "notff-agent.com"),
        CALENDAR_URL.replace("api.ff-agent.com", "api.ff-agent.com:8443"),
        CALENDAR_URL.replace("https://", "https://user:secret@"),
        CALENDAR_URL.replace("ical", "other"),
        "https://api.ff-agent.com/app2/ical/",
        "https://api.ff-agent.com/app2/ical",
        f"{CALENDAR_URL}/more",
        CALENDAR_QUERY,
        # The host of FF Agent only behind a separator.
        f"https://example.com?{CALENDAR_URL}",
        f"https://example.com#{CALENDAR_URL}",
        f"https://example.com/{CALENDAR_URL}",
        CALENDAR_URL.replace("https://", "https://example.com?@"),
        CALENDAR_URL.replace("https://", "https://example.com#@"),
        CALENDAR_URL.replace("https://", "https://example.com/@"),
        CALENDAR_URL.replace("https://", "https://example.com\\@"),
        CALENDAR_URL.replace("https://", "https://example.com%3F."),
        # The host of FF Agent only as user name.
        CALENDAR_URL.replace("ff-agent.com", "ff-agent.com@example.com"),
        CALENDAR_URL.replace("ff-agent.com", "ff-agent.com:x@example.com"),
        CALENDAR_URL.replace("ff-agent.com", "ff-agent.com\\@example.com"),
        # A fragment in front of the query.
        f"{CALENDAR_URL}#",
        f"{CALENDAR_URL}#part",
    ],
)
def test_invalid_addresses(url: str) -> None:
    """Only https, the host of FF Agent and the path of a calendar are accepted."""
    with pytest.raises(InvalidCalendarUrl) as error:
        parse_calendar_input(f"{url}{CALENDAR_QUERY}")
    assert str(error.value) == ""
    assert error.value.__cause__ is None


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?",
        "?user=hidden",
        "?pw=hidden",
        "?user=&pw=hidden",
        "?user=hidden&pw=",
        "?user=with%3Acolon&pw=hidden",
        # Another form than the one of FF Agent is not guessed.
        "?pw=hidden&user=hidden",
        "?more=1&user=hidden&pw=hidden",
        "?user=hidden#&password=hidden",
        # Without a "?" there is no query; the address is never stored like this.
        "&user=hidden&pw=hidden",
        "%3Fuser=hidden&pw=hidden",
    ],
)
def test_missing_credentials(query: str) -> None:
    """Both values are needed in their order; a user name contains no colon."""
    with pytest.raises(MissingCalendarCredentials) as error:
        parse_calendar_input(f"{CALENDAR_URL}{query}")
    assert str(error.value) == ""


def test_stored_access() -> None:
    """All three values or no calendar; the representation shows none of them."""
    assert calendar_access(CALENDAR_DATA) == ACCESS
    for key in CALENDAR_DATA:
        assert calendar_access({**CALENDAR_DATA, key: ""}) is None
    assert calendar_access({}) is None
    for value in CALENDAR_DATA.values():
        assert value not in repr(ACCESS)


# --- Retrieval -----------------------


async def test_fetch_uses_basic_authentication(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The credentials are in the header, UTF-8 encoded, and not in the address."""
    aioclient_mock.get(CALENDAR_URL, text=make_feed(mission("20261014T170000Z")))

    feed = await CalendarClient(hass, ACCESS).async_fetch()

    assert feed.missions == (START,)
    ((method, url, _, headers),) = aioclient_mock.mock_calls
    assert (method.lower(), str(url), url.query_string) == ("get", CALENDAR_URL, "")
    scheme, token = headers["Authorization"].split(" ")
    assert scheme == "Basic"
    expected = f"{CALENDAR_USERNAME}:{CALENDAR_PASSWORD}"
    assert base64.b64decode(token).decode("utf-8") == expected


async def test_fetch_never_follows_a_redirect(hass: HomeAssistant) -> None:
    """Redirects are switched off and there is a timeout."""
    session = MagicMock()
    session.get.side_effect = aiohttp.ClientConnectionError(CALENDAR_URL)
    with (
        patch(
            "custom_components.ff_agent.calendar_feed.async_get_clientsession",
            return_value=session,
        ),
        pytest.raises(CalendarConnectionError),
    ):
        await CalendarClient(hass, ACCESS).async_fetch()

    kwargs = session.get.call_args.kwargs
    assert kwargs["allow_redirects"] is False
    assert kwargs["timeout"].total == 20


@pytest.mark.parametrize("status", [401, 403, 404])
async def test_fetch_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, status: int
) -> None:
    """These answers mean that the access is not valid (anymore)."""
    aioclient_mock.get(CALENDAR_URL, status=status)
    with pytest.raises(CalendarAuthError) as error:
        await CalendarClient(hass, ACCESS).async_fetch()
    assert error.value.reason == status


@pytest.mark.parametrize(
    ("status", "headers", "retry_after"),
    [
        (302, {"Location": "https://example.com/"}, None),
        (204, {}, None),
        (429, {"Retry-After": "600"}, 600),
        (429, {"Retry-After": "1"}, 60),
        (503, {"Retry-After": "999999999"}, 86400),
        (503, {"Retry-After": "Wed, 14 Oct 2026 17:00:00 GMT"}, None),
        (500, {"Retry-After": "-5"}, None),
        (500, {"Retry-After": "9" * 5000}, None),
    ],
)
async def test_fetch_other_status(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    status: int,
    headers: dict[str, str],
    retry_after: int | None,
) -> None:
    """Everything but 200 is an error; a requested pause has limits."""
    aioclient_mock.get(CALENDAR_URL, status=status, headers=headers)
    with pytest.raises(CalendarHttpError) as error:
        await CalendarClient(hass, ACCESS).async_fetch()
    assert (error.value.reason, error.value.retry_after) == (status, retry_after)


@pytest.mark.parametrize(
    ("kwargs", "error_type"),
    [
        ({"exc": TimeoutError(CALENDAR_URL)}, "TimeoutError"),
        ({"exc": aiohttp.InvalidURL(CALENDAR_URL)}, "InvalidURL"),
        ({"closing": True}, "ClientConnectionError"),
    ],
)
async def test_fetch_without_an_answer(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    kwargs: dict[str, Any],
    error_type: str,
) -> None:
    """Only the type of the error is kept, not the error with the address."""
    aioclient_mock.get(CALENDAR_URL, **kwargs)
    with pytest.raises(CalendarConnectionError) as error:
        await CalendarClient(hass, ACCESS).async_fetch()
    assert error.value.reason == str(error.value) == error_type
    assert error.value.__cause__ is None
    assert error.value.__context__ is None


@pytest.mark.parametrize(
    "content", [b"<html></html>", b"x" * (CALENDAR_MAX_BYTES + 1)], ids=["html", "big"]
)
async def test_fetch_without_a_calendar(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, content: bytes
) -> None:
    """Another document and an answer that is too large are refused."""
    aioclient_mock.get(CALENDAR_URL, content=content)
    with pytest.raises(CalendarFormatError) as error:
        await CalendarClient(hass, ACCESS).async_fetch()
    assert error.value.reason == "CalendarFormatError"


async def test_fetch_accepts_broken_characters(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A wrong encoding of a title does not matter."""
    text = make_feed(mission("20261014T170000Z", "Übung"))
    aioclient_mock.get(CALENDAR_URL, content=text.encode("latin-1"))
    assert (await CalendarClient(hass, ACCESS).async_fetch()).missions == (START,)
