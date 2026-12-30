"""Tests of the regular tests: counting, both states, entities and the stored counts."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Generator
from datetime import datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components import webhook
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.setup import async_setup_component
from homeassistant.util.aiohttp import MockRequest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.ff_agent.alarm import AlarmManager
from custom_components.ff_agent.const import (
    CONF_REQUIRE_TOKEN,
    CONF_RESET_MINUTES,
    DOMAIN,
    SIGNAL_ALARM,
)
from custom_components.ff_agent.diagnostics import async_get_config_entry_diagnostics
from custom_components.ff_agent.entry_store import DATA_STORES, EntryStore
from custom_components.ff_agent.models import AlarmEvent
from custom_components.ff_agent.schedule import AlarmSchedule, parse_schedules
from custom_components.ff_agent.sensor import LastTimeSensor

from .common import async_setup_entry, entry_with_schedules, fire_ntfy
from .const import (
    ACCEPT_URL,
    OTHER_DAY,
    REJECT_URL,
    TEST_START,
    WEBHOOK_ID,
    WEEKLY,
)

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

pytestmark = pytest.mark.usefixtures("berlin")

ENTRY_ID = "test-entry-id"
UNLIMITED = {key: value for key, value in WEEKLY.items() if key != "test_calls"}
# The entities that are disabled without any test time, as platform and key.
COMMON_ENTITIES = {
    ("binary_sensor", "scheduled_test"),
    ("event", "scheduled_test"),
    ("sensor", "last_scheduled_test"),
    ("button", "reset_scheduled_test"),
    ("button", "simulate_scheduled_test"),
}
CALL_SENSORS = {("sensor", f"scheduled_test_calls_{slot}") for slot in (1, 2, 3)}
# Disabled as well, because no entry here has a calendar.
WITHOUT_CALENDAR = {("binary_sensor", "last_mission_accepted")}
HIDDEN = er.RegistryEntryHider
DISABLED = er.RegistryEntryDisabler


def _at(seconds: float) -> datetime:
    """Return the instant so many seconds after the start of the window."""
    return TEST_START + timedelta(seconds=seconds)


async def _go_to(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float
) -> None:
    """Go to that second of the window and fire the timers that are due."""
    freezer.move_to(_at(seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


# --- The alarm manager ---------------------------------------------------------------


class Manager:
    """An alarm manager with its store and the kinds of the reported alarms."""

    def __init__(self, hass: HomeAssistant, schedules: dict[str, Any]) -> None:
        self.store = EntryStore(hass, ENTRY_ID)
        self.alarm = AlarmManager(
            hass,
            ENTRY_ID,
            30,
            parse_schedules({"test_schedules": schedules}),
            self.store,
        )
        # True for a scheduled test, False for a real alarm.
        self.events: list[bool] = []
        self.disconnect = async_dispatcher_connect(
            hass, SIGNAL_ALARM.format(entry_id=ENTRY_ID), self._on_alarm
        )

    @callback
    def _on_alarm(self, event: AlarmEvent) -> None:
        self.events.append(event.scheduled_test)

    def call(self, *seconds: float) -> None:
        """Let calls of FF Agent arrive."""
        for second in seconds:
            self.alarm.async_handle_alarm(_at(second))

    @property
    def states(self) -> tuple[bool, bool]:
        """Return "mission active" and "scheduled test active"."""
        return self.alarm.active, self.alarm.test_active


@pytest.fixture
def create(hass: HomeAssistant) -> Generator[Callable[..., Manager]]:
    """Return a function that creates a manager; it is shut down after the test."""
    managers: list[Manager] = []

    def _create(**schedules: dict[str, Any]) -> Manager:
        numbered = {key.removeprefix("time"): v for key, v in schedules.items()}
        managers.append(Manager(hass, numbered))
        return managers[-1]

    yield _create
    for manager in managers:
        manager.disconnect()
        manager.alarm.async_shutdown()


async def test_the_call_after_the_limit_is_real(create: Callable[..., Manager]) -> None:
    """Four calls are one test; the fifth, seconds later, is a mission."""
    manager = create(time1=WEEKLY)

    manager.call(0, 3, 6, 9)
    assert manager.events == [True]
    assert manager.states == (False, True)
    assert manager.store.count(1) == 4
    assert manager.alarm.test_active_until == _at(300)
    assert manager.alarm.last_alarm is None
    assert manager.alarm.alarms_total == 0

    manager.call(11)
    assert manager.events == [True, False]
    assert manager.states == (True, True)
    assert manager.alarm.last_alarm == _at(11)
    assert manager.alarm.last_scheduled_test == _at(0)

    # Now the usual protection against repetitions applies.
    manager.call(20)
    assert manager.events == [True, False]
    assert manager.store.count(1) == 6
    manager.call(60)
    assert manager.events == [True, False, False]


async def test_without_a_limit_every_call_is_a_test(
    create: Callable[..., Manager],
) -> None:
    """There is no way to a mission within the window then."""
    manager = create(time1=UNLIMITED)
    manager.call(*range(0, 200, 10))
    assert manager.states == (False, True)
    assert manager.store.count(1) == 20
    assert set(manager.events) == {True}


async def test_later_calls_up_to_the_limit_are_reported_again(
    create: Callable[..., Manager],
) -> None:
    """After 30 seconds it is a new event, still a test."""
    manager = create(time1=WEEKLY)
    manager.call(0, 31)
    assert manager.events == [True, True]


async def test_a_call_right_after_the_window_is_real(
    create: Callable[..., Manager],
) -> None:
    """A real alarm never counts as a repetition of a test."""
    manager = create(time1=WEEKLY)
    manager.call(290, 300)
    assert manager.events == [True, False]


async def test_a_real_alarm_just_before_the_window(
    create: Callable[..., Manager],
) -> None:
    """The call over the limit is new, even 20 seconds after the last real alarm."""
    manager = create(time1={**WEEKLY, "test_calls": 1})
    manager.call(-10, 5, 10)
    assert manager.events == [False, True, False]
    assert manager.alarm.last_alarm == _at(10)


async def test_a_test_leaves_a_running_mission_alone(
    create: Callable[..., Manager],
) -> None:
    """Its reset time is not extended."""
    manager = create(time1=WEEKLY)
    manager.call(-60)
    until = manager.alarm.active_until
    manager.call(0)
    assert manager.states == (True, True)
    assert manager.alarm.active_until == until


async def test_reset_of_the_test_keeps_the_count(
    create: Callable[..., Manager],
) -> None:
    """A repetition stays quiet, a later call switches the state on again."""
    manager = create(time1=WEEKLY)
    assert manager.alarm.async_reset_test() is False
    manager.call(0)
    assert manager.alarm.async_reset() is False
    assert manager.alarm.async_reset_test() is True
    assert manager.states == (False, False)

    manager.call(10)
    assert manager.states == (False, False)
    manager.call(40)
    assert manager.states == (False, True)
    assert manager.store.count(1) == 3


async def test_overlapping_windows(create: Callable[..., Manager]) -> None:
    """Both count; if one is over its limit, the alarm is real."""
    manager = create(
        time1={**WEEKLY, "test_calls": 1},
        time2={**UNLIMITED, "time": "19:03:00", "duration": 10},
    )
    manager.call(210)
    assert manager.events == [True]
    assert manager.alarm.test_active_until == _at(13 * 60)
    manager.call(215)
    assert manager.events == [True, False]
    assert (manager.store.count(1), manager.store.count(2)) == (2, 2)


async def test_adjoining_windows(create: Callable[..., Manager]) -> None:
    """The first call of the next window is no repetition, its window would be lost."""
    manager = create(
        time1=WEEKLY, time2={**WEEKLY, "time": "19:05:00", "test_calls": 1}
    )
    manager.call(295, 305)
    assert manager.events == [True, True]
    assert manager.alarm.test_active_until == _at(600)
    assert (manager.store.count(1), manager.store.count(2)) == (1, 1)
    # Each one has its own limit.
    manager.call(310)
    assert manager.events == [True, True, False]


async def test_the_next_window_starts_at_one(create: Callable[..., Manager]) -> None:
    """A week later the count starts again."""
    manager = create(time1=WEEKLY)
    manager.call(0, 1, 2)
    manager.call(7 * 24 * 3600)
    assert manager.store.count(1) == 1


@pytest.mark.parametrize("scheduled_test", [False, True])
@pytest.mark.parametrize("in_window", [False, True])
async def test_a_call_of_ff_agent_beats_every_simulation(
    create: Callable[..., Manager], scheduled_test: bool, in_window: bool
) -> None:
    """It is always reported, lifts the block and only its own state stays on."""
    manager = create(time1=WEEKLY)
    second = 10 if in_window else 400
    manager.call(second)
    manager.alarm.async_reset()
    manager.alarm.async_reset_test()
    manager.alarm.async_simulate(scheduled_test=scheduled_test)
    assert manager.states == (not scheduled_test, scheduled_test)
    assert manager.alarm.simulated is True
    # A simulation does not count.
    assert manager.store.count(1) == (1 if in_window else None)

    # Within 30 seconds of the last alarm: not a repetition.
    manager.call(second + 5)

    assert manager.events == [in_window, in_window]
    assert manager.states == (not in_window, in_window)
    assert manager.alarm.simulated is False


@pytest.mark.parametrize("scheduled_test", [False, True])
async def test_no_simulation_during_an_alarm_of_ff_agent(
    create: Callable[..., Manager], scheduled_test: bool
) -> None:
    """It would block the reply to a possible mission."""
    manager = create(time1={**WEEKLY, "test_calls": 1})
    manager.call(0)
    with pytest.raises(ServiceValidationError) as error:
        manager.alarm.async_simulate(scheduled_test=scheduled_test)
    assert error.value.translation_key == "scheduled_test_active"

    manager.call(5)
    with pytest.raises(ServiceValidationError) as error:
        manager.alarm.async_simulate(scheduled_test=scheduled_test)
    assert error.value.translation_key == "real_alarm_active"
    assert manager.alarm.simulated is False
    assert manager.states == (True, True)


async def test_reasons_against_a_simulated_test_have_an_order(
    create: Callable[..., Manager],
) -> None:
    """An alarm of FF Agent comes first; the missing test time changes nothing."""
    manager = create(time1={**WEEKLY, "test_calls": 1})
    manager.alarm._can_simulate_test = lambda: False

    def _error() -> str | None:
        with pytest.raises(ServiceValidationError) as error:
            manager.alarm.async_simulate(scheduled_test=True)
        return error.value.translation_key

    manager.alarm.async_simulate()
    assert _error() == "scheduled_test_not_set_up"
    assert manager.states == (True, False)
    assert manager.alarm.simulated is True

    manager.call(0)
    assert _error() == "scheduled_test_active"
    manager.call(5)
    assert _error() == "real_alarm_active"


async def test_only_one_simulation_at_a_time(create: Callable[..., Manager]) -> None:
    """The other kind ends the running one."""
    manager = create()
    manager.alarm.async_simulate()
    manager.alarm.async_simulate(scheduled_test=True)
    assert manager.states == (False, True)
    manager.alarm.async_simulate()
    assert manager.states == (True, False)
    assert manager.alarm.simulated is True
    assert manager.alarm.last_alarm is None
    assert manager.alarm.last_scheduled_test is None


async def test_a_failing_check_never_loses_the_alarm(
    create: Callable[..., Manager], caplog: pytest.LogCaptureFixture
) -> None:
    """The alarm counts as real, and the log names only the type of the error."""
    manager = create(time1=WEEKLY)
    with patch.object(AlarmSchedule, "window", side_effect=ValueError("secret")):
        manager.call(0)
    assert manager.events == [False]
    assert manager.states == (True, False)
    assert "ValueError" in caplog.text
    assert "secret" not in caplog.text


async def test_nothing_happens_after_the_shutdown(
    create: Callable[..., Manager],
) -> None:
    """No timer may start once the entry is unloaded."""
    manager = create(time1=WEEKLY)
    manager.call(0)
    manager.alarm.async_shutdown()
    manager.alarm.async_simulate(scheduled_test=True)
    assert manager.alarm.async_reset_test() is False
    manager.call(60)
    assert manager.store.count(1) == 1


# --- Entities ------------------------------------------------------------------------


def _entity_id(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str:
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id == f"{entry.entry_id}_{key}" and entity.domain != "event":
            return entity.entity_id
    raise AssertionError(key)


def _value(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str:
    state = hass.states.get(_entity_id(hass, entry, key))
    assert state is not None
    return state.state


def _states(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[str, str]:
    """Return the binary sensors "mission active" and "scheduled test active"."""
    return _value(hass, entry, "alarm"), _value(hass, entry, "scheduled_test")


def _event(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> State:
    """Return the state of the event entity "alarm" or "scheduled_test"."""
    entity_id = er.async_get(hass).async_get_entity_id(
        "event", DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return state


def _last_event(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[str, bool]:
    """Return the type of the last event and whether it was simulated."""
    states = [_event(hass, entry, key) for key in ("alarm", "scheduled_test")]
    last = max(
        (state for state in states if state.state != "unknown"),
        key=lambda state: datetime.fromisoformat(state.state),
    )
    return last.attributes["event_type"], last.attributes["simulated"]


async def _call_webhook(hass: HomeAssistant) -> int:
    response = await webhook.async_handle_webhook(
        hass, WEBHOOK_ID, MockRequest(b"", "test", method="POST")
    )
    await hass.async_block_till_done()
    return response.status


async def _call_ntfy(hass: HomeAssistant) -> None:
    fire_ntfy(hass)
    await hass.async_block_till_done()


async def _press(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> None:
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": _entity_id(hass, entry, key)},
        blocking=True,
    )
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("fixture", "call"),
    [("mock_config_entry", _call_webhook), ("ntfy_entry", _call_ntfy)],
)
async def test_five_calls_through_both_sources(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    request: pytest.FixtureRequest,
    fixture: str,
    call: Callable[[HomeAssistant], Awaitable[Any]],
) -> None:
    """An automation on "mission active" starts with the fifth call only."""
    entry = entry_with_schedules(request.getfixturevalue(fixture), {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    calls = async_mock_service(hass, "test", "light_on")
    trigger = {
        "trigger": "state",
        "entity_id": _entity_id(hass, entry, "alarm"),
        "to": "on",
    }
    automation = {"triggers": [trigger], "actions": [{"action": "test.light_on"}]}
    assert await async_setup_component(hass, "automation", {"automation": automation})
    await hass.async_block_till_done()
    if fixture == "ntfy_entry":
        # The first value after the start is a restored one: it does not count.
        fire_ntfy(hass, _at(-3600))
        await hass.async_block_till_done()
    assert _value(hass, entry, "scheduled_test_calls_1") == "unknown"

    for number in range(1, 5):
        freezer.move_to(_at(number * 2))
        await call(hass)
        assert _value(hass, entry, "scheduled_test_calls_1") == str(number)
        assert _states(hass, entry) == ("off", "on")
        assert _last_event(hass, entry) == ("scheduled_test", False)
    assert not calls
    assert _event(hass, entry, "alarm").state == "unknown"
    last_test_event = _event(hass, entry, "scheduled_test").state
    assert _value(hass, entry, "last_alarm") == "unknown"
    last_test = _value(hass, entry, "last_scheduled_test")
    assert last_test == _at(2).isoformat()

    freezer.move_to(_at(10))
    await call(hass)

    assert len(calls) == 1
    assert _states(hass, entry) == ("on", "on")
    assert _last_event(hass, entry) == ("alarm", False)
    assert _event(hass, entry, "scheduled_test").state == last_test_event
    assert _value(hass, entry, "scheduled_test_calls_1") == "5"
    assert _value(hass, entry, "last_alarm") == _at(10).isoformat()
    assert _value(hass, entry, "last_scheduled_test") == last_test


async def test_rejected_calls_do_not_count(
    hass: HomeAssistant, token_entry: MockConfigEntry
) -> None:
    """A call without the required token is no call of FF Agent."""
    entry = entry_with_schedules(token_entry, {"1": WEEKLY})
    assert entry.options[CONF_REQUIRE_TOKEN] is True
    await async_setup_entry(hass, entry)

    assert await _call_webhook(hass) == HTTPStatus.UNAUTHORIZED

    assert _value(hass, entry, "scheduled_test_calls_1") == "unknown"
    assert _states(hass, entry) == ("off", "off")


@pytest.mark.parametrize(("minutes", "mission_after"), [(1, "off"), (60, "on")])
async def test_the_test_ends_with_its_window(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    minutes: int,
    mission_after: str,
) -> None:
    """The reset time only matters for "mission active"."""
    entry = entry_with_schedules(mock_config_entry, {"1": {**WEEKLY, "test_calls": 1}})
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_RESET_MINUTES: minutes}
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await _call_webhook(hass)
    freezer.move_to(_at(2))
    await _call_webhook(hass)
    assert _states(hass, entry) == ("on", "on")

    await _go_to(hass, freezer, 298)
    assert _states(hass, entry) == (mission_after, "on")
    await _go_to(hass, freezer, 300)
    assert _states(hass, entry) == (mission_after, "off")


@pytest.mark.parametrize("action", [False, True])
async def test_each_reset_has_its_own_state(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, action: bool
) -> None:
    """Button and action switch off one state and leave the other."""
    entry = entry_with_schedules(mock_config_entry, {"1": {**WEEKLY, "test_calls": 1}})
    await async_setup_entry(hass, entry)

    async def _reset(key: str) -> None:
        if action:
            data = {"config_entry_id": entry.entry_id}
            await hass.services.async_call(DOMAIN, key, data, blocking=True)
            await hass.async_block_till_done()
        else:
            await _press(hass, entry, key)

    await _call_webhook(hass)
    await _call_webhook(hass)
    assert _states(hass, entry) == ("on", "on")
    await _reset("reset_scheduled_test")
    assert _states(hass, entry) == ("on", "off")
    await _reset("reset_alarm")
    assert _states(hass, entry) == ("off", "off")


@pytest.mark.parametrize(
    ("service", "url"), [("accept", ACCEPT_URL), ("reject", REJECT_URL)]
)
async def test_replies_are_sent_during_a_scheduled_test(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    service: str,
    url: str,
) -> None:
    """It may be a real mission, so nothing is blocked."""
    aioclient_mock.get(url)
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    await _call_webhook(hass)

    await _press(hass, entry, service)

    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize("action", [False, True])
@pytest.mark.parametrize("scheduled_test", [False, True])
async def test_both_simulations(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    action: bool,
    scheduled_test: bool,
) -> None:
    """Right state and event; nothing is sent until the simulation is over."""
    aioclient_mock.get(ACCEPT_URL)
    entry = entry_with_schedules(mock_config_entry, {"1": OTHER_DAY})
    await async_setup_entry(hass, entry)
    event_types = _event(hass, entry, "scheduled_test").attributes["event_types"]
    assert event_types == ["scheduled_test"]
    if action:
        kind = {"kind": "scheduled_test"} if scheduled_test else {}
        data = {"config_entry_id": entry.entry_id, **kind}
        await hass.services.async_call(DOMAIN, "simulate_alarm", data, blocking=True)
        await hass.async_block_till_done()
    else:
        key = "simulate_scheduled_test" if scheduled_test else "simulate_alarm"
        await _press(hass, entry, key)

    active = ("off", "on") if scheduled_test else ("on", "off")
    assert _states(hass, entry) == active
    fired, silent = ("alarm", "scheduled_test")[:: -1 if scheduled_test else 1]
    assert _last_event(hass, entry) == (fired, True)
    assert _event(hass, entry, silent).state == "unknown"
    assert _value(hass, entry, "last_alarm") == "unknown"
    assert _value(hass, entry, "last_scheduled_test") == "unknown"
    with pytest.raises(ServiceValidationError) as error:
        await _press(hass, entry, "accept")
    assert error.value.translation_key == "simulated_alarm_active"
    assert aioclient_mock.call_count == 0

    # The test ends after 5 minutes, the mission after the reset time (30 minutes).
    end = 300 if scheduled_test else 1800
    await _go_to(hass, freezer, end - 2)
    assert _states(hass, entry) == active
    await _go_to(hass, freezer, end)
    assert _states(hass, entry) == ("off", "off")
    await _press(hass, entry, "accept")
    assert aioclient_mock.call_count == 1


# --- Reload, restart and changes in a running window ---------------------------------


async def _restart(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, entry: MockConfigEntry
) -> None:
    """Write the file, forget the memory and load the entry again."""
    freezer.tick(timedelta(seconds=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    del hass.data[DATA_STORES]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _change(
    hass: HomeAssistant, entry: MockConfigEntry, schedules: dict[str, Any]
) -> None:
    """Save other test times, as the options flow does."""
    options = {**entry.options, "test_schedules": schedules}
    if not schedules:
        del options["test_schedules"]
    hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize("restart", [False, True])
async def test_the_count_survives(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    restart: bool,
) -> None:
    """The fifth call is real after a reload or restart, without the sensor too."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    er.async_get(hass).async_update_entity(
        _entity_id(hass, entry, "scheduled_test_calls_1"),
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    for _ in range(4):
        await _call_webhook(hass)

    if restart:
        await _restart(hass, freezer, entry)
    else:
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    # Both states are volatile, the timestamp is restored.
    assert _states(hass, entry) == ("off", "off")
    assert _value(hass, entry, "last_scheduled_test") == TEST_START.isoformat()

    await _call_webhook(hass)
    assert _states(hass, entry) == ("on", "off")


async def test_changes_in_a_running_window(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Adding, changing and deleting apply from the next call on."""
    entry = mock_config_entry
    sensor = "scheduled_test_calls_1"
    await async_setup_entry(hass, entry)
    await _call_webhook(hass)
    assert _value(hass, entry, "alarm") == "on"

    # Added: earlier calls do not count.
    await _change(hass, entry, {"1": WEEKLY})
    freezer.move_to(_at(10))
    await _call_webhook(hass)
    assert _states(hass, entry) == ("off", "on")
    assert _value(hass, entry, sensor) == "1"

    # Another limit and length: the count goes on.
    await _change(hass, entry, {"1": {**WEEKLY, "duration": 9, "test_calls": 1}})
    assert _value(hass, entry, sensor) == "1"
    freezer.move_to(_at(20))
    await _call_webhook(hass)
    assert _states(hass, entry) == ("on", "off")
    assert _value(hass, entry, sensor) == "2"

    # Another start: a new window. The old value stays until the next call.
    await _change(hass, entry, {"1": {**WEEKLY, "time": "18:59:00", "duration": 9}})
    assert _value(hass, entry, sensor) == "2"
    freezer.move_to(_at(30))
    await _call_webhook(hass)
    assert _states(hass, entry) == ("off", "on")
    assert _value(hass, entry, sensor) == "1"

    # Deleted: real from now on, and the count is gone.
    await _change(hass, entry, {})
    freezer.move_to(_at(40))
    await _call_webhook(hass)
    assert _value(hass, entry, "alarm") == "on"
    assert entry.runtime_data.store.count(1) is None


# --- Enabled and disabled entities ---------------------------------------------------


def _entries(
    hass: HomeAssistant, entry: MockConfigEntry
) -> dict[tuple[str, str], er.RegistryEntry]:
    """Return all entities of the entry by platform and key."""
    registry = er.async_get(hass)
    return {
        (entity.domain, entity.unique_id.removeprefix(f"{entry.entry_id}_")): entity
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
    }


def _disabled(hass: HomeAssistant, entry: MockConfigEntry) -> set[tuple[str, str]]:
    """Return the entities the integration disabled.

    Only these have no state, not even "unavailable", and nothing is hidden.
    """
    entries = _entries(hass, entry)
    disabled = {
        key
        for key, entity in entries.items()
        if entity.disabled_by is DISABLED.INTEGRATION
    }
    without_state = {
        key
        for key, entity in entries.items()
        if hass.states.get(entity.entity_id) is None
    }
    assert without_state == disabled
    assert not [key for key, entity in entries.items() if entity.hidden_by]
    return disabled


# With an alarm path, so that its sensor is not hidden.
@pytest.mark.usefixtures("external_url")
async def test_only_what_is_set_up_is_enabled(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The entities follow the test times right after the reload."""
    entry = mock_config_entry
    await async_setup_entry(hass, entry)
    assert _disabled(hass, entry) == WITHOUT_CALENDAR | COMMON_ENTITIES | CALL_SENSORS
    assert len(_disabled(hass, entry)) == 9

    await _change(hass, entry, {"2": WEEKLY})
    assert _disabled(hass, entry) == (WITHOUT_CALENDAR | CALL_SENSORS) - {
        ("sensor", "scheduled_test_calls_2")
    }

    await _change(hass, entry, {"1": WEEKLY})
    assert _disabled(hass, entry) == (WITHOUT_CALENDAR | CALL_SENSORS) - {
        ("sensor", "scheduled_test_calls_1")
    }

    await _change(hass, entry, {})
    assert _disabled(hass, entry) == WITHOUT_CALENDAR | COMMON_ENTITIES | CALL_SENSORS


# With an alarm path, so that its sensor is not hidden.
@pytest.mark.usefixtures("external_url")
async def test_a_new_entry_with_a_test_time(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """With one test time only the sensors of the two others are disabled."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    assert _disabled(hass, entry) == WITHOUT_CALENDAR | {
        ("sensor", "scheduled_test_calls_2"),
        ("sensor", "scheduled_test_calls_3"),
    }


async def test_the_choice_of_the_user_stays(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """What the user disabled or hid stays so, in every transition."""
    entry = mock_config_entry
    registry = er.async_get(hass)
    await async_setup_entry(hass, entry)
    enabled = _entity_id(hass, entry, "reset_scheduled_test")
    disabled = _entity_id(hass, entry, "last_scheduled_test")
    hidden = _entity_id(hass, entry, "simulate_scheduled_test")
    registry.async_update_entity(enabled, disabled_by=None)
    registry.async_update_entity(disabled, disabled_by=DISABLED.USER)
    registry.async_update_entity(hidden, hidden_by=HIDDEN.USER)

    def _check(expected: er.RegistryEntryDisabler | None) -> None:
        """Check what the user chose; the hidden one is still disabled as needed."""
        assert registry.async_get(disabled).disabled_by is DISABLED.USER
        assert hass.states.get(disabled) is None
        assert registry.async_get(hidden).hidden_by is HIDDEN.USER
        assert registry.async_get(hidden).disabled_by is expected

    # Without a change of the test times nothing happens.
    await _change(hass, entry, {})
    await _restart(hass, freezer, entry)
    _check(DISABLED.INTEGRATION)
    assert registry.async_get(enabled).disabled_by is None
    assert hass.states.get(enabled) is not None

    await _change(hass, entry, {"1": WEEKLY})
    _check(None)
    await _restart(hass, freezer, entry)
    _check(None)

    await _change(hass, entry, {})
    _check(DISABLED.INTEGRATION)
    await _restart(hass, freezer, entry)
    _check(DISABLED.INTEGRATION)
    # Nobody knows who enabled it, so it follows the test times again.
    assert registry.async_get(enabled).disabled_by is DISABLED.INTEGRATION


@pytest.mark.parametrize("with_time", [False, True])
@pytest.mark.parametrize("hidden_by", [HIDDEN.INTEGRATION, HIDDEN.USER, None])
@pytest.mark.parametrize("disabled_by", [None, DISABLED.USER])
async def test_hidden_entities_of_unreleased_versions(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    with_time: bool,
    hidden_by: er.RegistryEntryHider | None,
    disabled_by: er.RegistryEntryDisabler | None,
) -> None:
    """What the integration hid is disabled instead, the rest stays as it is."""
    schedules = {"1": WEEKLY} if with_time else {}
    entry = entry_with_schedules(mock_config_entry, schedules)
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    entity_id = registry.async_get_or_create(
        "button",
        DOMAIN,
        f"{entry.entry_id}_simulate_scheduled_test",
        config_entry=entry,
        hidden_by=hidden_by,
        disabled_by=disabled_by,
    ).entity_id
    ours = hidden_by is HIDDEN.INTEGRATION
    expected = (
        None if ours else hidden_by,
        DISABLED.INTEGRATION
        if ours and not with_time and disabled_by is None
        else disabled_by,
    )

    # The second setup changes nothing.
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    for _ in range(2):
        entity = registry.async_get(entity_id)
        assert (entity.hidden_by, entity.disabled_by) == expected
        assert (hass.states.get(entity_id) is None) == (expected[1] is not None)
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    # Home Assistant does not reload once more.
    loaded = entry.runtime_data
    await _go_to(hass, freezer, 31)
    assert entry.runtime_data is loaded


async def test_home_assistant_reloads_once_more_after_a_new_time(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Exactly one more reload after 30 seconds, and only if a time is added."""
    entry = mock_config_entry
    with patch(
        "custom_components.ff_agent.parse_schedules", wraps=parse_schedules
    ) as setups:
        await async_setup_entry(hass, entry)
        await _go_to(hass, freezer, 40)
        assert setups.call_count == 1

        await _change(hass, entry, {"1": WEEKLY})
        assert setups.call_count == 2
        await _go_to(hass, freezer, 71)
        assert setups.call_count == 3
        await _go_to(hass, freezer, 110)
        assert setups.call_count == 3

        # Changed, restarted, deleted: only the reload itself.
        await _change(hass, entry, {"1": {**WEEKLY, "duration": 9}})
        await _go_to(hass, freezer, 150)
        assert setups.call_count == 4
        await _restart(hass, freezer, entry)
        await _go_to(hass, freezer, 190)
        assert setups.call_count == 5
        await _change(hass, entry, {})
        await _go_to(hass, freezer, 230)
        assert setups.call_count == 6


async def test_the_second_reload_keeps_the_count(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The call over the limit is a mission, even with the reload in between."""
    entry = mock_config_entry
    await async_setup_entry(hass, entry)
    await _change(hass, entry, {"1": WEEKLY})
    for _ in range(4):
        await _call_webhook(hass)
    assert _states(hass, entry) == ("off", "on")

    loaded = entry.runtime_data
    await _go_to(hass, freezer, 31)
    assert entry.runtime_data is not loaded
    assert _states(hass, entry) == ("off", "off")
    assert _value(hass, entry, "scheduled_test_calls_1") == "4"

    await _call_webhook(hass)
    assert _states(hass, entry) == ("on", "off")


@pytest.mark.parametrize("had_a_test", [False, True])
async def test_last_scheduled_test_after_deleting_and_adding(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    had_a_test: bool,
) -> None:
    """Home Assistant keeps the last value of a removed entity for some days."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    if had_a_test:
        await _call_webhook(hass)
    expected = TEST_START.isoformat() if had_a_test else "unknown"
    assert _value(hass, entry, "last_scheduled_test") == expected

    await _change(hass, entry, {})
    assert hass.states.get(_entity_id(hass, entry, "last_scheduled_test")) is None
    freezer.tick(timedelta(days=6))
    await _change(hass, entry, {"1": WEEKLY})

    assert _value(hass, entry, "last_scheduled_test") == expected


async def test_everything_works_without_the_entities(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Limit, counters and replies do not need the entities the user disabled."""
    aioclient_mock.get(ACCEPT_URL)
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    entries = _entries(hass, entry)
    for key in COMMON_ENTITIES | CALL_SENSORS:
        er.async_get(hass).async_update_entity(
            entries[key].entity_id, disabled_by=DISABLED.USER
        )
    await hass.async_block_till_done()
    alarm = entry.runtime_data.alarm

    for number in range(1, 5):
        await _call_webhook(hass)
        assert entry.runtime_data.store.count(1) == number
    assert (alarm.active, alarm.test_active) == (False, True)
    assert _value(hass, entry, "alarms_total") == "0"

    await _call_webhook(hass)
    assert _value(hass, entry, "alarm") == "on"
    assert _value(hass, entry, "alarms_total") == "1"
    await _press(hass, entry, "accept")
    assert aioclient_mock.call_count == 1
    assert _value(hass, entry, "accepted_total") == "1"


async def test_an_update_keeps_the_entity_id(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The new name "mission active" does not break existing automations."""
    entry = mock_config_entry
    entry.add_to_hass(hass)
    old_id = "binary_sensor.ff_agent_test_alarm_aktiv"
    er.async_get(hass).async_get_or_create(
        "binary_sensor",
        DOMAIN,
        f"{entry.entry_id}_alarm",
        suggested_object_id=old_id.split(".", 1)[1],
        config_entry=entry,
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert _entity_id(hass, entry, "alarm") == old_id
    await _call_webhook(hass)
    assert _value(hass, entry, "alarm") == "on"


# --- The stored counts ---------------------------------------------------------------


@pytest.mark.parametrize(
    "content",
    [
        # Unreadable: loading raises an error.
        {"key": "x"},
        {"version": 1, "data": "text"},
        {"version": 1, "data": {"configured": "1", "windows": []}},
        {
            "version": 1,
            "data": {"windows": {"1": {"start": TEST_START.isoformat(), "calls": -3}}},
        },
        {
            "version": 1,
            "data": {
                "configured": [1, 9],
                "windows": {
                    "1": {"start": "nonsense", "calls": 4},
                    "2": 5,
                    "3": {"start": TEST_START.isoformat(), "calls": "4"},
                },
            },
        },
    ],
)
async def test_a_broken_file_does_not_stop_the_alarms(
    hass: HomeAssistant,
    storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
    content: dict[str, Any],
) -> None:
    """The setup works and the counting starts at one."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    storage[f"{DOMAIN}.{entry.entry_id}"] = {"minor_version": 1, **content}
    await async_setup_entry(hass, entry)

    await _call_webhook(hass)

    assert _states(hass, entry) == ("off", "on")
    assert _value(hass, entry, "scheduled_test_calls_1") == "1"


@pytest.mark.parametrize("loaded", [False, True])
async def test_removing_the_entry_removes_the_file(
    hass: HomeAssistant,
    storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    loaded: bool,
) -> None:
    """Nothing is left behind, even if the entry was never loaded."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    key = f"{DOMAIN}.{entry.entry_id}"
    if loaded:
        await async_setup_entry(hass, entry)
        await _call_webhook(hass)
        await _go_to(hass, freezer, 2)
        assert storage[key]["data"] == {
            "configured": [1],
            "windows": {"1": {"start": TEST_START.isoformat(), "calls": 1}},
        }
    else:
        entry.add_to_hass(hass)
        storage[key] = {"version": 1, "minor_version": 1, "data": {}}

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert key not in storage
    assert entry.entry_id not in hass.data[DATA_STORES]


async def test_two_persons_count_separately(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    other_entry: MockConfigEntry,
) -> None:
    """The calls of one person do not use up the limit of the other."""
    first = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    second = entry_with_schedules(other_entry, {"1": WEEKLY})
    await async_setup_entry(hass, first)
    await async_setup_entry(hass, second)

    for _ in range(5):
        await _call_webhook(hass)

    assert _states(hass, first) == ("on", "on")
    assert _states(hass, second) == ("off", "off")
    assert _value(hass, second, "scheduled_test_calls_1") == "unknown"


async def test_diagnostics_show_the_counts(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Window and number of calls help to find the right limit."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY, "3": UNLIMITED})
    await async_setup_entry(hass, entry)
    await _call_webhook(hass)

    result = await async_get_config_entry_diagnostics(hass, entry)

    alarm = result["alarm"]
    counts = {"window_start": TEST_START.isoformat(), "calls": 1}
    assert alarm["schedules"] == {"1": counts, "3": counts}
    assert alarm["scheduled_test_active"] is True
    assert alarm["last_scheduled_test"] == TEST_START.isoformat()
    assert alarm["last_alarm"] is None
    assert alarm["active"] is False


async def test_a_time_added_again_starts_at_one(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The count of a deleted time is gone, even for the same window."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    for _ in range(4):
        await _call_webhook(hass)

    await _change(hass, entry, {})
    await _change(hass, entry, {"1": WEEKLY})
    await _call_webhook(hass)

    assert _value(hass, entry, "scheduled_test_calls_1") == "1"
    assert _states(hass, entry) == ("off", "on")


async def test_the_last_time_base_knows_no_time(
    mock_config_entry: MockConfigEntry,
) -> None:
    """Each kind of "last ..." sensor has to say which time it shows."""
    mock_config_entry.runtime_data = MagicMock()
    sensor = LastTimeSensor(mock_config_entry, "base")

    with pytest.raises(NotImplementedError):
        _ = sensor._last_time
