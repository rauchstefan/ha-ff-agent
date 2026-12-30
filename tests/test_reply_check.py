"""Tests for the voluntary check of the reply URL in the config flow.

With an open mission the check is a real rejection, so most tests are about when it is
NOT sent. Every request goes to the mock of the HTTP client.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Generator
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import aiohttp
import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult, FlowResultType, InvalidData
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)
from yarl import URL

from custom_components.ff_agent.const import (
    DOMAIN,
    REPLY_CHECK_MAX_BYTES,
    REPLY_CHECK_MAX_REDIRECTS,
    REPLY_CHECK_MIN_DISPLAY_SECONDS,
)
from custom_components.ff_agent.models import ReplyAction
from custom_components.ff_agent.reply import (
    _async_no_second_attempt,
    async_check_reply_url,
    async_send_reply,
)
from custom_components.ff_agent.reply_url import ReplyTarget, reply_unique_id

from .common import async_setup_entry
from .const import (
    ACCEPT_URL,
    OTHER_REPLY_ID,
    OTHER_REPLY_URL,
    REJECT_URL,
    REPLY_ID,
    REPLY_URL,
)

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

NO_MISSION = "Updated MissionStatus: kein passender Einsatz aktiv"
OTHER_REJECT_URL = REJECT_URL.replace(REPLY_ID, OTHER_REPLY_ID)
CONFIG_FLOW = "custom_components.ff_agent.config_flow"
MARKER = "answer-marker-placeholder"
AFTER_FAILURE = ["reply_check_edit", "reply_check_done", "reply_check"]


@pytest.fixture(autouse=True)
def min_display_seconds(request: pytest.FixtureRequest) -> Generator[None]:
    """Skip the waiting time of the menu, except in the tests of it."""
    seconds = getattr(request, "param", 0)
    with patch(f"{CONFIG_FLOW}.REPLY_CHECK_MIN_DISPLAY_SECONDS", seconds):
        yield


async def _configure(
    hass: HomeAssistant, flow_id: str, values: dict[str, Any] | None = None
) -> FlowResult:
    result = await hass.config_entries.flow.async_configure(flow_id, values)
    await hass.async_block_till_done()
    return result


async def _choose(hass: HomeAssistant, result: FlowResult, option: str) -> FlowResult:
    assert option in result["menu_options"]
    return await _configure(hass, result["flow_id"], {"next_step_id": option})


async def _to_check(hass: HomeAssistant, url: str = REPLY_URL) -> FlowResult:
    """Start the setup and enter the reply URL."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    return await _configure(
        hass, result["flow_id"], {"name": "Test Person", "reply_url": url}
    )


async def _reconfigure(
    hass: HomeAssistant, entry: MockConfigEntry, url: str = OTHER_REPLY_URL
) -> FlowResult:
    """Start the reconfiguration and enter another reply URL."""
    result = await entry.start_reconfigure_flow(hass)
    return await _configure(hass, result["flow_id"], {"reply_url": url})


def _assert_menu(result: FlowResult, step: str) -> None:
    assert (result["type"], result["step_id"]) == (FlowResultType.MENU, step)


async def test_nothing_is_sent_without_the_choice(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Showing and reopening the menu sends nothing, and neither does going on."""
    result = await _to_check(hass)
    _assert_menu(result, "reply_check")
    assert result["menu_options"] == ["reply_check_done", "reply_check_run"]
    # Reopening the dialog asks for the current step again.
    result = await _configure(hass, result["flow_id"])
    _assert_menu(result, "reply_check")

    result = await _choose(hass, result, "reply_check_done")
    assert result["step_id"] == "reply_settings"
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    "answer",
    [
        {"text": NO_MISSION},
        {"text": f"<html><p>{NO_MISSION.upper()}.</p></html>"},
        {"text": NO_MISSION.replace(" ", " \r\n ")},
        # The status of this answer is not known.
        {"text": NO_MISSION, "status": 404},
        {"text": NO_MISSION.ljust(REPLY_CHECK_MAX_BYTES * 2)},
        {"content": b"\xff" + NO_MISSION.encode()},
    ],
)
async def test_the_check_passes(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, answer: dict[str, Any]
) -> None:
    """One call of the rejection URL without parameters; then the setup goes on."""
    aioclient_mock.get(REJECT_URL, **answer)
    result = await _choose(hass, await _to_check(hass), "reply_check_run")

    _assert_menu(result, "reply_check_passed")
    assert result["menu_options"] == ["reply_check_done"]
    ((method, url, _data, _headers),) = aioclient_mock.mock_calls
    assert (method.lower(), str(url)) == ("get", REJECT_URL)

    result = await _configure(hass, result["flow_id"])
    _assert_menu(result, "reply_check_passed")
    result = await _choose(hass, result, "reply_check_done")
    assert result["step_id"] == "reply_settings"
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize(
    ("answer", "step", "placeholders"),
    [
        ({"text": "Updated MissionStatus"}, "failed", {"status": "200"}),
        ({"text": ""}, "failed", {"status": "200"}),
        ({"text": "Not found", "status": 404}, "failed", {"status": "404"}),
        ({"status": 500}, "failed", {"status": "500"}),
        # Behind the limit nothing is read.
        (
            {"text": " " * REPLY_CHECK_MAX_BYTES + NO_MISSION},
            "failed",
            {"status": "200"},
        ),
        ({"exc": TimeoutError()}, "unreachable", None),
        ({"exc": aiohttp.ClientError(REJECT_URL)}, "unreachable", None),
    ],
)
async def test_every_other_answer_fails(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    answer: dict[str, Any],
    step: str,
    placeholders: dict[str, str] | None,
) -> None:
    """There is no repetition; the user can check again, or go on without it."""
    aioclient_mock.get(REJECT_URL, **answer)
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    _assert_menu(result, f"reply_check_{step}")
    assert result["menu_options"] == AFTER_FAILURE
    assert result["description_placeholders"] == placeholders
    result = await _configure(hass, result["flow_id"])
    _assert_menu(result, f"reply_check_{step}")
    assert aioclient_mock.call_count == 1

    # Checking again goes through the menu with the warning.
    result = await _choose(hass, result, "reply_check")
    _assert_menu(result, "reply_check")
    assert aioclient_mock.call_count == 1
    result = await _choose(hass, result, "reply_check_run")
    _assert_menu(result, f"reply_check_{step}")
    assert aioclient_mock.call_count == 2
    result = await _choose(hass, result, "reply_check_done")
    assert result["step_id"] == "reply_settings"
    assert aioclient_mock.call_count == 2


async def test_the_url_can_be_corrected(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The form comes back with the input; the new URL is offered for a check."""
    aioclient_mock.get(REJECT_URL, status=404)
    aioclient_mock.get(OTHER_REJECT_URL, text=NO_MISSION)
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    result = await _choose(hass, result, "reply_check_edit")
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "user")
    assert {
        str(key): key.description["suggested_value"]
        for key in result["data_schema"].schema
    } == {"name": "Test Person", "reply_url": REPLY_URL}

    result = await _configure(
        hass, result["flow_id"], {"name": "Test Person", "reply_url": OTHER_REPLY_URL}
    )
    _assert_menu(result, "reply_check")
    assert aioclient_mock.call_count == 1
    result = await _choose(hass, result, "reply_check_run")
    _assert_menu(result, "reply_check_passed")
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["unique_id"] == reply_unique_id(OTHER_REPLY_ID)


# --- Redirects -----------------------


async def test_redirects_within_ff_agent_are_followed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A relative and an absolute address on a host of FF Agent."""
    path = f"/app2/other/{REPLY_ID}"
    aioclient_mock.get(REJECT_URL, status=302, headers={"Location": path})
    aioclient_mock.get(
        f"https://www.ff-agent.com{path}",
        status=307,
        headers={"Location": f"https://free.ff-agent.com{path}"},
    )
    aioclient_mock.get(f"https://free.ff-agent.com{path}", text=NO_MISSION)
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    _assert_menu(result, "reply_check_passed")
    assert aioclient_mock.call_count == 3


@pytest.mark.parametrize(
    "location",
    [
        f"https://example.com/{REPLY_ID}",
        f"//example.com/{REPLY_ID}",
        f"https://ff-agent.com.example.com/{REPLY_ID}",
        f"https://www.ff-agent.com@example.com/{REPLY_ID}",
        REJECT_URL.replace("https://", "http://"),
    ],
)
async def test_redirects_to_another_host_are_not_followed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, location: str
) -> None:
    """The reply ID never leaves FF Agent and is never sent without encryption."""
    # Also the text of the redirect itself does not count.
    aioclient_mock.get(
        REJECT_URL, status=302, headers={"Location": location}, text=NO_MISSION
    )
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    _assert_menu(result, "reply_check_failed")
    assert result["description_placeholders"] == {"status": "302"}
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize(
    "location",
    [
        REJECT_URL,
        f"{REJECT_URL}?again=1",
        f"{REJECT_URL}#again",
        ACCEPT_URL,
        f"{ACCEPT_URL}?transport=CAR",
        f"{ACCEPT_URL}/",
        ACCEPT_URL.replace("www.", "free."),
    ],
)
async def test_redirects_to_a_reply_are_not_followed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, location: str
) -> None:
    """No second rejection at the same address, and never an acceptance."""
    aioclient_mock.get(REJECT_URL, status=302, headers={"Location": location})
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    _assert_menu(result, "reply_check_failed")
    assert aioclient_mock.call_count == 1


async def test_the_number_of_redirects_is_limited(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """One more than allowed ends the check without the answer."""
    urls = [REJECT_URL] + [
        f"https://www.ff-agent.com/hop{number}"
        for number in range(REPLY_CHECK_MAX_REDIRECTS + 1)
    ]
    for source, target in zip(urls, urls[1:], strict=False):
        aioclient_mock.get(source, status=302, headers={"Location": target})
    aioclient_mock.get(urls[-1], text=NO_MISSION)
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    _assert_menu(result, "reply_check_failed")
    assert aioclient_mock.call_count == REPLY_CHECK_MAX_REDIRECTS + 1


# --- An active alarm -----------------------


@pytest.mark.parametrize("kind", ["alarm", "test"])
async def test_no_check_during_an_alarm(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    kind: str,
) -> None:
    """The check is not offered, also not for a new reply URL of the same person."""
    aioclient_mock.get(OTHER_REJECT_URL, text=NO_MISSION)
    await async_setup_entry(hass, mock_config_entry)
    alarm = mock_config_entry.runtime_data.alarm
    if kind == "alarm":
        alarm.async_handle_alarm(dt_util.utcnow())
        assert alarm.active
    else:
        # No test time is set up in this entry.
        alarm._can_simulate_test = lambda: True
        alarm.async_simulate(scheduled_test=True)
        assert alarm.test_active

    result = await _reconfigure(hass, mock_config_entry)
    _assert_menu(result, "reply_check_blocked")
    assert result["menu_options"] == ["reply_check_done", "reply_check"]
    result = await _choose(hass, result, "reply_check")
    _assert_menu(result, "reply_check_blocked")

    alarm.async_reset()
    alarm.async_reset_test()
    result = await _choose(hass, result, "reply_check")
    _assert_menu(result, "reply_check")
    assert aioclient_mock.call_count == 0


async def test_an_alarm_after_the_menu_stops_the_check(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The alarm of another entry counts too, up to the moment of sending."""
    aioclient_mock.get(OTHER_REJECT_URL, text=NO_MISSION)
    await async_setup_entry(hass, mock_config_entry)
    result = await _to_check(hass, OTHER_REPLY_URL)
    _assert_menu(result, "reply_check")
    mock_config_entry.runtime_data.alarm.async_handle_alarm(dt_util.utcnow())

    result = await _choose(hass, result, "reply_check_run")
    _assert_menu(result, "reply_check_blocked")
    assert aioclient_mock.call_count == 0
    result = await _choose(hass, result, "reply_check_done")
    assert result["step_id"] == "reply_settings"


# --- Reconfigure -----------------------


@pytest.mark.usefixtures("external_url")
async def test_reconfigure_with_a_new_url(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The entry only changes after the check, and the URL can be corrected."""
    aioclient_mock.get(OTHER_REJECT_URL, status=404)
    await async_setup_entry(hass, mock_config_entry)
    data = dict(mock_config_entry.data)
    result = await _reconfigure(hass, mock_config_entry)
    _assert_menu(result, "reply_check")
    result = await _choose(hass, result, "reply_check_run")
    _assert_menu(result, "reply_check_failed")
    result = await _choose(hass, result, "reply_check_edit")
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "reconfigure")
    assert mock_config_entry.data == data

    aioclient_mock.clear_requests()
    aioclient_mock.get(OTHER_REJECT_URL, text=NO_MISSION)
    result = await _configure(hass, result["flow_id"], {"reply_url": OTHER_REPLY_URL})
    result = await _choose(hass, result, "reply_check_run")
    _assert_menu(result, "reply_check_passed")
    assert mock_config_entry.data == data
    result = await _choose(hass, result, "reply_check_done")
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {**data, "reply_id": OTHER_REPLY_ID}
    assert mock_config_entry.unique_id == reply_unique_id(OTHER_REPLY_ID)
    # The reload sends nothing.
    assert aioclient_mock.call_count == 1


@pytest.mark.usefixtures("external_url")
@pytest.mark.parametrize("url", ["", REPLY_URL])
async def test_reconfigure_without_a_new_url_offers_no_check(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, url: str
) -> None:
    """Without a change of the reply URL there is no additional question."""
    await async_setup_entry(hass, mock_config_entry)
    result = await _reconfigure(hass, mock_config_entry, url)
    assert result["reason"] == "reconfigure_successful"


# --- No reply, no trace -----------------------


async def test_the_check_is_no_reply(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Result, counters, states and the repeat guard of the entry stay the same."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(OTHER_REJECT_URL, text=NO_MISSION)
    await async_setup_entry(hass, mock_config_entry)
    await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
    client = mock_config_entry.runtime_data.reply
    last = client.last_result
    states = {state.entity_id: state.state for state in hass.states.async_all()}

    result = await _reconfigure(hass, mock_config_entry)
    await _choose(hass, result, "reply_check_run")
    assert aioclient_mock.call_count == 2
    assert client.last_result is last
    assert (client.attempts_total, client.failed_total) == (1, 0)
    assert {s.entity_id: s.state for s in hass.states.async_all()} == states
    # The same acceptance again is still a repetition.
    again = await async_send_reply(hass, mock_config_entry, ReplyAction.ACCEPT)
    assert again.skipped


@pytest.mark.parametrize(
    "answer",
    [
        {"text": NO_MISSION + MARKER},
        {"text": MARKER, "status": 404},
        {"exc": aiohttp.ClientError(f"{REJECT_URL} {MARKER}")},
        {"status": 302, "headers": {"Location": f"https://example.com/{MARKER}"}},
        {"status": 302, "headers": {"Location": f"https://[{MARKER}"}},
    ],
)
async def test_the_check_leaves_no_trace(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    answer: dict[str, Any],
) -> None:
    """Neither the reply ID nor the answer is in the log or in the dialog."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(REJECT_URL, **answer)
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    assert result["type"] is FlowResultType.MENU
    shown = str(result.get("description_placeholders"))
    ours = "\n".join(
        f"{record.getMessage()}\n{record.exc_text or ''}"
        for record in caplog.records
        if record.name.startswith("custom_components.ff_agent")
        or record.levelno >= logging.WARNING
    )
    for secret in (REPLY_ID, MARKER):
        assert secret not in ours
        assert secret not in shown


# --- Only once, and never by itself -----------------------


async def test_a_double_click_sends_one_request(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The same choice twice, while the first request is still under way."""
    release = asyncio.Event()

    async def _slow(method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        await release.wait()
        return AiohttpClientMockResponse(method, url, text=NO_MISSION)

    aioclient_mock.get(REJECT_URL, side_effect=_slow)
    result = await _to_check(hass)
    choice = {"next_step_id": "reply_check_run"}
    clicks = [
        asyncio.create_task(
            hass.config_entries.flow.async_configure(result["flow_id"], choice)
        )
        for _ in range(2)
    ]
    for _ in range(20):
        await asyncio.sleep(0)
    release.set()
    await asyncio.gather(*clicks, return_exceptions=True)

    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize("status", [200, 404])
async def test_a_late_second_click_sends_nothing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, status: int
) -> None:
    """Home Assistant rejects the outdated choice, and the step sends nothing."""
    text = NO_MISSION if status == 200 else ""
    aioclient_mock.get(REJECT_URL, status=status, text=text)
    first = await _choose(hass, await _to_check(hass), "reply_check_run")
    flow_id = first["flow_id"]
    with pytest.raises(InvalidData):
        await _configure(hass, flow_id, {"next_step_id": "reply_check_run"})
    assert (await _configure(hass, flow_id))["step_id"] == first["step_id"]

    # The step itself sends nothing either.
    flow = hass.config_entries.flow._progress[flow_id]
    late = await flow.async_step_reply_check_run()
    assert late["step_id"] == first["step_id"]
    assert aioclient_mock.call_count == 1

    # Nor after the user has gone on.
    await flow.async_step_reply_check_done()
    await flow.async_step_reply_check_run()
    assert aioclient_mock.call_count == 1


async def test_the_check_needs_the_menu_with_the_warning(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Without the check having been offered, the step ends the flow."""
    result = await _choose(hass, await _to_check(hass), "reply_check_done")
    flow = hass.config_entries.flow._progress[result["flow_id"]]
    result = await flow.async_step_reply_check_run()
    assert result["type"] is FlowResultType.ABORT
    assert aioclient_mock.call_count == 0


def _age_menu(hass: HomeAssistant, flow_id: str, seconds: float) -> None:
    """Pretend that the menu with the warning appeared earlier."""
    flow = hass.config_entries.flow._progress[flow_id]
    assert flow._check_offered_at is not None
    flow._check_offered_at -= seconds


@pytest.mark.parametrize(
    "min_display_seconds", [REPLY_CHECK_MIN_DISPLAY_SECONDS], indirect=True
)
async def test_a_double_click_on_the_dialog_before_sends_nothing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """After the form and after "check again" the menu has to be shown for a moment."""
    aioclient_mock.get(REJECT_URL, status=404)
    result = await _to_check(hass)
    flow_id = result["flow_id"]
    for calls in (1, 2):
        # Early clicks show the menu again, and do not restart the waiting time.
        result = await _choose(hass, result, "reply_check_run")
        _assert_menu(result, "reply_check")
        _age_menu(hass, flow_id, REPLY_CHECK_MIN_DISPLAY_SECONDS / 2)
        result = await _choose(hass, result, "reply_check_run")
        _assert_menu(result, "reply_check")
        assert aioclient_mock.call_count == calls - 1
        _age_menu(hass, flow_id, REPLY_CHECK_MIN_DISPLAY_SECONDS / 2)
        result = await _choose(hass, result, "reply_check_run")
        _assert_menu(result, "reply_check_failed")
        assert aioclient_mock.call_count == calls
        result = await _choose(hass, result, "reply_check")
        _assert_menu(result, "reply_check")


@pytest.mark.parametrize(
    "min_display_seconds", [REPLY_CHECK_MIN_DISPLAY_SECONDS], indirect=True
)
async def test_the_waiting_time_starts_again_after_an_alarm(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Trying again after an alarm is a new display of the warning."""
    await async_setup_entry(hass, mock_config_entry)
    alarm = mock_config_entry.runtime_data.alarm
    result = await _to_check(hass, OTHER_REPLY_URL)
    _age_menu(hass, result["flow_id"], REPLY_CHECK_MIN_DISPLAY_SECONDS)
    alarm.async_handle_alarm(dt_util.utcnow())
    result = await _configure(hass, result["flow_id"])
    _assert_menu(result, "reply_check_blocked")
    alarm.async_reset()
    result = await _choose(hass, result, "reply_check")
    result = await _choose(hass, result, "reply_check_run")
    _assert_menu(result, "reply_check")
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize("second", [None, "reply_check_done"])
async def test_other_steps_wait_for_the_check_under_way(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, second: str | None
) -> None:
    """Opening the dialog again shows the result; going on happens after it."""
    release = asyncio.Event()

    async def _slow(method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        await release.wait()
        return AiohttpClientMockResponse(method, url, text=NO_MISSION)

    aioclient_mock.get(REJECT_URL, side_effect=_slow)
    flow_id = (await _to_check(hass))["flow_id"]
    configure = hass.config_entries.flow.async_configure
    first = asyncio.create_task(configure(flow_id, {"next_step_id": "reply_check_run"}))
    for _ in range(20):
        await asyncio.sleep(0)
    choice = {"next_step_id": second} if second else None
    other = asyncio.create_task(configure(flow_id, choice))
    for _ in range(20):
        await asyncio.sleep(0)
    assert not other.done()
    release.set()

    _assert_menu(await first, "reply_check_passed")
    assert (await other)["step_id"] == {
        None: "reply_check_passed",
        "reply_check_done": "reply_settings",
    }[second]
    assert aioclient_mock.call_count == 1


async def test_closing_the_dialog_stops_the_check(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The request does not go on in the background."""
    cancelled = asyncio.Event()

    async def _hang(method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
        raise AssertionError

    aioclient_mock.get(REJECT_URL, side_effect=_hang)
    flow_id = (await _to_check(hass))["flow_id"]
    click = asyncio.create_task(
        hass.config_entries.flow.async_configure(
            flow_id, {"next_step_id": "reply_check_run"}
        )
    )
    for _ in range(20):
        await asyncio.sleep(0)
    hass.config_entries.flow.async_abort(flow_id)
    await asyncio.gather(click, return_exceptions=True)
    assert cancelled.is_set()
    assert aioclient_mock.call_count == 1


@pytest.mark.usefixtures("socket_enabled")
@pytest.mark.parametrize(("guarded", "requests"), [(True, 1), (False, 2)])
async def test_a_broken_connection_is_not_repeated(
    guarded: bool, requests: int
) -> None:
    """aiohttp repeats a GET on its own; the middleware of the check prevents it."""
    received = 0

    async def _drop(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        nonlocal received
        await reader.readuntil(b"\r\n\r\n")
        received += 1
        writer.close()

    server = await asyncio.start_server(_drop, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    middlewares = (_async_no_second_attempt,) if guarded else ()
    async with server, aiohttp.ClientSession() as session:
        with pytest.raises(aiohttp.ClientConnectionError):
            await session.get(f"http://127.0.0.1:{port}/", middlewares=middlewares)
    assert received == requests

    # Nobody listens any more: the error stays the same.
    async with aiohttp.ClientSession() as session:
        with pytest.raises(aiohttp.ClientConnectorError):
            await session.get(f"http://127.0.0.1:{port}/", middlewares=middlewares)


async def test_the_check_uses_the_middleware(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The request of the check goes through the protection against repetitions."""
    aioclient_mock.get(REJECT_URL, text=NO_MISSION)
    with patch.object(
        aioclient_mock, "match_request", wraps=aioclient_mock.match_request
    ) as request:
        await async_check_reply_url(hass, ReplyTarget("www.ff-agent.com", REPLY_ID))
    request.assert_called_once()
    assert request.call_args.kwargs["middlewares"] == (_async_no_second_attempt,)
    assert request.call_args.kwargs["allow_redirects"] is False


async def test_setup_reload_and_unload_send_nothing(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The check belongs to the dialog, never to the life cycle of an entry."""
    await async_setup_entry(hass, mock_config_entry)
    assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 0


async def test_the_allowed_number_of_redirects_is_followed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Exactly the limit still reaches the answer."""
    urls = [REJECT_URL] + [
        f"https://www.ff-agent.com/hop{number}"
        for number in range(REPLY_CHECK_MAX_REDIRECTS)
    ]
    for source, target in zip(urls, urls[1:], strict=False):
        aioclient_mock.get(source, status=302, headers={"Location": target})
    aioclient_mock.get(urls[-1], text=NO_MISSION)
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    _assert_menu(result, "reply_check_passed")
    assert aioclient_mock.call_count == REPLY_CHECK_MAX_REDIRECTS + 1


async def test_a_redirect_to_another_port_is_not_followed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Only the standard port of https."""
    location = f"https://www.ff-agent.com:8443/{REPLY_ID}"
    aioclient_mock.get(REJECT_URL, status=302, headers={"Location": location})
    result = await _choose(hass, await _to_check(hass), "reply_check_run")
    _assert_menu(result, "reply_check_failed")
    assert aioclient_mock.call_count == 1
