"""Tests of the actions of the integration."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.components import webhook
from homeassistant.const import ATTR_RESTORED, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util.aiohttp import MockRequest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ff_agent.const import DOMAIN
from custom_components.ff_agent.models import ReplyAction
from custom_components.ff_agent.reply import async_get_reply_session

from .common import async_setup_entry, entry_with_schedules
from .const import (
    ACCEPT_URL,
    LATITUDE,
    LOCATION_ENTITY,
    LONGITUDE,
    OTHER_ACCEPT_URL,
    OTHER_DAY,
    OTHER_REPLY_ID,
    REJECT_URL,
    REPLY_ID,
    WEBHOOK_ID,
)

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )


POSITION = {"latitude": 11.5, "longitude": 12.5}


async def _call(hass: HomeAssistant, service: str, data: dict[str, Any]) -> None:
    await hass.services.async_call(DOMAIN, service, data, blocking=True)


async def _alarm_comes_in(hass: HomeAssistant) -> None:
    """Let FF Agent call the webhook once, as it does through a cloudhook."""
    response = await webhook.async_handle_webhook(
        hass, WEBHOOK_ID, MockRequest(b"", "test", method="POST")
    )
    assert response.status == 200
    await hass.async_block_till_done()


SERVICES = (
    "accept",
    "reject",
    "reset_alarm",
    "reset_scheduled_test",
    "simulate_alarm",
)


# --- Registration ---------------------------------------------------------------


async def test_actions_exist_even_without_an_entry(hass: HomeAssistant) -> None:
    """The actions are registered once by async_setup, not by an entry."""
    assert await async_setup_component(hass, DOMAIN, {})

    assert hass.services.has_service(DOMAIN, "accept")
    assert hass.services.has_service(DOMAIN, "reject")
    assert hass.services.has_service(DOMAIN, "reset_alarm")
    assert hass.services.has_service(DOMAIN, "reset_scheduled_test")
    assert hass.services.has_service(DOMAIN, "simulate_alarm")


async def test_actions_are_registered_when_an_entry_is_set_up(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Setting up an entry sets up the integration and with it the actions."""
    await async_setup_entry(hass, mock_config_entry)

    assert hass.services.has_service(DOMAIN, "accept")
    assert hass.services.has_service(DOMAIN, "reject")
    assert hass.services.has_service(DOMAIN, "reset_alarm")
    assert hass.services.has_service(DOMAIN, "reset_scheduled_test")
    assert hass.services.has_service(DOMAIN, "simulate_alarm")


# --- Accept ---------------------------------------------------------------------


async def test_accept_uses_the_default_transport(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Without fields the acceptance carries the default transport and no location."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)

    await _call(hass, "accept", {"config_entry_id": mock_config_entry.entry_id})

    assert aioclient_mock.call_count == 1
    method, url, _data, _headers = aioclient_mock.mock_calls[0]
    assert method == "GET"
    assert url.path == f"/app2/missionreplies/{REPLY_ID}/accept"
    assert dict(url.query) == {"transport": "CAR"}


@pytest.mark.parametrize(
    ("transport", "expected"),
    [("car", "CAR"), ("feet", "FEET"), ("bicycle", "BICYCLE")],
)
async def test_accept_sends_each_transport_in_upper_case(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    transport: str,
    expected: str,
) -> None:
    """Every transport of the action reaches FF Agent as its upper case value."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)

    await _call(
        hass,
        "accept",
        {"config_entry_id": mock_config_entry.entry_id, "transport": transport},
    )

    assert aioclient_mock.call_count == 1
    url = aioclient_mock.mock_calls[0][1]
    assert dict(url.query) == {"transport": expected}


async def test_accept_with_transport_and_coordinates(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The fields are passed on: transport, latitude as lat, longitude as lng."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)

    await _call(
        hass,
        "accept",
        {
            "config_entry_id": mock_config_entry.entry_id,
            "transport": "car",
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
        },
    )

    url = aioclient_mock.mock_calls[0][1]
    assert dict(url.query) == {
        "transport": "CAR",
        "lat": "1.234500",
        "lng": "6.789000",
    }


async def test_accept_coordinates_win_over_the_location_entity(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    location_entry: MockConfigEntry,
) -> None:
    """Coordinates in the call replace the position of the location entity."""
    aioclient_mock.get(ACCEPT_URL)
    hass.states.async_set(LOCATION_ENTITY, "home", POSITION)
    await async_setup_entry(hass, location_entry)

    await _call(
        hass,
        "accept",
        {
            "config_entry_id": location_entry.entry_id,
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
        },
    )

    url = aioclient_mock.mock_calls[0][1]
    assert dict(url.query) == {
        "transport": "CAR",
        "lat": "1.234500",
        "lng": "6.789000",
    }


async def test_accept_without_coordinates_uses_the_location_entity(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    location_entry: MockConfigEntry,
) -> None:
    """Without coordinates in the call the option decides."""
    aioclient_mock.get(ACCEPT_URL)
    hass.states.async_set(LOCATION_ENTITY, "home", POSITION)
    await async_setup_entry(hass, location_entry)

    await _call(hass, "accept", {"config_entry_id": location_entry.entry_id})

    url = aioclient_mock.mock_calls[0][1]
    assert dict(url.query) == {
        "transport": "CAR",
        "lat": "11.500000",
        "lng": "12.500000",
    }


# --- Reject ---------------------------------------------------------------------


async def test_reject_sends_the_rejection(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The rejection is a GET to the reject path without a query."""
    aioclient_mock.get(REJECT_URL)
    await async_setup_entry(hass, mock_config_entry)

    await _call(hass, "reject", {"config_entry_id": mock_config_entry.entry_id})

    assert aioclient_mock.call_count == 1
    method, url, _data, _headers = aioclient_mock.mock_calls[0]
    assert method == "GET"
    assert url.path == f"/app2/missionreplies/{REPLY_ID}/reject"
    assert url.query_string == ""


# --- Reset alarm ----------------------------------------------------------------


async def test_reset_alarm_switches_the_alarm_off(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The action ends "alarm active" of the named entry and sends nothing."""
    await async_setup_entry(hass, mock_config_entry)
    alarm = mock_config_entry.runtime_data.alarm
    await _alarm_comes_in(hass)
    assert alarm.active is True
    last_alarm = alarm.last_alarm

    await _call(hass, "reset_alarm", {"config_entry_id": mock_config_entry.entry_id})

    assert alarm.active is False
    assert alarm.last_alarm == last_alarm
    assert aioclient_mock.call_count == 0


async def test_reset_alarm_without_an_alarm_does_nothing(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Without an active alarm the action succeeds and changes nothing."""
    await async_setup_entry(hass, mock_config_entry)

    await _call(hass, "reset_alarm", {"config_entry_id": mock_config_entry.entry_id})

    assert mock_config_entry.runtime_data.alarm.active is False
    assert aioclient_mock.call_count == 0


async def test_reset_alarm_only_touches_the_named_entry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """With two people the reset ends the alarm of the named person only."""
    await async_setup_entry(hass, mock_config_entry)
    await async_setup_entry(hass, other_entry)
    now = dt_util.utcnow()
    mock_config_entry.runtime_data.alarm.async_handle_alarm(now)
    other_entry.runtime_data.alarm.async_handle_alarm(now)

    await _call(hass, "reset_alarm", {"config_entry_id": other_entry.entry_id})

    assert mock_config_entry.runtime_data.alarm.active is True
    assert other_entry.runtime_data.alarm.active is False


# --- Several people -------------------------------------------------------------


async def test_the_reply_id_of_the_named_entry_is_used(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """With two people each call goes to the URL of the entry that is named."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(OTHER_ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    await async_setup_entry(hass, other_entry)

    await _call(hass, "accept", {"config_entry_id": other_entry.entry_id})
    assert aioclient_mock.call_count == 1
    assert OTHER_REPLY_ID in aioclient_mock.mock_calls[-1][1].path
    assert REPLY_ID not in aioclient_mock.mock_calls[-1][1].path

    # The repeat guard belongs to the person: the first person can still accept.
    await _call(hass, "accept", {"config_entry_id": mock_config_entry.entry_id})
    assert aioclient_mock.call_count == 2
    assert REPLY_ID in aioclient_mock.mock_calls[-1][1].path
    assert OTHER_REPLY_ID not in aioclient_mock.mock_calls[-1][1].path


# --- Errors ---------------------------------------------------------------------


@pytest.mark.parametrize("service", SERVICES)
async def test_an_unknown_entry_is_refused(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    service: str,
) -> None:
    """An entry ID that does not exist raises a validation error, nothing is sent."""
    await async_setup_entry(hass, mock_config_entry)

    with pytest.raises(ServiceValidationError):
        await _call(hass, service, {"config_entry_id": "does-not-exist"})

    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize("service", SERVICES)
async def test_an_entry_of_another_integration_is_refused(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    service: str,
) -> None:
    """The ID of an entry of another integration is refused."""
    await async_setup_entry(hass, mock_config_entry)
    foreign = MockConfigEntry(domain="other_integration")
    foreign.add_to_hass(hass)

    with pytest.raises(ServiceValidationError):
        await _call(hass, service, {"config_entry_id": foreign.entry_id})

    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize("service", SERVICES)
async def test_an_entry_that_is_not_loaded_is_refused(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
    service: str,
) -> None:
    """A known entry that is not loaded cannot reply."""
    await async_setup_entry(hass, mock_config_entry)
    other_entry.add_to_hass(hass)

    with pytest.raises(ServiceValidationError):
        await _call(hass, service, {"config_entry_id": other_entry.entry_id})

    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize("service", SERVICES)
async def test_the_entry_is_required(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    service: str,
) -> None:
    """A call without config_entry_id is refused, even with a single entry."""
    await async_setup_entry(hass, mock_config_entry)

    with pytest.raises(vol.Invalid):
        await _call(hass, service, {})

    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    ("service", "data"),
    [
        # Latitude and longitude only come together.
        ("accept", {"latitude": LATITUDE}),
        ("accept", {"longitude": LONGITUDE}),
        # Out of range.
        ("accept", {"latitude": 90.5, "longitude": LONGITUDE}),
        ("accept", {"latitude": LATITUDE, "longitude": -180.5}),
        # Only the three transports of FF Agent, in lower case.
        ("accept", {"transport": "BIKE"}),
        ("accept", {"transport": "bike"}),
        ("accept", {"transport": "walk"}),
        ("accept", {"transport": "CAR"}),
        ("accept", {"transport": "FEET"}),
        ("accept", {"transport": "BICYCLE"}),
        # The rejection has no further fields.
        ("reject", {"transport": "CAR"}),
        ("reject", {"latitude": LATITUDE, "longitude": LONGITUDE}),
        # Neither has the reset.
        ("reset_alarm", {"transport": "CAR"}),
        ("reset_scheduled_test", {"transport": "CAR"}),
        # The simulation knows two kinds.
        ("simulate_alarm", {"transport": "car"}),
        ("simulate_alarm", {"kind": "test"}),
    ],
)
async def test_invalid_fields_are_rejected_by_the_schema(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    service: str,
    data: dict[str, Any],
) -> None:
    """The schema refuses wrong fields before anything is sent."""
    await async_setup_entry(hass, mock_config_entry)

    with pytest.raises(vol.Invalid):
        await _call(
            hass, service, {"config_entry_id": mock_config_entry.entry_id, **data}
        )

    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    ("service", "url", "status", "key"),
    [
        ("accept", ACCEPT_URL, 404, "reply_http_error"),
        ("reject", REJECT_URL, 500, "reply_http_error"),
    ],
)
async def test_an_http_error_is_translated(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    service: str,
    url: str,
    status: int,
    key: str,
) -> None:
    """A status outside of 2xx is a translated error with the status."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(url, status=status)
    await async_setup_entry(hass, mock_config_entry)

    with pytest.raises(HomeAssistantError) as error:
        await _call(hass, service, {"config_entry_id": mock_config_entry.entry_id})

    assert error.value.translation_key == key
    assert error.value.translation_placeholders == {"status": str(status)}
    assert REPLY_ID not in str(error.value)
    assert REPLY_ID not in caplog.text


async def test_a_connection_error_is_translated(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A timeout is a translated error without placeholders."""
    aioclient_mock.get(ACCEPT_URL, exc=TimeoutError())
    await async_setup_entry(hass, mock_config_entry)

    with pytest.raises(HomeAssistantError) as error:
        await _call(hass, "accept", {"config_entry_id": mock_config_entry.entry_id})

    assert error.value.translation_key == "reply_connection_error"


# --- Simulate alarm ---------------------------------------------------------------


async def test_simulate_alarm_starts_an_alarm_and_sends_nothing(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The action starts the simulation of the named entry only in Home Assistant."""
    await async_setup_entry(hass, mock_config_entry)

    await _call(hass, "simulate_alarm", {"config_entry_id": mock_config_entry.entry_id})

    alarm = mock_config_entry.runtime_data.alarm
    assert (alarm.active, alarm.simulated) == (True, True)
    assert alarm.last_alarm is None
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize("service", ["accept", "reject"])
async def test_replies_are_blocked_during_a_simulated_alarm(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    service: str,
) -> None:
    """The action fails translated and sends nothing."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(REJECT_URL)
    await async_setup_entry(hass, mock_config_entry)
    data = {"config_entry_id": mock_config_entry.entry_id}
    await _call(hass, "simulate_alarm", data)

    with pytest.raises(ServiceValidationError) as error:
        await _call(hass, service, data)

    assert error.value.translation_key == "simulated_alarm_active"
    assert aioclient_mock.call_count == 0
    reply = mock_config_entry.runtime_data.reply
    assert reply.last_result is None
    assert reply.attempts_total == 0


@pytest.mark.parametrize("end", ["reset", "real alarm"])
async def test_accept_works_again_after_the_simulation(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    end: str,
) -> None:
    """A reset or a real alarm lifts the block."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    data = {"config_entry_id": mock_config_entry.entry_id}
    await _call(hass, "simulate_alarm", data)

    if end == "reset":
        await _call(hass, "reset_alarm", data)
    else:
        await _alarm_comes_in(hass)
    await _call(hass, "accept", data)

    assert aioclient_mock.call_count == 1


async def test_simulate_alarm_is_refused_during_a_real_alarm(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The action fails and the reply to the real alarm still works."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    data = {"config_entry_id": mock_config_entry.entry_id}
    await _alarm_comes_in(hass)

    with pytest.raises(ServiceValidationError) as error:
        await _call(hass, "simulate_alarm", data)

    assert error.value.translation_key == "real_alarm_active"
    assert mock_config_entry.runtime_data.alarm.simulated is False
    await _call(hass, "accept", data)
    assert aioclient_mock.call_count == 1


async def test_simulate_scheduled_test_without_a_test_time(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """No automation could start, so it is refused and changes nothing."""
    aioclient_mock.get(ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    alarm = mock_config_entry.runtime_data.alarm
    entry_id = {"config_entry_id": mock_config_entry.entry_id}
    test = {**entry_id, "kind": "scheduled_test"}

    with pytest.raises(ServiceValidationError) as error:
        await _call(hass, "simulate_alarm", test)
    assert error.value.translation_domain == DOMAIN
    assert error.value.translation_key == "scheduled_test_not_set_up"
    assert (alarm.active, alarm.test_active, alarm.simulated) == (False, False, False)
    # Replies are not blocked.
    await _call(hass, "accept", entry_id)
    assert aioclient_mock.call_count == 1

    # A running simulation of a mission goes on.
    await _call(hass, "simulate_alarm", {**entry_id, "kind": "mission"})
    until = alarm.active_until
    with pytest.raises(ServiceValidationError) as error:
        await _call(hass, "simulate_alarm", test)
    assert error.value.translation_key == "scheduled_test_not_set_up"
    assert (alarm.active, alarm.test_active, alarm.simulated) == (True, False, True)
    assert alarm.active_until == until

    # A real alarm is the more important reason.
    await _alarm_comes_in(hass)
    with pytest.raises(ServiceValidationError) as error:
        await _call(hass, "simulate_alarm", test)
    assert error.value.translation_key == "real_alarm_active"


@pytest.mark.parametrize("by_hand", [False, True], ids=["test time", "by hand"])
@pytest.mark.usefixtures("berlin")
async def test_simulate_scheduled_test_with_its_event(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, by_hand: bool
) -> None:
    """It works with a test time and with an event that the user enabled."""
    entry = mock_config_entry
    if not by_hand:
        entry = entry_with_schedules(entry, {"1": OTHER_DAY})
    await async_setup_entry(hass, entry)
    registry = er.async_get(hass)
    event = registry.async_get_entity_id(
        "event", DOMAIN, f"{entry.entry_id}_scheduled_test"
    )
    if by_hand:
        registry.async_update_entity(event, disabled_by=None)
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert hass.states.get(event).state == "unknown"

    data = {"config_entry_id": entry.entry_id, "kind": "scheduled_test"}
    await _call(hass, "simulate_alarm", data)
    await hass.async_block_till_done()

    assert entry.runtime_data.alarm.test_active is True
    assert hass.states.get(event).attributes["event_type"] == "scheduled_test"


@pytest.mark.parametrize("placeholder", [False, True])
async def test_simulate_scheduled_test_before_its_event_is_loaded(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, placeholder: bool
) -> None:
    """Right after enabling the event by hand, it could not fire yet.

    Home Assistant 2026.12 writes a placeholder state until the entity is loaded, older
    versions write none.
    """
    entry = mock_config_entry
    await async_setup_entry(hass, entry)
    registry = er.async_get(hass)
    event = registry.async_get_entity_id(
        "event", DOMAIN, f"{entry.entry_id}_scheduled_test"
    )
    registry.async_update_entity(event, disabled_by=None)
    await hass.async_block_till_done()
    if placeholder:
        hass.states.async_set(event, STATE_UNAVAILABLE, {ATTR_RESTORED: True})
    state = hass.states.get(event)
    assert state is None or state.attributes[ATTR_RESTORED] is True

    data = {"config_entry_id": entry.entry_id, "kind": "scheduled_test"}
    with pytest.raises(ServiceValidationError) as error:
        await _call(hass, "simulate_alarm", data)

    assert error.value.translation_key == "scheduled_test_not_set_up"
    alarm = entry.runtime_data.alarm
    assert (alarm.active, alarm.test_active, alarm.simulated) == (False, False, False)


async def test_a_simulation_blocks_its_own_entry_only(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """With two people the other one can still reply."""
    aioclient_mock.get(OTHER_ACCEPT_URL)
    await async_setup_entry(hass, mock_config_entry)
    await async_setup_entry(hass, other_entry)

    await _call(hass, "simulate_alarm", {"config_entry_id": mock_config_entry.entry_id})
    await _call(hass, "accept", {"config_entry_id": other_entry.entry_id})

    assert other_entry.runtime_data.alarm.active is False
    assert aioclient_mock.call_count == 1
    assert OTHER_REPLY_ID in aioclient_mock.mock_calls[0][1].path


async def test_an_earlier_reply_stays_during_a_simulated_alarm(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A refused reply does not overwrite the result of the last real one."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(REJECT_URL)
    await async_setup_entry(hass, mock_config_entry)
    data = {"config_entry_id": mock_config_entry.entry_id}
    await _call(hass, "accept", data)
    reply = mock_config_entry.runtime_data.reply
    result = reply.last_result
    counters = (reply.attempts_total, reply.failed_total, reply.skipped_total)
    await _call(hass, "simulate_alarm", data)

    with pytest.raises(ServiceValidationError):
        await _call(hass, "reject", data)

    assert reply.last_result is result
    assert (
        reply.attempts_total,
        reply.failed_total,
        reply.skipped_total,
    ) == counters
    assert aioclient_mock.call_count == 1


async def test_a_waiting_reply_is_blocked_by_a_simulation_started_meanwhile(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The running request is sent; the one behind it is refused at its turn."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(REJECT_URL)
    await async_setup_entry(hass, mock_config_entry)
    data = {"config_entry_id": mock_config_entry.entry_id}
    client = mock_config_entry.runtime_data.reply

    started = asyncio.Event()
    release = asyncio.Event()
    session = async_get_reply_session(hass)
    original = session._request
    send = client.async_send
    queued: list[ReplyAction] = []

    async def _slow(*args: Any, **kwargs: Any) -> Any:
        started.set()
        await release.wait()
        return await original(*args, **kwargs)

    async def _send(action: ReplyAction, **kwargs: Any) -> Any:
        queued.append(action)
        return await send(action, **kwargs)

    with (
        patch.object(session, "_request", _slow),
        patch.object(client, "async_send", _send),
    ):
        first = hass.async_create_task(_call(hass, "accept", data))
        await started.wait()
        second = hass.async_create_task(_call(hass, "reject", data))
        await asyncio.sleep(0)
        # The second reply passed the first check and now waits for the lock.
        assert queued == [ReplyAction.ACCEPT, ReplyAction.REJECT]
        mock_config_entry.runtime_data.alarm.async_simulate()
        release.set()
        await first
        with pytest.raises(ServiceValidationError) as error:
            await second

    assert error.value.translation_key == "simulated_alarm_active"
    assert aioclient_mock.call_count == 1
    counters = (
        client.attempts_total,
        client.succeeded_total,
        client.failed_total,
        client.skipped_total,
    )
    assert counters == (1, 1, 0, 0)
    assert client.last_result is not None
    assert client.last_result.action is ReplyAction.ACCEPT
