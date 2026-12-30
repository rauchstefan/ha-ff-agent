"""Helpers shared by the tests."""

from __future__ import annotations

import sys
from collections.abc import Callable, Generator
from contextlib import contextmanager
from datetime import datetime
from enum import Enum
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant import components
from homeassistant.config_entries import ConfigSubentryDataWithId
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult, FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .const import (
    CALENDAR_DATA,
    CLOUDHOOK_URL,
    NTFY_ENTITY_ID,
    NTFY_SERVER,
    NTFY_SUBENTRY_ID,
    NTFY_TOPIC,
)

CLOUD_MODULE = "homeassistant.components.cloud"


class CloudNotAvailable(HomeAssistantError):
    """Stand-in for homeassistant.components.cloud.CloudNotAvailable."""


class CloudNotConnected(CloudNotAvailable):
    """Stand-in for homeassistant.components.cloud.CloudNotConnected."""


class CloudConnectionState(Enum):
    """Stand-in for homeassistant.components.cloud.CloudConnectionState."""

    CLOUD_CONNECTED = "cloud_connected"
    CLOUD_DISCONNECTED = "cloud_disconnected"


def _subscribe(listeners: list[Any], listener: Any) -> Callable[[], None]:
    """Add a listener and return the function that removes it."""
    listeners.append(listener)
    return lambda: listeners.remove(listener)


def fire_cloud_connection(cloud: dict[str, Any], connected: bool) -> None:
    """Report a connection change like the cloud integration does.

    The signal comes before the library changes its state, so "is_connected" keeps its
    value on purpose.
    """
    state = (
        CloudConnectionState.CLOUD_CONNECTED
        if connected
        else CloudConnectionState.CLOUD_DISCONNECTED
    )
    for target in list(cloud["connection_listeners"]):
        target(state)


def fire_cloudhooks(cloud: dict[str, Any], cloudhooks: dict[str, str]) -> None:
    """Report all cloudhooks (webhook ID -> URL), as after every change of one."""
    for webhook_id, on_change in list(cloud["cloudhook_listeners"]):
        url = cloudhooks.get(webhook_id)
        on_change({"webhook_id": webhook_id, "cloudhook_url": url} if url else None)


@contextmanager
def patch_cloud(
    hass: HomeAssistant,
    *,
    subscription: bool = True,
    connected: bool = True,
    cloudhook_url: str = CLOUDHOOK_URL,
) -> Generator[dict[str, Any]]:
    """Make the cloud integration look loaded.

    The real cloud integration cannot be imported in the test environment (its
    imports reach modules whose requirements are not installed), so a small stand-in
    module with the public helpers FF Agent uses replaces it.
    """
    mocks: dict[str, Any] = {
        "active_subscription": MagicMock(return_value=subscription),
        "is_connected": MagicMock(return_value=connected),
        "get_or_create": AsyncMock(return_value=cloudhook_url),
        "delete": AsyncMock(),
        "connection_listeners": [],
        "cloudhook_listeners": [],
    }

    def listen_connection(hass: HomeAssistant, target: Any) -> Callable[[], None]:
        return _subscribe(mocks["connection_listeners"], target)

    def listen_cloudhook(
        hass: HomeAssistant, webhook_id: str, on_change: Any
    ) -> Callable[[], None]:
        return _subscribe(mocks["cloudhook_listeners"], (webhook_id, on_change))

    module = ModuleType(CLOUD_MODULE)
    module.async_active_subscription = mocks["active_subscription"]
    module.async_is_connected = mocks["is_connected"]
    module.async_get_or_create_cloudhook = mocks["get_or_create"]
    module.async_delete_cloudhook = mocks["delete"]
    module.CloudConnectionState = CloudConnectionState
    module.async_listen_connection_change = listen_connection
    module.async_listen_cloudhook_change = listen_cloudhook
    # Used by the URL helpers of Home Assistant; there is no remote UI in the tests.
    module.async_remote_ui_url = MagicMock(side_effect=CloudNotAvailable)
    module.CloudNotAvailable = CloudNotAvailable
    module.CloudNotConnected = CloudNotConnected

    hass.config.components.add("cloud")
    try:
        with (
            patch.dict(sys.modules, {CLOUD_MODULE: module}),
            patch.object(components, "cloud", module, create=True),
        ):
            yield mocks
    finally:
        hass.config.components.remove("cloud")


async def async_setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add a config entry to Home Assistant and set it up."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def entry_with_schedules(
    entry: MockConfigEntry, schedules: dict[str, dict[str, Any]]
) -> MockConfigEntry:
    """Return a copy of the entry (not added yet) with regular test times."""
    return MockConfigEntry(
        domain=entry.domain,
        minor_version=entry.minor_version,
        title=entry.title,
        unique_id=entry.unique_id,
        data=dict(entry.data),
        options={**entry.options, "test_schedules": schedules},
    )


async def open_options(
    hass: HomeAssistant, entry: MockConfigEntry, step: str
) -> FlowResult:
    """Open the options of an entry and choose one of the menu items."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "init"
    assert result["menu_options"] == ["settings", "test_schedules", "calendar"]
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def skip_reply_check(hass: HomeAssistant, result: FlowResult) -> FlowResult:
    """Continue without the check of the reply URL, if the flow offers it."""
    if result["type"] is not FlowResultType.MENU or result["step_id"] not in (
        "reply_check",
        "reply_check_blocked",
    ):
        return result
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "reply_check_done"}
    )


def entry_with_calendar(entry: MockConfigEntry) -> MockConfigEntry:
    """Return a copy of the entry (not added yet) with a personal calendar."""
    return MockConfigEntry(
        domain=entry.domain,
        minor_version=entry.minor_version,
        title=entry.title,
        unique_id=entry.unique_id,
        data={**entry.data, **CALENDAR_DATA},
        options=dict(entry.options),
    )


def make_feed(*events: str) -> str:
    """Return an invented calendar; an event is given as its lines."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//invented//test//EN"]
    for number, event in enumerate(events):
        lines += ["BEGIN:VEVENT", f"UID:invented-{number}", event, "END:VEVENT"]
    return "\r\n".join([*lines, "END:VCALENDAR", ""])


def mission(start: str, title: str = "Invented keyword, Invented street 1") -> str:
    """Return the lines of a mission in the calendar."""
    return f"DTSTART:{start}\r\nSUMMARY:E: {title}"


def add_ntfy_entry(
    hass: HomeAssistant,
    topics: dict[str, str] | None = None,
    url: str = NTFY_SERVER,
) -> MockConfigEntry:
    """Add a config entry of the ntfy integration with one subentry per topic.

    The ntfy integration itself is never set up in the tests: only its config entry,
    its registry entries and its states are simulated.
    """
    if topics is None:
        topics = {NTFY_SUBENTRY_ID: NTFY_TOPIC}
    entry = MockConfigEntry(
        domain="ntfy",
        title="ntfy.sh",
        data={"url": url},
        subentries_data=[
            ConfigSubentryDataWithId(
                data={"topic": topic},
                subentry_id=subentry_id,
                subentry_type="topic",
                title="FF Agent Alarm",
                unique_id=topic,
            )
            for subentry_id, topic in topics.items()
        ],
    )
    entry.add_to_hass(hass)
    return entry


def add_ntfy_entity(
    hass: HomeAssistant,
    ntfy_entry: MockConfigEntry,
    subentry_id: str = NTFY_SUBENTRY_ID,
    entity_id: str = NTFY_ENTITY_ID,
    **kwargs: Any,
) -> er.RegistryEntry:
    """Register the event entity of an ntfy subscription."""
    return er.async_get(hass).async_get_or_create(
        "event",
        "ntfy",
        f"{subentry_id}_subscribe",
        config_entry=ntfy_entry,
        config_subentry_id=subentry_id,
        suggested_object_id=entity_id.split(".", 1)[1],
        **kwargs,
    )


def fire_ntfy(
    hass: HomeAssistant,
    timestamp: datetime | None = None,
    attributes: dict[str, Any] | None = None,
    entity_id: str = NTFY_ENTITY_ID,
) -> datetime:
    """Write a state like the ntfy event entity does for a message (GET /trigger)."""
    timestamp = timestamp or dt_util.utcnow()
    hass.states.async_set(
        entity_id,
        timestamp.isoformat(timespec="milliseconds"),
        {
            "event_type": "triggered",
            "message": "triggered",
            "topic": NTFY_TOPIC,
            **(attributes or {}),
        },
    )
    return timestamp
