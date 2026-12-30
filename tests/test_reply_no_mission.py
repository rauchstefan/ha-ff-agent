"""Tests for replies without an open mission, and for requests that must not repeat."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import (
    async_create_clientsession,
    async_get_clientsession,
)
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)
from yarl import URL

from custom_components.ff_agent.const import DOMAIN, REPLY_MAX_BYTES
from custom_components.ff_agent.models import ReplyAction
from custom_components.ff_agent.reply import (
    _async_no_second_attempt,
    _error_type,
    async_check_reply_url,
    async_get_reply_session,
    async_send_reply,
)
from custom_components.ff_agent.reply_url import ReplyTarget

from .common import async_setup_entry
from .const import ACCEPT_URL, REJECT_URL, REPLY_ID

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

NO_MISSION = "Updated MissionStatus: kein passender Einsatz aktiv"
MARKER = "answer-marker-placeholder"
URLS = {ReplyAction.ACCEPT: ACCEPT_URL, ReplyAction.REJECT: REJECT_URL}


def _last_reply(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_last_reply"
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return state.state


@pytest.mark.parametrize("action", list(ReplyAction))
@pytest.mark.parametrize("status", [200, 404])
async def test_no_open_mission_is_an_own_result(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    action: ReplyAction,
    status: int,
) -> None:
    """It is an error with its own text, is not counted and leaves no trace."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(URLS[action], status=status, text=f"<p>{NO_MISSION}</p>{MARKER}")
    await async_setup_entry(hass, mock_config_entry)
    data = mock_config_entry.runtime_data
    data.alarm.async_handle_alarm(dt_util.utcnow())

    with (
        patch.object(data.reply, "_on_replied", Mock()) as on_replied,
        pytest.raises(HomeAssistantError) as error,
    ):
        await async_send_reply(hass, mock_config_entry, action)
    await hass.async_block_till_done()

    assert error.value.translation_key == "reply_no_mission"
    on_replied.assert_not_called()
    assert _last_reply(hass, mock_config_entry) == "no_mission"
    client = data.reply
    assert (client.attempts_total, client.no_mission_total) == (1, 1)
    assert (client.succeeded_total, client.failed_total) == (0, 0)
    assert client.last_result is not None
    assert client.last_result.as_diagnostics()["no_mission"] is True
    for secret in (MARKER, REPLY_ID):
        assert secret not in caplog.text
        assert secret not in repr(client.last_result)


async def test_the_next_try_is_sent(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The repeat guard only protects a success, also not an earlier one."""
    await async_setup_entry(hass, mock_config_entry)
    aioclient_mock.get(ACCEPT_URL, text=NO_MISSION)
    with pytest.raises(HomeAssistantError):
        await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)

    aioclient_mock.clear_requests()
    aioclient_mock.get(ACCEPT_URL, text="Updated MissionStatus")
    result = await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
    await hass.async_block_till_done()
    assert result.success
    assert not result.skipped
    assert aioclient_mock.call_count == 1
    assert _last_reply(hass, mock_config_entry) == "accepted"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Updated MissionStatus",
        "kein Einsatz",
        # Behind the limit nothing is read.
        " " * REPLY_MAX_BYTES + NO_MISSION,
    ],
)
async def test_every_other_text_stays_a_success(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    text: str,
) -> None:
    """Only the known sentence changes the result."""
    aioclient_mock.get(ACCEPT_URL, text=text)
    await async_setup_entry(hass, mock_config_entry)
    result = await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
    assert (result.success, result.no_mission) == (True, False)


@pytest.mark.parametrize("error", [TimeoutError(), aiohttp.ClientPayloadError(MARKER)])
async def test_an_unreadable_text_leaves_the_status(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
) -> None:
    """The reply arrived, so a broken text is no failure."""
    caplog.set_level(logging.DEBUG)

    class _BrokenResponse(AiohttpClientMockResponse):
        @property
        def content(self) -> Mock:
            return Mock(iter_chunked=Mock(side_effect=error))

    async def _broken(method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        return _BrokenResponse(method, url)

    aioclient_mock.get(ACCEPT_URL, side_effect=_broken)
    await async_setup_entry(hass, mock_config_entry)
    result = await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
    assert result.success
    assert "The answer could not be read" in caplog.text
    assert MARKER not in caplog.text


# --- No second request -----------------------


@pytest.mark.usefixtures("socket_enabled")
@pytest.mark.parametrize(("own", "requests"), [(True, 1), (False, 2)])
async def test_a_broken_connection_is_not_repeated(
    hass: HomeAssistant, own: bool, requests: int
) -> None:
    """aiohttp repeats a GET on its own; the session of the replies prevents it."""
    received = 0

    async def _drop(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        nonlocal received
        await reader.readuntil(b"\r\n\r\n")
        received += 1
        writer.close()

    session = async_get_reply_session(hass) if own else async_get_clientsession(hass)
    server = await asyncio.start_server(_drop, "127.0.0.1", 0)
    url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/"
    async with server:
        with pytest.raises(aiohttp.ClientConnectionError) as error:
            await session.get(url)
    assert received == requests
    # The log still names the original error.
    assert _error_type(error.value) == "ServerDisconnectedError"

    # Nobody listens any more: this error stays the same.
    with pytest.raises(aiohttp.ClientConnectorError):
        await session.get(url)


async def test_replies_and_the_check_share_the_protected_session(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """One session for all, which outlives the entry that used it first."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(REJECT_URL, text=NO_MISSION)
    with patch(
        "custom_components.ff_agent.reply.async_create_clientsession",
        wraps=async_create_clientsession,
    ) as create:
        await async_setup_entry(hass, mock_config_entry)
        await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
        assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
        await hass.async_block_till_done()
        await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
        await async_check_reply_url(hass, ReplyTarget("www.ff-agent.com", REPLY_ID))
    create.assert_called_once_with(
        hass, auto_cleanup=False, middlewares=(_async_no_second_attempt,)
    )
    assert aioclient_mock.call_count == 3


# --- A real connection -----------------------


def _answer(status: str, body: str, length: int | None = None) -> bytes:
    declared = len(body.encode()) if length is None else length
    head = f"HTTP/1.1 {status}\r\nContent-Length: {declared}\r\nConnection: close\r\n"
    return f"{head}\r\n{body}".encode()


@pytest.mark.usefixtures("socket_enabled")
@pytest.mark.parametrize("stall", [True, False], ids=["timeout", "cut off"])
@pytest.mark.parametrize("status", ["200 OK", "404 Not Found"])
async def test_a_body_that_does_not_arrive_leaves_the_status(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    status: str,
    stall: bool,
) -> None:
    """With real aiohttp errors: one request, and the status decides alone."""
    received = 0
    release = asyncio.Event()

    async def _serve(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        nonlocal received
        await reader.readuntil(b"\r\n\r\n")
        received += 1
        writer.write(_answer(status, "Updated", length=100))
        await writer.drain()
        if stall:
            await release.wait()
        writer.close()

    await async_setup_entry(hass, mock_config_entry)
    server = await asyncio.start_server(_serve, "127.0.0.1", 0)
    url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/"
    async with server:
        with (
            patch("custom_components.ff_agent.reply._reply_url", return_value=url),
            patch("custom_components.ff_agent.reply.REPLY_TIMEOUT_SECONDS", 0.5),
        ):
            if status.startswith("200"):
                result = await async_send_reply(
                    hass, mock_config_entry, ReplyAction.REJECT
                )
                assert (result.success, result.no_mission) == (True, False)
            else:
                with pytest.raises(HomeAssistantError) as error:
                    await async_send_reply(hass, mock_config_entry, ReplyAction.REJECT)
                assert error.value.translation_key == "reply_http_error"
        release.set()
    assert received == 1


@pytest.mark.usefixtures("socket_enabled")
@pytest.mark.parametrize("stall", [True, False], ids=["timeout", "cut off"])
@pytest.mark.parametrize("checked", [False, True], ids=["reply", "check"])
async def test_the_sentence_counts_before_the_body_breaks_off(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, stall: bool, checked: bool
) -> None:
    """The search ends with the sentence and does not wait for the rest."""
    release = asyncio.Event()

    async def _serve(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await reader.readuntil(b"\r\n\r\n")
        # The sentence arrives in two parts.
        writer.write(_answer("200 OK", NO_MISSION[:-5], length=1000))
        await writer.drain()
        await asyncio.sleep(0.05)
        writer.write(NO_MISSION[-5:].encode())
        await writer.drain()
        if stall:
            await release.wait()
        else:
            await asyncio.sleep(0.05)
        writer.close()

    await async_setup_entry(hass, mock_config_entry)
    server = await asyncio.start_server(_serve, "127.0.0.1", 0)
    url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/"
    async with server:
        with patch("custom_components.ff_agent.reply._reply_url", return_value=url):
            async with asyncio.timeout(5):
                if checked:
                    target = ReplyTarget("www.ff-agent.com", REPLY_ID)
                    await async_check_reply_url(hass, target)
                else:
                    with pytest.raises(HomeAssistantError) as error:
                        await async_send_reply(
                            hass, mock_config_entry, ReplyAction.REJECT
                        )
                    assert error.value.translation_key == "reply_no_mission"
        release.set()


@pytest.mark.parametrize("error", [TimeoutError(), aiohttp.ClientPayloadError(MARKER)])
@pytest.mark.parametrize("found", [True, False])
async def test_the_text_before_an_error_is_searched(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    error: Exception,
    found: bool,
) -> None:
    """A part with the sentence decides, any other part leaves the status."""

    async def _chunks(_size: int) -> AsyncGenerator[bytes]:
        yield (NO_MISSION if found else "Updated MissionStatus").encode()
        raise error

    class _BrokenResponse(AiohttpClientMockResponse):
        @property
        def content(self) -> Mock:
            return Mock(iter_chunked=_chunks)

    async def _broken(method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        return _BrokenResponse(method, url)

    aioclient_mock.get(ACCEPT_URL, side_effect=_broken)
    await async_setup_entry(hass, mock_config_entry)
    if found:
        with pytest.raises(HomeAssistantError) as raised:
            await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
        assert raised.value.translation_key == "reply_no_mission"
    else:
        result = await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
        assert result.success


@pytest.mark.usefixtures("socket_enabled")
async def test_the_answer_after_a_redirect_counts(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """A reply still follows redirects, and the final text is searched."""
    paths: list[str] = []

    async def _serve(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        request = await reader.readuntil(b"\r\n\r\n")
        paths.append(request.split()[1].decode())
        if paths[-1] == "/":
            writer.write(
                b"HTTP/1.1 302 Found\r\nLocation: /final\r\n"
                b"Content-Length: 0\r\nConnection: close\r\n\r\n"
            )
        else:
            writer.write(_answer("200 OK", NO_MISSION))
        await writer.drain()
        writer.close()

    await async_setup_entry(hass, mock_config_entry)
    server = await asyncio.start_server(_serve, "127.0.0.1", 0)
    url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/"
    async with server:
        with (
            patch("custom_components.ff_agent.reply._reply_url", return_value=url),
            pytest.raises(HomeAssistantError) as error,
        ):
            await async_send_reply(hass, mock_config_entry, ReplyAction.REJECT)
    assert error.value.translation_key == "reply_no_mission"
    assert paths == ["/", "/final"]
