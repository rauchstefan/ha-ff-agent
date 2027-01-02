# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Constants for the FF Agent integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from homeassistant.const import CONF_WEBHOOK_ID

DOMAIN: Final = "ff_agent"
NAME: Final = "FF Agent"

CONF_REPLY_ID: Final = "reply_id"
CONF_REPLY_HOST: Final = "reply_host"
CONF_CLOUDHOOK: Final = "cloudhook"  # bool
CONF_CLOUDHOOK_URL: Final = "cloudhook_url"  # str | None, secret
CONF_HEADER_TOKEN: Final = "header_token"  # str, secret, always generated
# CONF_WEBHOOK_ID and CONF_NAME come from homeassistant.const

CONF_REPLY_URL: Final = "reply_url"  # flow field only, never stored
CONF_REGENERATE_WEBHOOK: Final = "regenerate_webhook"  # flow field only

# Where the alarm comes from (ADR 0003). Exactly one source is active per entry.
CONF_ALARM_SOURCE: Final = "alarm_source"
SOURCE_WEBHOOK: Final = "webhook"
SOURCE_NTFY: Final = "ntfy"
ALARM_SOURCES: Final = (SOURCE_WEBHOOK, SOURCE_NTFY)  # choice in the reconfigure flow

# Menus of the config flow. The options are step IDs, the order is the display order
# (menus have no preselection, so the recommended option comes first).
# The check of the reply URL can be a real rejection: it is never the first option, and
# only the menu with the full warning (reply_check) offers it.
MENU_REPLY_CHECK: Final = ["reply_check_done", "reply_check_run"]
MENU_REPLY_CHECK_PASSED: Final = ["reply_check_done"]
MENU_REPLY_CHECK_FAILED: Final = [
    "reply_check_edit",
    "reply_check_done",
    "reply_check",
]
MENU_REPLY_CHECK_BLOCKED: Final = ["reply_check_done", "reply_check"]
MENU_ALARM_SOURCE: Final = ["cloud", "no_cloud"]
MENU_NO_CLOUD: Final = ["ntfy", "cloud", "own_address"]
MENU_CLOUD_SETUP: Final = ["cloud", "ntfy", "webhook_anyway"]
MENU_CLOUD_NOT_CONNECTED: Final = ["cloud", "ntfy"]
MENU_NTFY: Final = ["ntfy_find", "cloud"]

CONF_NTFY_ENTITY_UUID: Final = "ntfy_entity_uuid"  # registry UUID, secret
CONF_NTFY_TOPIC: Final = "ntfy_topic"  # secret
CONF_NTFY_SERVER: Final = "ntfy_server"  # only shown, not secret
CONF_NTFY_ENTITY: Final = "ntfy_entity"  # flow field only (entity ID), never stored
NTFY_PUBLISH_URL: Final = "ntfy_publish_url"  # placeholder, contains the topic

# Keys of the core integration ntfy. Not imported: homeassistant.components.ntfy
# imports aiontfy. Guarded by tests/test_ntfy_contract.py.
NTFY_DOMAIN: Final = "ntfy"
NTFY_SUBENTRY_TYPE: Final = "topic"
NTFY_CONF_TOPIC: Final = "topic"
NTFY_CONF_URL: Final = "url"
NTFY_DEFAULT_SERVER: Final = "https://ntfy.sh/"
NTFY_TOPIC_BYTES: Final = 16  # secrets.token_hex -> 32 characters, 128 bits
# A timestamp of the ntfy entity older than this is a restored value, not an alarm.
NTFY_MAX_EVENT_AGE_SECONDS: Final = 60

ISSUE_NTFY_ENTITY_MISSING: Final = "ntfy_entity_missing_{entry_id}"

# My Home Assistant links. Translations must not contain URLs (hassfest), so they are
# passed as description placeholders.
MY_CLOUD_URL: Final = "https://my.home-assistant.io/redirect/cloud/"
MY_NETWORK_URL: Final = "https://my.home-assistant.io/redirect/network/"
MY_NTFY_SETUP_URL: Final = (
    "https://my.home-assistant.io/redirect/config_flow_start/?domain=ntfy"
)
MY_NTFY_INTEGRATION_URL: Final = (
    "https://my.home-assistant.io/redirect/integration/?domain=ntfy"
)
# Screenshot in the dialogs of the calendar, a placeholder for the same reason.
CALENDAR_IMAGE_URL: Final = (
    "https://raw.githubusercontent.com/rauchstefan/ha-ff-agent/main/"
    "docs/assets/calendar-settings.png"
)

CONF_RESET_MINUTES: Final = "reset_minutes"
CONF_DEFAULT_TRANSPORT: Final = "default_transport"
CONF_LOCATION_ENTITY: Final = "location_entity"  # only for the source "entity"
# Where the location of an acceptance comes from. Options created before the source
# existed have none; reply.configured_location_source() derives it.
CONF_LOCATION_SOURCE: Final = "location_source"
CONF_LOCATION_LATITUDE: Final = "location_latitude"  # float, only for "manual"
CONF_LOCATION_LONGITUDE: Final = "location_longitude"  # float, only for "manual"
LOCATION_SOURCE_NONE: Final = "none"
LOCATION_SOURCE_HOME: Final = "home"  # position of Home Assistant, read when sending
LOCATION_SOURCE_MANUAL: Final = "manual"
LOCATION_SOURCE_ENTITY: Final = "entity"  # person or device tracker
# The order is the display order of the dropdown.
LOCATION_SOURCES: Final = (
    LOCATION_SOURCE_NONE,
    LOCATION_SOURCE_HOME,
    LOCATION_SOURCE_MANUAL,
    LOCATION_SOURCE_ENTITY,
)
DEFAULT_LOCATION_SOURCE: Final = LOCATION_SOURCE_NONE
# The options that belong to a location source; the others are kept when it changes.
LOCATION_VALUE_KEYS: Final = (
    CONF_LOCATION_ENTITY,
    CONF_LOCATION_LATITUDE,
    CONF_LOCATION_LONGITUDE,
)
LOCATION_OPTION_KEYS: Final = (CONF_LOCATION_SOURCE, *LOCATION_VALUE_KEYS)
CONF_REQUIRE_TOKEN: Final = "require_token"  # bool, default False (ADR 0002, 5.)

# Regular test times: options[CONF_TEST_SCHEDULES] maps the number ("1" to "3") to a
# schedule. The key is missing without a schedule.
CONF_TEST_SCHEDULES: Final = "test_schedules"
CONF_FREQUENCY: Final = "frequency"
CONF_WEEKDAY: Final = "weekday"  # homeassistant.const.WEEKDAYS
CONF_TIME: Final = "time"  # local time, "HH:MM:SS"
CONF_DURATION: Final = "duration"  # int, minutes
# So many calls in a window count as a test, the next one is real. Missing: all.
CONF_TEST_CALLS: Final = "test_calls"
CONF_LIMIT_ENABLED: Final = "limit_enabled"  # flow field only, never stored
CONF_SCHEDULE: Final = "schedule"  # flow field only, never stored
SCHEDULE_SLOTS: Final = (1, 2, 3)
FREQUENCY_WEEKLY: Final = "weekly"
FREQUENCY_LAST: Final = "last"
MONTHLY_ORDINALS: Final = {"first": 1, "second": 2, "third": 3, "fourth": 4}
# The order is the display order of the dropdown.
FREQUENCIES: Final = (FREQUENCY_WEEKLY, *MONTHLY_ORDINALS, FREQUENCY_LAST)
MIN_DURATION_MINUTES: Final = 1
MAX_DURATION_MINUTES: Final = 60
DEFAULT_DURATION_MINUTES: Final = 5
MIN_TEST_CALLS: Final = 1
MAX_TEST_CALLS: Final = 50
# A scheduled test started by the user has no window; it ends after this time.
SIMULATED_TEST_MINUTES: Final = 5

# Keys of the entities that belong to the regular test times.
KEY_SCHEDULED_TEST: Final = "scheduled_test"
KEY_LAST_SCHEDULED_TEST: Final = "last_scheduled_test"
KEY_SCHEDULED_TEST_CALLS: Final = "scheduled_test_calls_{slot}"
KEY_SIMULATE_SCHEDULED_TEST: Final = "simulate_scheduled_test"

# The binary sensor "alarm path connected" and its attributes.
KEY_ALARM_PATH_CONNECTED: Final = "alarm_path_connected"
ATTR_ALARM_PATH: Final = "alarm_path"
ATTR_REASON: Final = "reason"

# The select "mode of transport".
KEY_TRANSPORT: Final = "transport"

# The counters of the real alarms: one in total and one for each calendar period.
KEY_ALARMS_TOTAL: Final = "alarms_total"
KEY_ALARMS_PERIOD: Final = "alarms_{period}"
PERIOD_DAY: Final = "day"
PERIOD_MONTH: Final = "month"
PERIOD_YEAR: Final = "year"
ALARM_PERIODS: Final = (PERIOD_DAY, PERIOD_MONTH, PERIOD_YEAR)
# The same for the alarms that were accepted while they were active.
KEY_ACCEPTED_TOTAL: Final = "accepted_total"
KEY_ACCEPTED_PERIOD: Final = "accepted_{period}"
# The sensor that follows the personal calendar.
KEY_LAST_ACCEPTANCE: Final = "last_acceptance"
# The binary sensor of 1.2.0 that it replaced; the setup removes it.
KEY_OLD_LAST_MISSION_ACCEPTED: Final = "last_mission_accepted"

# Menus of the options flow; the options are step IDs in display order.
MENU_OPTIONS: Final = ["settings", "test_schedules", "calendar"]
MENU_CALENDAR: Final = ["calendar_setup", "calendar_remove"]
MENU_CALENDAR_CONFIRM: Final = ["calendar_save", "calendar_setup"]

# The personal calendar (ADR 0004): optional, all three values or none, all secret.
CONF_CALENDAR_URL: Final = "calendar_url"  # without a query
CONF_CALENDAR_USERNAME: Final = "calendar_username"
CONF_CALENDAR_PASSWORD: Final = "calendar_password"
CALENDAR_KEYS: Final = (
    CONF_CALENDAR_URL,
    CONF_CALENDAR_USERNAME,
    CONF_CALENDAR_PASSWORD,
)
CALENDAR_TIMEOUT_SECONDS: Final = 20
CALENDAR_MAX_BYTES: Final = 5 * 1024 * 1024
CALENDAR_IDLE_INTERVAL: Final = timedelta(hours=6)
# The interval up to an age of the last alarm; after that the idle interval applies.
CALENDAR_INTERVALS: Final = (
    (timedelta(minutes=15), timedelta(minutes=5)),
    (timedelta(hours=4), timedelta(minutes=15)),
    (timedelta(hours=24), timedelta(hours=1)),
)
# The first retrieval after an alarm. The random part spreads the load of a whole unit.
CALENDAR_ALARM_DELAY_SECONDS: Final = 120
CALENDAR_ALARM_JITTER_SECONDS: Final = 30
# The retrieval after a successful reply through Home Assistant.
CALENDAR_REPLY_DELAY_SECONDS: Final = 30
# Alarms that are remembered to find their mission; the latest one always is.
CALENDAR_ALARM_MAX_AGE: Final = timedelta(days=14)
CALENDAR_MAX_ALARMS: Final = 50
# A rejection without an active alarm is no longer for an alarm that is older than this.
CALENDAR_REJECT_MAX_AGE: Final = timedelta(hours=24)
# A mission belongs to an alarm if it starts within this time around it.
CALENDAR_MATCH_BEFORE: Final = timedelta(minutes=30)
CALENDAR_MATCH_AFTER: Final = timedelta(minutes=5)
# An acceptance is taken back after this number of retrievals without the mission.
CALENDAR_MISSES: Final = 2
# This many additional old missions mean that the filter in FF Agent was removed.
CALENDAR_FILTER_LIMIT: Final = 3
ISSUE_CALENDAR_FILTER: Final = "calendar_filter_{entry_id}"
# Limits for the pause that the server asks for with "Retry-After".
CALENDAR_MIN_RETRY_AFTER_SECONDS: Final = 60
CALENDAR_MAX_RETRY_AFTER_SECONDS: Final = 86400
# The kind of a calendar entry is in front of the first colon of its title.
CALENDAR_MISSION_PREFIX: Final = "E"

TOKEN_HEADER: Final = "X-FF-Agent-Token"
ISSUE_TOKEN_REJECTED: Final = "webhook_token_rejected_{entry_id}"

DEFAULT_RESET_MINUTES: Final = 30
MIN_RESET_MINUTES: Final = 1
MAX_RESET_MINUTES: Final = 1440
DEFAULT_TRANSPORT: Final = "car"
# The transports of the actions and the options are lower case, because translation
# keys must be (hassfest). FF Agent gets the upper case value. The three values are
# the ones the FF Agent web UI names for the optional parameter (research 3.7, A9).
TRANSPORT_API_VALUES: Final = {"car": "CAR", "feet": "FEET", "bicycle": "BICYCLE"}
TRANSPORTS: Final = tuple(TRANSPORT_API_VALUES)
# Entries from the first version stored the value for FF Agent as default transport.
LEGACY_TRANSPORTS: Final = {api: key for key, api in TRANSPORT_API_VALUES.items()}

# Calls within this time after the last recognized alarm are only counted (A3).
DEDUP_SECONDS: Final = 30

# Reply to FF Agent: GET <host>/app2/missionreplies/<reply_id>/<accept|reject> (A6).
REPLY_PATH: Final = "/app2/missionreplies/{reply_id}/{action}"
REPLY_TIMEOUT_SECONDS: Final = 10
# Without an open mission FF Agent answers a reply with this text. Only the beginning
# of an answer is searched for it.
REPLY_NO_MISSION_TEXT: Final = "kein passender Einsatz aktiv"
REPLY_MAX_BYTES: Final = 64 * 1024
# The voluntary check of the reply URL in the config flow (ADR 0002, 3.).
REPLY_CHECK_MAX_REDIRECTS: Final = 3
# A choice of the check this soon after its warning appeared is not deliberate: it is
# the second half of a double click on the dialog before.
REPLY_CHECK_MIN_DISPLAY_SECONDS: Final = 1.0
# The same reply (action and transport) right after a success is not sent a second time
# (double click).
REPLY_REPEAT_GUARD_SECONDS: Final = 10

# Values of the sensor "last reply".
REPLY_STATE_ACCEPTED: Final = "accepted"
REPLY_STATE_REJECTED: Final = "rejected"
REPLY_STATE_FAILED: Final = "failed"
REPLY_STATE_NO_MISSION: Final = "no_mission"
REPLY_OPTIONS: Final = (
    REPLY_STATE_ACCEPTED,
    REPLY_STATE_REJECTED,
    REPLY_STATE_FAILED,
    REPLY_STATE_NO_MISSION,
)

# Actions of the integration.
SERVICE_ACCEPT: Final = "accept"
SERVICE_REJECT: Final = "reject"
SERVICE_RESET_ALARM: Final = "reset_alarm"
SERVICE_SIMULATE_ALARM: Final = "simulate_alarm"
SERVICE_RESET_SCHEDULED_TEST: Final = "reset_scheduled_test"
ATTR_KIND: Final = "kind"
KIND_MISSION: Final = "mission"
KIND_SCHEDULED_TEST: Final = "scheduled_test"
SIMULATE_KINDS: Final = (KIND_MISSION, KIND_SCHEDULED_TEST)

# The automation trigger "ff_agent.alarm_received". It has a target, but no options.
TRIGGER_ALARM_RECEIVED: Final = "alarm_received"

ATTR_TRANSPORT: Final = "transport"
# Attribute of both event entities: True for a simulated alarm (Home Assistant only).
ATTR_SIMULATED: Final = "simulated"
# Data of the automation trigger: True if the event entity "scheduled test" fired. The
# event entities have no such attribute, their event type tells it.
ATTR_SCHEDULED_TEST: Final = "scheduled_test"

# Dispatcher signals of the alarm manager, one set per config entry.
SIGNAL_ALARM: Final = "ff_agent_alarm_{entry_id}"  # payload AlarmEvent
SIGNAL_ALARM_STATE: Final = "ff_agent_alarm_state_{entry_id}"
# Sent before SIGNAL_ALARM, so that an automation on the event finds the new count.
SIGNAL_ALARM_COUNT: Final = "ff_agent_alarm_count_{entry_id}"  # no payload
# A simulated alarm has its own signal, so that "last alarm" and the counters of the
# real alarms never see it.
# Payload: True if a scheduled test is simulated, False for a mission.
SIGNAL_SIMULATED_ALARM: Final = "ff_agent_simulated_alarm_{entry_id}"
SIGNAL_TEST_CALLS: Final = "ff_agent_test_calls_{entry_id}"  # no payload
# Dispatcher signal of the reply client, one per config entry.
SIGNAL_REPLY: Final = "ff_agent_reply_{entry_id}"  # payload ReplyResult
# Sent before SIGNAL_REPLY, so that an automation on "last reply" finds the new count.
SIGNAL_ACCEPTED_COUNT: Final = "ff_agent_accepted_count_{entry_id}"  # no payload

# Dispatcher signal of the alarm path monitor, one per config entry, no payload.
SIGNAL_ALARM_PATH: Final = "ff_agent_alarm_path_{entry_id}"

# The event types: one for each of the event entities "alarm" and "scheduled test".
EVENT_TYPE_ALARM: Final = "alarm"
EVENT_TYPE_SCHEDULED_TEST: Final = "scheduled_test"

# Device of a config entry. The manufacturer is neutral on purpose: this is an
# unofficial community project and must not name the vendor or operator of FF Agent.
MANUFACTURER: Final = "ha-ff-agent (inoffiziell)"
MODEL: Final = "FF Agent"

# Analysis of an incoming webhook call: only the shape is kept, never a value.
# A body longer than MAX_BODY_ANALYSIS_CHARS is cut before it is parsed, so a large
# JSON body is recorded as "text" (a cut-off JSON document cannot be parsed).
MAX_BODY_ANALYSIS_CHARS: Final = 65536
MAX_SHAPE_DEPTH: Final = 5
MAX_SHAPE_KEYS: Final = 50
MAX_NAME_CHARS: Final = 64  # longest header name, query key or body key that is kept
MAX_USER_AGENT_CHARS: Final = 120
MAX_CONTENT_TYPE_CHARS: Final = 100  # media type only, without parameters

DEFAULT_REPLY_HOST: Final = "www.ff-agent.com"
WEBHOOK_ALLOWED_METHODS: Final = ("GET", "POST")  # exactly what FF Agent offers [G]

TO_REDACT: Final = {
    CONF_REPLY_ID,
    CONF_WEBHOOK_ID,
    CONF_CLOUDHOOK_URL,
    "webhook_url",
    CONF_HEADER_TOKEN,
    *CALENDAR_KEYS,
    "unique_id",
    "title",
    CONF_LOCATION_ENTITY,
    # Coordinates are personal data.
    CONF_LOCATION_LATITUDE,
    CONF_LOCATION_LONGITUDE,
    CONF_NTFY_TOPIC,
    CONF_NTFY_ENTITY_UUID,
    CONF_NTFY_ENTITY,
    NTFY_PUBLISH_URL,
    # The entity ID of the ntfy entity contains the topic if it has no display name.
    "entity_id",
}

# Hints about functions that came with an update, see features.py. The entry data holds
# the keys of the functions that need no hint (anymore).
CONF_KNOWN_FEATURES: Final = "known_features"  # list[str], not secret
ISSUE_NEW_FEATURE: Final = "new_feature_{key}_{entry_id}"
# The frontend opens this page of its own instead of an external one.
URL_INTEGRATION: Final = f"homeassistant://config/integrations/integration/{DOMAIN}"
