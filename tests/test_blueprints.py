"""Tests of the automation blueprints in ``blueprints/automation/ff_agent``.

The static tests check every file: valid blueprint, metadata, and that the German and
the English file of a blueprint differ in their texts only. The behaviour tests run the
blueprints as automations against the real integration. Lights, speech output and phone
are mocked, and every reply goes to the mock of the HTTP client.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from collections.abc import AsyncGenerator, Generator
from datetime import timedelta
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any
from unittest.mock import patch
from urllib.parse import unquote

import pytest
from homeassistant import components
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint import models
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util import yaml as yaml_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.ff_agent.const import DOMAIN

from .common import async_setup_entry, entry_with_schedules
from .const import ACCEPT_URL, OTHER_ACCEPT_URL, REJECT_URL, WEEKLY

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

ROOT = Path(__file__).parent.parent
FOLDER = ROOT / "blueprints" / "automation" / "ff_agent"
KINDS = ("alarm_light", "alarm_announcement", "alarm_notification")
LANGUAGES = ("de", "en")
FILES = [f"{kind}_{language}.yaml" for kind in KINDS for language in LANGUAGES]
SOURCE_URL = "https://github.com/rauchstefan/ha-ff-agent/blob/main/"
MOBILE_APP = "homeassistant.components.mobile_app"

# What the blueprints show or say with their default texts.
TEXTS = {
    "de": {
        "announcement": "Achtung, Alarm!",
        "announcement_simulated": "Test. Achtung, Alarm!",
        "announcement_scheduled": "Geplanter Probealarm. Achtung, Alarm!",
        "title": "Alarm",
        "title_simulated": "Test: Alarm",
        "title_scheduled": "Geplanter Probealarm: Alarm",
        "message": "Du wurdest über FF Agent alarmiert.",
        "accept": "Zusagen",
        "reject": "Absagen",
        "accepted": "Zusage an FF Agent gesendet.",
        "rejected": "Absage an FF Agent gesendet.",
        "failed": (
            "Unklar, ob die Rückmeldung angekommen ist. "
            "Bitte in FF Agent prüfen und dort antworten."
        ),
        "simulated": "Test: Der Knopf funktioniert. An FF Agent wurde nichts gesendet.",
    },
    "en": {
        "announcement": "Attention, alarm!",
        "announcement_simulated": "Simulated alarm. Attention, alarm!",
        "announcement_scheduled": "Scheduled test. Attention, alarm!",
        "title": "Alarm",
        "title_simulated": "Simulated alarm: Alarm",
        "title_scheduled": "Scheduled test: Alarm",
        "message": "You have been alerted through FF Agent.",
        "accept": "Accept",
        "reject": "Decline",
        "accepted": "Acceptance sent to FF Agent.",
        "rejected": "Decline sent to FF Agent.",
        "failed": (
            "It is unclear whether your reply arrived. "
            "Please check in FF Agent and answer there."
        ),
        "simulated": (
            "Simulated alarm: the button works. Nothing was sent to FF Agent."
        ),
    },
}


def _load(name: str) -> dict[str, Any]:
    return yaml_util.load_yaml(str(FOLDER / name))


def _blueprint(name: str) -> models.Blueprint:
    return models.Blueprint(
        _load(name),
        expected_domain="automation",
        path=name,
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )


# --- Static checks ---------------------------------------------------------------


def test_the_folder_holds_every_blueprint_in_both_languages() -> None:
    """There are exactly the agreed files; their names are fixed once published."""
    assert sorted(path.name for path in FOLDER.iterdir()) == sorted(FILES)


@pytest.mark.parametrize("name", FILES)
def test_blueprint_is_valid_and_uses_every_input(name: str) -> None:
    """Home Assistant loads the file; no input is undefined or unused."""
    blueprint = _blueprint(name)

    assert blueprint.validate() is None
    # Undefined inputs fail in the constructor, unused ones only here.
    assert yaml_util.extract_inputs(blueprint.data) == set(blueprint.inputs)


@pytest.mark.parametrize("name", FILES)
def test_blueprint_metadata(name: str) -> None:
    """Minimum version, source, author and mode are as agreed."""
    data = _blueprint(name).data
    hacs = json.loads((ROOT / "hacs.json").read_text("utf-8"))
    metadata = data["blueprint"]

    assert metadata["homeassistant"]["min_version"] == hacs["homeassistant"]
    path = f"blueprints/automation/ff_agent/{name}"
    assert metadata["source_url"] == SOURCE_URL + path
    assert metadata["author"] == "rauchstefan"
    assert metadata["name"].startswith("FF Agent: ")
    assert data["mode"] == "restart"


@pytest.mark.parametrize("name", FILES)
def test_blueprint_does_not_use_the_trigger_of_the_integration(name: str) -> None:
    """The files come from the branch main, also for users of an older release.

    Version 1.0.0 does not know the trigger ff_agent.alarm_received. The automation
    would be invalid there and stay silent on an alarm; there is no fallback in YAML.
    """
    triggers = _load(name)["triggers"]
    assert triggers
    for trigger in triggers:
        assert not trigger["trigger"].startswith(f"{DOMAIN}.")


def _logic(value: Any) -> Any:
    """Return the file without its texts: what is left must not depend on the language.

    Texts are replaced, not removed, so a text that is missing in one language still
    shows up. Texts are: names, descriptions, the defaults of text inputs, aliases, the
    reasons of "stop" and the source URL.
    """
    if isinstance(value, list):
        return [_logic(item) for item in value]
    if not isinstance(value, dict):
        return value
    selector = value.get("selector")
    text_input = isinstance(selector, dict) and "text" in selector
    result = {}
    for key, item in value.items():
        is_text = key in ("name", "description", "alias", "stop", "source_url")
        if (is_text or (key == "default" and text_input)) and isinstance(item, str):
            result[key] = "<text>"
        else:
            result[key] = _logic(item)
    return result


@pytest.mark.parametrize("kind", KINDS)
def test_both_languages_have_the_same_logic(kind: str) -> None:
    """German and English file differ in their texts only."""
    german = _load(f"{kind}_de.yaml")
    english = _load(f"{kind}_en.yaml")

    assert _logic(german) == _logic(english)
    # Same order of the fields in the interface.
    assert list(german["blueprint"]["input"]) == list(english["blueprint"]["input"])
    assert german["blueprint"]["name"] != english["blueprint"]["name"]
    assert german["blueprint"]["description"] != english["blueprint"]["description"]


def test_logic_comparison_notices_a_difference() -> None:
    """The comparison above is not blind: a changed filter or default is found."""
    changed = _load("alarm_light_de.yaml")
    changed["triggers"][0]["not_to"] = ["unavailable"]
    assert _logic(changed) != _logic(_load("alarm_light_en.yaml"))

    changed = _load("alarm_light_de.yaml")
    changed["blueprint"]["input"]["brightness"]["default"] = 50
    assert _logic(changed) != _logic(_load("alarm_light_en.yaml"))


@pytest.mark.parametrize("name", FILES)
def test_blueprint_texts_follow_the_project_rules(name: str) -> None:
    """No link to the website of FF Agent; a simulation is never a "test alarm"."""
    text = (FOLDER / name).read_text("utf-8").lower()

    assert "ff-agent.com" not in text
    assert "testalarm" not in text
    assert "test alarm" not in text
    # The notification must not break through silent mode.
    for forbidden in ("critical", "alarm_stream"):
        assert forbidden not in text


def test_readme_import_buttons_match_the_files() -> None:
    """Every file has one import button, in the README part of its language."""
    readme = (ROOT / "README.md").read_text("utf-8")
    pattern = re.compile(
        r"https://my\.home-assistant\.io/redirect/blueprint_import/"
        r"\?blueprint_url=([^)\s\"]+)"
    )
    german, english = readme.split("\n# English\n")
    for language, part in (("de", german), ("en", english)):
        urls = sorted(unquote(url) for url in pattern.findall(part))
        assert urls == sorted(
            f"{SOURCE_URL}blueprints/automation/ff_agent/{kind}_{language}.yaml"
            for kind in KINDS
        )


# --- Behaviour: helpers ----------------------------------------------------------


@pytest.fixture(autouse=True)
async def stop_automations(hass: HomeAssistant) -> AsyncGenerator[None]:
    """Stop runs that still wait for an answer at the end of a test."""
    yield
    if "automation" in hass.config.components:
        await hass.services.async_call(
            "automation", "turn_off", {"entity_id": "all"}, blocking=True
        )


@pytest.fixture
def phones(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> Generator[dict[str, str]]:
    """Make the notify device action of the companion app usable.

    The package of mobile_app imports many libraries that are not installed here. An
    empty package takes its place, so the real module with the device action is
    loaded and renders title, message and data. Only the lookup of the phone is
    patched. The returned mapping is device ID -> name of the phone.
    """
    package = ModuleType(MOBILE_APP)
    package.__path__ = [str(Path(components.__path__[0]) / "mobile_app")]
    cloud = ModuleType("homeassistant.components.cloud")
    for name, module in (("mobile_app", package), ("cloud", cloud)):
        monkeypatch.setitem(sys.modules, f"homeassistant.components.{name}", module)
        monkeypatch.setattr(components, name, module, raising=False)
    device_action = import_module(f"{MOBILE_APP}.device_action")
    names: dict[str, str] = {}

    with (
        patch.object(
            device_action,
            "webhook_id_from_device_id",
            lambda _hass, device_id: names[device_id],
        ),
        patch.object(
            device_action,
            "get_notify_service",
            lambda _hass, webhook_id: f"mobile_app_{webhook_id}",
        ),
    ):
        yield names

    for key in [key for key in sys.modules if key.startswith(f"{MOBILE_APP}.")]:
        del sys.modules[key]


def _phone(
    hass: HomeAssistant, phones: dict[str, str], name: str
) -> tuple[str, list[ServiceCall]]:
    """Create a phone; return its device ID and the notifications sent to it."""
    entry = MockConfigEntry(domain="fake_mobile", data={})
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("fake_mobile", name)}
    )
    phones[device.id] = name
    return device.id, async_mock_service(hass, "notify", f"mobile_app_{name}")


def _event_entity(
    hass: HomeAssistant, entry: MockConfigEntry, key: str = "alarm"
) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        "event", DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert entity_id is not None
    return entity_id


async def _person(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    """Set up the entry of a person and return its alarm event entity."""
    await async_setup_entry(hass, entry)
    return _event_entity(hass, entry)


async def _spin() -> None:
    """Let the automations run.

    async_block_till_done would wait for a run that waits for an answer.
    """
    for _ in range(100):
        await asyncio.sleep(0)


async def _automate(
    hass: HomeAssistant, *automations: tuple[str, dict[str, Any]]
) -> None:
    """Create one automation per pair of blueprint file and inputs."""

    def _load_from_repo(self: models.DomainBlueprints, path: str) -> models.Blueprint:
        return _blueprint(path)

    config = [
        {
            "alias": f"Blueprint {index}",
            "use_blueprint": {"path": name, "input": inputs},
        }
        for index, (name, inputs) in enumerate(automations)
    ]
    with patch.object(models.DomainBlueprints, "_load_blueprint", _load_from_repo):
        assert await async_setup_component(hass, "automation", {"automation": config})
        await hass.async_block_till_done()
    for index in range(len(automations)):
        state = hass.states.get(f"automation.blueprint_{index}")
        assert state is not None
        # An invalid automation would be unavailable.
        assert state.state == "on"


async def _alarm(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.runtime_data.alarm.async_handle_alarm(dt_util.utcnow())
    await _spin()


async def _simulate(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.runtime_data.alarm.async_simulate()
    await _spin()


async def _simulate_test(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.runtime_data.alarm.async_simulate(scheduled_test=True)
    await _spin()


async def _run_by_hand(hass: HomeAssistant) -> None:
    """Start the first automation like "Run actions" in the interface does."""
    await hass.services.async_call(
        "automation", "trigger", {"entity_id": "automation.blueprint_0"}
    )
    await _spin()


async def _tap(hass: HomeAssistant, action_id: str) -> None:
    """Tap a button of a notification."""
    hass.bus.async_fire("mobile_app_notification_action", {"action": action_id})
    await _spin()


def _action_ids(notification: ServiceCall) -> tuple[str, str]:
    accept, reject = notification.data["data"]["actions"]
    return accept["action"], reject["action"]


def _light_inputs(*entities: str, **extra: Any) -> dict[str, Any]:
    return {
        "alarm_entities": list(entities),
        "light_target": {"entity_id": "light.hall"},
        **extra,
    }


def _announcement_inputs(*entities: str, **extra: Any) -> dict[str, Any]:
    return {
        "alarm_entities": list(entities),
        "tts_entity": "tts.test",
        "media_players": ["media_player.hall"],
        **extra,
    }


def _inputs_and_calls(
    hass: HomeAssistant, phones: dict[str, str], kind: str, *entity_ids: str
) -> tuple[dict[str, Any], list[ServiceCall]]:
    """Return minimal inputs of a blueprint and the calls it makes."""
    if kind == "alarm_light":
        return _light_inputs(*entity_ids), async_mock_service(hass, "light", "turn_on")
    if kind == "alarm_announcement":
        calls = async_mock_service(hass, "tts", "speak")
        return _announcement_inputs(*entity_ids), calls
    device_id, calls = _phone(hass, phones, "one")
    return {"alarm_entity": list(entity_ids), "notify_device": device_id}, calls


# --- Behaviour: all blueprints ---------------------------------------------------


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("kind", KINDS)
async def test_first_alarm_runs_but_reload_and_disabling_do_not(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
    kind: str,
    language: str,
) -> None:
    """The very first alarm arrives; nothing else looks like an alarm."""
    entity_id = await _person(hass, mock_config_entry)
    inputs, calls = _inputs_and_calls(hass, phones, kind, entity_id)
    await _automate(hass, (f"{kind}_{language}.yaml", inputs))
    assert hass.states.get(entity_id).state == "unknown"

    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1

    assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await _spin()
    assert len(calls) == 1

    # Disabling removes the state: a change without a new state.
    registry = er.async_get(hass)
    registry.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    await _spin()
    assert hass.states.get(entity_id) is None
    assert len(calls) == 1
    # Without a new state no variable may fail.
    assert "Error rendering variables" not in caplog.text

    # Enabling restores the time of the last alarm: a change without an old state.
    registry.async_update_entity(entity_id, disabled_by=None)
    assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await _spin()
    assert hass.states.get(entity_id).state not in ("unknown", "unavailable")
    assert len(calls) == 1


# --- Behaviour: light and announcement -------------------------------------------


@pytest.mark.parametrize("language", LANGUAGES)
async def test_light_is_turned_on_with_the_brightness(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, language: str
) -> None:
    """The lights are turned on, for a simulated alarm too (default)."""
    entity_id = await _person(hass, mock_config_entry)
    calls = async_mock_service(hass, "light", "turn_on")
    await _automate(hass, (f"alarm_light_{language}.yaml", _light_inputs(entity_id)))

    await _simulate(hass, mock_config_entry)

    assert [dict(call.data) for call in calls] == [
        {"entity_id": ["light.hall"], "brightness_pct": 100}
    ]


@pytest.mark.parametrize("language", LANGUAGES)
async def test_announcement_speaks_the_text(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    language: str,
) -> None:
    """A simulated alarm gets its prefix, a real alarm does not."""
    entity_id = await _person(hass, mock_config_entry)
    calls = async_mock_service(hass, "tts", "speak")
    name = f"alarm_announcement_{language}.yaml"
    await _automate(hass, (name, _announcement_inputs(entity_id)))

    await _simulate(hass, mock_config_entry)
    freezer.tick(timedelta(seconds=1))
    await _alarm(hass, mock_config_entry)

    expected = {
        "entity_id": ["tts.test"],
        "media_player_entity_id": ["media_player.hall"],
    }
    assert [dict(call.data) for call in calls] == [
        {**expected, "message": TEXTS[language]["announcement_simulated"]},
        {**expected, "message": TEXTS[language]["announcement"]},
    ]


@pytest.mark.parametrize("kind", ["alarm_light", "alarm_announcement"])
async def test_simulated_alarm_can_be_left_out(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
    kind: str,
) -> None:
    """With run_on_simulated off only the real alarm runs the automation."""
    entity_id = await _person(hass, mock_config_entry)
    inputs, calls = _inputs_and_calls(hass, phones, kind, entity_id)
    await _automate(hass, (f"{kind}_de.yaml", {**inputs, "run_on_simulated": False}))

    await _simulate(hass, mock_config_entry)
    assert not calls

    freezer.tick(timedelta(seconds=1))
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1

    # "Run actions" skips all conditions.
    await _run_by_hand(hass)
    assert len(calls) == 2


@pytest.mark.parametrize("kind", ["alarm_light", "alarm_announcement"])
async def test_additional_conditions(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
    kind: str,
) -> None:
    """The additional conditions of the user block the run or let it pass."""
    entity_id = await _person(hass, mock_config_entry)
    inputs, calls = _inputs_and_calls(hass, phones, kind, entity_id)
    condition = {"condition": "state", "entity_id": "test.night", "state": "on"}
    await _automate(
        hass, (f"{kind}_de.yaml", {**inputs, "extra_conditions": [condition]})
    )

    hass.states.async_set("test.night", "off")
    await _alarm(hass, mock_config_entry)
    assert not calls

    hass.states.async_set("test.night", "on")
    freezer.tick(timedelta(seconds=31))
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1


async def test_one_automation_for_two_persons(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """Both alarm entities start the same automation."""
    first = await _person(hass, mock_config_entry)
    second = await _person(hass, other_entry)
    calls = async_mock_service(hass, "light", "turn_on")
    await _automate(hass, ("alarm_light_de.yaml", _light_inputs(first, second)))

    await _alarm(hass, mock_config_entry)
    await _alarm(hass, other_entry)

    assert len(calls) == 2


async def test_alarm_without_the_attributes_is_real(
    hass: HomeAssistant,
) -> None:
    """Earlier versions lack the attributes: such an alarm counts as real.

    The automation still has the value of a switch that no longer exists. It must load
    and the value must have no effect.
    """
    hass.states.async_set("event.old_alarm", "unknown")
    hass.states.async_set("event.test", "unknown")
    calls = async_mock_service(hass, "light", "turn_on")
    inputs = _light_inputs(
        "event.old_alarm",
        "event.test",
        run_on_simulated=False,
        run_on_scheduled_test=False,
    )
    await _automate(hass, ("alarm_light_de.yaml", inputs))

    hass.states.async_set(
        "event.old_alarm", dt_util.utcnow().isoformat(), {"event_type": "alarm"}
    )
    await _spin()
    assert len(calls) == 1

    hass.states.async_set(
        "event.test", dt_util.utcnow().isoformat(), {"event_type": "scheduled_test"}
    )
    await _spin()
    assert len(calls) == 2


# --- Behaviour: regular tests ------------------------------------------------------


@pytest.fixture
def scheduled_entry(
    berlin: None, mock_config_entry: MockConfigEntry
) -> MockConfigEntry:
    """Return an entry in a running window in which only the first call is a test."""
    return entry_with_schedules(mock_config_entry, {"1": {**WEEKLY, "test_calls": 1}})


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("both", [True, False], ids=["both events", "alarm only"])
async def test_the_selection_decides_about_scheduled_tests(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    scheduled_entry: MockConfigEntry,
    phones: dict[str, str],
    kind: str,
    both: bool,
) -> None:
    """Without the event "scheduled test" only the call over the limit runs."""
    entity_ids = [await _person(hass, scheduled_entry)]
    if both:
        entity_ids.append(_event_entity(hass, scheduled_entry, "scheduled_test"))
    inputs, calls = _inputs_and_calls(hass, phones, kind, *entity_ids)
    if kind != "alarm_notification":
        # This switch is about "simulate mission" only.
        inputs["run_on_simulated"] = False
        await _automate(hass, (f"{kind}_en.yaml", inputs))
        await _simulate(hass, scheduled_entry)
        assert not calls
        freezer.tick(timedelta(seconds=1))
    else:
        await _automate(hass, (f"{kind}_en.yaml", inputs))

    await _simulate_test(hass, scheduled_entry)
    assert len(calls) == both
    calls.clear()

    freezer.tick(timedelta(seconds=1))
    await _alarm(hass, scheduled_entry)
    assert len(calls) == both
    calls.clear()

    freezer.tick(timedelta(seconds=1))
    await _alarm(hass, scheduled_entry)
    assert len(calls) == 1


@pytest.mark.parametrize("language", LANGUAGES)
async def test_announcement_names_the_scheduled_test(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    scheduled_entry: MockConfigEntry,
    language: str,
) -> None:
    """Simulated or not, a scheduled test has its own prefix."""
    alarm = await _person(hass, scheduled_entry)
    test = _event_entity(hass, scheduled_entry, "scheduled_test")
    calls = async_mock_service(hass, "tts", "speak")
    name = f"alarm_announcement_{language}.yaml"
    await _automate(hass, (name, _announcement_inputs(alarm, test)))

    await _simulate_test(hass, scheduled_entry)
    for _ in range(2):
        freezer.tick(timedelta(seconds=1))
        await _alarm(hass, scheduled_entry)

    texts = TEXTS[language]
    assert [call.data["message"] for call in calls] == [
        texts["announcement_scheduled"],
        texts["announcement_scheduled"],
        texts["announcement"],
    ]


async def test_after_the_last_test_time_is_deleted(
    hass: HomeAssistant, scheduled_entry: MockConfigEntry
) -> None:
    """The event "scheduled test" is disabled; the next alarm runs once, as real."""
    entry = scheduled_entry
    alarm = await _person(hass, entry)
    test = _event_entity(hass, entry, "scheduled_test")
    calls = async_mock_service(hass, "tts", "speak")
    inputs = _announcement_inputs(alarm, test)
    await _automate(hass, ("alarm_announcement_de.yaml", inputs))

    options = {k: v for k, v in entry.options.items() if k != "test_schedules"}
    hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await _spin()
    assert hass.states.get(test) is None
    assert not calls

    await _alarm(hass, entry)
    assert [call.data["message"] for call in calls] == [TEXTS["de"]["announcement"]]


# --- Behaviour: notification -----------------------------------------------------


async def _setup_notification(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    phones: dict[str, str],
    language: str = "de",
    **extra: Any,
) -> list[ServiceCall]:
    """Set up a person with a phone and the notification; return what it receives.

    Both events of the person are selected.
    """
    entity_ids = [
        await _person(hass, entry),
        _event_entity(hass, entry, "scheduled_test"),
    ]
    device_id, notifications = _phone(hass, phones, "one")
    inputs = {"alarm_entity": entity_ids, "notify_device": device_id, **extra}
    await _automate(hass, (f"alarm_notification_{language}.yaml", inputs))
    return notifications


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize(
    ("button", "url", "confirmation"),
    [(0, ACCEPT_URL, "accepted"), (1, REJECT_URL, "rejected")],
)
async def test_answer_is_sent_once_and_confirmed(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
    language: str,
    button: int,
    url: str,
    confirmation: str,
) -> None:
    """A tap sends exactly one request and replaces the notification."""
    aioclient_mock.get(url)
    notifications = await _setup_notification(hass, mock_config_entry, phones, language)
    texts = TEXTS[language]
    tag = f"ff_agent_{mock_config_entry.entry_id}"

    await _alarm(hass, mock_config_entry)

    assert len(notifications) == 1
    accept_id, reject_id = _action_ids(notifications[0])
    assert accept_id.startswith("FF_AGENT_ACCEPT_")
    assert reject_id.startswith("FF_AGENT_REJECT_")
    assert notifications[0].data["title"] == texts["title"]
    assert notifications[0].data["message"] == texts["message"]
    assert notifications[0].data["data"] == {
        "tag": tag,
        "ttl": 1_800_000,
        "priority": "high",
        "timeout": 1800,
        "push": {"interruption-level": "time-sensitive"},
        "actions": [
            {
                "action": accept_id,
                "title": texts["accept"],
                "authenticationRequired": False,
            },
            {
                "action": reject_id,
                "title": texts["reject"],
                "authenticationRequired": False,
            },
        ],
    }
    assert aioclient_mock.call_count == 0

    await _tap(hass, (accept_id, reject_id)[button])
    await _tap(hass, (accept_id, reject_id)[button])

    assert aioclient_mock.call_count == 1
    assert len(notifications) == 2
    assert notifications[1].data["message"] == texts[confirmation]
    assert notifications[1].data["data"] == {"tag": tag}


async def test_unlock_and_answer_time_are_passed_on(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """The options of the user end up in the notification."""
    notifications = await _setup_notification(
        hass, mock_config_entry, phones, require_unlock=True, valid_minutes=5
    )

    await _alarm(hass, mock_config_entry)

    data = notifications[0].data["data"]
    # ttl counts milliseconds, timeout seconds.
    assert data["ttl"] == 300_000
    assert data["timeout"] == 300
    assert [item["authenticationRequired"] for item in data["actions"]] == [True, True]


async def test_answer_goes_to_the_person_who_tapped(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """Two persons: a tap of the second only reaches her own reply URL.

    The entity is a single value here, as the field stored it before it was a list.
    """
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(OTHER_ACCEPT_URL)
    first = await _person(hass, mock_config_entry)
    second = await _person(hass, other_entry)
    first_device, first_notifications = _phone(hass, phones, "one")
    second_device, second_notifications = _phone(hass, phones, "two")
    name = "alarm_notification_de.yaml"
    await _automate(
        hass,
        (name, {"alarm_entity": first, "notify_device": first_device}),
        (name, {"alarm_entity": second, "notify_device": second_device}),
    )
    await _alarm(hass, mock_config_entry)
    await _alarm(hass, other_entry)

    await _tap(hass, _action_ids(second_notifications[0])[0])

    assert aioclient_mock.call_count == 1
    assert aioclient_mock.mock_calls[0][1].path == (
        f"/app2/missionreplies/{other_entry.data['reply_id']}/accept"
    )
    assert len(first_notifications) == 1
    assert len(second_notifications) == 2


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_answer_names_no_transport(language: str) -> None:
    """So the phone follows the entity; version 1.0.0 sends its default."""
    text = (FOLDER / f"alarm_notification_{language}.yaml").read_text("utf-8")
    assert "ff_agent.accept" in text
    assert "transport" not in text


async def test_the_phone_sends_the_chosen_transport(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """A tap on "accept" sends what is chosen in Home Assistant."""
    aioclient_mock.get(ACCEPT_URL)
    notifications = await _setup_notification(hass, mock_config_entry, phones)
    mock_config_entry.runtime_data.transport.async_select("bicycle")
    await _alarm(hass, mock_config_entry)

    await _tap(hass, _action_ids(notifications[0])[0])

    assert aioclient_mock.call_count == 1
    assert aioclient_mock.mock_calls[0][1].query["transport"] == "BICYCLE"


async def test_foreign_and_old_buttons_send_nothing(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """Only the buttons of the newest alarm have an effect."""
    aioclient_mock.get(ACCEPT_URL)
    notifications = await _setup_notification(hass, mock_config_entry, phones)
    await _alarm(hass, mock_config_entry)
    old_ids = _action_ids(notifications[0])

    await _tap(hass, "FF_AGENT_ACCEPT_foreign")
    assert aioclient_mock.call_count == 0

    freezer.tick(timedelta(seconds=31))
    await _alarm(hass, mock_config_entry)
    new_ids = _action_ids(notifications[1])
    assert set(old_ids).isdisjoint(new_ids)

    for old_id in old_ids:
        await _tap(hass, old_id)
    assert aioclient_mock.call_count == 0
    assert len(notifications) == 2

    await _tap(hass, new_ids[0])
    assert aioclient_mock.call_count == 1


async def test_notification_is_cleared_after_the_answer_time(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """After the time the notification is removed and its buttons are dead."""
    notifications = await _setup_notification(
        hass, mock_config_entry, phones, valid_minutes=5
    )
    await _alarm(hass, mock_config_entry)
    ids = _action_ids(notifications[0])

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=6))
    await _spin()

    assert len(notifications) == 2
    assert notifications[1].data["message"] == "clear_notification"
    assert notifications[1].data["data"] == {
        "tag": f"ff_agent_{mock_config_entry.entry_id}"
    }
    for action_id in ids:
        await _tap(hass, action_id)
    assert aioclient_mock.call_count == 0
    assert len(notifications) == 2


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("button", [0, 1])
@pytest.mark.parametrize("ended", [False, True])
async def test_simulated_alarm_never_sends(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
    language: str,
    button: int,
    ended: bool,
) -> None:
    """A tap on a simulated alarm sends nothing, not even after the alarm ended."""
    notifications = await _setup_notification(hass, mock_config_entry, phones, language)
    await _simulate(hass, mock_config_entry)
    assert notifications[0].data["title"] == TEXTS[language]["title_simulated"]
    if ended:
        mock_config_entry.runtime_data.alarm.async_reset()
        await _spin()

    await _tap(hass, _action_ids(notifications[0])[button])

    assert aioclient_mock.call_count == 0
    assert len(notifications) == 2
    assert notifications[1].data["message"] == TEXTS[language]["simulated"]


@pytest.mark.parametrize("language", LANGUAGES)
async def test_buttons_really_send_for_a_scheduled_test(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    scheduled_entry: MockConfigEntry,
    phones: dict[str, str],
    language: str,
) -> None:
    """It may be a real mission, so the answer goes to FF Agent."""
    aioclient_mock.get(ACCEPT_URL)
    notifications = await _setup_notification(hass, scheduled_entry, phones, language)
    await _alarm(hass, scheduled_entry)
    assert notifications[0].data["title"] == TEXTS[language]["title_scheduled"]

    await _tap(hass, _action_ids(notifications[0])[0])

    assert aioclient_mock.call_count == 1
    assert notifications[1].data["message"] == TEXTS[language]["accepted"]


@pytest.mark.parametrize("language", LANGUAGES)
async def test_simulated_scheduled_test_never_sends(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    scheduled_entry: MockConfigEntry,
    phones: dict[str, str],
    language: str,
) -> None:
    """It looks like a scheduled test, but nothing leaves Home Assistant."""
    notifications = await _setup_notification(hass, scheduled_entry, phones, language)
    await _simulate_test(hass, scheduled_entry)
    assert notifications[0].data["title"] == TEXTS[language]["title_scheduled"]

    await _tap(hass, _action_ids(notifications[0])[0])

    assert aioclient_mock.call_count == 0
    assert notifications[1].data["message"] == TEXTS[language]["simulated"]


@pytest.mark.usefixtures("berlin")
async def test_the_event_that_fired_decides_who_answers(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """The entry follows from the trigger, not from the first selected entity."""
    aioclient_mock.get(OTHER_ACCEPT_URL)
    second = entry_with_schedules(other_entry, {"1": WEEKLY})
    first_alarm = await _person(hass, mock_config_entry)
    second_alarm = await _person(hass, second)
    second_test = _event_entity(hass, second, "scheduled_test")
    inputs, notifications = _inputs_and_calls(
        hass, phones, "alarm_notification", first_alarm, second_alarm, second_test
    )
    await _automate(hass, ("alarm_notification_de.yaml", inputs))

    await _alarm(hass, second)
    assert notifications[0].data["title"] == TEXTS["de"]["title_scheduled"]
    assert notifications[0].data["data"]["tag"] == f"ff_agent_{second.entry_id}"
    await _tap(hass, _action_ids(notifications[0])[0])

    assert aioclient_mock.call_count == 1
    assert aioclient_mock.mock_calls[0][1].path == (
        f"/app2/missionreplies/{second.data['reply_id']}/accept"
    )


@pytest.mark.parametrize("single", [False, True], ids=["list", "single value"])
async def test_start_by_hand_never_sends(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
    single: bool,
) -> None:
    """A start through "Run actions" counts as a simulated alarm.

    It has no entity that fired: the first selected one tells the person.
    """
    extra = {"alarm_entity": "event.ff_agent_test_alarm"} if single else {}
    notifications = await _setup_notification(hass, mock_config_entry, phones, **extra)
    await _run_by_hand(hass)
    assert notifications[0].data["title"] == TEXTS["de"]["title_simulated"]
    tag = f"ff_agent_{mock_config_entry.entry_id}"
    assert notifications[0].data["data"]["tag"] == tag

    await _tap(hass, _action_ids(notifications[0])[0])

    assert aioclient_mock.call_count == 0
    assert notifications[1].data["message"] == TEXTS["de"]["simulated"]


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("failure", ["http_500", "timeout", "not_loaded"])
async def test_failed_reply_is_not_confirmed(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
    language: str,
    failure: str,
) -> None:
    """If the reply fails, the error message replaces the confirmation."""
    if failure == "http_500":
        aioclient_mock.get(ACCEPT_URL, status=500)
    elif failure == "timeout":
        aioclient_mock.get(ACCEPT_URL, exc=TimeoutError())
    notifications = await _setup_notification(hass, mock_config_entry, phones, language)
    await _alarm(hass, mock_config_entry)
    if failure == "not_loaded":
        assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
        await _spin()

    await _tap(hass, _action_ids(notifications[0])[0])

    assert aioclient_mock.call_count == (0 if failure == "not_loaded" else 1)
    assert [call.data["message"] for call in notifications[1:]] == [
        TEXTS[language]["failed"]
    ]


async def test_real_alarm_replaces_a_waiting_simulation(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """A real alarm restarts the automation; its answer is sent."""
    aioclient_mock.get(ACCEPT_URL)
    notifications = await _setup_notification(hass, mock_config_entry, phones)
    await _simulate(hass, mock_config_entry)
    simulated_id = _action_ids(notifications[0])[0]

    freezer.tick(timedelta(seconds=1))
    await _alarm(hass, mock_config_entry)
    assert notifications[1].data["title"] == TEXTS["de"]["title"]

    await _tap(hass, simulated_id)
    assert aioclient_mock.call_count == 0

    await _tap(hass, _action_ids(notifications[1])[0])
    assert aioclient_mock.call_count == 1
    assert notifications[2].data["message"] == TEXTS["de"]["accepted"]


@pytest.mark.parametrize("kind", KINDS)
async def test_renaming_the_alarm_entity_is_no_alarm(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
    kind: str,
) -> None:
    """A change of an attribute only keeps the time of the last alarm: nothing runs."""
    entity_id = await _person(hass, mock_config_entry)
    inputs, calls = _inputs_and_calls(hass, phones, kind, entity_id)
    await _automate(hass, (f"{kind}_de.yaml", inputs))
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1
    before = hass.states.get(entity_id)

    er.async_get(hass).async_update_entity(entity_id, name="Other name")
    await _spin()

    after = hass.states.get(entity_id)
    assert after.state == before.state
    assert after.attributes["friendly_name"] != before.attributes["friendly_name"]
    assert len(calls) == 1


async def test_buttons_are_dead_after_the_automation_was_restarted(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """A stopped run does not come back; its notification sends nothing anymore."""
    aioclient_mock.get(ACCEPT_URL)
    aioclient_mock.get(REJECT_URL)
    notifications = await _setup_notification(hass, mock_config_entry, phones)
    await _alarm(hass, mock_config_entry)
    ids = _action_ids(notifications[0])

    for service in ("turn_off", "turn_on"):
        await hass.services.async_call(
            "automation",
            service,
            {"entity_id": "automation.blueprint_0"},
            blocking=True,
        )
    await _spin()
    for action_id in ids:
        await _tap(hass, action_id)

    assert aioclient_mock.call_count == 0
    assert len(notifications) == 1


async def test_simulation_replaces_a_waiting_real_alarm(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """After a reset a simulation takes over: neither notification sends anything."""
    aioclient_mock.get(ACCEPT_URL)
    notifications = await _setup_notification(hass, mock_config_entry, phones)
    await _alarm(hass, mock_config_entry)
    real_id = _action_ids(notifications[0])[0]
    mock_config_entry.runtime_data.alarm.async_reset()

    freezer.tick(timedelta(seconds=1))
    await _simulate(hass, mock_config_entry)
    await _tap(hass, real_id)
    assert len(notifications) == 2

    await _tap(hass, _action_ids(notifications[1])[0])

    assert aioclient_mock.call_count == 0
    assert notifications[2].data["message"] == TEXTS["de"]["simulated"]


async def test_new_alarm_while_the_reply_is_being_sent(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    phones: dict[str, str],
) -> None:
    """A new alarm stops the waiting request; the old answer is never confirmed.

    The restarted run cancels the request, so nobody knows whether FF Agent got it.
    The new notification replaces the old one and its buttons work.
    """
    release = asyncio.Event()
    cancelled: list[bool] = []

    async def _slow(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        try:
            await release.wait()
        except asyncio.CancelledError:
            cancelled.append(True)
            raise
        return AiohttpClientMockResponse(method, url)

    aioclient_mock.get(ACCEPT_URL, side_effect=_slow)
    notifications = await _setup_notification(hass, mock_config_entry, phones)
    await _alarm(hass, mock_config_entry)
    await _tap(hass, _action_ids(notifications[0])[0])
    assert aioclient_mock.call_count == 1
    assert len(notifications) == 1

    freezer.tick(timedelta(seconds=31))
    await _alarm(hass, mock_config_entry)

    assert cancelled == [True]
    assert len(notifications) == 2
    assert notifications[1].data["message"] == TEXTS["de"]["message"]

    release.set()
    await _tap(hass, _action_ids(notifications[1])[0])

    assert aioclient_mock.call_count == 2
    assert [call.data["message"] for call in notifications[2:]] == [
        TEXTS["de"]["accepted"]
    ]
