"""Tests of the diagnostic sensor "alarm path connected"."""

from __future__ import annotations

import json
import logging
from datetime import timedelta
from http import HTTPStatus
from typing import Any

import pytest
from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResult, FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from homeassistant.util.aiohttp import MockRequest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ff_agent.const import (
    CONF_CLOUDHOOK,
    CONF_CLOUDHOOK_URL,
    CONF_NTFY_ENTITY_UUID,
    CONF_NTFY_TOPIC,
    CONF_WEBHOOK_ID,
    DOMAIN,
    ISSUE_NTFY_ENTITY_MISSING,
)
from custom_components.ff_agent.diagnostics import async_get_config_entry_diagnostics

from .common import (
    add_ntfy_entity,
    add_ntfy_entry,
    async_setup_entry,
    fire_cloud_connection,
    fire_cloudhooks,
    fire_ntfy,
    patch_cloud,
)
from .const import (
    CLOUDHOOK_URL,
    EXTERNAL_URL,
    HEADER_TOKEN,
    NEW_CLOUDHOOK_URL,
    NTFY_ENTITY_ID,
    NTFY_TOPIC,
    OTHER_NTFY_ENTITY_ID,
    OTHER_NTFY_SUBENTRY_ID,
    OTHER_NTFY_TOPIC,
    REPLY_ID,
    WEBHOOK_ID,
)

CLOUD = "home_assistant_cloud"
HIDDEN = er.RegistryEntryHider.INTEGRATION


def _registry_entry(hass: HomeAssistant, entry: MockConfigEntry) -> er.RegistryEntry:
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_alarm_path_connected"
    )
    assert entity_id is not None
    registry_entry = registry.async_get(entity_id)
    assert registry_entry is not None
    return registry_entry


def _state(hass: HomeAssistant, entry: MockConfigEntry) -> State:
    state = hass.states.get(_registry_entry(hass, entry).entity_id)
    assert state is not None
    return state


def _status(
    hass: HomeAssistant, entry: MockConfigEntry
) -> tuple[str, str | None, str | None]:
    """Return state, path and reason."""
    state = _state(hass, entry)
    return state.state, state.attributes["alarm_path"], state.attributes["reason"]


async def _reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def _set_external_url(hass: HomeAssistant, url: str | None) -> None:
    """Change the external URL like the user interface does (fires the event)."""
    await hass.config.async_update(external_url=url)
    await hass.async_block_till_done()


async def _reconfigure(
    hass: HomeAssistant, entry: MockConfigEntry, values: dict[str, Any] | None = None
) -> FlowResult:
    """Submit the first form of the reconfigure flow."""
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], values or {}
    )
    await hass.async_block_till_done()
    return result


async def _switch_to_ntfy(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Switch to ntfy through the reconfigure flow, with a new subscription."""
    result = await _reconfigure(hass, entry, {"alarm_source": "ntfy"})
    assert result["type"] is FlowResultType.MENU
    topic = result["description_placeholders"]["ntfy_topic"]
    add_ntfy_entity(hass, add_ntfy_entry(hass, {"ntfy-subentry-placeholder": topic}))
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ntfy_find"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful_ntfy"


# --- Home Assistant Cloud -------------------------------------------------------


async def test_cloud_connection_is_followed(
    hass: HomeAssistant, cloud: dict[str, Any], cloudhook_entry: MockConfigEntry
) -> None:
    """The reported state counts, not the state the library still has then."""
    await async_setup_entry(hass, cloudhook_entry)
    assert _status(hass, cloudhook_entry) == ("on", CLOUD, None)

    fire_cloud_connection(cloud, False)
    await hass.async_block_till_done()
    assert cloud["is_connected"]() is True
    assert _status(hass, cloudhook_entry) == ("off", CLOUD, "cloud_disconnected")

    fire_cloud_connection(cloud, True)
    await hass.async_block_till_done()
    assert _status(hass, cloudhook_entry) == ("on", CLOUD, None)


async def test_cloud_not_connected_at_setup(
    hass: HomeAssistant, cloudhook_entry: MockConfigEntry
) -> None:
    """The setup succeeds, and the sensor turns on with the connection."""
    with patch_cloud(hass, connected=False) as cloud:
        await async_setup_entry(hass, cloudhook_entry)
        assert cloudhook_entry.state is ConfigEntryState.LOADED
        assert _status(hass, cloudhook_entry) == ("off", CLOUD, "cloud_disconnected")

        fire_cloud_connection(cloud, True)
        await hass.async_block_till_done()
        assert _status(hass, cloudhook_entry) == ("on", CLOUD, None)


async def test_cloud_not_loaded(
    hass: HomeAssistant, cloudhook_entry: MockConfigEntry
) -> None:
    """Without the cloud integration the path is off, the setup succeeds."""
    await async_setup_entry(hass, cloudhook_entry)

    assert cloudhook_entry.state is ConfigEntryState.LOADED
    assert _status(hass, cloudhook_entry) == ("off", CLOUD, "cloud_disconnected")


@pytest.mark.parametrize(
    "cloudhooks", [{}, {WEBHOOK_ID: NEW_CLOUDHOOK_URL}], ids=["deleted", "replaced"]
)
async def test_lost_cloudhook_until_reconfigured(
    hass: HomeAssistant,
    cloud: dict[str, Any],
    cloudhook_entry: MockConfigEntry,
    cloudhooks: dict[str, str],
) -> None:
    """A lost address stays reported until the reconfigure flow creates a new one."""
    await async_setup_entry(hass, cloudhook_entry)

    fire_cloudhooks(cloud, cloudhooks)
    await hass.async_block_till_done()
    lost = ("off", CLOUD, "cloudhook_missing")
    assert _status(hass, cloudhook_entry) == lost
    assert cloudhook_entry.data[CONF_CLOUDHOOK] is True
    assert cloudhook_entry.data[CONF_CLOUDHOOK_URL] is None

    # The lost address comes before a lost connection.
    fire_cloud_connection(cloud, False)
    await hass.async_block_till_done()
    assert _status(hass, cloudhook_entry) == lost

    await _reload(hass, cloudhook_entry)
    assert _status(hass, cloudhook_entry) == lost

    # Creating the new cloudhook reports a change to the monitor that still runs.
    async def _create(hass: HomeAssistant, webhook_id: str) -> str:
        fire_cloudhooks(cloud, {webhook_id: NEW_CLOUDHOOK_URL})
        return NEW_CLOUDHOOK_URL

    cloud["get_or_create"].side_effect = _create
    result = await _reconfigure(hass, cloudhook_entry)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful_new_webhook"
    assert result["description_placeholders"]["webhook_url"] == NEW_CLOUDHOOK_URL
    assert cloudhook_entry.data[CONF_CLOUDHOOK_URL] == NEW_CLOUDHOOK_URL
    assert _status(hass, cloudhook_entry) == ("on", CLOUD, None)


async def test_change_of_another_cloudhook_has_no_effect(
    hass: HomeAssistant, cloud: dict[str, Any], cloudhook_entry: MockConfigEntry
) -> None:
    """Every change reports all cloudhooks; the own one is unchanged."""
    await async_setup_entry(hass, cloudhook_entry)
    data = dict(cloudhook_entry.data)

    fire_cloudhooks(cloud, {WEBHOOK_ID: CLOUDHOOK_URL, "other": NEW_CLOUDHOOK_URL})
    fire_cloudhooks(cloud, {WEBHOOK_ID: CLOUDHOOK_URL})
    await hass.async_block_till_done()

    assert dict(cloudhook_entry.data) == data
    assert _status(hass, cloudhook_entry) == ("on", CLOUD, None)


async def test_new_address_keeps_the_new_data(
    hass: HomeAssistant, cloud: dict[str, Any], cloudhook_entry: MockConfigEntry
) -> None:
    """The deletion of the old address must not mark the new one as lost."""
    await async_setup_entry(hass, cloudhook_entry)
    cloud["get_or_create"].return_value = NEW_CLOUDHOOK_URL
    monitor = cloudhook_entry.runtime_data.path

    async def _delete(hass: HomeAssistant, webhook_id: str) -> None:
        assert webhook_id == WEBHOOK_ID
        # The worst case: the monitor of the old address is still listening.
        monitor._async_cloudhook_changed(None)

    cloud["delete"].side_effect = _delete
    await _reconfigure(hass, cloudhook_entry, {"regenerate_webhook": True})

    cloud["delete"].assert_awaited_once()
    assert cloudhook_entry.data[CONF_WEBHOOK_ID] != WEBHOOK_ID
    assert cloudhook_entry.data[CONF_CLOUDHOOK_URL] == NEW_CLOUDHOOK_URL
    assert _status(hass, cloudhook_entry) == ("on", CLOUD, None)


async def test_switch_from_cloud_to_ntfy_and_back(
    hass: HomeAssistant, cloud: dict[str, Any], cloudhook_entry: MockConfigEntry
) -> None:
    """The entity stays the same and only follows the current path."""
    await async_setup_entry(hass, cloudhook_entry)
    entity_id = _registry_entry(hass, cloudhook_entry).entity_id
    monitor = cloudhook_entry.runtime_data.path

    async def _delete(hass: HomeAssistant, webhook_id: str) -> None:
        monitor._async_cloudhook_changed(None)

    cloud["delete"].side_effect = _delete
    await _switch_to_ntfy(hass, cloudhook_entry)

    cloud["delete"].assert_awaited_once()
    data = cloudhook_entry.data
    assert (data[CONF_CLOUDHOOK], data[CONF_CLOUDHOOK_URL]) == (False, None)
    assert _registry_entry(hass, cloudhook_entry).entity_id == entity_id
    assert _status(hass, cloudhook_entry) == ("off", "ntfy", "ntfy_disconnected")
    # Nothing follows the cloud anymore.
    assert cloud["connection_listeners"] == []
    assert cloud["cloudhook_listeners"] == []
    fire_ntfy(hass)
    await hass.async_block_till_done()
    assert _status(hass, cloudhook_entry) == ("on", "ntfy", None)

    await _reconfigure(hass, cloudhook_entry, {"alarm_source": "webhook"})
    assert _registry_entry(hass, cloudhook_entry).entity_id == entity_id
    assert _status(hass, cloudhook_entry) == ("on", CLOUD, None)
    hass.states.async_set(NTFY_ENTITY_ID, "unavailable")
    await hass.async_block_till_done()
    assert _status(hass, cloudhook_entry) == ("on", CLOUD, None)


# --- Own address ----------------------------------------------------------------


@pytest.mark.usefixtures("external_url")
async def test_own_address_is_never_on(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Unknown with an address, even after a call; off and visible without one."""
    await async_setup_entry(hass, mock_config_entry)
    alarm = mock_config_entry.runtime_data.alarm
    unknown = ("unknown", "own_address", "not_verifiable")
    assert _status(hass, mock_config_entry) == unknown

    request = MockRequest(b"", "test", method="POST")
    response = await webhook.async_handle_webhook(hass, WEBHOOK_ID, request)
    await hass.async_block_till_done()
    assert response.status == HTTPStatus.OK
    assert alarm.alarms_total == 1
    assert _status(hass, mock_config_entry) == unknown

    await _set_external_url(hass, None)
    assert _status(hass, mock_config_entry) == (
        "off",
        "own_address",
        "no_external_address",
    )
    assert _registry_entry(hass, mock_config_entry).hidden_by is None

    await _set_external_url(hass, EXTERNAL_URL)
    assert _status(hass, mock_config_entry) == unknown
    # All of that without a reload.
    assert mock_config_entry.runtime_data.alarm is alarm


# --- ntfy -----------------------------------------------------------------------


async def test_ntfy_state_is_followed(
    hass: HomeAssistant, ntfy_entry: MockConfigEntry
) -> None:
    """A timestamp or "unknown" is on, everything else off. None of it is an alarm."""
    on = ("on", "ntfy", None)
    off = ("off", "ntfy", "ntfy_disconnected")
    old = (dt_util.utcnow() - timedelta(hours=1)).isoformat(timespec="milliseconds")
    hass.states.async_set(NTFY_ENTITY_ID, "unknown")
    await async_setup_entry(hass, ntfy_entry)
    assert _status(hass, ntfy_entry) == on

    for state, attributes, expected in (
        ("unavailable", {}, off),
        (old, {}, on),
        ("unavailable", {"restored": True}, off),
        (old, {}, on),
    ):
        hass.states.async_set(NTFY_ENTITY_ID, state, attributes)
        await hass.async_block_till_done()
        assert _status(hass, ntfy_entry) == expected

    hass.states.async_remove(NTFY_ENTITY_ID)
    await hass.async_block_till_done()
    assert _status(hass, ntfy_entry) == off
    assert ntfy_entry.runtime_data.alarm.alarms_total == 0


async def test_ntfy_entity_missing_at_setup(
    hass: HomeAssistant, ntfy_entry: MockConfigEntry
) -> None:
    """An unknown entity: off with the reason, and the repair issue as before."""
    ntfy_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        ntfy_entry,
        data={
            **ntfy_entry.data,
            CONF_NTFY_ENTITY_UUID: "missing",
            CONF_NTFY_TOPIC: OTHER_NTFY_TOPIC,
        },
    )
    assert await hass.config_entries.async_setup(ntfy_entry.entry_id)
    await hass.async_block_till_done()

    assert _status(hass, ntfy_entry) == ("off", "ntfy", "ntfy_entity_missing")
    assert _registry_entry(hass, ntfy_entry).hidden_by is None
    issue_id = ISSUE_NTFY_ENTITY_MISSING.format(entry_id=ntfy_entry.entry_id)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None


async def test_ntfy_entity_removed_and_subscribed_again(
    hass: HomeAssistant, ntfy_entry: MockConfigEntry
) -> None:
    """After a removal the reason changes; a new subscription heals the path."""
    issue_id = ISSUE_NTFY_ENTITY_MISSING.format(entry_id=ntfy_entry.entry_id)
    hass.states.async_set(NTFY_ENTITY_ID, "unknown")
    await async_setup_entry(hass, ntfy_entry)

    er.async_get(hass).async_remove(NTFY_ENTITY_ID)
    await hass.async_block_till_done()
    assert _status(hass, ntfy_entry) == ("off", "ntfy", "ntfy_entity_missing")
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None

    hass.states.async_set(OTHER_NTFY_ENTITY_ID, "unknown")
    add_ntfy_entity(
        hass,
        add_ntfy_entry(hass, {OTHER_NTFY_SUBENTRY_ID: NTFY_TOPIC}),
        OTHER_NTFY_SUBENTRY_ID,
        OTHER_NTFY_ENTITY_ID,
    )
    await hass.async_block_till_done()
    entity_id = er.async_resolve_entity_id(
        er.async_get(hass), ntfy_entry.data[CONF_NTFY_ENTITY_UUID]
    )
    assert entity_id is not None
    hass.states.async_set(entity_id, "unknown")
    await hass.async_block_till_done()
    assert _status(hass, ntfy_entry) == ("on", "ntfy", None)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_ntfy_entity_disabled_enabled_and_renamed(
    hass: HomeAssistant, ntfy_entry: MockConfigEntry
) -> None:
    """The existing reload also brings the sensor up to date."""
    registry = er.async_get(hass)
    hass.states.async_set(NTFY_ENTITY_ID, "unknown")
    await async_setup_entry(hass, ntfy_entry)

    registry.async_update_entity(
        NTFY_ENTITY_ID, disabled_by=er.RegistryEntryDisabler.USER
    )
    await hass.async_block_till_done()
    assert _status(hass, ntfy_entry) == ("off", "ntfy", "ntfy_entity_missing")

    registry.async_update_entity(NTFY_ENTITY_ID, disabled_by=None)
    await hass.async_block_till_done()
    hass.states.async_set(NTFY_ENTITY_ID, "unknown")
    await hass.async_block_till_done()
    assert _status(hass, ntfy_entry) == ("on", "ntfy", None)

    registry.async_update_entity(NTFY_ENTITY_ID, new_entity_id=OTHER_NTFY_ENTITY_ID)
    await hass.async_block_till_done()
    assert _status(hass, ntfy_entry) == ("off", "ntfy", "ntfy_disconnected")
    hass.states.async_set(OTHER_NTFY_ENTITY_ID, "unknown")
    await hass.async_block_till_done()
    assert _status(hass, ntfy_entry) == ("on", "ntfy", None)


# --- Visibility -----------------------------------------------------------------


async def test_hidden_until_an_external_address_is_set(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Shown without a reload; losing the address later does not hide it again."""
    await async_setup_entry(hass, mock_config_entry)
    registry_entry = _registry_entry(hass, mock_config_entry)
    assert registry_entry.hidden_by is HIDDEN
    assert registry_entry.disabled_by is None
    assert registry_entry.entity_category is EntityCategory.DIAGNOSTIC

    await _set_external_url(hass, EXTERNAL_URL)
    assert _registry_entry(hass, mock_config_entry).hidden_by is None

    await _set_external_url(hass, None)
    await _reload(hass, mock_config_entry)
    assert _registry_entry(hass, mock_config_entry).hidden_by is None


async def test_shown_after_reconfiguring(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Setting up a path later shows the sensor."""
    await async_setup_entry(hass, mock_config_entry)
    assert _registry_entry(hass, mock_config_entry).hidden_by is HIDDEN

    await _switch_to_ntfy(hass, mock_config_entry)

    assert _registry_entry(hass, mock_config_entry).hidden_by is None


async def test_hidden_by_the_user_stays_hidden(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The integration never shows what the user has hidden."""
    await async_setup_entry(hass, mock_config_entry)
    er.async_get(hass).async_update_entity(
        _registry_entry(hass, mock_config_entry).entity_id,
        hidden_by=er.RegistryEntryHider.USER,
    )

    await _set_external_url(hass, EXTERNAL_URL)
    await _reload(hass, mock_config_entry)

    hidden_by = _registry_entry(hass, mock_config_entry).hidden_by
    assert hidden_by is er.RegistryEntryHider.USER


async def test_visible_for_an_existing_entry_with_a_path(
    hass: HomeAssistant, cloud: dict[str, Any], cloudhook_entry: MockConfigEntry
) -> None:
    """After the update the new entity of a configured entry is visible."""
    await async_setup_entry(hass, cloudhook_entry)

    assert _registry_entry(hass, cloudhook_entry).hidden_by is None


# --- Lifecycle ------------------------------------------------------------------


async def test_unload_removes_all_listeners(
    hass: HomeAssistant, cloud: dict[str, Any], cloudhook_entry: MockConfigEntry
) -> None:
    """Unloaded, the sensor is unavailable and nothing listens anymore."""
    await async_setup_entry(hass, cloudhook_entry)
    monitor = cloudhook_entry.runtime_data.path
    assert len(cloud["connection_listeners"]) == 1
    assert len(cloud["cloudhook_listeners"]) == 1

    assert await hass.config_entries.async_unload(cloudhook_entry.entry_id)
    await hass.async_block_till_done()

    assert _state(hass, cloudhook_entry).state == "unavailable"
    assert cloud["connection_listeners"] == []
    assert cloud["cloudhook_listeners"] == []
    monitor.async_stop()  # A second call is no error.


async def test_two_entries_are_independent(
    hass: HomeAssistant,
    cloud: dict[str, Any],
    cloudhook_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """The lost address of one person does not touch the entry of the other."""
    await async_setup_entry(hass, cloudhook_entry)
    other_url = f"{CLOUDHOOK_URL}-other"
    other_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        other_entry,
        data={
            **other_entry.data,
            CONF_CLOUDHOOK: True,
            CONF_CLOUDHOOK_URL: other_url,
        },
    )
    assert await hass.config_entries.async_setup(other_entry.entry_id)
    await hass.async_block_till_done()

    fire_cloudhooks(cloud, {other_entry.data[CONF_WEBHOOK_ID]: other_url})
    await hass.async_block_till_done()

    assert _status(hass, cloudhook_entry) == ("off", CLOUD, "cloudhook_missing")
    assert _status(hass, other_entry) == ("on", CLOUD, None)


# --- Privacy --------------------------------------------------------------------


async def test_no_secret_of_the_cloud_path(
    hass: HomeAssistant,
    cloud: dict[str, Any],
    cloudhook_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Exactly the agreed attributes; no secret, not even when the address is lost."""
    caplog.set_level(logging.DEBUG)
    await async_setup_entry(hass, cloudhook_entry)
    caplog.clear()
    fire_cloudhooks(cloud, {WEBHOOK_ID: NEW_CLOUDHOOK_URL})
    await hass.async_block_till_done()

    state = _state(hass, cloudhook_entry)
    assert set(state.attributes) == {
        "alarm_path",
        "reason",
        "device_class",
        "friendly_name",
    }
    assert state.attributes["device_class"] == "connectivity"
    diagnostics = await async_get_config_entry_diagnostics(hass, cloudhook_entry)
    assert diagnostics["alarm_path"] == {
        "connected": False,
        "path": CLOUD,
        "reason": "cloudhook_missing",
    }
    ours = " ".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components.ff_agent")
    )
    assert "cloudhook_missing" in ours
    dumped = json.dumps([state.as_dict_json.decode(), diagnostics, ours])
    for secret in (
        CLOUDHOOK_URL,
        NEW_CLOUDHOOK_URL,
        WEBHOOK_ID,
        HEADER_TOKEN,
        REPLY_ID,
    ):
        assert secret not in dumped


async def test_no_secret_of_the_ntfy_path(
    hass: HomeAssistant,
    ntfy_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Neither the topic, the server nor the entity of ntfy is shown or logged."""
    caplog.set_level(logging.DEBUG, logger="custom_components.ff_agent")
    fire_ntfy(hass)
    await async_setup_entry(hass, ntfy_entry)
    hass.states.async_set(NTFY_ENTITY_ID, "unavailable")
    await hass.async_block_till_done()

    state = _state(hass, ntfy_entry)
    assert set(state.attributes) == {
        "alarm_path",
        "reason",
        "device_class",
        "friendly_name",
    }
    ours = " ".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components.ff_agent")
    )
    dumped = json.dumps([state.as_dict_json.decode(), ours])
    for secret in (NTFY_TOPIC, NTFY_ENTITY_ID, "ntfy.sh"):
        assert secret not in dumped


@pytest.mark.usefixtures("external_url")
async def test_no_secret_of_the_own_address(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The external address is neither shown nor logged."""
    caplog.set_level(logging.DEBUG, logger="custom_components.ff_agent")
    await async_setup_entry(hass, mock_config_entry)
    await _set_external_url(hass, None)
    await _set_external_url(hass, EXTERNAL_URL)

    state = _state(hass, mock_config_entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    assert diagnostics["alarm_path"] == {
        "connected": None,
        "path": "own_address",
        "reason": "not_verifiable",
    }
    ours = " ".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components.ff_agent")
    )
    assert "not_verifiable" in ours
    dumped = json.dumps([state.as_dict_json.decode(), diagnostics["alarm_path"], ours])
    for secret in (EXTERNAL_URL, WEBHOOK_ID, HEADER_TOKEN, REPLY_ID):
        assert secret not in dumped


# --- Without the entity, without cloud calls ------------------------------------


async def test_the_sensor_never_calls_the_cloud(
    hass: HomeAssistant, cloud: dict[str, Any], cloudhook_entry: MockConfigEntry
) -> None:
    """Following the path creates and deletes no address, not even a lost one."""
    await async_setup_entry(hass, cloudhook_entry)
    fire_cloud_connection(cloud, False)
    fire_cloud_connection(cloud, True)
    fire_cloudhooks(cloud, {})
    await hass.async_block_till_done()
    await _reload(hass, cloudhook_entry)

    cloud["get_or_create"].assert_not_awaited()
    cloud["delete"].assert_not_awaited()


async def test_lost_cloudhook_is_noticed_with_a_disabled_sensor(
    hass: HomeAssistant, cloud: dict[str, Any], cloudhook_entry: MockConfigEntry
) -> None:
    """The monitor does not depend on the entity."""
    await async_setup_entry(hass, cloudhook_entry)
    er.async_get(hass).async_update_entity(
        _registry_entry(hass, cloudhook_entry).entity_id,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    await _reload(hass, cloudhook_entry)

    fire_cloudhooks(cloud, {})
    await hass.async_block_till_done()

    assert cloudhook_entry.data[CONF_CLOUDHOOK_URL] is None


@pytest.mark.usefixtures("external_url")
async def test_unload_stops_following_the_external_address(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """After the unload a change of the configuration is not looked at anymore."""
    await async_setup_entry(hass, mock_config_entry)
    monitor = mock_config_entry.runtime_data.path
    before = monitor.status

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await _set_external_url(hass, None)

    assert monitor.status == before


async def test_unload_stops_following_the_ntfy_entity(
    hass: HomeAssistant, ntfy_entry: MockConfigEntry
) -> None:
    """After the unload a state of the ntfy entity is not looked at anymore."""
    hass.states.async_set(NTFY_ENTITY_ID, "unknown")
    await async_setup_entry(hass, ntfy_entry)
    monitor = ntfy_entry.runtime_data.path
    # Stopping the source would change the reason at the next look.
    before = monitor.status

    assert await hass.config_entries.async_unload(ntfy_entry.entry_id)
    hass.states.async_set(NTFY_ENTITY_ID, "unavailable")
    await hass.async_block_till_done()

    assert monitor.status == before
