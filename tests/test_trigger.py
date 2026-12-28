"""Tests of the automation trigger ``ff_agent.alarm_received``.

Every behaviour test runs a real automation against the real integration. The action is
a mocked service that keeps the data of the trigger.

This file also runs against the oldest supported Home Assistant (job "pytest-min"), so
it must not use newer functions of Home Assistant.
"""

from __future__ import annotations

import inspect
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.core import CoreState, HomeAssistant, ServiceCall, State
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers.trigger import async_get_all_descriptions
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
    mock_restore_cache_with_extra_data,
)

from custom_components.ff_agent.const import DOMAIN
from custom_components.ff_agent.trigger import AlarmReceivedTrigger

from .common import async_setup_entry, entry_with_schedules, fire_ntfy
from .const import NTFY_ENTITY_ID, OTHER_DAY, TEST_START, WEEKLY

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory

AUTOMATION = "automation.alarm_test"
TRIGGER = "ff_agent.alarm_received"
# Both event entities; the key is also the event type.
KEYS = ("alarm", "scheduled_test")
# Longer than the time in which a second call is a repetition.
NEXT_ALARM = timedelta(seconds=31)


# --- Helpers ---------------------------------------------------------------------


def _entity_id(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    platform: str = "event",
    key: str = "alarm",
) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert entity_id is not None
    return entity_id


def _config(
    target: dict[str, Any] | None, options: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Return an automation that hands the data of the trigger to a service."""
    trigger: dict[str, Any] = {"trigger": TRIGGER}
    if target is not None:
        trigger["target"] = target
    if options is not None:
        trigger["options"] = options
    return {
        "alias": "Alarm test",
        "triggers": [trigger],
        "actions": [
            {
                "action": "test.record",
                "data": {
                    "source": "{{ trigger.entity_id }}",
                    "simulated": "{{ trigger.simulated }}",
                    "scheduled_test": "{{ trigger.scheduled_test }}",
                    "old": "{{ trigger.from_state.state }}",
                    "new": "{{ trigger.to_state.state }}",
                    "platform": "{{ trigger.platform }}",
                },
            }
        ],
    }


async def _automate(
    hass: HomeAssistant,
    target: dict[str, Any] | None,
    options: dict[str, Any] | None = None,
    state: str = "on",
) -> list[ServiceCall]:
    """Create the automation; return the list of its (future) runs."""
    calls = async_mock_service(hass, "test", "record")
    config = {"automation": [_config(target, options)]}
    assert await async_setup_component(hass, "automation", config)
    await hass.async_block_till_done()
    # An invalid automation is unavailable.
    assert _state(hass, AUTOMATION).state == state
    return calls


def _state(hass: HomeAssistant, entity_id: str) -> State:
    state = hass.states.get(entity_id)
    assert state is not None
    return state


async def _alarm(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Receive a call of FF Agent."""
    entry.runtime_data.alarm.async_handle_alarm(dt_util.utcnow())
    await hass.async_block_till_done()


async def _simulate(
    hass: HomeAssistant, entry: MockConfigEntry, *, scheduled_test: bool = False
) -> None:
    entry.runtime_data.alarm.async_simulate(scheduled_test=scheduled_test)
    await hass.async_block_till_done()


async def _fire(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> None:
    """Let the event entity with this key fire; it has to be enabled."""
    if key == "alarm":
        await _alarm(hass, entry)
    else:
        await _simulate(hass, entry, scheduled_test=True)


def _device_id(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return devices[0].id


async def _reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


# --- When the trigger fires ------------------------------------------------------


async def test_first_and_second_alarm(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The very first alarm fires, a repetition does not, the next alarm does."""
    await async_setup_entry(hass, mock_config_entry)
    entity_id = _entity_id(hass, mock_config_entry)
    calls = await _automate(hass, {"entity_id": entity_id})
    assert _state(hass, entity_id).state == "unknown"
    assert not calls

    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1
    first = _state(hass, entity_id).state
    assert dict(calls[0].data) == {
        "source": entity_id,
        "simulated": False,
        "scheduled_test": False,
        "old": "unknown",
        "new": first,
        "platform": TRIGGER,
    }

    # A repetition within 30 seconds is no new alarm.
    freezer.tick(timedelta(seconds=10))
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1

    freezer.tick(NEXT_ALARM)
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 2
    assert calls[1].data["old"] == first
    assert calls[1].data["new"] == _state(hass, entity_id).state


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.usefixtures("berlin")
async def test_reload_does_not_fire(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    key: str,
) -> None:
    """A reload restores the time of the last alarm, which is no new alarm."""
    entry = entry_with_schedules(mock_config_entry, {"1": OTHER_DAY})
    await async_setup_entry(hass, entry)
    entity_id = _entity_id(hass, entry, key=key)
    calls = await _automate(hass, {"entity_id": entity_id})
    await _fire(hass, entry, key)
    restored = _state(hass, entity_id).state
    assert len(calls) == 1

    freezer.tick(NEXT_ALARM)
    await _reload(hass, entry)
    assert _state(hass, entity_id).state == restored
    assert len(calls) == 1

    await _fire(hass, entry, key)
    assert len(calls) == 2


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("late", [False, True], ids=["before start", "after start"])
async def test_restart_does_not_fire(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, late: bool, key: str
) -> None:
    """After a restart the last alarm is restored, before or after the start."""
    hass.set_state(CoreState.not_running)
    mock_config_entry.add_to_hass(hass)
    entity_id = (
        er.async_get(hass)
        .async_get_or_create(
            "event",
            DOMAIN,
            f"{mock_config_entry.entry_id}_{key}",
            config_entry=mock_config_entry,
        )
        .entity_id
    )
    restored = "2026-10-01T08:30:00.000+00:00"
    extra = {
        "last_event_type": key,
        "last_event_attributes": {"simulated": False},
    }
    mock_restore_cache_with_extra_data(hass, ((State(entity_id, restored), extra),))
    # Home Assistant writes this for registered entities that are not loaded yet.
    hass.states.async_set(entity_id, "unavailable", {"restored": True})

    async def _load() -> None:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()
        assert _state(hass, entity_id).state == restored

    calls = await _automate(hass, {"entity_id": entity_id})
    if not late:
        await _load()
    # Do not open a port.
    with patch("homeassistant.components.http.HomeAssistantHTTP.start"):
        await hass.async_start()
        await hass.async_block_till_done()
        assert hass.state is CoreState.running
        if late:
            await _load()
    assert not calls

    await _fire(hass, mock_config_entry, key)
    assert len(calls) == 1
    assert calls[0].data["old"] == restored


async def test_disabling_enabling_and_renaming_do_not_fire(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Changes in the registry are no alarm."""
    await async_setup_entry(hass, mock_config_entry)
    entity_id = _entity_id(hass, mock_config_entry)
    calls = await _automate(hass, {"entity_id": entity_id})
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1
    registry = er.async_get(hass)

    registry.async_update_entity(entity_id, name="Another name")
    await hass.async_block_till_done()
    assert "Another name" in _state(hass, entity_id).name
    assert len(calls) == 1

    # Without a state, and then a state without a previous one.
    registry.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id) is None
    registry.async_update_entity(entity_id, disabled_by=None)
    await _reload(hass, mock_config_entry)
    assert _state(hass, entity_id).state not in ("unknown", "unavailable")
    assert len(calls) == 1

    freezer.tick(NEXT_ALARM)
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 2


async def test_changing_the_entity_id_does_not_fire(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A renamed entity comes back with the last alarm; the device target follows it."""
    await async_setup_entry(hass, mock_config_entry)
    entity_id = _entity_id(hass, mock_config_entry)
    device_id = er.async_get(hass).async_get(entity_id).device_id
    calls = await _automate(hass, {"device_id": device_id})
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1
    restored = _state(hass, entity_id).state

    renamed = "event.renamed_alarm"
    er.async_get(hass).async_update_entity(entity_id, new_entity_id=renamed)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id) is None
    assert _state(hass, renamed).state == restored
    assert len(calls) == 1

    freezer.tick(NEXT_ALARM)
    await _alarm(hass, mock_config_entry)
    assert [call.data["source"] for call in calls] == [entity_id, renamed]


async def test_disabling_the_entry_does_not_fire(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Disabling and enabling the whole entry is no alarm."""
    await async_setup_entry(hass, mock_config_entry)
    entity_id = _entity_id(hass, mock_config_entry)
    calls = await _automate(hass, {"entity_id": entity_id})
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1
    restored = _state(hass, entity_id).state

    for disabled_by in (config_entries.ConfigEntryDisabler.USER, None):
        freezer.tick(NEXT_ALARM)
        assert await hass.config_entries.async_set_disabled_by(
            mock_config_entry.entry_id, disabled_by
        )
        await hass.async_block_till_done()
    assert _state(hass, entity_id).state == restored
    assert len(calls) == 1

    await _alarm(hass, mock_config_entry)
    assert len(calls) == 2


async def test_automation_reloaded_during_an_alarm(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A running alarm does not start an automation that is loaded meanwhile."""
    await async_setup_entry(hass, mock_config_entry)
    target = {"entity_id": _entity_id(hass, mock_config_entry)}
    calls = await _automate(hass, target)
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1
    assert mock_config_entry.runtime_data.alarm.active

    # An unchanged automation would not be loaded again.
    changed = {**_config(target), "description": "Changed"}
    with patch(
        "homeassistant.config.load_yaml_config_file",
        autospec=True,
        return_value={"automation": [changed]},
    ):
        await hass.services.async_call("automation", "reload", blocking=True)
        await hass.async_block_till_done()
    assert _state(hass, AUTOMATION).state == "on"
    assert len(calls) == 1

    # Exactly one run: the old trigger is gone.
    freezer.tick(NEXT_ALARM)
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 2


async def test_automation_turned_off(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Detaching the trigger works with both kinds of the target tracking."""
    await async_setup_entry(hass, mock_config_entry)
    calls = await _automate(hass, {"entity_id": _entity_id(hass, mock_config_entry)})

    data = {"entity_id": AUTOMATION}
    await hass.services.async_call("automation", "turn_off", data, blocking=True)
    await _alarm(hass, mock_config_entry)
    assert not calls

    await hass.services.async_call("automation", "turn_on", data, blocking=True)
    await hass.async_block_till_done()
    assert not calls
    freezer.tick(NEXT_ALARM)
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1


# --- Kind of the alarm and data --------------------------------------------------


def _target(hass: HomeAssistant, entry: MockConfigEntry, target: str) -> dict[str, Any]:
    """Return one event entity, both of them or the device as the target."""
    if target == "device":
        return {"device_id": _device_id(hass, entry)}
    keys = KEYS if target == "both" else (target,)
    return {"entity_id": [_entity_id(hass, entry, key=key) for key in keys]}


@pytest.mark.parametrize(
    ("event", "simulated", "scheduled_test"),
    [
        ("mission", False, False),
        ("scheduled test", False, True),
        ("simulated mission", True, False),
        ("simulated scheduled test", True, True),
    ],
)
@pytest.mark.parametrize("target", [*KEYS, "both", "device"])
@pytest.mark.usefixtures("berlin")
async def test_the_target_decides(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    target: str,
    event: str,
    simulated: bool,
    scheduled_test: bool,
) -> None:
    """Only the chosen event entities start a run, and one alarm is one run."""
    if event != "scheduled test":
        # Outside the time window.
        freezer.move_to(TEST_START - timedelta(hours=1))
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    calls = await _automate(hass, _target(hass, entry, target))

    if simulated:
        await _simulate(hass, entry, scheduled_test=scheduled_test)
    else:
        await _alarm(hass, entry)

    key = "scheduled_test" if scheduled_test else "alarm"
    source = _entity_id(hass, entry, key=key)
    expected = target in (key, "both", "device")
    assert [
        (call.data["source"], call.data["simulated"], call.data["scheduled_test"])
        for call in calls
    ] == ([(source, simulated, scheduled_test)] if expected else [])


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("alarm", [5]),
        ("scheduled_test", [1, 2, 3, 4]),
        ("both", [1, 2, 3, 4, 5]),
        ("device", [1, 2, 3, 4, 5]),
    ],
)
@pytest.mark.usefixtures("berlin")
async def test_call_above_the_limit_is_a_mission(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    target: str,
    expected: list[int],
) -> None:
    """Four calls of the window are tests, the fifth is a mission."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    calls = await _automate(hass, _target(hass, entry, target))

    fired = []
    for number in range(1, 6):
        before = len(calls)
        await _alarm(hass, entry)
        fired += [number] * (len(calls) - before)
        freezer.tick(NEXT_ALARM)

    assert fired == expected


async def test_call_of_ff_agent_during_a_simulation(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The real alarm fires again, right after the simulated one."""
    await async_setup_entry(hass, mock_config_entry)
    calls = await _automate(hass, {"entity_id": _entity_id(hass, mock_config_entry)})

    await _simulate(hass, mock_config_entry)
    freezer.tick(timedelta(seconds=1))
    await _alarm(hass, mock_config_entry)

    assert [call.data["simulated"] for call in calls] == [True, False]


async def test_missing_attributes_and_other_changes(hass: HomeAssistant) -> None:
    """The event type alone tells the kind; other event types do not count."""
    entity_id = (
        er.async_get(hass).async_get_or_create("event", DOMAIN, "placeholder").entity_id
    )
    hass.states.async_set(entity_id, "unknown")
    calls = await _automate(hass, {"entity_id": entity_id})

    hass.states.async_set(
        entity_id, "2026-10-01T08:00:00.000+00:00", {"event_type": "alarm"}
    )
    await hass.async_block_till_done()
    assert len(calls) == 1
    assert calls[0].data["simulated"] is False
    assert calls[0].data["scheduled_test"] is False

    hass.states.async_set(
        entity_id, "2026-10-01T07:00:00.000+00:00", {"event_type": "scheduled_test"}
    )
    await hass.async_block_till_done()
    assert len(calls) == 2
    assert calls[1].data["simulated"] is False
    assert calls[1].data["scheduled_test"] is True

    # The same time with another attribute, another event type, no value.
    for state, attributes in (
        ("2026-10-01T07:00:00.000+00:00", {"event_type": "alarm", "extra": 1}),
        ("2026-10-01T09:00:00.000+00:00", {"event_type": "other"}),
        ("unknown", {"event_type": "alarm"}),
        ("unavailable", {"event_type": "alarm"}),
        ("2026-10-01T10:00:00.000+00:00", {"event_type": "alarm"}),
    ):
        hass.states.async_set(entity_id, state, attributes)
        await hass.async_block_till_done()
    assert len(calls) == 2


# --- Target ----------------------------------------------------------------------


async def test_target_device(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """One run per alarm; the buttons and sensors of the device do not fire."""
    await async_setup_entry(hass, mock_config_entry)
    device_id = _device_id(hass, mock_config_entry)
    calls = await _automate(hass, {"device_id": device_id})

    for key, runs in (("simulate_alarm", 1), ("reset_alarm", 1)):
        button = _entity_id(hass, mock_config_entry, "button", key)
        await hass.services.async_call(
            "button", "press", {"entity_id": button}, blocking=True
        )
        await hass.async_block_till_done()
        assert _state(hass, button).state != "unknown"
        assert len(calls) == runs

    freezer.tick(NEXT_ALARM)
    await _alarm(hass, mock_config_entry)
    assert len(calls) == 2
    assert {call.data["source"] for call in calls} == {
        _entity_id(hass, mock_config_entry)
    }


@pytest.mark.usefixtures("berlin")
async def test_hidden_and_renamed_scheduled_test(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A device covers the entity once it is visible; chosen directly it always counts.

    Home Assistant leaves hidden entities out of a device, an area or a label.
    """
    entry = entry_with_schedules(mock_config_entry, {"1": OTHER_DAY})
    await async_setup_entry(hass, entry)
    entity_id = _entity_id(hass, entry, key="scheduled_test")
    registry = er.async_get(hass)
    registry.async_update_entity(entity_id, hidden_by=er.RegistryEntryHider.USER)
    await hass.async_block_till_done()
    calls = async_mock_service(hass, "test", "record")
    automations = [
        {**_config({"device_id": _device_id(hass, entry)}), "alias": "A"},
        {**_config({"entity_id": entity_id}), "alias": "B"},
    ]
    assert await async_setup_component(hass, "automation", {"automation": automations})
    await hass.async_block_till_done()

    await _simulate(hass, entry, scheduled_test=True)
    assert [call.data["source"] for call in calls] == [entity_id]
    calls.clear()

    registry.async_update_entity(entity_id, hidden_by=None)
    await hass.async_block_till_done()
    assert not calls
    freezer.tick(timedelta(seconds=1))
    await _simulate(hass, entry, scheduled_test=True)
    assert [call.data["source"] for call in calls] == [entity_id, entity_id]
    calls.clear()

    # The name does not matter: the event type tells the kind. The direct target keeps
    # the old ID and stays silent.
    renamed = "event.something_else"
    registry.async_update_entity(entity_id, new_entity_id=renamed)
    await hass.async_block_till_done()
    assert not calls
    freezer.tick(timedelta(seconds=1))
    await _simulate(hass, entry, scheduled_test=True)
    assert [call.data["source"] for call in calls] == [renamed]
    assert calls[0].data["scheduled_test"] is True


@pytest.mark.parametrize("target", ["both", "device"])
@pytest.mark.usefixtures("berlin")
async def test_test_time_that_is_added_later(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    target: str,
) -> None:
    """The first scheduled test fires without loading the automation again.

    Neither enabling the event entity nor the second reload by Home Assistant fires.
    """
    entry = mock_config_entry
    await async_setup_entry(hass, entry)
    alarm, test = (_entity_id(hass, entry, key=key) for key in KEYS)
    assert hass.states.get(test) is None
    calls = await _automate(hass, _target(hass, entry, target))
    await _alarm(hass, entry)
    assert [call.data["source"] for call in calls] == [alarm]

    options = {**entry.options, "test_schedules": {"1": WEEKLY}}
    hass.config_entries.async_update_entry(entry, options=options)
    await _reload(hass, entry)
    assert _state(hass, test).state == "unknown"
    assert len(calls) == 1
    freezer.tick(timedelta(seconds=1))
    await _alarm(hass, entry)
    assert [call.data["source"] for call in calls] == [alarm, test]

    loaded = entry.runtime_data
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert entry.runtime_data is not loaded
    assert len(calls) == 2
    await _alarm(hass, entry)
    assert [call.data["source"] for call in calls] == [alarm, test, test]


@pytest.mark.usefixtures("berlin")
async def test_two_people(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """Each person fires once, and the entity tells who it is and which kind."""
    other_entry = entry_with_schedules(other_entry, {"1": OTHER_DAY})
    await async_setup_entry(hass, mock_config_entry)
    await async_setup_entry(hass, other_entry)
    entity_ids = [
        _entity_id(hass, entry, key=key)
        for entry in (mock_config_entry, other_entry)
        for key in KEYS
    ]
    calls = await _automate(hass, {"entity_id": entity_ids})

    await _alarm(hass, mock_config_entry)
    await _simulate(hass, other_entry, scheduled_test=True)

    assert [call.data["source"] for call in calls] == [entity_ids[0], entity_ids[3]]


async def test_entry_that_is_added_later(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The target follows the registry: adding does not fire, the first alarm does."""
    label = lr.async_get(hass).async_create("Fire brigade").label_id
    calls = await _automate(hass, {"label_id": label})

    await async_setup_entry(hass, mock_config_entry)
    entity_id = _entity_id(hass, mock_config_entry)
    er.async_get(hass).async_update_entity(entity_id, labels={label})
    await hass.async_block_till_done()
    assert not calls

    await _alarm(hass, mock_config_entry)
    assert [call.data["source"] for call in calls] == [entity_id]


@pytest.mark.usefixtures("ntfy_entity")
async def test_foreign_event_entity_never_fires(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The event entity of ntfy is not an alarm, whatever its event type is."""
    hass.states.async_set(NTFY_ENTITY_ID, "unknown")
    calls = await _automate(hass, {"entity_id": NTFY_ENTITY_ID})

    for event_type in ("triggered", "alarm"):
        freezer.tick(NEXT_ALARM)
        fire_ntfy(hass, attributes={"event_type": event_type})
        await hass.async_block_till_done()

    assert not calls


# --- Config and interface --------------------------------------------------------


@pytest.mark.parametrize(
    ("target", "options"),
    [
        # An option of an unreleased version. It must not be ignored silently.
        ({"entity_id": "event.placeholder"}, {"alarm_type": "mission"}),
        ({"entity_id": "event.placeholder"}, {"other": "all"}),
        (None, None),
        (None, {}),
    ],
)
async def test_invalid_config(
    hass: HomeAssistant,
    target: dict[str, Any] | None,
    options: dict[str, Any] | None,
) -> None:
    """An unknown option or a missing target makes the automation invalid."""
    await _automate(hass, target, options, state="unavailable")


async def test_empty_options_are_valid(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The editor may store an empty mapping."""
    await async_setup_entry(hass, mock_config_entry)
    target = {"entity_id": _entity_id(hass, mock_config_entry)}
    calls = await _automate(hass, target, {})

    await _alarm(hass, mock_config_entry)
    assert len(calls) == 1


async def test_description_for_the_editor(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Home Assistant offers the trigger, without a preview feature."""
    await async_setup_entry(hass, mock_config_entry)
    await _automate(hass, {"entity_id": _entity_id(hass, mock_config_entry)})

    description = (await async_get_all_descriptions(hass))[TRIGGER]

    assert description is not None
    assert description["target"]
    assert not description.get("fields")


@pytest.mark.parametrize("arguments", [1, 2])
def test_runner_accepts_both_interfaces(arguments: int) -> None:
    """2026.3 passes the action only, newer versions did_not_trigger as well."""
    signature = inspect.signature(AlarmReceivedTrigger.async_attach_runner)
    signature.bind("self", *["argument"] * arguments)
