"""Placeholder values shared by the tests. None of them is a real identifier."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Final

REPLY_ID: Final = "00000000-0000-4000-8000-000000000000"
OTHER_REPLY_ID: Final = "00000000-0000-4000-8000-000000000001"
REPLY_URL: Final = (
    f"https://www.ff-agent.com/app2/missionreplies/{REPLY_ID}/accept?transport=CAR"
)
OTHER_REPLY_URL: Final = (
    f"https://www.ff-agent.com/app2/missionreplies/{OTHER_REPLY_ID}/accept"
    "?transport=CAR"
)
WEBHOOK_ID: Final = "test-webhook-id-placeholder"
CLOUDHOOK_URL: Final = "https://hooks.nabu.casa/test-placeholder"
EXTERNAL_URL: Final = "https://example.com"
INTERNAL_URL: Final = "http://192.168.1.10:8123"
HEADER_TOKEN: Final = "test-header-token-placeholder-0123456789abcdef"

# Reply URLs without a query: the mock of the HTTP client matches any query.
ACCEPT_URL: Final = f"https://www.ff-agent.com/app2/missionreplies/{REPLY_ID}/accept"
REJECT_URL: Final = f"https://www.ff-agent.com/app2/missionreplies/{REPLY_ID}/reject"
OTHER_ACCEPT_URL: Final = (
    f"https://www.ff-agent.com/app2/missionreplies/{OTHER_REPLY_ID}/accept"
)
OTHER_WEBHOOK_ID: Final = "test-webhook-id-placeholder-other"

# An invented position and the entity that provides it. Not a real place.
LATITUDE: Final = 1.2345
LONGITUDE: Final = 6.789
LOCATION_ENTITY: Final = "person.test_person"
# Another invented position, for the coordinates typed in by hand.
MANUAL_LATITUDE: Final = 12.3456
MANUAL_LONGITUDE: Final = -65.4321
NEW_CLOUDHOOK_URL: Final = "https://hooks.nabu.casa/test-placeholder-new"

# ntfy: an invented topic and the entity of its subscription. Not real identifiers.
NTFY_TOPIC: Final = "0123456789abcdef0123456789abcdef"
OTHER_NTFY_TOPIC: Final = "fedcba9876543210fedcba9876543210"
NTFY_ENTITY_ID: Final = "event.ff_agent_alarm"
OTHER_NTFY_ENTITY_ID: Final = "event.ff_agent_alarm_other"
NTFY_SUBENTRY_ID: Final = "ntfy-subentry-placeholder"
OTHER_NTFY_SUBENTRY_ID: Final = "ntfy-subentry-placeholder-other"
NTFY_SERVER: Final = "https://ntfy.sh/"
NTFY_PUBLISH_URL: Final = f"https://ntfy.sh/{NTFY_TOPIC}/trigger"
OWN_NTFY_SERVER: Final = "https://ntfy.example.com/"

# A regular test time: 4 of the calls count as a test.
WEEKLY: Final[dict[str, Any]] = {
    "frequency": "weekly",
    "weekday": "wed",
    "time": "19:00:00",
    "duration": 5,
    "test_calls": 4,
}
# On another day than TEST_START: the entities of the regular tests exist, but no call
# at that time is a test.
OTHER_DAY: Final[dict[str, Any]] = {**WEEKLY, "weekday": "mon"}
# The start of a window of WEEKLY, 19:00 in Berlin.
TEST_START: Final = datetime(2026, 10, 14, 17, 0, tzinfo=UTC)

# The personal calendar: an invented address and invented credentials.
CALENDAR_ID: Final = "calendar-id-placeholder"
CALENDAR_URL: Final = f"https://api.ff-agent.com/app2/ical/{CALENDAR_ID}"
OTHER_CALENDAR_URL: Final = f"{CALENDAR_URL}-other"
CALENDAR_USERNAME: Final = "calendar-user-placeholder"
CALENDAR_PASSWORD: Final = "calendar-pässword-placeholder"
CALENDAR_DATA: Final = {
    "calendar_url": CALENDAR_URL,
    "calendar_username": CALENDAR_USERNAME,
    "calendar_password": CALENDAR_PASSWORD,
}
# What the user pastes: the address of the integrated authentication.
CALENDAR_QUERY: Final = (
    "?user=calendar-user-placeholder&pw=calendar-p%C3%A4ssword-placeholder"
)
CALENDAR_INPUT: Final = {"calendar_url": f"{CALENDAR_URL}{CALENDAR_QUERY}"}
OTHER_CALENDAR_INPUT: Final = {"calendar_url": f"{OTHER_CALENDAR_URL}{CALENDAR_QUERY}"}
