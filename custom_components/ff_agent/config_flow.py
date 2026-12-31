# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Config flow, reconfigure flow and options flow for the FF Agent integration.

The config flow first asks for the reply URL and offers to check it, then asks for what
is sent with an acceptance (transport and location source, step "reply_settings"), then
how the alarm reaches Home Assistant (ADR 0003): through Home Assistant Cloud or an own
internet address (a webhook), or through the free service ntfy. Each path is a guide
with numbered steps, and the user can switch between the paths at any time.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.components import webhook
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_NAME, CONF_WEBHOOK_ID, WEEKDAYS
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .alarm import clamp_reset_minutes
from .calendar_feed import (
    CalendarAccess,
    CalendarAuthError,
    CalendarClient,
    CalendarError,
    CalendarFeed,
    CalendarFormatError,
    InvalidCalendarUrl,
    MissingCalendarCredentials,
    calendar_access,
    parse_calendar_input,
)
from .const import (
    ALARM_SOURCES,
    CALENDAR_IMAGE_URL,
    CALENDAR_KEYS,
    CONF_ALARM_SOURCE,
    CONF_CALENDAR_URL,
    CONF_CLOUDHOOK,
    CONF_CLOUDHOOK_URL,
    CONF_DEFAULT_TRANSPORT,
    CONF_DURATION,
    CONF_FREQUENCY,
    CONF_HEADER_TOKEN,
    CONF_KNOWN_FEATURES,
    CONF_LIMIT_ENABLED,
    CONF_LOCATION_ENTITY,
    CONF_LOCATION_LATITUDE,
    CONF_LOCATION_LONGITUDE,
    CONF_LOCATION_SOURCE,
    CONF_NTFY_ENTITY,
    CONF_NTFY_ENTITY_UUID,
    CONF_NTFY_SERVER,
    CONF_NTFY_TOPIC,
    CONF_REGENERATE_WEBHOOK,
    CONF_REPLY_HOST,
    CONF_REPLY_ID,
    CONF_REPLY_URL,
    CONF_REQUIRE_TOKEN,
    CONF_RESET_MINUTES,
    CONF_SCHEDULE,
    CONF_TEST_CALLS,
    CONF_TEST_SCHEDULES,
    CONF_TIME,
    CONF_WEEKDAY,
    DEFAULT_DURATION_MINUTES,
    DEFAULT_LOCATION_SOURCE,
    DEFAULT_RESET_MINUTES,
    DEFAULT_TRANSPORT,
    DOMAIN,
    FREQUENCIES,
    FREQUENCY_WEEKLY,
    ISSUE_NTFY_ENTITY_MISSING,
    ISSUE_TOKEN_REJECTED,
    LOCATION_OPTION_KEYS,
    LOCATION_SOURCE_ENTITY,
    LOCATION_SOURCE_MANUAL,
    LOCATION_SOURCES,
    LOCATION_VALUE_KEYS,
    MAX_DURATION_MINUTES,
    MAX_RESET_MINUTES,
    MAX_TEST_CALLS,
    MENU_ALARM_SOURCE,
    MENU_CALENDAR,
    MENU_CALENDAR_CONFIRM,
    MENU_CLOUD_NOT_CONNECTED,
    MENU_CLOUD_SETUP,
    MENU_NO_CLOUD,
    MENU_NTFY,
    MENU_OPTIONS,
    MENU_REPLY_CHECK,
    MENU_REPLY_CHECK_BLOCKED,
    MENU_REPLY_CHECK_FAILED,
    MENU_REPLY_CHECK_PASSED,
    MIN_DURATION_MINUTES,
    MIN_RESET_MINUTES,
    MIN_TEST_CALLS,
    MY_CLOUD_URL,
    MY_NETWORK_URL,
    MY_NTFY_INTEGRATION_URL,
    MY_NTFY_SETUP_URL,
    NAME,
    NTFY_CONF_URL,
    NTFY_DEFAULT_SERVER,
    NTFY_DOMAIN,
    NTFY_PUBLISH_URL,
    REPLY_CHECK_MIN_DISPLAY_SECONDS,
    SCHEDULE_SLOTS,
    SOURCE_NTFY,
    SOURCE_WEBHOOK,
    TOKEN_HEADER,
    TRANSPORTS,
)
from .entry_store import async_get_entry_store
from .features import all_feature_keys
from .models import NtfySubscription
from .ntfy_source import (
    async_describe_entity,
    async_find_subscription_by_topic,
    async_generate_topic,
    ntfy_publish_url,
)
from .reply import (
    ReplyCheckError,
    ReplyConnectionError,
    async_check_reply_url,
    configured_location_source,
    configured_transport,
    home_position,
    valid_latitude,
    valid_longitude,
)
from .reply_url import (
    InvalidReplyUrl,
    ReplyTarget,
    parse_reply_input,
    reply_unique_id,
)
from .schedule import AlarmSchedule, parse_schedules
from .webhook_url import (
    CloudhookUnavailable,
    Reachability,
    UrlKind,
    async_cloudhook_lost,
    async_create_webhook_url,
    async_delete_cloudhook,
    async_get_webhook_url,
    async_local_webhook_url,
    async_probe_reachability,
)

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME, default=NAME): str,
        vol.Required(CONF_REPLY_URL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        ),
    }
)

# A number box in the UI; the value arrives as float and is stored as int.
RESET_MINUTES_VALIDATOR = vol.All(
    NumberSelector(
        NumberSelectorConfig(
            min=MIN_RESET_MINUTES,
            max=MAX_RESET_MINUTES,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement="min",
        )
    ),
    vol.Coerce(int),
    vol.Range(min=MIN_RESET_MINUTES, max=MAX_RESET_MINUTES),
)

# The fields of a regular test time. Numbers are stored as int as well.
DURATION_VALIDATOR = vol.All(
    NumberSelector(
        NumberSelectorConfig(
            min=MIN_DURATION_MINUTES,
            max=MAX_DURATION_MINUTES,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement="min",
        )
    ),
    vol.Coerce(int),
    vol.Range(min=MIN_DURATION_MINUTES, max=MAX_DURATION_MINUTES),
)

TEST_CALLS_VALIDATOR = vol.All(
    NumberSelector(
        NumberSelectorConfig(
            min=MIN_TEST_CALLS,
            max=MAX_TEST_CALLS,
            step=1,
            mode=NumberSelectorMode.BOX,
        )
    ),
    vol.Coerce(int),
    vol.Range(min=MIN_TEST_CALLS, max=MAX_TEST_CALLS),
)

SCHEDULE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_FREQUENCY): SelectSelector(
            SelectSelectorConfig(
                options=list(FREQUENCIES),
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="frequency",
            )
        ),
        vol.Required(CONF_WEEKDAY): SelectSelector(
            SelectSelectorConfig(
                options=list(WEEKDAYS),
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="weekday",
            )
        ),
        vol.Required(CONF_TIME): TimeSelector(),
        vol.Required(CONF_DURATION): DURATION_VALIDATOR,
        vol.Required(CONF_LIMIT_ENABLED, default=False): BooleanSelector(),
        # Only needed with the limit; the step checks that.
        vol.Optional(CONF_TEST_CALLS): TEST_CALLS_VALIDATOR,
    }
)

TRANSPORT_SELECTOR = SelectSelector(
    SelectSelectorConfig(options=list(TRANSPORTS), translation_key="transport")
)

LOCATION_SELECTOR = EntitySelector(
    EntitySelectorConfig(domain=["person", "device_tracker"])
)

LOCATION_SOURCE_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=list(LOCATION_SOURCES),
        mode=SelectSelectorMode.DROPDOWN,
        translation_key="location_source",
    )
)

# Decimal degrees with as many places as the user types. No minimum and maximum here:
# the selector would refuse a value outside of the range with a generic error, the
# step checks it and shows a message at the field.
COORDINATE_SELECTOR = NumberSelector(
    NumberSelectorConfig(step="any", mode=NumberSelectorMode.BOX)
)

MANUAL_LOCATION_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_LOCATION_LATITUDE): COORDINATE_SELECTOR,
        vol.Required(CONF_LOCATION_LONGITUDE): COORDINATE_SELECTOR,
    }
)

ENTITY_LOCATION_SCHEMA = vol.Schema(
    {vol.Required(CONF_LOCATION_ENTITY): LOCATION_SELECTOR}
)

ALARM_SOURCE_SELECTOR = SelectSelector(
    SelectSelectorConfig(options=list(ALARM_SOURCES), translation_key="alarm_source")
)

# The UI only offers event entities of ntfy; the flow checks the choice again.
NTFY_ENTITY_SELECTOR = EntitySelector(
    EntitySelectorConfig(integration=NTFY_DOMAIN, domain="event")
)

# The address contains the password, so the UI hides it like one.
CALENDAR_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CALENDAR_URL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="off")
        ),
    }
)

# Kinds of a webhook URL that FF Agent cannot reach from the internet.
UNREACHABLE_KINDS = (UrlKind.INTERNAL, UrlKind.PATH_ONLY)

# Shown instead of the ntfy entity when the entry has none.
NO_VALUE = "–"

# Closing text when the chosen ntfy entity differs from the address the guide showed.
NTFY_OTHER_ADDRESS = "ntfy_other_address"


def _link_placeholders() -> dict[str, str]:
    """Return the My Home Assistant links that the texts use as placeholders."""
    return {
        "cloud_url": MY_CLOUD_URL,
        "network_url": MY_NETWORK_URL,
        "ntfy_setup_url": MY_NTFY_SETUP_URL,
        "ntfy_integration_url": MY_NTFY_INTEGRATION_URL,
    }


def _default_options() -> dict[str, Any]:
    """Return the options of a new entry."""
    return {
        CONF_RESET_MINUTES: DEFAULT_RESET_MINUTES,
        CONF_DEFAULT_TRANSPORT: DEFAULT_TRANSPORT,
        CONF_REQUIRE_TOKEN: False,
    }


def _reconfigure_schema(current_source: str) -> vol.Schema:
    """Return the reconfigure form; the alarm source starts with the current one.

    The reply URL is optional: an empty field means "unchanged". The stored reply URL
    is a secret and is never shown, so the field is never pre-filled.
    """
    return vol.Schema(
        {
            vol.Optional(CONF_REPLY_URL): TextSelector(
                TextSelectorConfig(type=TextSelectorType.TEXT)
            ),
            vol.Required(
                CONF_ALARM_SOURCE, default=current_source
            ): ALARM_SOURCE_SELECTOR,
            vol.Optional(CONF_REGENERATE_WEBHOOK, default=False): BooleanSelector(),
        }
    )


@callback
def _home_suggestion(hass: HomeAssistant) -> dict[str, float]:
    """Return the home position as the suggestion for the manual coordinates."""
    if (home := home_position(hass)) is None:
        return {}
    return {CONF_LOCATION_LATITUDE: home[0], CONF_LOCATION_LONGITUDE: home[1]}


class LocationStepsMixin:
    """The follow-up steps of the location source, shared by both flows.

    Only the sources "manual" and "entity" need a second question. The mixin belongs
    in front of a flow handler (it uses ``async_show_form`` and
    ``add_suggested_values_to_schema``). The flow remembers the chosen source in
    ``_location_source`` and has to provide two methods:

    - ``_location_suggestions()`` returns the values the follow-up forms start with.
    - ``_async_location_chosen(values)`` continues with the options of the chosen
      source (``values`` is empty for the sources none and home).

    Coordinates and the location entity are personal data and are never logged.
    """

    _location_source: str = DEFAULT_LOCATION_SOURCE

    async def _async_choose_location(self, source: str) -> ConfigFlowResult:
        """Go to the follow-up step of the source, or finish if it needs none."""
        self._location_source = source
        if source == LOCATION_SOURCE_MANUAL:
            return await self.async_step_location_manual()
        if source == LOCATION_SOURCE_ENTITY:
            return await self.async_step_location_entity()
        return await self._async_location_chosen({})

    async def async_step_location_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for latitude and longitude; invalid values show an error."""
        errors: dict[str, str] = {}
        if user_input is not None:
            latitude = user_input[CONF_LOCATION_LATITUDE]
            longitude = user_input[CONF_LOCATION_LONGITUDE]
            if not valid_latitude(latitude):
                errors[CONF_LOCATION_LATITUDE] = "invalid_latitude"
            if not valid_longitude(longitude):
                errors[CONF_LOCATION_LONGITUDE] = "invalid_longitude"
            if not errors:
                return await self._async_location_chosen(
                    {
                        CONF_LOCATION_LATITUDE: float(latitude),
                        CONF_LOCATION_LONGITUDE: float(longitude),
                    }
                )

        # After a mistake the form keeps what the user typed.
        suggested = user_input or self._location_suggestions()
        return self.async_show_form(
            step_id="location_manual",
            data_schema=self.add_suggested_values_to_schema(
                MANUAL_LOCATION_SCHEMA, suggested
            ),
            errors=errors,
        )

    async def async_step_location_entity(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the person or device tracker (a required field here)."""
        if user_input is not None:
            return await self._async_location_chosen(
                {CONF_LOCATION_ENTITY: user_input[CONF_LOCATION_ENTITY]}
            )

        return self.async_show_form(
            step_id="location_entity",
            data_schema=self.add_suggested_values_to_schema(
                ENTITY_LOCATION_SCHEMA, self._location_suggestions()
            ),
        )


class CalendarStepsMixin:
    """The form for the personal calendar, shared by the options and the reauth flow.

    The mixin belongs in front of a flow handler. Neither stored values nor the last
    input are ever shown. After a mistake the field is empty: the address without its
    credentials would only lead to the next error.
    """

    # The checked access and its content, until the user saves it.
    _calendar: CalendarAccess | None = None
    _feed: CalendarFeed | None = None

    async def _async_check_calendar(
        self, entry: ConfigEntry, user_input: dict[str, Any]
    ) -> dict[str, str]:
        """Check the input with a trial retrieval; return the errors of the form."""
        self._calendar = self._feed = None
        try:
            access = parse_calendar_input(user_input[CONF_CALENDAR_URL])
        except InvalidCalendarUrl:
            return {CONF_CALENDAR_URL: "invalid_calendar_url"}
        except MissingCalendarCredentials:
            return {CONF_CALENDAR_URL: "calendar_credentials_missing"}
        if any(
            other.entry_id != entry.entry_id
            and other.data.get(CONF_CALENDAR_URL) == access.url
            for other in self.hass.config_entries.async_entries(DOMAIN)
        ):
            # Otherwise the missions of one person would count for another one.
            return {CONF_CALENDAR_URL: "calendar_in_use"}

        try:
            feed = await CalendarClient(self.hass, access).async_fetch()
        except CalendarAuthError:
            return {"base": "calendar_auth_failed"}
        except CalendarFormatError:
            return {"base": "calendar_invalid"}
        except CalendarError:
            return {"base": "calendar_unreachable"}
        self._calendar = access
        self._feed = feed
        return {}

    @callback
    def _async_show_calendar_form(
        self,
        step_id: str,
        errors: dict[str, str],
        placeholders: dict[str, str] | None = None,
    ) -> ConfigFlowResult:
        """Show the empty form."""
        return self.async_show_form(
            step_id=step_id,
            data_schema=CALENDAR_SCHEMA,
            errors=errors,
            description_placeholders={
                "calendar_image_url": CALENDAR_IMAGE_URL,
                **(placeholders or {}),
            },
        )


class FFAgentConfigFlow(
    CalendarStepsMixin, LocationStepsMixin, ConfigFlow, domain=DOMAIN
):
    """Handle the config flow for FF Agent.

    One config entry stands for one person. The only request to FF Agent is the check
    of the reply URL, and only if the user chooses it: with an open mission it would be
    a real rejection. The steps of the alarm
    paths are shared by the config flow and the reconfigure flow; only the closing
    step differs (``self.source``).
    """

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Initialize the state of the flow."""
        self._name = NAME
        self._reply_data: dict[str, Any] = {}  # reply ID and host of a new entry
        self._reply_options: dict[str, Any] = {}  # transport, location of a new entry
        self._reply_updates: dict[str, Any] = {}  # reconfigure: changed reply data
        self._unique_id: str | None = None  # reconfigure: unique ID after the change
        self._webhook_id = ""
        self._header_token = ""
        self._regenerate = False
        self._ntfy_topic: str | None = None
        # The URL for FF Agent that the ntfy guide showed last (a secret, never logged).
        self._shown_ntfy_url: str | None = None
        self._cloud_attempts = 0  # unsuccessful checks in the cloud path
        # The reply URL to check, and the form it comes from (to correct it).
        self._reply_target: ReplyTarget | None = None
        self._form_input: dict[str, Any] | None = None
        self._check_status = 0  # HTTP status of the last failed check
        self._check_result: str | None = None  # passed, failed or unreachable
        self._check_task: asyncio.Task[None] | None = None  # the check under way
        # When the menu with the warning appeared (loop time), until it is used.
        self._check_offered_at: float | None = None
        # reconfigure: updates, unique ID, alarm source, regenerate; used after the
        # check of the reply URL.
        self._reconfigure_choice: tuple[dict[str, Any], str | None, str, bool] = (
            {},
            None,
            SOURCE_WEBHOOK,
            False,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> FFAgentOptionsFlow:
        """Return the options flow; it reloads the entry when the options change."""
        return FFAgentOptionsFlow()

    @property
    def _reconfiguring(self) -> bool:
        """Return whether the flow changes an existing entry."""
        return self.source == SOURCE_RECONFIGURE

    # --- Setup and the first question -----------------------

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the name and the reply URL; the duplicate check comes first."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                target = parse_reply_input(user_input[CONF_REPLY_URL])
            except InvalidReplyUrl:
                errors[CONF_REPLY_URL] = "invalid_reply_url"
            else:
                await self.async_set_unique_id(reply_unique_id(target.reply_id))
                self._abort_if_unique_id_configured()

                self._name = user_input[CONF_NAME].strip() or NAME
                self._reply_data = {
                    CONF_REPLY_ID: target.reply_id,
                    CONF_REPLY_HOST: target.host,
                }
                # Both are created for every entry, also in ntfy mode: a later switch
                # to the webhook then needs no special case.
                self._webhook_id = webhook.async_generate_id()
                self._header_token = secrets.token_urlsafe(32)
                self._reply_target = target
                self._form_input = user_input
                return await self.async_step_reply_check()

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, user_input or self._form_input
            ),
            errors=errors,
        )

    # --- The voluntary check of the reply URL -----------------------

    @callback
    def _alarm_running(self) -> bool:
        """Return whether an alarm is active in any entry, also a regular test.

        A new entry or a new reply URL has no alarm of its own yet, so the alarms of
        all entries count. A mission is probably open then, and the check would be a
        real rejection.
        """
        return any(
            entry.runtime_data.alarm.active or entry.runtime_data.alarm.test_active
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.state is ConfigEntryState.LOADED
        )

    @property
    def _check_running(self) -> bool:
        """Return whether the request of a check is under way."""
        return self._check_task is not None and not self._check_task.done()

    async def _async_end_check(self) -> None:
        """Leave the check: a late click on it does nothing any more."""
        self._check_offered_at = None
        if self._check_task is not None:
            await asyncio.wait([self._check_task])

    async def _async_check_reply_url(self, target: ReplyTarget) -> None:
        """Check the reply URL once and keep the result for all callers."""
        # Also the result of a check that did not end: the call may have arrived.
        self._check_result = "unreachable"
        try:
            await async_check_reply_url(self.hass, target)
        except ReplyConnectionError:
            return
        except ReplyCheckError as err:
            self._check_status = err.status
            self._check_result = "failed"
            return
        self._check_result = "passed"

    async def _async_show_check_result(self) -> ConfigFlowResult:
        """Show the result of the last check; nothing is sent here."""
        if self._check_result == "passed":
            return await self.async_step_reply_check_passed()
        if self._check_result == "failed":
            return await self.async_step_reply_check_failed()
        return await self.async_step_reply_check_unreachable()

    @callback
    def async_remove(self) -> None:
        """Stop a check that is under way when the dialog is closed."""
        if self._check_task is not None:
            self._check_task.cancel()
        super().async_remove()

    async def async_step_reply_check(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer the check of the reply URL; nothing is sent here."""
        if self._check_task is not None and self._check_running:
            # The dialog was opened again while the check is under way.
            await asyncio.wait([self._check_task])
            return await self._async_show_check_result()
        if self._alarm_running():
            self._check_offered_at = None
            return await self.async_step_reply_check_blocked()
        if self._check_offered_at is None:
            # Showing the same menu again does not restart the waiting time.
            self._check_offered_at = self.hass.loop.time()
        return self.async_show_menu(
            step_id="reply_check", menu_options=MENU_REPLY_CHECK
        )

    async def async_step_reply_check_blocked(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """An alarm is active: the check is not possible now."""
        return self.async_show_menu(
            step_id="reply_check_blocked", menu_options=MENU_REPLY_CHECK_BLOCKED
        )

    async def async_step_reply_check_run(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Check the reply URL once. Only reached by choosing it in the menu.

        Each display of the menu with the warning allows one check, and only after a
        moment: the second half of a double click on the dialog before shows the menu
        again. A second click on the check waits for the first one. Home Assistant
        rejects a choice that the current menu does not offer; if the step is reached
        anyway, it only shows the last result. No result has this step ID, so reopening
        the dialog never sends anything.
        """
        if not self._check_running:
            offered_at = self._check_offered_at
            if offered_at is None or self._reply_target is None:
                if self._check_result is None:
                    return self.async_abort(reason="unknown")
                return await self._async_show_check_result()
            shown_for = self.hass.loop.time() - offered_at
            if shown_for < REPLY_CHECK_MIN_DISPLAY_SECONDS:
                return await self.async_step_reply_check()
            self._check_offered_at = None
            # An alarm may have started since the menu was shown.
            if self._alarm_running():
                return await self.async_step_reply_check_blocked()
            self._check_task = self.hass.async_create_task(
                self._async_check_reply_url(self._reply_target),
                "ff_agent check of the reply URL",
            )
        task = self._check_task
        assert task is not None
        # The task belongs to all callers: a cancelled one must not cancel it.
        await asyncio.wait([task])
        if not task.cancelled():
            task.result()
        return await self._async_show_check_result()

    async def async_step_reply_check_passed(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """FF Agent answered as expected."""
        return self.async_show_menu(
            step_id="reply_check_passed", menu_options=MENU_REPLY_CHECK_PASSED
        )

    async def async_step_reply_check_failed(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """FF Agent gave another answer: a wrong URL or an open mission."""
        return self.async_show_menu(
            step_id="reply_check_failed",
            menu_options=MENU_REPLY_CHECK_FAILED,
            description_placeholders={"status": str(self._check_status)},
        )

    async def async_step_reply_check_unreachable(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """There was no answer; the call may have arrived anyway."""
        return self.async_show_menu(
            step_id="reply_check_unreachable", menu_options=MENU_REPLY_CHECK_FAILED
        )

    async def async_step_reply_check_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Go back to the form with the last input of the user."""
        await self._async_end_check()
        if self._reconfiguring:
            return await self.async_step_reconfigure()
        return await self.async_step_user()

    async def async_step_reply_check_done(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Go on, after the check or without it."""
        await self._async_end_check()
        if self._reconfiguring:
            return await self._async_reconfigure_source(
                self._get_reconfigure_entry(), *self._reconfigure_choice
            )
        return await self.async_step_reply_settings()

    # --- What is sent with an acceptance -----------------------

    async def async_step_reply_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask what is sent with every acceptance: transport and location source.

        The values become the options of the new entry, the same ones the options flow
        shows later. Nothing is sent now. The sources "manual" and "entity" ask for the
        coordinates or the entity in a follow-up step. The location is personal data
        and is never logged.
        """
        if user_input is not None:
            self._reply_options = {
                CONF_DEFAULT_TRANSPORT: user_input[CONF_DEFAULT_TRANSPORT]
            }
            return await self._async_choose_location(user_input[CONF_LOCATION_SOURCE])

        return self.async_show_form(
            step_id="reply_settings",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DEFAULT_TRANSPORT, default=DEFAULT_TRANSPORT
                    ): TRANSPORT_SELECTOR,
                    vol.Required(
                        CONF_LOCATION_SOURCE, default=DEFAULT_LOCATION_SOURCE
                    ): LOCATION_SOURCE_SELECTOR,
                }
            ),
        )

    @callback
    def _location_suggestions(self) -> dict[str, Any]:
        """Suggest the home position of Home Assistant for the coordinates."""
        return _home_suggestion(self.hass)

    async def _async_location_chosen(self, values: dict[str, Any]) -> ConfigFlowResult:
        """Remember the location options and go on with the alarm source."""
        self._reply_options[CONF_LOCATION_SOURCE] = self._location_source
        self._reply_options.update(values)
        return await self.async_step_alarm_source()

    @callback
    def _new_entry_options(self) -> dict[str, Any]:
        """Return the options of the new entry: the defaults and the reply settings."""
        return {**_default_options(), **self._reply_options}

    async def async_step_alarm_source(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask whether the user has Home Assistant Cloud.

        A detected subscription only changes the text (a second step ID), never the
        choice: nothing happens until the user picks an option.
        """
        if async_probe_reachability(self.hass) is Reachability.CLOUD:
            return await self.async_step_alarm_source_cloud()
        return self._async_show_menu("alarm_source", MENU_ALARM_SOURCE)

    async def async_step_alarm_source_cloud(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask the same question with the text for a detected subscription."""
        return self._async_show_menu("alarm_source_cloud", MENU_ALARM_SOURCE)

    async def async_step_no_cloud(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Point to ntfy as the free alternative; cloud and own address stay open."""
        return self._async_show_menu("no_cloud", MENU_NO_CLOUD)

    @callback
    def _async_show_menu(
        self, step_id: str, menu_options: list[str]
    ) -> ConfigFlowResult:
        """Show a menu whose text may use the My Home Assistant links."""
        return self.async_show_menu(
            step_id=step_id,
            menu_options=menu_options,
            description_placeholders=_link_placeholders(),
        )

    # --- The cloud path (webhook) -----------------------

    async def async_step_own_address(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Use an own internet address: the cloud path detects it anyway."""
        return await self.async_step_cloud()

    async def async_step_cloud(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create the webhook URL if Home Assistant is reachable, else guide."""
        if async_probe_reachability(self.hass) is Reachability.NONE:
            self._cloud_attempts += 1
            if self._cloud_attempts > 1:
                # The second unsuccessful check shows what to look at.
                return await self.async_step_cloud_setup_retry()
            return await self.async_step_cloud_setup()

        try:
            url, kind, cloudhook = await async_create_webhook_url(
                self.hass, self._webhook_id
            )
        except CloudhookUnavailable:
            return await self.async_step_cloud_not_connected()
        except Exception as err:
            # Only the type is logged: the message may contain the URL.
            _LOGGER.error(
                "Unexpected error while creating the webhook URL: %s",
                type(err).__name__,
            )
            return self.async_abort(reason="unknown")
        return await self._async_finish_webhook(url, kind, cloudhook)

    async def async_step_cloud_setup(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Guide through setting up Home Assistant Cloud, without a dead end."""
        return self._async_show_menu("cloud_setup", MENU_CLOUD_SETUP)

    async def async_step_cloud_setup_retry(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Still not reachable: show what to check."""
        return self._async_show_menu("cloud_setup_retry", MENU_CLOUD_SETUP)

    async def async_step_cloud_not_connected(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The subscription is active, but the cloud is not connected."""
        return self._async_show_menu("cloud_not_connected", MENU_CLOUD_NOT_CONNECTED)

    async def async_step_webhook_anyway(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Save with a local address: replies work, alarms can be added later."""
        url, kind = async_local_webhook_url(self.hass, self._webhook_id)
        return await self._async_finish_webhook(url, kind, False)

    async def _async_finish_webhook(
        self, url: str, kind: UrlKind, cloudhook: bool
    ) -> ConfigFlowResult:
        """Create the entry, or update it in the reconfigure flow."""
        webhook_data = {
            CONF_ALARM_SOURCE: SOURCE_WEBHOOK,
            CONF_WEBHOOK_ID: self._webhook_id,
            CONF_CLOUDHOOK: cloudhook,
            CONF_CLOUDHOOK_URL: url if cloudhook else None,
            CONF_HEADER_TOKEN: self._header_token,
        }
        if not self._reconfiguring:
            if self._used_by_another_entry(None, self.unique_id):
                if cloudhook:
                    await self._async_delete_old_cloudhook(self._webhook_id)
                return self.async_abort(reason="already_configured")
            return self.async_create_entry(
                title=self._name,
                data={
                    **self._reply_data,
                    **webhook_data,
                    CONF_NTFY_ENTITY_UUID: None,
                    CONF_NTFY_TOPIC: None,
                    CONF_NTFY_SERVER: None,
                    CONF_KNOWN_FEATURES: all_feature_keys(),
                },
                options=self._new_entry_options(),
                description=kind,
                description_placeholders={**_link_placeholders(), "webhook_url": url},
            )

        entry = self._get_reconfigure_entry()
        if self._used_by_another_entry(entry, self._unique_id):
            if cloudhook and (
                self._webhook_id != entry.data[CONF_WEBHOOK_ID]
                or not entry.data.get(CONF_CLOUDHOOK_URL)
            ):
                # Created for this dialog only: the entry has another one or none.
                await self._async_delete_old_cloudhook(self._webhook_id)
            return self.async_abort(reason="already_configured")
        data = {**entry.data, **self._reply_updates, **webhook_data}
        if data == dict(entry.data) and self._unique_id == entry.unique_id:
            # Nothing changed: no reload (which would reset a running alarm).
            return self.async_abort(reason="reconfigure_successful")

        old_webhook_id = entry.data[CONF_WEBHOOK_ID]
        had_cloudhook = bool(entry.data.get(CONF_CLOUDHOOK))
        new_token = entry.data[CONF_HEADER_TOKEN] != self._header_token
        self._async_update(entry, data)
        if new_token:
            # The new token makes the hint about a rejected call obsolete.
            self._async_delete_issue(ISSUE_TOKEN_REJECTED, entry)
        self._async_delete_issue(ISSUE_NTFY_ENTITY_MISSING, entry)
        # A cloudhook that the entry does not use anymore is deleted. The new access
        # was created first, so a failure here leaves a working entry.
        if had_cloudhook and (old_webhook_id != self._webhook_id or not cloudhook):
            await self._async_delete_old_cloudhook(old_webhook_id)

        # This dialog is the only place that shows the new access. An address that
        # FF Agent cannot reach gets the text of "continue anyway".
        reason = "reconfigure_successful_new_webhook"
        if kind in UNREACHABLE_KINDS:
            reason = "reconfigure_successful_local"
        return self.async_abort(
            reason=reason,
            description_placeholders={
                **_link_placeholders(),
                "webhook_url": url,
                "token_header": TOKEN_HEADER,
                "token": self._header_token,
            },
        )

    # --- The ntfy path -----------------------

    async def async_step_ntfy(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the guide for ntfy with the topic and the URL for FF Agent."""
        return self.async_show_menu(
            step_id="ntfy",
            menu_options=MENU_NTFY,
            description_placeholders=self._ntfy_placeholders(),
        )

    async def async_step_ntfy_find(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Find the ntfy entity of the topic; without a hit ask for it."""
        errors: dict[str, str] = {}
        if (subscription := self._async_search(errors)) is not None:
            return await self._async_finish_ntfy(subscription)
        return self._async_show_ntfy_select(errors, None)

    async def async_step_ntfy_select(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Search again (empty field) or check the entity the user chose."""
        errors: dict[str, str] = {}
        chosen: str | None = None
        if user_input is not None:
            if chosen := user_input.get(CONF_NTFY_ENTITY):
                subscription = async_describe_entity(self.hass, chosen)
                if subscription is None:
                    errors[CONF_NTFY_ENTITY] = "ntfy_entity_invalid"
                elif self._ntfy_entity_in_use(subscription.entity_uuid):
                    errors["base"] = "ntfy_entity_in_use"
                else:
                    return await self._async_finish_ntfy(subscription)
            elif (subscription := self._async_search(errors)) is not None:
                return await self._async_finish_ntfy(subscription)
        return self._async_show_ntfy_select(errors, chosen)

    @callback
    def _async_show_ntfy_select(
        self, errors: dict[str, str], chosen: str | None
    ) -> ConfigFlowResult:
        """Show the form to choose the ntfy entity."""
        suggested = chosen or self._current_ntfy_entity_id()
        key = vol.Optional(
            CONF_NTFY_ENTITY,
            description={"suggested_value": suggested} if suggested else None,
        )
        return self.async_show_form(
            step_id="ntfy_select",
            data_schema=vol.Schema({key: NTFY_ENTITY_SELECTOR}),
            errors=errors,
            description_placeholders=self._ntfy_placeholders(),
        )

    @callback
    def _async_search(self, errors: dict[str, str]) -> NtfySubscription | None:
        """Search the entity by the topic; on failure fill ``errors``."""
        if not self.hass.config_entries.async_entries(NTFY_DOMAIN):
            errors["base"] = "ntfy_not_set_up"
            return None
        subscription = async_find_subscription_by_topic(self.hass, self._topic)
        if subscription is None:
            errors["base"] = "ntfy_entity_not_found"
            return None
        if self._ntfy_entity_in_use(subscription.entity_uuid):
            errors["base"] = "ntfy_entity_in_use"
            return None
        return subscription

    async def _async_finish_ntfy(
        self, subscription: NtfySubscription
    ) -> ConfigFlowResult:
        """Create the entry, or update it in the reconfigure flow.

        The chosen entity is the source of truth: its topic and server win over the
        generated topic. If its topic cannot be read, no URL is shown at all, because
        the generated topic would be a wrong one.
        """
        topic = subscription.topic
        server = subscription.server or NTFY_DEFAULT_SERVER
        ntfy_data = {
            CONF_ALARM_SOURCE: SOURCE_NTFY,
            CONF_NTFY_ENTITY_UUID: subscription.entity_uuid,
            CONF_NTFY_TOPIC: topic,
            CONF_NTFY_SERVER: server,
            # Dormant in ntfy mode, kept for a later switch back to the webhook.
            CONF_WEBHOOK_ID: self._webhook_id,
            CONF_HEADER_TOKEN: self._header_token,
            # No cloudhook in ntfy mode: an entry has exactly one open entrance.
            CONF_CLOUDHOOK: False,
            CONF_CLOUDHOOK_URL: None,
        }
        placeholders = _link_placeholders()
        if not topic:
            text = "ntfy_topic_unknown"
        elif (url := ntfy_publish_url(server, topic)) == self._shown_ntfy_url:
            # Short text: the guide showed exactly this URL, so it is not repeated.
            text = SOURCE_NTFY
        else:
            text = NTFY_OTHER_ADDRESS
            placeholders[NTFY_PUBLISH_URL] = url
        if not self._reconfiguring:
            if self._used_by_another_entry(None, self.unique_id):
                return self.async_abort(reason="already_configured")
            return self.async_create_entry(
                title=self._name,
                data={
                    **self._reply_data,
                    **ntfy_data,
                    CONF_KNOWN_FEATURES: all_feature_keys(),
                },
                options=self._new_entry_options(),
                description=text,
                description_placeholders=placeholders,
            )

        entry = self._get_reconfigure_entry()
        if self._used_by_another_entry(entry, self._unique_id):
            return self.async_abort(reason="already_configured")
        data = {**entry.data, **self._reply_updates, **ntfy_data}
        if data == dict(entry.data) and self._unique_id == entry.unique_id:
            # Nothing changed: no reload (which would reset a running alarm).
            return self.async_abort(reason="reconfigure_successful")

        old_webhook_id = entry.data[CONF_WEBHOOK_ID]
        had_cloudhook = bool(entry.data.get(CONF_CLOUDHOOK))
        self._async_update(entry, data)
        self._async_delete_issue(ISSUE_TOKEN_REJECTED, entry)
        self._async_delete_issue(ISSUE_NTFY_ENTITY_MISSING, entry)
        if had_cloudhook:
            await self._async_delete_old_cloudhook(old_webhook_id)
        return self.async_abort(
            reason=f"reconfigure_successful_{text}",
            description_placeholders=placeholders,
        )

    @property
    def _topic(self) -> str:
        """Return the topic of the flow, created once when the guide is first shown.

        The reconfigure flow keeps the stored topic unless a new one is wanted.
        """
        if self._ntfy_topic is None:
            self._ntfy_topic = self._stored_ntfy_topic() or async_generate_topic()
        return self._ntfy_topic

    @callback
    def _stored_ntfy_topic(self) -> str | None:
        """Return the topic to keep in the reconfigure flow, if any."""
        if not self._reconfiguring or self._regenerate:
            return None
        data = self._get_reconfigure_entry().data
        if data.get(CONF_ALARM_SOURCE) != SOURCE_NTFY:
            return None
        return data.get(CONF_NTFY_TOPIC)

    @callback
    def _current_ntfy_entity_id(self) -> str | None:
        """Return the entity ID of the ntfy entity (reconfigure only)."""
        if not self._reconfiguring:
            return None
        data = self._get_reconfigure_entry().data
        uuid = data.get(CONF_NTFY_ENTITY_UUID)
        if data.get(CONF_ALARM_SOURCE) != SOURCE_NTFY or not uuid:
            return None
        return er.async_resolve_entity_id(er.async_get(self.hass), uuid)

    @callback
    def _ntfy_placeholders(self) -> dict[str, str]:
        """Return topic, URL for FF Agent and links for the ntfy texts.

        Only the steps "ntfy" and "ntfy_select" call this, and both show the URL. It is
        remembered, so the closing dialog can tell whether the chosen entity changes it.
        """
        topic = self._topic
        ntfy_entries = self.hass.config_entries.async_entries(NTFY_DOMAIN)
        server = NTFY_DEFAULT_SERVER
        if len(ntfy_entries) == 1:
            url = ntfy_entries[0].data.get(NTFY_CONF_URL)
            if isinstance(url, str) and url:
                server = url
        self._shown_ntfy_url = ntfy_publish_url(server, topic)
        return {
            **_link_placeholders(),
            "ntfy_topic": topic,
            NTFY_PUBLISH_URL: self._shown_ntfy_url,
        }

    @callback
    def _ntfy_entity_in_use(self, entity_uuid: str) -> bool:
        """Return whether another FF Agent entry uses the ntfy entity.

        Otherwise a second person would get the same alarms.
        """
        own = self._get_reconfigure_entry().entry_id if self._reconfiguring else None
        return any(
            entry.entry_id != own
            and entry.data.get(CONF_ALARM_SOURCE) == SOURCE_NTFY
            and entry.data.get(CONF_NTFY_ENTITY_UUID) == entity_uuid
            for entry in self._async_current_entries(include_ignore=False)
        )

    # --- Shared helpers -----------------------

    @callback
    def _used_by_another_entry(
        self, entry: ConfigEntry | None, unique_id: str | None
    ) -> bool:
        """Return whether another entry has the unique ID (the same reply URL).

        entry is the one to reconfigure, None in the config flow. Checked again right
        before saving: another dialog may have used the reply URL while this one was
        open.
        """
        if unique_id is None or (entry and unique_id == entry.unique_id):
            return False
        other = self.hass.config_entries.async_entry_for_domain_unique_id(
            DOMAIN, unique_id
        )
        return other is not None and other is not entry

    @callback
    def _async_update(self, entry: ConfigEntry, data: dict[str, Any]) -> None:
        """Store the new data and schedule the reload of the entry."""
        self.hass.config_entries.async_update_entry(
            entry, unique_id=self._unique_id, data=data
        )
        # From here on the new data is valid. The reload is scheduled first, so
        # nothing below can keep the entry from running with it.
        self.hass.config_entries.async_schedule_reload(entry.entry_id)

    @callback
    def _async_delete_issue(self, issue: str, entry: ConfigEntry) -> None:
        """Delete a repair issue of the entry."""
        ir.async_delete_issue(self.hass, DOMAIN, issue.format(entry_id=entry.entry_id))

    async def _async_delete_old_cloudhook(self, webhook_id: str) -> None:
        """Delete a cloudhook the entry does not use anymore; errors are harmless."""
        try:
            await async_delete_cloudhook(self.hass, webhook_id)
        except Exception as err:
            # A leftover cloudhook is harmless (nobody knows its URL anymore, or it
            # points at a webhook that is not registered in ntfy mode). Only the type
            # is logged: the message may contain the URL.
            _LOGGER.warning(
                "Could not delete the old cloudhook: %s", type(err).__name__
            )

    # --- Reconfigure -----------------------

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the reply URL, the alarm source and/or the secret address.

        The stored reply URL is never shown. An empty field leaves it as it is. A new
        reply URL may change the unique ID; if another entry already has that ID, the
        flow aborts. The path to the alarm source is the same as in the config flow,
        without the first question: the field "alarm source" replaces it.
        """
        entry = self._get_reconfigure_entry()
        current_source = entry.data.get(CONF_ALARM_SOURCE, SOURCE_WEBHOOK)
        errors: dict[str, str] = {}

        if user_input is not None:
            reply_input = (user_input.get(CONF_REPLY_URL) or "").strip()
            updates: dict[str, Any] = {}
            unique_id = entry.unique_id
            if reply_input:
                try:
                    target = parse_reply_input(reply_input)
                except InvalidReplyUrl:
                    errors[CONF_REPLY_URL] = "invalid_reply_url"
                else:
                    updates = {
                        CONF_REPLY_ID: target.reply_id,
                        CONF_REPLY_HOST: target.host,
                    }
                    unique_id = reply_unique_id(target.reply_id)

            if not errors and self._used_by_another_entry(entry, unique_id):
                return self.async_abort(reason="already_configured")

            if not errors:
                self._reconfigure_choice = (
                    updates,
                    unique_id,
                    user_input.get(CONF_ALARM_SOURCE, current_source),
                    bool(user_input.get(CONF_REGENERATE_WEBHOOK)),
                )
                if updates.items() <= entry.data.items():
                    # No new reply URL: there is nothing to check.
                    return await self.async_step_reply_check_done()
                self._reply_target = target
                self._form_input = user_input
                return await self.async_step_reply_check()

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                _reconfigure_schema(current_source), user_input or self._form_input
            ),
            errors=errors,
        )

    async def _async_reconfigure_source(
        self,
        entry: ConfigEntry,
        updates: dict[str, Any],
        unique_id: str | None,
        target_source: str,
        regenerate: bool,
    ) -> ConfigFlowResult:
        """Go on with the path of the chosen alarm source."""
        current_source = entry.data.get(CONF_ALARM_SOURCE, SOURCE_WEBHOOK)
        self._reply_updates = updates
        self._unique_id = unique_id
        self._regenerate = regenerate
        self._webhook_id = entry.data[CONF_WEBHOOK_ID]
        self._header_token = entry.data[CONF_HEADER_TOKEN]

        # The menu of the check may have been open for a while.
        if self._used_by_another_entry(entry, unique_id):
            return self.async_abort(reason="already_configured")

        if regenerate:
            # A new secret address renews the webhook values, also the dormant ones
            # of an ntfy entry.
            self._webhook_id = webhook.async_generate_id()
            self._header_token = secrets.token_urlsafe(32)

        if target_source == SOURCE_NTFY:
            uuid = entry.data.get(CONF_NTFY_ENTITY_UUID)
            valid = uuid is not None and async_describe_entity(self.hass, uuid)
            if current_source != SOURCE_NTFY or regenerate or not valid:
                # With "regenerate" the guide shows a new topic.
                return await self.async_step_ntfy()
            # ntfy stays as it is: only the reply URL may have changed.
        elif (
            current_source == SOURCE_NTFY
            or regenerate
            # FF Agent only knows the old address: create a new one.
            or async_cloudhook_lost(entry)
            or async_get_webhook_url(self.hass, entry)[1] in UNREACHABLE_KINDS
        ):
            return await self.async_step_cloud()

        if updates.items() <= entry.data.items():
            # Nothing changed: no update and no reload (which would reset the
            # running alarm).
            return self.async_abort(reason="reconfigure_successful")
        return self.async_update_reload_and_abort(
            entry, unique_id=unique_id, data_updates=updates
        )

    # --- New credentials of the calendar -----------------------

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """The calendar refused the access; alarm and replies go on meanwhile."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address again; it contains the new credentials."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._async_check_calendar(entry, user_input)
            if self._calendar is not None:
                return self.async_update_reload_and_abort(
                    entry, data_updates=self._calendar.as_entry_data()
                )
        return self._async_show_calendar_form(
            "reauth_confirm", errors, {"title": entry.title}
        )


class FFAgentOptionsFlow(CalendarStepsMixin, LocationStepsMixin, OptionsFlowWithReload):
    """Options of one entry. Saving reloads the entry and resets a running alarm."""

    def __init__(self) -> None:
        """Initialize the state of the flow."""
        super().__init__()
        # The options of the form, kept while a follow-up step asks for the location.
        self._form_options: dict[str, Any] = {}
        # The test time to change or delete, and the step that asked for it.
        self._slot: int | None = None
        self._schedule_step = "edit_schedule"

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose between the general settings, the test times and the calendar."""
        return self.async_show_menu(step_id="init", menu_options=MENU_OPTIONS)

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show and save the options. The form also shows the webhook access."""
        if self.config_entry.data.get(CONF_ALARM_SOURCE) == SOURCE_NTFY:
            return await self.async_step_ntfy()

        if user_input is not None:
            return await self._async_submit(user_input)

        entry = self.config_entry
        # URL and token are secrets. They are shown here on purpose and never logged.
        url, url_kind = async_get_webhook_url(self.hass, entry)
        return self.async_show_form(
            step_id="settings",
            data_schema=self._schema(with_token=True),
            description_placeholders={
                "webhook_url": url,
                "url_kind": url_kind.value,
                "token_header": TOKEN_HEADER,
                "token": entry.data[CONF_HEADER_TOKEN],
                "cloud_url": MY_CLOUD_URL,
            },
        )

    async def async_step_ntfy(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show and save the options in ntfy mode: there is no additional token."""
        options = self.config_entry.options
        if user_input is not None:
            # The token option is kept, so it applies again after a switch back to
            # the webhook.
            return await self._async_submit(
                {
                    **user_input,
                    CONF_REQUIRE_TOKEN: bool(options.get(CONF_REQUIRE_TOKEN, False)),
                }
            )

        data = self.config_entry.data
        uuid = data.get(CONF_NTFY_ENTITY_UUID)
        entity_id = (
            er.async_resolve_entity_id(er.async_get(self.hass), uuid) if uuid else None
        )
        publish_url = NO_VALUE
        if topic := data.get(CONF_NTFY_TOPIC):
            publish_url = ntfy_publish_url(data.get(CONF_NTFY_SERVER), topic)
        # Topic and entity ID are secrets. They are shown here on purpose.
        return self.async_show_form(
            step_id="ntfy",
            data_schema=self._schema(with_token=False),
            description_placeholders={
                "ntfy_entity": entity_id or NO_VALUE,
                NTFY_PUBLISH_URL: publish_url,
            },
        )

    # --- Regular test times ---

    async def async_step_test_schedules(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """List the regular test times and offer what is possible with them."""
        schedules = parse_schedules(self.config_entry.options)
        texts = await self._async_schedule_texts(schedules)
        options = []
        if len(schedules) < len(SCHEDULE_SLOTS):
            options.append("add_schedule")
        if schedules:
            options += ["edit_schedule", "delete_schedule"]
        overview = "\n".join(f"- {text}" for text in texts.values())
        return self.async_show_menu(
            step_id="test_schedules",
            menu_options=options,
            description_placeholders={
                "schedules": overview or await self._async_overview_text("none")
            },
        )

    async def async_step_add_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a test time under the smallest free number."""
        used = parse_schedules(self.config_entry.options)
        slot = next((slot for slot in SCHEDULE_SLOTS if slot not in used), None)
        if slot is None:
            # Another dialog took the last one meanwhile.
            return await self.async_step_test_schedules()
        return await self._async_schedule_form(
            "add_schedule",
            slot,
            {
                CONF_FREQUENCY: FREQUENCY_WEEKLY,
                CONF_DURATION: DEFAULT_DURATION_MINUTES,
            },
            user_input,
        )

    async def async_step_edit_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change a test time; the form starts with its values."""
        self._schedule_step = "edit_schedule"
        schedules = parse_schedules(self.config_entry.options)
        if (slot := self._chosen_slot(schedules)) is None:
            return await self.async_step_choose_schedule()
        stored = self.config_entry.options[CONF_TEST_SCHEDULES][str(slot)]
        return await self._async_schedule_form(
            "edit_schedule",
            slot,
            {**stored, CONF_LIMIT_ENABLED: CONF_TEST_CALLS in stored},
            user_input,
        )

    async def async_step_delete_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Delete a test time after a confirmation."""
        self._schedule_step = "delete_schedule"
        schedules = parse_schedules(self.config_entry.options)
        if (slot := self._chosen_slot(schedules)) is None:
            return await self.async_step_choose_schedule()
        if user_input is not None:
            return self._async_save_schedule(slot, None)
        texts = await self._async_schedule_texts(schedules)
        return self.async_show_form(
            step_id="delete_schedule",
            data_schema=vol.Schema({}),
            description_placeholders={"schedule": texts[slot]},
        )

    async def async_step_choose_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask which test time to change or delete."""
        if user_input is not None:
            self._slot = int(user_input[CONF_SCHEDULE])
            if self._schedule_step == "delete_schedule":
                return await self.async_step_delete_schedule()
            return await self.async_step_edit_schedule()

        schedules = parse_schedules(self.config_entry.options)
        if not schedules:
            # Another dialog deleted them meanwhile.
            return await self.async_step_test_schedules()
        texts = await self._async_schedule_texts(schedules)
        selector = SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=str(slot), label=text)
                    for slot, text in texts.items()
                ],
                mode=SelectSelectorMode.LIST,
            )
        )
        return self.async_show_form(
            step_id="choose_schedule",
            data_schema=vol.Schema({vol.Required(CONF_SCHEDULE): selector}),
        )

    @callback
    def _chosen_slot(self, schedules: Mapping[int, AlarmSchedule]) -> int | None:
        """Return the chosen test time; the only one needs no choice."""
        if self._slot is None and len(schedules) == 1:
            self._slot = next(iter(schedules))
        if self._slot not in schedules:
            self._slot = None
        return self._slot

    async def _async_schedule_form(
        self,
        step_id: str,
        slot: int,
        current: Mapping[str, Any],
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        """Show the form of a test time or save it."""
        errors: dict[str, str] = {}
        if user_input is not None:
            schedule = dict(user_input)
            if not schedule.pop(CONF_LIMIT_ENABLED):
                # A number without the switch would be lost silently. The stored one
                # is filled in already, so switching off alone is enough to drop it.
                test_calls = schedule.pop(CONF_TEST_CALLS, None)
                if test_calls not in (None, current.get(CONF_TEST_CALLS)):
                    errors[CONF_TEST_CALLS] = "test_calls_without_limit"
            elif CONF_TEST_CALLS not in schedule:
                errors[CONF_TEST_CALLS] = "test_calls_required"
            if not errors:
                return self._async_save_schedule(slot, schedule)

        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                SCHEDULE_SCHEMA, user_input or current
            ),
            errors=errors,
        )

    @callback
    def _async_save_schedule(
        self, slot: int, schedule: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Store or delete (None) one test time; all other options stay."""
        options = dict(self.config_entry.options)
        stored = options.pop(CONF_TEST_SCHEDULES, {})
        # Invalid ones are not shown anywhere, so they are dropped here.
        valid = parse_schedules(self.config_entry.options)
        schedules = {str(key): stored[str(key)] for key in valid}
        schedules.pop(str(slot), None)
        if schedule is not None:
            schedules[str(slot)] = schedule
        if schedules:
            options[CONF_TEST_SCHEDULES] = dict(sorted(schedules.items()))
        return self.async_create_entry(data=options)

    async def _async_schedule_texts(
        self, schedules: Mapping[int, AlarmSchedule]
    ) -> dict[int, str]:
        """Describe the test times in the language of Home Assistant."""
        texts: dict[int, str] = {}
        for slot, schedule in schedules.items():
            limited = schedule.test_calls is not None
            text = await self._async_overview_text("limited" if limited else "all")
            texts[slot] = text.format(
                slot=slot,
                frequency=await self._async_selector_text(
                    "frequency", schedule.frequency
                ),
                weekday=await self._async_selector_text(
                    "weekday", WEEKDAYS[schedule.weekday]
                ),
                time=schedule.start.isoformat(
                    "seconds" if schedule.start.second else "minutes"
                ),
                duration=int(schedule.duration.total_seconds() // 60),
                test_calls=schedule.test_calls,
            )
        return texts

    async def _async_overview_text(self, key: str) -> str:
        """Return a text of the overview."""
        return await self._async_selector_text("schedule_overview", key)

    async def _async_selector_text(self, selector: str, option: str) -> str:
        """Return the translation of a selector option (cached by Home Assistant)."""
        translations = await async_get_translations(
            self.hass, self.hass.config.language, "selector", [DOMAIN]
        )
        return translations[f"component.{DOMAIN}.selector.{selector}.options.{option}"]

    # --- The personal calendar ---

    async def async_step_calendar(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer to replace or remove the calendar; without one ask for it."""
        if calendar_access(self.config_entry.data) is None:
            return await self.async_step_calendar_setup()
        return self.async_show_menu(step_id="calendar", menu_options=MENU_CALENDAR)

    async def async_step_calendar_setup(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address and retrieve the calendar once."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._async_check_calendar(self.config_entry, user_input)
            if not errors:
                return await self.async_step_calendar_confirm()
        return self._async_show_calendar_form("calendar_setup", errors)

    async def async_step_calendar_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user check that the calendar only contains the own missions.

        A missing filter cannot be recognized in the calendar (ADR 0004, 6.).
        """
        if self._feed is None or not self._feed.missions:
            return await self.async_step_calendar_confirm_empty()
        # The time that the sensor will show, unless all missions are in the future.
        last = dt_util.as_local(
            self._feed.last_mission(dt_util.utcnow()) or self._feed.missions[-1]
        )
        return self.async_show_menu(
            step_id="calendar_confirm",
            menu_options=MENU_CALENDAR_CONFIRM,
            description_placeholders={
                "count": str(len(self._feed.missions)),
                "last": last.strftime("%Y-%m-%d %H:%M"),
            },
        )

    async def async_step_calendar_confirm_empty(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The calendar has no mission: point to the setting that hides old ones."""
        return self.async_show_menu(
            step_id="calendar_confirm_empty", menu_options=MENU_CALENDAR_CONFIRM
        )

    async def async_step_calendar_save(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Store the checked access."""
        if self._calendar is None:
            return await self.async_step_calendar_setup()
        # The user has just confirmed the missions, so the check of the filter restarts.
        store = async_get_entry_store(self.hass, self.config_entry.entry_id)
        await store.async_load()
        store.async_confirm_calendar()
        return self._async_store_calendar(self._calendar.as_entry_data())

    async def async_step_calendar_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Remove the calendar after a confirmation."""
        if user_input is not None:
            return self._async_store_calendar({})
        return self.async_show_form(
            step_id="calendar_remove", data_schema=vol.Schema({})
        )

    @callback
    def _async_store_calendar(self, values: dict[str, str]) -> ConfigFlowResult:
        """Replace the access in the entry data and reload.

        The credentials belong to the data, not to the options. The options stay the
        same, so the flow does not reload the entry a second time.
        """
        entry = self.config_entry
        kept = {k: v for k, v in entry.data.items() if k not in CALENDAR_KEYS}
        self.hass.config_entries.async_update_entry(entry, data={**kept, **values})
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_create_entry(data=dict(entry.options))

    # --- General settings ---

    async def _async_submit(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        """Take the form and go on with the location source.

        The options are replaced as a whole, but only the ones of the location source
        are dropped: all others are kept. A source that needs no follow-up step saves
        right away; the fields of the other sources are gone afterwards.
        """
        kept = {
            key: value
            for key, value in self.config_entry.options.items()
            if key not in LOCATION_OPTION_KEYS
        }
        form = {k: v for k, v in user_input.items() if k != CONF_LOCATION_SOURCE}
        self._form_options = {**kept, **form}
        return await self._async_choose_location(user_input[CONF_LOCATION_SOURCE])

    @callback
    def _location_suggestions(self) -> dict[str, Any]:
        """Suggest the stored values; the coordinates default to the home position."""
        options = self.config_entry.options
        suggestions: dict[str, Any] = _home_suggestion(self.hass)
        for key in LOCATION_VALUE_KEYS:
            if (value := options.get(key)) is not None:
                suggestions[key] = value
        return suggestions

    async def _async_location_chosen(self, values: dict[str, Any]) -> ConfigFlowResult:
        """Save the options with the chosen source and only its own fields."""
        return self.async_create_entry(
            data={
                **self._form_options,
                CONF_LOCATION_SOURCE: self._location_source,
                **values,
            }
        )

    @callback
    def _schema(self, *, with_token: bool) -> vol.Schema:
        """Return the options form with the current values."""
        options = self.config_entry.options
        reset_minutes = int(
            clamp_reset_minutes(options.get(CONF_RESET_MINUTES, DEFAULT_RESET_MINUTES))
        )
        schema: dict[Any, Any] = {
            vol.Required(
                CONF_RESET_MINUTES, default=reset_minutes
            ): RESET_MINUTES_VALIDATOR,
            vol.Required(
                CONF_DEFAULT_TRANSPORT,
                default=configured_transport(options.get(CONF_DEFAULT_TRANSPORT)),
            ): TRANSPORT_SELECTOR,
            vol.Required(
                CONF_LOCATION_SOURCE, default=configured_location_source(options)
            ): LOCATION_SOURCE_SELECTOR,
        }
        if with_token:
            # The token switch comes first, as it always did.
            schema = {
                vol.Required(
                    CONF_REQUIRE_TOKEN, default=bool(options.get(CONF_REQUIRE_TOKEN))
                ): BooleanSelector(),
                **schema,
            }
        return vol.Schema(schema)
