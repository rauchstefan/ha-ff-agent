"""Static checks for the HACS and Home Assistant metadata files."""

from __future__ import annotations

import base64
import json
import re
import struct
from pathlib import Path

import pytest
from homeassistant.const import WEEKDAYS
from homeassistant.util import yaml as yaml_util

from custom_components.ff_agent.alarm_path import AlarmPath, PathReason
from custom_components.ff_agent.const import (
    CALENDAR_IMAGE_URL,
    DOMAIN,
    FREQUENCIES,
    LOCATION_SOURCES,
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
    SCHEDULE_SLOTS,
    SIMULATE_KINDS,
    TRANSPORT_API_VALUES,
    TRANSPORTS,
    TRIGGER_ALARM_RECEIVED,
)

ROOT = Path(__file__).parent.parent
INTEGRATION = ROOT / "custom_components" / DOMAIN
# Firmenname des Herstellers von FF Agent, absichtlich nicht im Klartext
# (öffentliches Repo). Die Prüfung ist eine case-insensitive Teilstring-Suche.
_ENCODED_VENDOR_WORDS = ("bWFja295", "Y29uc3VsdGluZw==")
_FORBIDDEN_VENDOR_WORDS = tuple(
    base64.b64decode(word).decode().lower() for word in _ENCODED_VENDOR_WORDS
)
# Menus of the config flow: step ID -> options.
MENUS = {
    "reply_check": MENU_REPLY_CHECK,
    "reply_check_blocked": MENU_REPLY_CHECK_BLOCKED,
    "reply_check_passed": MENU_REPLY_CHECK_PASSED,
    "reply_check_failed": MENU_REPLY_CHECK_FAILED,
    "reply_check_unreachable": MENU_REPLY_CHECK_FAILED,
    "alarm_source": MENU_ALARM_SOURCE,
    "alarm_source_cloud": MENU_ALARM_SOURCE,
    "no_cloud": MENU_NO_CLOUD,
    "cloud_setup": MENU_CLOUD_SETUP,
    "cloud_setup_retry": MENU_CLOUD_SETUP,
    "cloud_not_connected": MENU_CLOUD_NOT_CONNECTED,
    "ntfy": MENU_NTFY,
}
HACS_REQUIRED_MANIFEST_KEYS = {
    "domain",
    "documentation",
    "issue_tracker",
    "codeowners",
    "name",
    "version",
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _flatten(data: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in data.items():
        full = f"{prefix}{key}"
        if isinstance(value, dict):
            keys |= _flatten(value, f"{full}.")
        else:
            keys.add(full)
    return keys


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def test_hacs_json_has_agreed_keys() -> None:
    """hacs.json holds exactly the agreed keys.

    ``hide_default_branch`` asks HACS not to offer the default branch. HACS 2.x
    does not evaluate it yet; version numbers come from regular releases.
    """
    assert _load(ROOT / "hacs.json") == {
        "name": "FF Agent",
        "homeassistant": "2026.3.0",
        "hide_default_branch": True,
        "zip_release": True,
        "filename": "ff_agent.zip",
    }


def test_release_workflow_attaches_the_file_hacs_downloads() -> None:
    """HACS cannot install a release without the file named in hacs.json."""
    path = ROOT / ".github" / "workflows" / "release.yml"
    workflow = yaml_util.load_yaml(str(path))
    assert workflow["env"]["ASSET"] == _load(ROOT / "hacs.json")["filename"]
    text = path.read_text("utf-8")
    assert "types: [published]" in text
    assert f"HEAD:{INTEGRATION.relative_to(ROOT).as_posix()}\n" in text
    assert '-- "${TAG}" "${ASSET}"' in text


def test_manifest_has_hacs_required_keys() -> None:
    """The manifest contains all keys HACS requires and the domain matches."""
    manifest = _load(INTEGRATION / "manifest.json")
    assert HACS_REQUIRED_MANIFEST_KEYS <= manifest.keys()
    assert manifest["domain"] == DOMAIN
    assert {"iot_class", "config_flow", "integration_type"} <= manifest.keys()


def test_manifest_describes_a_push_service() -> None:
    """FF Agent pushes alarms to a webhook; there is one entry per person."""
    manifest = _load(INTEGRATION / "manifest.json")
    assert manifest["iot_class"] == "cloud_push"
    assert manifest["integration_type"] == "service"
    assert "webhook" in manifest["dependencies"]
    assert manifest["after_dependencies"] == ["cloud"]
    assert "single_config_entry" not in manifest


def test_manifest_version_matches_the_latest_changelog_release() -> None:
    """The manifest version is the newest released version in the CHANGELOG."""
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    latest = re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.MULTILINE)
    assert latest is not None
    assert _load(INTEGRATION / "manifest.json")["version"] == latest.group(1)


def test_every_integration_module_starts_with_the_license_header() -> None:
    """Copyright and SPDX license identifier are the first two lines."""
    header = (
        "# Copyright (c) 2026 Stefan Rauch\n"
        "# SPDX-License-Identifier: AGPL-3.0-or-later\n"
    )
    modules = sorted(INTEGRATION.rglob("*.py"))
    assert modules
    missing = [
        path.relative_to(ROOT).as_posix()
        for path in modules
        if not path.read_text("utf-8").startswith(header)
    ]
    assert missing == []


def test_integration_ships_the_repository_license() -> None:
    """HACS installs only the integration folder, so it holds a copy of LICENSE."""
    copy = (INTEGRATION / "LICENSE").read_bytes()
    assert copy == (ROOT / "LICENSE").read_bytes()


def test_manifest_key_order() -> None:
    """Hassfest order: domain, name, then the remaining keys alphabetically."""
    keys = list(_load(INTEGRATION / "manifest.json"))
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])


def test_translations_en_de_have_same_keys() -> None:
    """German and English translations cover the same keys."""
    en = _flatten(_load(INTEGRATION / "translations" / "en.json"))
    de = _flatten(_load(INTEGRATION / "translations" / "de.json"))
    assert en == de


@pytest.mark.parametrize("language", ["en", "de"])
def test_translations_cover_the_config_flow(language: str) -> None:
    """The user step, its errors and all four closing dialogs are translated."""
    keys = _flatten(_load(INTEGRATION / "translations" / f"{language}.json"))
    expected = {
        "config.step.user.title",
        "config.step.user.description",
        "config.step.user.data.name",
        "config.step.user.data.reply_url",
        "config.step.user.data_description.reply_url",
        "config.step.reply_settings.title",
        "config.step.reply_settings.description",
        "config.step.reply_settings.data.default_transport",
        "config.step.reply_settings.data.location_source",
        "config.step.reply_settings.data_description.default_transport",
        "config.step.reply_settings.data_description.location_source",
        "config.error.invalid_reply_url",
        "config.error.invalid_latitude",
        "config.error.invalid_longitude",
        "config.error.ntfy_not_set_up",
        "config.error.ntfy_entity_not_found",
        "config.error.ntfy_entity_invalid",
        "config.error.ntfy_entity_in_use",
        "config.abort.already_in_progress",
        "config.abort.already_configured",
        "config.abort.unknown",
        "config.abort.reconfigure_successful_ntfy",
        "config.abort.reconfigure_successful_ntfy_other_address",
        "config.abort.reconfigure_successful_ntfy_topic_unknown",
        "config.abort.reconfigure_successful_local",
        "config.create_entry.ntfy_topic_unknown",
        "config.create_entry.cloud",
        "config.create_entry.external",
        "config.create_entry.internal",
        "config.create_entry.path_only",
        "config.create_entry.ntfy",
        "config.create_entry.ntfy_other_address",
        "config.step.ntfy_select.title",
        "config.step.ntfy_select.description",
        "config.step.ntfy_select.data.ntfy_entity",
        "config.step.ntfy_select.data_description.ntfy_entity",
        "selector.alarm_source.options.webhook",
        "selector.alarm_source.options.ntfy",
        *(f"selector.location_source.options.{key}" for key in LOCATION_SOURCES),
        "issues.ntfy_entity_missing.title",
        "issues.ntfy_entity_missing.description",
    }
    for step, options in MENUS.items():
        expected |= {f"config.step.{step}.title", f"config.step.{step}.description"}
        expected |= {f"config.step.{step}.menu_options.{option}" for option in options}
    assert expected <= keys
    assert "config.abort.single_instance_allowed" not in keys
    # The connection error is a menu now, the unexpected error an abort.
    assert "config.error.cloud_not_connected" not in keys
    assert "config.error.unknown" not in keys


@pytest.mark.parametrize("language", ["en", "de"])
def test_translations_cover_the_repair_issue(language: str) -> None:
    """The repair issue for a rejected webhook call has a title and a description."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    issue = texts["issues"]["webhook_token_rejected"]
    assert issue["title"]
    assert "{title}" in issue["description"]
    assert "X-FF-Agent-Token" in issue["description"]


@pytest.mark.parametrize("language", ["en", "de"])
@pytest.mark.parametrize("kind", ["cloud", "external", "internal", "path_only"])
def test_closing_dialogs_show_the_webhook_url(language: str, kind: str) -> None:
    """Every closing dialog contains the webhook URL placeholder."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    assert "{webhook_url}" in texts["config"]["create_entry"][kind]


@pytest.mark.parametrize(
    ("name", "size"),
    [("icon.png", (256, 256)), ("icon@2x.png", (512, 512))],
)
def test_brand_icon_dimensions(name: str, size: tuple[int, int]) -> None:
    """Brand icons have the sizes required for local brand images."""
    assert _png_size(INTEGRATION / "brand" / name) == size


@pytest.mark.parametrize("language", ["en", "de"])
def test_translations_contain_no_urls(language: str) -> None:
    """hassfest rejects URLs in translations, so they must live in placeholders."""
    values = _load(INTEGRATION / "translations" / f"{language}.json")
    assert "http://" not in json.dumps(values)
    assert "https://" not in json.dumps(values)


def test_icons_cover_the_entities() -> None:
    """Every entity has an icon translation; the alarm lamp lights up when active."""
    icons = _load(INTEGRATION / "icons.json")["entity"]
    assert icons["binary_sensor"]["alarm"] == {
        "default": "mdi:alarm-light-outline",
        "state": {"on": "mdi:alarm-light"},
    }
    assert icons["event"]["alarm"] == {"default": "mdi:fire-truck"}
    assert icons["sensor"]["last_alarm"] == {"default": "mdi:clock-alert-outline"}


@pytest.mark.parametrize(
    ("language", "names"),
    [
        ("en", ("Mission active", "Alarm", "Last alarm")),
        ("de", ("Einsatz aktiv", "Alarm", "Letzter Alarm")),
    ],
)
def test_translations_name_the_alarm_entities(
    language: str, names: tuple[str, str, str]
) -> None:
    """The entity names are translated, the event type has a label."""
    entities = _load(INTEGRATION / "translations" / f"{language}.json")["entity"]
    assert entities["binary_sensor"]["alarm"]["name"] == names[0]
    assert entities["event"]["alarm"]["name"] == names[1]
    assert entities["sensor"]["last_alarm"]["name"] == names[2]
    event_type = entities["event"]["alarm"]["state_attributes"]["event_type"]
    assert event_type["state"]["alarm"] == "Alarm"


def test_icons_cover_the_reply_entities_and_actions() -> None:
    """The buttons, the sensor and the actions have an icon."""
    icons = _load(INTEGRATION / "icons.json")
    assert icons["entity"]["button"]["accept"] == {"default": "mdi:check-circle"}
    assert icons["entity"]["button"]["reject"] == {"default": "mdi:close-circle"}
    assert icons["entity"]["button"]["reset_alarm"] == {
        "default": "mdi:alarm-light-off"
    }
    assert icons["entity"]["button"]["simulate_alarm"] == {
        "default": "mdi:alarm-light-outline"
    }
    assert icons["entity"]["sensor"]["last_acceptance"] == {
        "default": "mdi:account-clock"
    }
    assert "last_mission_accepted" not in icons["entity"]["binary_sensor"]
    assert icons["entity"]["sensor"]["last_reply"] == {
        "default": "mdi:message-reply-text"
    }
    assert icons["services"] == {
        "accept": {"service": "mdi:check-circle"},
        "reject": {"service": "mdi:close-circle"},
        "reset_alarm": {"service": "mdi:alarm-light-off"},
        "reset_scheduled_test": icons["services"]["reset_scheduled_test"],
        "simulate_alarm": {"service": "mdi:alarm-light-outline"},
    }


@pytest.mark.parametrize("language", ["en", "de"])
def test_translations_cover_replies_actions_and_exceptions(language: str) -> None:
    """Buttons, sensor states, actions and errors are translated."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    entity = texts["entity"]
    assert entity["button"]["accept"]["name"]
    assert entity["button"]["reject"]["name"]
    assert entity["button"]["reset_alarm"]["name"]
    assert entity["button"]["simulate_alarm"]["name"]
    assert entity["event"]["alarm"]["state_attributes"]["simulated"]["name"]
    for key in (
        "simulated_alarm_active",
        "real_alarm_active",
        "scheduled_test_active",
        "scheduled_test_not_set_up",
    ):
        assert texts["exceptions"][key]["message"]
    assert "Home Assistant" in entity["sensor"]["last_acceptance"]["name"]
    assert "Home Assistant" in entity["sensor"]["last_reply"]["name"]
    issue = texts["issues"]["calendar_filter"]
    assert issue["title"]
    assert "{title}" in issue["description"]
    # The texts name the entity as it is called.
    name = entity["sensor"]["last_acceptance"]["name"]
    assert name in issue["description"]
    assert name in texts["options"]["step"]["calendar_setup"]["description"]
    last_reply = entity["sensor"]["last_reply"]
    assert last_reply["name"]
    assert set(last_reply["state"]) == {
        "accepted",
        "rejected",
        "failed",
        "no_mission",
    }
    assert "{status}" in texts["exceptions"]["reply_http_error"]["message"]
    assert "{transport}" in texts["exceptions"]["invalid_transport"]["message"]
    assert set(texts["selector"]["transport"]["options"]) == set(TRANSPORTS)
    for label in texts["selector"]["transport"]["options"].values():
        assert label
    assert texts["exceptions"]["reply_connection_error"]["message"]
    for service in (
        "accept",
        "reject",
        "reset_alarm",
        "reset_scheduled_test",
        "simulate_alarm",
    ):
        assert texts["services"][service]["name"]
        assert texts["services"][service]["description"]
    fields = texts["services"]["accept"]["fields"]
    assert set(fields) == {"config_entry_id", "transport", "latitude", "longitude"}
    assert set(texts["services"]["reject"]["fields"]) == {"config_entry_id"}
    assert set(texts["services"]["reset_alarm"]["fields"]) == {"config_entry_id"}
    reset_test = texts["services"]["reset_scheduled_test"]["fields"]
    assert set(reset_test) == {"config_entry_id"}
    simulate = texts["services"]["simulate_alarm"]["fields"]
    assert set(simulate) == {"config_entry_id", "kind"}
    kinds = texts["selector"]["simulate_kind"]["options"]
    assert list(kinds) == list(SIMULATE_KINDS)
    for field in fields.values():
        assert field["name"]
        assert field["description"]


@pytest.mark.parametrize(
    ("language", "name", "labels"),
    [
        ("en", "Mode of transport", ["Car", "On foot", "Bicycle"]),
        ("de", "Verkehrsmittel", ["Auto", "Zu Fuß", "Fahrrad"]),
    ],
)
def test_transport_select_has_texts_and_icons(
    language: str, name: str, labels: list[str]
) -> None:
    """The select has a name, a label for every value and its icons."""
    icons = _load(INTEGRATION / "icons.json")["entity"]["select"]
    assert icons["transport"] == {
        "default": "mdi:car",
        "state": {"feet": "mdi:walk", "bicycle": "mdi:bicycle"},
    }
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    entity = texts["entity"]["select"]["transport"]
    assert entity["name"] == name
    assert entity["state"] == dict(zip(TRANSPORTS, labels, strict=True))


@pytest.mark.parametrize(
    ("language", "prefix", "names"),
    [
        (
            "en",
            "accepted",
            [
                "Total accepted missions",
                "Accepted missions today",
                "Accepted missions this month",
                "Accepted missions this year",
            ],
        ),
        (
            "de",
            "accepted",
            [
                "Zugesagte Einsätze gesamt",
                "Zugesagte Einsätze heute",
                "Zugesagte Einsätze diesen Monat",
                "Zugesagte Einsätze dieses Jahr",
            ],
        ),
        (
            "en",
            "alarms",
            ["Total alarms", "Alarms today", "Alarms this month", "Alarms this year"],
        ),
        (
            "de",
            "alarms",
            [
                "Alarme gesamt",
                "Alarme heute",
                "Alarme diesen Monat",
                "Alarme dieses Jahr",
            ],
        ),
    ],
)
def test_counters_have_names_and_icons(
    language: str, prefix: str, names: list[str]
) -> None:
    """The counter in total and the ones for the periods."""
    icons = _load(INTEGRATION / "icons.json")["entity"]["sensor"]
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    sensors = texts["entity"]["sensor"]
    keys = [f"{prefix}_{key}" for key in ("total", "day", "month", "year")]
    assert [sensors[key]["name"] for key in keys] == names
    for key in keys:
        assert icons[key]["default"].startswith("mdi:")


@pytest.mark.parametrize(
    ("language", "name"),
    [("en", "Alarm path connected"), ("de", "Alarmweg verbunden")],
)
def test_alarm_path_sensor_has_texts_and_icons(language: str, name: str) -> None:
    """Name, icons and a text for every path and every reason."""
    icons = _load(INTEGRATION / "icons.json")["entity"]["binary_sensor"]
    assert icons["alarm_path_connected"] == {
        "default": "mdi:lan-pending",
        "state": {"off": "mdi:lan-disconnect", "on": "mdi:lan-connect"},
    }
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    entity = texts["entity"]["binary_sensor"]["alarm_path_connected"]
    assert entity["name"] == name
    attributes = entity["state_attributes"]
    assert set(attributes) == {"alarm_path", "reason"}
    for key, values in (("alarm_path", AlarmPath), ("reason", PathReason)):
        assert attributes[key]["name"]
        assert list(attributes[key]["state"]) == [str(value) for value in values]
        assert all(attributes[key]["state"].values())


# The entities of regular tests: platform -> keys.
SCHEDULED_TEST_ENTITIES = {
    "binary_sensor": ["scheduled_test"],
    "event": ["scheduled_test"],
    "sensor": [
        "last_scheduled_test",
        *(f"scheduled_test_calls_{slot}" for slot in SCHEDULE_SLOTS),
    ],
    "button": ["reset_scheduled_test", "simulate_scheduled_test"],
}


@pytest.mark.parametrize("language", ["en", "de"])
def test_regular_tests_have_names_and_icons(language: str) -> None:
    """Every new entity has an icon and a name of its own."""
    icons = _load(INTEGRATION / "icons.json")
    entities = _load(INTEGRATION / "translations" / f"{language}.json")["entity"]
    for platform, keys in SCHEDULED_TEST_ENTITIES.items():
        names = [entities[platform][key]["name"] for key in keys]
        assert len(set(names)) == len(keys)
        for key in keys:
            assert icons["entity"][platform][key]["default"].startswith("mdi:")
    assert icons["services"]["reset_scheduled_test"]["service"].startswith("mdi:")
    # Both events have the same attribute, and the event type is named like its entity.
    for key in ("alarm", "scheduled_test"):
        event = entities["event"][key]
        attributes = event["state_attributes"]
        assert set(attributes) == {"event_type", "simulated"}
        assert attributes["event_type"]["state"] == {key: event["name"]}


@pytest.mark.parametrize(
    ("language", "risk", "groups", "silent"),
    [
        (
            "en",
            "**A real mission in this time window counts as a",
            "one per group",
            'The event "Alarm" stays silent then',
        ),
        (
            "de",
            "**Auch ein echter Einsatz in diesem Zeitfenster",
            "einen je Gruppe",
            "Das Ereignis „Alarm“ bleibt dabei still",
        ),
    ],
)
def test_the_dialogs_name_both_risks_of_regular_tests(
    language: str, risk: str, groups: str, silent: str
) -> None:
    """A mission can be taken for a test, and one test can cause several calls.

    Automations on "Alarm" alone do not run then.
    """
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    steps = texts["options"]["step"]
    for step in ("test_schedules", "add_schedule", "edit_schedule"):
        assert risk in steps[step]["description"]
        assert silent in steps[step]["description"]
    # Only a new time enables entities, so only then Home Assistant reloads once more.
    assert " 30 " in steps["add_schedule"]["description"]
    assert " 30 " not in steps["edit_schedule"]["description"]
    assert groups in steps["test_schedules"]["description"]
    assert "{schedules}" in steps["test_schedules"]["description"]
    assert "{schedule}" in steps["delete_schedule"]["description"]
    fields = {
        "frequency",
        "weekday",
        "time",
        "duration",
        "limit_enabled",
        "test_calls",
    }
    for step in ("add_schedule", "edit_schedule"):
        assert set(steps[step]["data"]) == fields
        assert set(steps[step]["data_description"]) == fields
        assert groups in steps[step]["data_description"]["test_calls"]
    selector = texts["selector"]
    assert list(selector["frequency"]["options"]) == list(FREQUENCIES)
    assert list(selector["weekday"]["options"]) == list(WEEKDAYS)
    assert set(selector["schedule_overview"]["options"]) == {"all", "limited", "none"}


@pytest.mark.parametrize("language", ["en", "de"])
def test_error_messages_do_not_contain_addresses(language: str) -> None:
    """The translated errors name no URL and no ID."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    for error in texts["exceptions"].values():
        assert "http://" not in error["message"].lower()
        assert "https://" not in error["message"].lower()
        assert "uuid" not in error["message"].lower()


def test_services_yaml_matches_the_translations_and_the_schemas() -> None:
    """Every field of services.yaml is translated and the transport list matches."""
    services = yaml_util.load_yaml(str(INTEGRATION / "services.yaml"))
    assert set(services) == {
        "accept",
        "reject",
        "reset_alarm",
        "reset_scheduled_test",
        "simulate_alarm",
    }
    assert set(services["accept"]["fields"]) == {
        "config_entry_id",
        "transport",
        "latitude",
        "longitude",
    }
    assert set(services["reject"]["fields"]) == {"config_entry_id"}
    assert set(services["reset_alarm"]["fields"]) == {"config_entry_id"}
    assert set(services["reset_scheduled_test"]["fields"]) == {"config_entry_id"}
    assert set(services["simulate_alarm"]["fields"]) == {"config_entry_id", "kind"}
    kind = services["simulate_alarm"]["fields"]["kind"]["selector"]["select"]
    assert kind["options"] == list(SIMULATE_KINDS)
    assert kind["translation_key"] == "simulate_kind"
    for service in services.values():
        entry = service["fields"]["config_entry_id"]
        assert entry["required"] is True
        assert entry["selector"] == {"config_entry": {"integration": DOMAIN}}
    transport = services["accept"]["fields"]["transport"]["selector"]["select"]
    assert transport["options"] == list(TRANSPORTS)
    assert transport["translation_key"] == "transport"
    assert list(TRANSPORTS) == ["car", "feet", "bicycle"]
    assert dict(TRANSPORT_API_VALUES) == {
        "car": "CAR",
        "feet": "FEET",
        "bicycle": "BICYCLE",
    }
    for key in ("latitude", "longitude"):
        assert services["accept"]["fields"][key]["selector"]["number"]["step"] == "any"


def test_triggers_yaml_describes_the_trigger() -> None:
    """The editor offers the event entities only; there are no options."""
    triggers = yaml_util.load_yaml(str(INTEGRATION / "triggers.yaml"))
    assert triggers == {
        TRIGGER_ALARM_RECEIVED: {
            "target": {"entity": {"integration": DOMAIN, "domain": "event"}}
        }
    }


@pytest.mark.parametrize("language", ["en", "de"])
def test_trigger_has_texts_and_an_icon(language: str) -> None:
    """Name and description are translated; the description names both events."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    assert set(texts["triggers"]) == {TRIGGER_ALARM_RECEIVED}
    trigger = texts["triggers"][TRIGGER_ALARM_RECEIVED]
    assert set(trigger) == {"name", "description"}
    assert trigger["name"]
    for event in texts["entity"]["event"].values():
        assert event["name"] in trigger["description"]
    icons = _load(INTEGRATION / "icons.json")
    assert icons["triggers"] == {TRIGGER_ALARM_RECEIVED: {"trigger": "mdi:alarm-light"}}


def test_no_removed_option_is_left() -> None:
    """The kind of alarm is chosen through the event entity, not through an option."""
    files = [
        *INTEGRATION.rglob("*.py"),
        *INTEGRATION.rglob("*.json"),
        *INTEGRATION.rglob("*.yaml"),
        *(ROOT / "blueprints").rglob("*.yaml"),
    ]
    assert len(files) > 10
    for path in files:
        text = path.read_text("utf-8")
        for removed in ("alarm_type", "run_on_scheduled_test"):
            assert removed not in text, f"{removed} in {path.relative_to(ROOT)}"


@pytest.mark.parametrize("language", ["en", "de"])
def test_translations_cover_the_options_and_the_reconfigure_flow(
    language: str,
) -> None:
    """Both flows, their fields, errors and closing dialogs are translated."""
    keys = _flatten(_load(INTEGRATION / "translations" / f"{language}.json"))
    expected = {
        "config.step.reconfigure.title",
        "config.step.reconfigure.description",
        "config.step.reconfigure.data.reply_url",
        "config.step.reconfigure.data.alarm_source",
        "config.step.reconfigure.data.regenerate_webhook",
        "config.step.reconfigure.data_description.reply_url",
        "config.step.reconfigure.data_description.alarm_source",
        "config.step.reconfigure.data_description.regenerate_webhook",
        "config.abort.reconfigure_successful",
        "config.abort.reconfigure_successful_new_webhook",
        "options.step.init.title",
        "options.step.init.description",
        "options.step.init.menu_options.settings",
        "options.step.init.menu_options.test_schedules",
        "options.step.settings.title",
        "options.step.settings.description",
    }
    for field in (
        "require_token",
        "reset_minutes",
        "default_transport",
        "location_source",
    ):
        expected.add(f"options.step.settings.data.{field}")
        expected.add(f"options.step.settings.data_description.{field}")
    assert expected <= keys


@pytest.mark.parametrize("language", ["en", "de"])
def test_translations_cover_the_location_source(language: str) -> None:
    """The dropdown, both follow-up steps of both flows and the errors have texts."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    # The order of the dropdown is the order of the options in the translation.
    options = texts["selector"]["location_source"]["options"]
    assert list(options) == list(LOCATION_SOURCES)
    fields = {
        "location_manual": {"location_latitude", "location_longitude"},
        "location_entity": {"location_entity"},
    }
    for flow in ("config", "options"):
        steps = texts[flow]["step"]
        for step, names in fields.items():
            assert steps[step]["title"]
            assert steps[step]["description"]
            assert set(steps[step]["data"]) == names
            assert set(steps[step]["data_description"]) == names
        assert texts[flow]["error"]["invalid_latitude"]
        assert texts[flow]["error"]["invalid_longitude"]
    for step in ("settings", "ntfy"):
        data = texts["options"]["step"][step]["data"]
        assert "location_source" in data
        assert "location_entity" not in data
    assert "location_entity" not in texts["config"]["step"]["reply_settings"]["data"]


@pytest.mark.parametrize("language", ["en", "de"])
def test_options_form_shows_the_access_and_warns_about_the_reload(
    language: str,
) -> None:
    """The description names URL, header and token and the reset of a running alarm."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    step = texts["options"]["step"]["settings"]
    for placeholder in ("webhook_url", "url_kind", "token_header", "token"):
        assert f"{{{placeholder}}}" in step["description"]
    reload_hint = {
        "en": "Saving reloads the integration; an alarm that is active at that "
        "moment is reset.",
        "de": "Speichern lädt die Integration neu; ein gerade aktiver Alarm wird "
        "dabei zurückgesetzt.",
    }[language]
    assert reload_hint in step["description"]
    token_hint = step["data_description"]["require_token"]
    assert "x-ff-agent-token" in token_hint
    assert "header_names" in token_hint
    reconfigure = texts["config"]["step"]["reconfigure"]["description"]
    assert reload_hint in reconfigure


@pytest.mark.parametrize("language", ["en", "de"])
@pytest.mark.parametrize("kind", ["internal", "path_only"])
def test_unreachable_url_dialogs_point_to_reconfigure(language: str, kind: str) -> None:
    """Saved without alarm: the way out is the cloud link and the reconfigure flow."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    text = texts["config"]["create_entry"][kind]
    assert "{cloud_url}" in text
    assert {"en": "Reconfigure", "de": "Neu konfigurieren"}[language] in text
    assert "ntfy" in text
    for outdated in ("remove this entry", "lege sie neu an", "Entferne danach"):
        assert outdated not in text


@pytest.mark.parametrize("language", ["en", "de"])
def test_new_webhook_dialog_shows_the_access_once(language: str) -> None:
    """The closing dialog after a new access shows URL, header name and token."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    text = texts["config"]["abort"]["reconfigure_successful_new_webhook"]
    for placeholder in ("webhook_url", "token_header", "token"):
        assert f"{{{placeholder}}}" in text


@pytest.mark.parametrize("language", ["en", "de"])
def test_reply_url_help_names_the_place_in_the_person_settings(language: str) -> None:
    """The help of the field points to the personal settings of the person."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    step = texts["config"]["step"]["user"]
    text = step["data_description"]["reply_url"]
    assert "Weblinks für Einsatzmeldung" in text
    assert "Übung/Einsatz" in text
    for outdated in ("Einsatzrückmeldungen", "Mission replies"):
        assert outdated not in text
    # hassfest does not allow URLs in translations.
    assert "http://" not in text
    assert "https://" not in text


# --- The alarm source (ADR 0003) -----------------------


@pytest.mark.parametrize(
    ("language", "warning"), [("en", "real rejection"), ("de", "echte Absage")]
)
def test_every_menu_with_the_check_warns(language: str, warning: str) -> None:
    """The check of the reply URL can be a real rejection; every dialog says so."""
    steps = _load(INTEGRATION / "translations" / f"{language}.json")["config"]["step"]
    for step, options in MENUS.items():
        if "reply_check_run" in options:
            assert warning in steps[step]["description"]


@pytest.mark.parametrize("language", ["en", "de"])
def test_menus_have_exactly_their_options(language: str) -> None:
    """Every menu option of the flow has a label, and no label is left over."""
    steps = _load(INTEGRATION / "translations" / f"{language}.json")["config"]["step"]
    for step, options in MENUS.items():
        assert list(steps[step]["menu_options"]) == options


@pytest.mark.parametrize(
    ("language", "word"), [("en", "(recommended)"), ("de", "(empfohlen)")]
)
def test_cloud_is_recommended_in_the_first_question(language: str, word: str) -> None:
    """Menus have no preselection, so the recommendation is in the label."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    steps = texts["config"]["step"]
    for step in ("alarm_source", "alarm_source_cloud"):
        assert word in steps[step]["menu_options"]["cloud"]
        assert word not in steps[step]["menu_options"]["no_cloud"]
    assert word in texts["selector"]["alarm_source"]["options"]["webhook"]


@pytest.mark.parametrize("language", ["en", "de"])
def test_guides_have_numbered_steps(language: str) -> None:
    """The guides for the cloud and for ntfy are numbered step by step."""
    steps = _load(INTEGRATION / "translations" / f"{language}.json")["config"]["step"]
    for step in ("cloud_setup", "cloud_setup_retry", "cloud_not_connected"):
        lines = steps[step]["description"].split("\n")
        assert {"1.", "2.", "3."} <= {line[:2] for line in lines}
    ntfy = steps["ntfy"]["description"]
    for number in ("**1.", "**2.", "**3.", "**4."):
        assert number in ntfy


@pytest.mark.parametrize("language", ["en", "de"])
def test_ntfy_texts_show_the_url_for_ff_agent(language: str) -> None:
    """The guide, the closing dialogs and the options show the GET URL."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    config = texts["config"]
    for text in (
        config["step"]["ntfy"]["description"],
        config["create_entry"]["ntfy_other_address"],
        config["abort"]["reconfigure_successful_ntfy_other_address"],
        texts["options"]["step"]["ntfy"]["description"],
    ):
        assert "{ntfy_publish_url}" in text
        assert "GET" in text
    guide = config["step"]["ntfy"]["description"]
    for placeholder in ("ntfy_topic", "ntfy_setup_url", "ntfy_integration_url"):
        assert f"{{{placeholder}}}" in guide
    cloud_guide = config["step"]["cloud_setup"]["description"]
    assert "{cloud_url}" in cloud_guide
    assert "{network_url}" in cloud_guide
    assert "{cloud_url}" in texts["options"]["step"]["settings"]["description"]


@pytest.mark.parametrize("language", ["en", "de"])
def test_short_ntfy_closing_texts_repeat_no_values(language: str) -> None:
    """If the guide showed the URL, the closing text only points to a test alarm."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    config = texts["config"]
    test_alarm = {"en": "test alarm", "de": "Testalarm"}[language]
    good_to_know = {"en": "Good to know", "de": "Gut zu wissen"}[language]
    for text in (
        config["create_entry"]["ntfy"],
        config["abort"]["reconfigure_successful_ntfy"],
    ):
        assert not re.findall(r"\{\w+\}", text)
        assert "GET" not in text
        assert test_alarm in text
    assert good_to_know in config["create_entry"]["ntfy"]


@pytest.mark.parametrize("language", ["en", "de"])
def test_ntfy_issue_names_the_entry(language: str) -> None:
    """The repair issue names the entry and nothing secret."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    issue = texts["issues"]["ntfy_entity_missing"]
    assert issue["title"]
    assert set(re.findall(r"\{(\w+)\}", issue["description"])) == {"title"}


@pytest.mark.parametrize("language", ["en", "de"])
def test_texts_name_no_vendor_and_no_price(language: str) -> None:
    """No company name of FF Agent and no price in the texts."""
    text = (INTEGRATION / "translations" / f"{language}.json").read_text("utf-8")
    for forbidden in (*_FORBIDDEN_VENDOR_WORDS, "€", "eur ", "$"):
        assert forbidden not in text.lower()
    assert "Home Assistant Link" in text


def test_no_vendor_name_in_code_and_user_docs() -> None:
    """No company name of FF Agent in the code or user docs.

    This is an unofficial community project; the device info shows a neutral
    manufacturer and no text names the vendor or operator of FF Agent. The
    repository is public, so names of third parties must not reappear anywhere:
    not in the integration, README, CHANGELOG, blueprints or project page.
    This test file is not scanned because it holds the words (encoded).
    """
    files = [
        path
        for path in INTEGRATION.rglob("*")
        if path.is_file() and path.suffix in {".py", ".json", ".yaml", ".yml"}
    ]
    files += [ROOT / "README.md", ROOT / "CHANGELOG.md"]
    blueprints = list((ROOT / "blueprints").rglob("*.yaml"))
    assert blueprints
    files += blueprints
    files += [ROOT / "site" / "index.html", ROOT / "site" / "sitemap.xml"]
    assert len(files) > 10
    for path in files:
        text = path.read_text("utf-8").lower()
        for forbidden in _FORBIDDEN_VENDOR_WORDS:
            assert forbidden not in text, (
                f"{forbidden!r} found in {path.relative_to(ROOT)}"
            )


def test_project_page_links_only_to_known_hosts() -> None:
    """The page has no third-party scripts and no link to the FF Agent website."""
    page = (ROOT / "site" / "index.html").read_text("utf-8")
    assert set(re.findall(r"https?://([^/\"]+)", page)) == {
        "github.com",
        "hacs.xyz",
        "my.home-assistant.io",
        "rauchstefan.github.io",
        "www.home-assistant.io",
    }
    assert "<script" not in page
    assert "nicht mit dem Hersteller von FF Agent" in page


def test_manifest_does_not_depend_on_ntfy() -> None:
    """ntfy stays optional: no dependency, no after_dependency (ADR 0003, 1.)."""
    manifest = _load(INTEGRATION / "manifest.json")
    assert "ntfy" not in manifest.get("dependencies", [])
    assert "ntfy" not in manifest.get("after_dependencies", [])


@pytest.mark.parametrize(
    ("language", "reconfigure", "service_url"),
    [("en", "Reconfigure", "service URL"), ("de", "Neu konfigurieren", "Dienst-URL")],
)
def test_ntfy_texts_use_the_terms_of_the_ui(
    language: str, reconfigure: str, service_url: str
) -> None:
    """The issue names the fallback; the guide uses the field name of ntfy."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    issue = texts["issues"]["ntfy_entity_missing"]["description"]
    assert reconfigure in issue.split("\n\n")[-1]
    assert service_url in texts["config"]["step"]["ntfy"]["description"]
    assert "Dienstadresse" not in json.dumps(texts, ensure_ascii=False)
    aborts = texts["config"]["abort"]
    assert "{webhook_url}" in aborts["reconfigure_successful_local"]
    assert "GET" in aborts["reconfigure_successful_ntfy_topic_unknown"]


@pytest.mark.parametrize(
    ("language", "subscription", "domain", "free"),
    [("en", "subscription", "domain", "free"), ("de", "Abo", "Domain", "kostenlos")],
)
def test_reconfigure_asks_how_the_alarm_arrives(
    language: str, subscription: str, domain: str, free: str
) -> None:
    """The field is a question and each option names what it requires."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    label = texts["config"]["step"]["reconfigure"]["data"]["alarm_source"]
    assert label.endswith("?")
    options = texts["selector"]["alarm_source"]["options"]
    assert subscription in options["webhook"]
    assert domain in options["webhook"]
    assert free in options["ntfy"]


@pytest.mark.parametrize(
    ("language", "word", "forbidden"),
    [("en", "simulated", "test alarm"), ("de", "Probealarm", "Testalarm")],
)
def test_simulated_alarm_is_never_called_a_test_alarm(
    language: str, word: str, forbidden: str
) -> None:
    """FF Agent has test alarms of its own; they count as real alarms here."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    simulation = [
        texts["services"]["simulate_alarm"],
        texts["entity"]["button"]["simulate_alarm"],
        texts["entity"]["event"]["alarm"]["state_attributes"]["simulated"],
        texts["exceptions"]["simulated_alarm_active"],
        texts["exceptions"]["real_alarm_active"],
    ]
    dumped = json.dumps(simulation, ensure_ascii=False)
    assert word.lower() in dumped.lower()
    assert forbidden.lower() not in dumped.lower()


# --- The personal calendar (ADR 0004) -----------------------


@pytest.mark.parametrize(
    ("language", "reload_hint", "keep_working"),
    [
        ("en", "Saving reloads the integration", "keep working"),
        ("de", "Speichern lädt die Integration neu", "funktionieren weiter"),
    ],
)
def test_calendar_dialogs_are_complete(
    language: str, reload_hint: str, keep_working: str
) -> None:
    """Both flows explain the two settings; menus, fields and errors have texts."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    options = texts["options"]["step"]
    reauth = texts["config"]["step"]["reauth_confirm"]
    for step in (options["calendar_setup"], reauth):
        for setting in (
            "nur meine Einsätze anzeigen (Teilnehmer)",
            "nur anstehende/aktive Einsätze anzeigen",
            "Zugriff aktiviert",
            "Integrierte",
        ):
            assert setting in step["description"]
        assert reload_hint in step["description"]
        assert set(step["data"]) == {"calendar_url"}
        assert set(step["data_description"]) == {"calendar_url"}
    assert reload_hint in options["calendar_remove"]["description"]
    assert keep_working in reauth["description"]
    assert "{title}" in reauth["description"]
    assert texts["config"]["abort"]["reauth_successful"]

    assert list(options["init"]["menu_options"]) == MENU_OPTIONS
    assert list(options["calendar"]["menu_options"]) == MENU_CALENDAR
    for step in ("calendar_confirm", "calendar_confirm_empty"):
        assert list(options[step]["menu_options"]) == MENU_CALENDAR_CONFIRM
    confirm = options["calendar_confirm"]["description"]
    assert set(re.findall(r"\{(\w+)\}", confirm)) == {"count", "last"}

    errors = {
        "invalid_calendar_url",
        "calendar_credentials_missing",
        "calendar_auth_failed",
        "calendar_unreachable",
        "calendar_invalid",
        "calendar_in_use",
    }
    for flow in ("config", "options"):
        assert errors <= set(texts[flow]["error"])


@pytest.mark.parametrize("language", ["en", "de"])
def test_calendar_dialogs_show_the_picture_once(language: str) -> None:
    """The picture is a paragraph of its own after the list, with an alt text."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    picture = re.compile(r"!\[[^\[\]]+\]\(\{calendar_image_url\}\)")
    for step in (
        texts["options"]["step"]["calendar_setup"],
        texts["config"]["step"]["reauth_confirm"],
    ):
        assert step["description"].count("{calendar_image_url}") == 1
        paragraphs = step["description"].split("\n\n")
        (index,) = [i for i, text in enumerate(paragraphs) if picture.fullmatch(text)]
        steps = paragraphs[index - 1].split("\n")
        assert [line[:3] for line in steps] == ["1. ", "2. ", "3. ", "4. "]
        assert "Basis Authentifizierung" in steps[3]


def test_calendar_picture_exists() -> None:
    """The address points to a file of this repository; the README shows it twice."""
    base = "https://raw.githubusercontent.com/rauchstefan/ha-ff-agent/main/"
    assert CALENDAR_IMAGE_URL.startswith(base)
    width, height = _png_size(ROOT / CALENDAR_IMAGE_URL.removeprefix(base))
    assert width > 0
    assert height > 0
    assert (ROOT / "README.md").read_text("utf-8").count(CALENDAR_IMAGE_URL) == 2


@pytest.mark.parametrize(
    ("language", "acceptance", "reply"),
    [
        (
            "en",
            "Last acceptance via app and Home Assistant",
            "Last reply via Home Assistant",
        ),
        (
            "de",
            "Letzte Zusage via App und Home Assistant",
            "Letzte Rückmeldung via Home Assistant",
        ),
    ],
)
def test_names_of_the_reply_entities(
    language: str, acceptance: str, reply: str
) -> None:
    """Both names are fixed and every text that names the sensor uses the new one."""
    texts = _load(INTEGRATION / "translations" / f"{language}.json")
    entity = texts["entity"]
    assert entity["sensor"]["last_acceptance"]["name"] == acceptance
    assert entity["sensor"]["last_reply"]["name"] == reply
    for description in (
        texts["options"]["step"]["calendar_setup"]["description"],
        texts["issues"]["new_feature_calendar"]["description"],
        texts["issues"]["calendar_filter"]["description"],
    ):
        assert acceptance in description
