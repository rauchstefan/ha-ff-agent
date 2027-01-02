# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Data models of the FF Agent integration."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Literal

from homeassistant.config_entries import ConfigEntry

if TYPE_CHECKING:
    from .alarm import AlarmManager
    from .alarm_path import AlarmPathMonitor
    from .coordinator import CalendarCoordinator
    from .entry_store import EntryStore
    from .ntfy_source import NtfyAlarmSource
    from .reply import ReplyClient
    from .schedule import AlarmSchedule
    from .transport import TransportSelection

type BodyKind = Literal["empty", "json", "form", "text", "binary"]


@dataclass(frozen=True, slots=True)
class WebhookCall:
    """The shape of one incoming webhook call.

    Contains no values of the call (no header values, query values or body values),
    only names, types and lengths. That keeps mission data out of memory, logs and
    diagnostics even if FF Agent sends some.
    """

    received_at: datetime
    method: str
    content_type: str | None  # media type only, no parameters
    # Characters for a text body; for "binary" the bytes from the Content-Length header.
    body_length: int
    header_names: tuple[str, ...]  # sorted, lower case
    user_agent: str | None
    query_keys: tuple[str, ...]
    body_kind: BodyKind
    body_shape: Any

    def as_diagnostics(self) -> dict[str, Any]:
        """Return the call as JSON-serializable data for the diagnostics."""
        return {
            "received_at": self.received_at.isoformat(),
            "method": self.method,
            "content_type": self.content_type,
            "body_length": self.body_length,
            "header_names": list(self.header_names),
            "user_agent": self.user_agent,
            "query_keys": list(self.query_keys),
            "body_kind": self.body_kind,
            "body_shape": self.body_shape,
        }


@dataclass(frozen=True, slots=True)
class AlarmEvent:
    """A recognized alarm: a call that was not a duplicate.

    ``scheduled_test`` is True if it counts as a regular test (see schedule.py).

    It carries no mission data: the call only signals that there is an alarm. A later
    ``details`` field would be the place for mission details.
    """

    received_at: datetime
    scheduled_test: bool = False


@dataclass(eq=False, slots=True)
class CountedAlarm:
    """A real alarm in the counters, and whether it counts as accepted.

    Without a calendar it lives in memory only, until the alarm ends or the reply to it
    has arrived. With one the entry store keeps the alarms of the last days.
    """

    periods: Mapping[str, date]  # first days of the periods the alarm belongs to
    received_at: datetime  # UTC
    # Counted as accepted: by a reply through Home Assistant or by the calendar.
    accepted: bool = False
    # Declined through Home Assistant: its mission only counts again after it has been
    # missing in the calendar.
    hold: bool = False
    rejected_at: datetime | None = None  # when that was sent; not stored
    # Whether its mission is in the calendar; None before the first retrieval.
    listed: bool | None = None
    misses: int = 0  # retrievals in a row without the mission
    mission_start: datetime | None = None  # of the assigned mission
    # Minutes until a retrieval found the mission for the first time.
    listed_after_minutes: int | None = None


class ReplyAction(StrEnum):
    """The two replies to a mission; the value is the last part of the reply URL."""

    ACCEPT = "accept"
    REJECT = "reject"


@dataclass(frozen=True, slots=True)
class ReplyResult:
    """The outcome of one reply.

    Contains no URL and no reply ID: only what is needed to tell the user and the
    diagnostics what happened.
    """

    action: ReplyAction
    at: datetime
    success: bool
    status: int | None = None  # HTTP status, None if there was no response
    content_type: str | None = None  # media type of the response
    error_type: str | None = None  # class name of a connection error, never its text
    # True if the reply was not sent because the same reply had just succeeded.
    skipped: bool = False
    # True if FF Agent answered that no mission is open: nothing was recorded.
    no_mission: bool = False

    def as_diagnostics(self) -> dict[str, Any]:
        """Return the result as JSON-serializable data for the diagnostics."""
        return {
            "action": str(self.action),
            "at": self.at.isoformat(),
            "success": self.success,
            "status": self.status,
            "content_type": self.content_type,
            "error_type": self.error_type,
            "no_mission": self.no_mission,
        }


@dataclass(frozen=True, slots=True)
class TransportChoice:
    """A chosen mode of transport and the default of the options at that time."""

    value: str
    default: str


@dataclass(frozen=True, slots=True)
class NtfySubscription:
    """An ntfy subscription as read from the entity registry and the ntfy entry.

    Topic and entity ID are secrets (the entity ID contains the topic if the
    subscription has no display name): never log them.
    """

    entity_id: str
    entity_uuid: str
    topic: str | None  # None if it cannot be read
    server: str | None  # None if it cannot be read


@dataclass(frozen=True, slots=True)
class NtfyEventShape:
    """The shape of an accepted ntfy message, without any value."""

    received_at: datetime
    age_seconds: float
    message_length: int | None
    has_title: bool
    tags_count: int | None

    def as_diagnostics(self) -> dict[str, Any]:
        """Return the shape as JSON-serializable data for the diagnostics."""
        return {
            "received_at": self.received_at.isoformat(),
            "age_seconds": self.age_seconds,
            "message_length": self.message_length,
            "has_title": self.has_title,
            "tags_count": self.tags_count,
        }


@dataclass(slots=True)
class FFAgentData:
    """Runtime data of a config entry."""

    alarm: AlarmManager
    reply: ReplyClient
    store: EntryStore
    transport: TransportSelection
    schedules: dict[int, AlarmSchedule] = field(default_factory=dict)
    # The listener on the ntfy entity; None in webhook mode or without a valid entity.
    source: NtfyAlarmSource | None = None
    # None only until the setup has started it.
    path: AlarmPathMonitor | None = None
    # The personal calendar; None if it is not set up.
    calendar: CalendarCoordinator | None = None


type FFAgentConfigEntry = ConfigEntry[FFAgentData]
