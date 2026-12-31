# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actions of the FF Agent integration.

ff_agent.accept and ff_agent.reject reply to FF Agent. The others (reset_alarm,
reset_scheduled_test and simulate_alarm) only change the state in Home Assistant.
"""

from __future__ import annotations

import voluptuous as vol
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import service

from .const import (
    ATTR_KIND,
    ATTR_TRANSPORT,
    DOMAIN,
    KIND_MISSION,
    KIND_SCHEDULED_TEST,
    SERVICE_ACCEPT,
    SERVICE_REJECT,
    SERVICE_RESET_ALARM,
    SERVICE_RESET_SCHEDULED_TEST,
    SERVICE_SIMULATE_ALARM,
    SIMULATE_KINDS,
    TRANSPORTS,
)
from .models import ReplyAction
from .reply import async_send_reply

# The entry is named explicitly: one entry is one person, and a reply is personal.
ATTR_CONFIG_ENTRY_ID = "config_entry_id"

ACCEPT_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_TRANSPORT): vol.In(TRANSPORTS),
        vol.Inclusive(ATTR_LATITUDE, "location"): cv.latitude,
        vol.Inclusive(ATTR_LONGITUDE, "location"): cv.longitude,
    }
)
REJECT_SCHEMA = vol.Schema({vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string})
RESET_ALARM_SCHEMA = vol.Schema({vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string})
RESET_SCHEDULED_TEST_SCHEMA = vol.Schema(
    {vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string}
)
SIMULATE_ALARM_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_KIND, default=KIND_MISSION): vol.In(SIMULATE_KINDS),
    }
)


async def _async_accept(call: ServiceCall) -> None:
    """Accept the current mission for the person of the given entry."""
    entry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
    )
    location = None
    if ATTR_LATITUDE in call.data:
        location = (call.data[ATTR_LATITUDE], call.data[ATTR_LONGITUDE])
    await async_send_reply(
        call.hass,
        entry,
        ReplyAction.ACCEPT,
        transport=call.data.get(ATTR_TRANSPORT),
        location=location,
    )


async def _async_reject(call: ServiceCall) -> None:
    """Decline the current mission for the person of the given entry."""
    entry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
    )
    await async_send_reply(call.hass, entry, ReplyAction.REJECT)


async def _async_reset_alarm(call: ServiceCall) -> None:
    """Switch "mission active" of the given entry off. Nothing is sent to FF Agent."""
    entry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
    )
    entry.runtime_data.alarm.async_reset()


async def _async_reset_scheduled_test(call: ServiceCall) -> None:
    """Switch "scheduled test active" of the given entry off."""
    entry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
    )
    entry.runtime_data.alarm.async_reset_test()


async def _async_simulate_alarm(call: ServiceCall) -> None:
    """Simulate a mission or a scheduled test. Nothing is sent to FF Agent."""
    entry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
    )
    entry.runtime_data.alarm.async_simulate(
        scheduled_test=call.data[ATTR_KIND] == KIND_SCHEDULED_TEST
    )


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions. They are available even if no entry is loaded."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_ACCEPT,
        _async_accept,
        schema=ACCEPT_SCHEMA,
        supports_response=SupportsResponse.NONE,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REJECT,
        _async_reject,
        schema=REJECT_SCHEMA,
        supports_response=SupportsResponse.NONE,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RESET_ALARM,
        _async_reset_alarm,
        schema=RESET_ALARM_SCHEMA,
        supports_response=SupportsResponse.NONE,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RESET_SCHEDULED_TEST,
        _async_reset_scheduled_test,
        schema=RESET_SCHEDULED_TEST_SCHEMA,
        supports_response=SupportsResponse.NONE,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SIMULATE_ALARM,
        _async_simulate_alarm,
        schema=SIMULATE_ALARM_SCHEMA,
        supports_response=SupportsResponse.NONE,
    )
