# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Diagnostics for the FF Agent integration.

Secrets (reply ID, webhook ID, cloudhook URL, token, ntfy topic, the registry UUID
and the entity ID of the ntfy entity), the title, the location entity and the manual
coordinates are redacted (the chosen location source is not), and so are the address
and the credentials of the calendar, of which only numbers are shown. Of the last
webhook call and the last ntfy message only the shape is available, of the last reply
only the outcome: no address, no coordinates.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .alarm import AlarmManager
from .const import (
    CONF_ALARM_SOURCE,
    CONF_NTFY_ENTITY_UUID,
    CONF_NTFY_SERVER,
    CONF_REQUIRE_TOKEN,
    DEDUP_SECONDS,
    NTFY_DOMAIN,
    REPLY_REPEAT_GUARD_SECONDS,
    SOURCE_NTFY,
    SOURCE_WEBHOOK,
    TO_REDACT,
    WEBHOOK_ALLOWED_METHODS,
)
from .models import FFAgentConfigEntry, FFAgentData
from .webhook_url import async_get_webhook_url


def _stats(alarm: AlarmManager | None) -> dict[str, Any] | None:
    """Return the webhook counters and the shape of the last call."""
    if alarm is None:
        return None
    return {
        "calls_total": alarm.calls_total,
        "rejected_total": alarm.rejected_total,
        "last_call": alarm.last_call.as_diagnostics() if alarm.last_call else None,
    }


def _isoformat(value: datetime | None) -> str | None:
    """Return a time as JSON-serializable data."""
    return value.isoformat() if value else None


def _alarm(runtime_data: FFAgentData | None) -> dict[str, Any] | None:
    """Return the state and the counters of the alarm logic."""
    if runtime_data is None:
        return None
    alarm = runtime_data.alarm
    store = runtime_data.store
    return {
        "active": alarm.active,
        "simulated": alarm.simulated,
        "last_alarm": _isoformat(alarm.last_alarm),
        "active_until": _isoformat(alarm.active_until),
        "scheduled_test_active": alarm.test_active,
        "last_scheduled_test": _isoformat(alarm.last_scheduled_test),
        # The schedules themselves are part of the entry options.
        "schedules": {
            str(slot): {
                "window_start": _isoformat(store.window_start(slot)),
                "calls": store.count(slot),
            }
            for slot in runtime_data.schedules
        },
        # Counts since the last start or reload only, unlike the sensor "Total alarms".
        "alarms_total": alarm.alarms_total,
        "deduplicated_total": alarm.deduplicated_total,
        "dedup_seconds": DEDUP_SECONDS,
        "reset_minutes": alarm.reset_minutes,
    }


def _alarm_path(runtime_data: FFAgentData | None) -> dict[str, Any] | None:
    """Return the state of the alarm path, never an address or an identifier."""
    if runtime_data is None or runtime_data.path is None:
        return None
    return runtime_data.path.status.as_diagnostics()


def _reply(runtime_data: FFAgentData | None) -> dict[str, Any] | None:
    """Return the counters and the last result of the replies, never an address."""
    if runtime_data is None:
        return None
    reply = runtime_data.reply
    last = reply.last_result
    return {
        "attempts_total": reply.attempts_total,
        "succeeded_total": reply.succeeded_total,
        "failed_total": reply.failed_total,
        "no_mission_total": reply.no_mission_total,
        "skipped_total": reply.skipped_total,
        "repeat_guard_seconds": REPLY_REPEAT_GUARD_SECONDS,
        # Whether a choice replaces the default of the options, not which one.
        "transport_selected": runtime_data.transport.selected,
        "last_result": last.as_diagnostics() if last else None,
    }


def _webhook(hass: HomeAssistant, entry: FFAgentConfigEntry) -> dict[str, Any]:
    """Return the kind of the webhook URL, never the URL itself."""
    _, url_kind = async_get_webhook_url(hass, entry)
    return {
        "url_kind": str(url_kind),
        "allowed_methods": list(WEBHOOK_ALLOWED_METHODS),
        "require_token": entry.options.get(CONF_REQUIRE_TOKEN, False),
    }


def _ntfy(
    hass: HomeAssistant, entry: FFAgentConfigEntry, runtime_data: FFAgentData | None
) -> dict[str, Any]:
    """Return the state of the ntfy entity and the listener, never an identifier."""
    uuid = entry.data.get(CONF_NTFY_ENTITY_UUID)
    registry = er.async_get(hass)
    entity_id = er.async_resolve_entity_id(registry, uuid) if uuid else None
    registry_entry = registry.async_get(entity_id) if entity_id else None

    platform_ok = False
    disabled: bool | None = None
    available: bool | None = None
    if registry_entry is not None:
        platform_ok = (
            registry_entry.platform == NTFY_DOMAIN and registry_entry.domain == "event"
        )
        disabled = registry_entry.disabled
        state = hass.states.get(registry_entry.entity_id)
        available = state is not None and state.state != STATE_UNAVAILABLE

    result: dict[str, Any] = {
        "entity_found": registry_entry is not None,
        "entity_platform_ok": platform_ok,
        "entity_disabled": disabled,
        "entity_available": available,
        "server": entry.data.get(CONF_NTFY_SERVER),
    }
    if runtime_data is not None and runtime_data.source is not None:
        result.update(runtime_data.source.as_diagnostics())
    return result


def _calendar(runtime_data: FFAgentData | None) -> dict[str, Any] | None:
    """Return the state of the calendar retrieval; None without a calendar."""
    if runtime_data is None or runtime_data.calendar is None:
        return None
    return runtime_data.calendar.as_diagnostics()


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FFAgentConfigEntry
) -> dict[str, Any]:
    """Return the redacted diagnostics of a config entry."""
    source = entry.data.get(CONF_ALARM_SOURCE, SOURCE_WEBHOOK)
    # Not loaded (e.g. disabled or failed): there is no runtime data.
    runtime_data: FFAgentData | None = getattr(entry, "runtime_data", None)
    alarm = runtime_data.alarm if runtime_data else None

    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "alarm_source": source,
        "alarm_path": _alarm_path(runtime_data),
        "webhook": _webhook(hass, entry) if source == SOURCE_WEBHOOK else None,
        "ntfy": _ntfy(hass, entry, runtime_data) if source == SOURCE_NTFY else None,
        "stats": _stats(alarm),
        "alarm": _alarm(runtime_data),
        "reply": _reply(runtime_data),
        "calendar": _calendar(runtime_data),
    }
