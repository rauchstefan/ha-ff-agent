"""Tests of the binary sensor "last mission accepted" and what feeds it."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ff_agent.acceptance import match_missions
from custom_components.ff_agent.calendar_feed import CalendarFeed
from custom_components.ff_agent.const import DOMAIN
from custom_components.ff_agent.coordinator import interval_after
from custom_components.ff_agent.entry_store import DATA_STORES
from custom_components.ff_agent.models import CountedAlarm, ReplyAction
from custom_components.ff_agent.reply import async_send_reply

from .common import (
    async_setup_entry,
    entry_with_calendar,
    entry_with_schedules,
    make_feed,
    mission,
    open_options,
)
from .const import (
    ACCEPT_URL,
    CALENDAR_DATA,
    CALENDAR_INPUT,
    CALENDAR_URL,
    REJECT_URL,
    TEST_START,
    WEEKLY,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

pytestmark = pytest.mark.usefixtures("berlin")

KEY = "last_mission_accepted"
FETCH = "custom_components.ff_agent.coordinator.CalendarClient.async_fetch"
MISSION = "20261014T165900Z"  # one minute before the first alarm
OLD = tuple(f"202609{day:02}T100000Z" for day in range(1, 10))


@pytest.fixture
def entry(mock_config_entry: MockConfigEntry) -> MockConfigEntry:
    """Return an entry with a calendar."""
    return entry_with_calendar(mock_config_entry)


class Calendar:
    """The calendar of the tests and the time that passes."""

    def __init__(
        self,
        hass: HomeAssistant,
        freezer: FrozenDateTimeFactory,
        mock: AiohttpClientMocker,
        entry: MockConfigEntry,
    ) -> None:
        """Start with an empty calendar."""
        self.hass = hass
        self.freezer = freezer
        self.mock = mock
        self.entry = entry
        self.answer()

    def answer(self, *starts: str, **kwargs: Any) -> None:
        """Set the missions of the next answers and forget the calls."""
        self.mock.clear_requests()
        self.mock.get(ACCEPT_URL)
        self.mock.get(REJECT_URL)
        feed = make_feed(*(mission(start) for start in starts))
        self.mock.get(CALENDAR_URL, **{"text": feed, **kwargs})

    @property
    def calls(self) -> int:
        """Return the number of retrievals since the last answer was set."""
        return sum(str(call[1]) == CALENDAR_URL for call in self.mock.mock_calls)

    async def finish(self) -> None:
        """Wait for the background as well."""
        await self.hass.async_block_till_done(wait_background_tasks=True)

    async def set_up(self) -> None:
        """Set up the entry and wait for the first retrieval."""
        await async_setup_entry(self.hass, self.entry)
        await self.finish()

    async def wait(self, **delta: float) -> None:
        """Let time pass."""
        self.freezer.tick(timedelta(**delta))
        async_fire_time_changed(self.hass)
        await self.finish()

    async def alarm(self) -> None:
        """Let a new real alarm arrive."""
        manager = self.entry.runtime_data.alarm
        assert manager.async_handle_alarm(dt_util.utcnow())
        await self.hass.async_block_till_done()

    async def retrieve(self, *starts: str, **kwargs: Any) -> str:
        """Retrieve the given missions a minute later and return the state."""
        self.freezer.tick(timedelta(minutes=1))
        self.answer(*starts, **kwargs)
        await self.entry.runtime_data.calendar.async_refresh()
        await self.finish()
        return self.state.state

    async def restart(self) -> None:
        """Restart Home Assistant, as far as the entry can notice it."""
        await self.wait(seconds=2)
        assert await self.hass.config_entries.async_unload(self.entry.entry_id)
        del self.hass.data[DATA_STORES]
        ir.async_delete_issue(self.hass, DOMAIN, self.issue_id)
        assert await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.finish()

    @property
    def entity(self) -> er.RegistryEntry:
        """Return the registry entry of the sensor."""
        registry = er.async_get(self.hass)
        entity_id = registry.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{self.entry.entry_id}_{KEY}"
        )
        assert entity_id is not None
        found = registry.async_get(entity_id)
        assert found is not None
        return found

    @property
    def state(self) -> State:
        """Return the state of the sensor."""
        state = self.hass.states.get(self.entity.entity_id)
        assert state is not None
        return state

    @property
    def issue_id(self) -> str:
        """Return the ID of the hint about missions of others."""
        return f"calendar_filter_{self.entry.entry_id}"

    @property
    def issue(self) -> ir.IssueEntry | None:
        """Return the hint about missions of others."""
        return ir.async_get(self.hass).async_get_issue(DOMAIN, self.issue_id)


@pytest.fixture
def calendar(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    entry: MockConfigEntry,
) -> Calendar:
    """Return the calendar of the entry, which is not set up yet."""
    return Calendar(hass, freezer, aioclient_mock, entry)


# --- Which mission belongs to which alarm -----------------------------------------


def _match(
    alarms: list[float], missions: list[float], **known: Any
) -> dict[int, float]:
    """Match alarms and missions given in minutes, return them by their position."""
    counted = [CountedAlarm({}, TEST_START + timedelta(minutes=at)) for at in alarms]
    for key, value in known.items():
        setattr(counted[0], key, value)
    starts = [TEST_START + timedelta(minutes=at) for at in missions]
    return {
        counted.index(alarm): (start - TEST_START).total_seconds() / 60
        for alarm, start in match_missions(counted, starts).items()
    }


@pytest.mark.parametrize(
    ("alarms", "missions", "expected"),
    [
        ([0], [], {}),
        ([], [0], {}),
        # The limits of the window.
        ([0], [-30], {0: -30}),
        ([0], [-30.1], {}),
        ([0], [5], {0: 5}),
        ([0], [5.1], {}),
        # One mission never counts for two alarms, one alarm never takes two missions.
        ([0, 6], [-1], {0: -1}),
        ([0], [-20, -1], {0: -1}),
        # Two missions shortly after each other.
        ([0, 20], [-1, 19], {0: -1, 1: 19}),
        ([0, 20], [19], {1: 19}),
    ],
)
def test_matching(
    alarms: list[float], missions: list[float], expected: dict[int, float]
) -> None:
    """The nearest mission within the window counts, and only once."""
    assert _match(alarms, missions) == expected


def test_matching_prefers_what_is_known() -> None:
    """An existing assignment and a reply through Home Assistant win."""
    # The second alarm is nearer, but the first one was accepted.
    assert _match([0, 6], [4], accepted=True) == {0: 4}
    assert _match([0, 6], [4]) == {1: 4}
    # A mission nearby does not replace the assigned one.
    known = TEST_START - timedelta(minutes=20)
    assert _match([0], [-20, -1], mission_start=known) == {0: -20}


# --- The course after an alarm ----------------------------------------------------


async def test_the_state_follows_the_calendar(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """Unknown, off, on; and a new alarm starts again."""
    await calendar.set_up()
    assert calendar.state.state == "unknown"
    assert set(calendar.state.attributes) == {"friendly_name"}

    await calendar.alarm()
    assert calendar.state.state == "unknown"
    assert await calendar.retrieve() == "off"
    assert await calendar.retrieve(MISSION) == "on"

    await calendar.wait(minutes=20)
    await calendar.alarm()
    assert calendar.state.state == "unknown"
    # The mission still belongs to the alarm before.
    assert await calendar.retrieve(MISSION) == "off"
    assert await calendar.retrieve(MISSION, "20261014T172100Z") == "on"


async def test_missions_without_an_alarm_change_nothing(calendar: Calendar) -> None:
    """The history is ignored."""
    calendar.answer(MISSION, *OLD)
    await calendar.set_up()
    assert calendar.state.state == "unknown"


async def test_taken_back_after_two_retrievals(calendar: Calendar) -> None:
    """One retrieval without the mission is not enough, and an error does not count."""
    other = "20261013T100000Z"
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.retrieve(MISSION, other) == "on"
    assert await calendar.retrieve(other) == "on"
    assert await calendar.retrieve(MISSION, other) == "on"
    for _ in range(2):
        assert await calendar.retrieve(status=500) == "unavailable"
    assert await calendar.retrieve(other) == "on"
    assert await calendar.retrieve(other) == "off"
    assert await calendar.retrieve(MISSION, other) == "on"


async def test_an_empty_calendar_takes_nothing_back(calendar: Calendar) -> None:
    """Everything gone at once is a changed setting; a single mission may go."""
    other = "20261013T100000Z"
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.retrieve(MISSION, other) == "on"
    for _ in range(3):
        assert await calendar.retrieve() == "on"
    assert await calendar.retrieve(MISSION) == "on"
    assert await calendar.retrieve() == "on"
    assert await calendar.retrieve() == "off"


async def test_an_alarm_during_a_retrieval_stays_unknown(calendar: Calendar) -> None:
    """The answer cannot contain its mission yet."""
    await calendar.set_up()

    async def _fetch(client: Any) -> CalendarFeed:
        await calendar.alarm()
        return CalendarFeed((), 0, 0)

    with patch(FETCH, new=_fetch):
        await calendar.entry.runtime_data.calendar.async_refresh()
    await calendar.finish()
    assert calendar.state.state == "unknown"


async def test_an_error_in_the_evaluation_stays_there(
    calendar: Calendar, caplog: pytest.LogCaptureFixture
) -> None:
    """The coordinator and the other listeners go on; the log only has the type."""
    await calendar.set_up()
    await calendar.alarm()
    with patch(
        "custom_components.ff_agent.acceptance.match_missions",
        side_effect=RuntimeError("Invented-Secret"),
    ):
        assert await calendar.retrieve(MISSION) == "unknown"
    assert "Evaluating the calendar failed (RuntimeError)" in caplog.text
    assert "Invented-Secret" not in caplog.text
    assert await calendar.retrieve(MISSION) == "on"


# --- When the calendar is retrieved -----------------------------------------------


@pytest.mark.parametrize(
    ("age", "interval"),
    [
        (None, timedelta(hours=6)),
        (timedelta(minutes=-5), timedelta(minutes=5)),
        (timedelta(0), timedelta(minutes=5)),
        (timedelta(minutes=15), timedelta(minutes=15)),
        (timedelta(hours=4), timedelta(hours=1)),
        (timedelta(hours=24), timedelta(hours=6)),
    ],
)
def test_interval(age: timedelta | None, interval: timedelta) -> None:
    """The interval grows with the age of the last alarm."""
    assert interval_after(age) == interval


async def test_the_plan_after_an_alarm(calendar: Calendar) -> None:
    """Often at first, then less, and a new alarm starts again in every phase."""
    await calendar.set_up()
    coordinator = calendar.entry.runtime_data.calendar
    for _ in range(2):
        calendar.answer()
        await calendar.alarm()
        await calendar.wait(minutes=1)
        assert calendar.calls == 0
        calls = 0
        for wait, interval in (
            (2, 5),  # 3 minutes after the alarm
            (6, 5),  # 9
            (5.5, 5),  # 14.5
            (6, 15),  # 20.5
            (16, 15),  # 36.5
            (240, 60),
            (61, 60),
            (1200, 360),
        ):
            await calendar.wait(minutes=wait)
            calls += 1
            assert calendar.calls == calls
            assert coordinator.update_interval == timedelta(minutes=interval)


async def test_a_restart_continues_the_plan(calendar: Calendar) -> None:
    """The age of the alarm comes from the store."""
    await calendar.set_up()
    await calendar.alarm()
    for minutes, interval in ((1, 5), (60, 15), (600, 60), (1500, 360)):
        await calendar.wait(minutes=minutes)
        await calendar.restart()
        coordinator = calendar.entry.runtime_data.calendar
        assert coordinator.update_interval == timedelta(minutes=interval)


async def test_a_reply_is_followed_by_a_retrieval(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """After half a minute, but only if FF Agent took the reply."""
    await calendar.set_up()
    await calendar.alarm()
    calendar.answer(MISSION)
    assert (await async_send_reply(hass, calendar.entry, ReplyAction.ACCEPT)).success
    await calendar.wait(seconds=20)
    assert calendar.calls == 0
    await calendar.wait(seconds=15)
    assert calendar.calls == 1
    assert calendar.state.state == "on"

    calendar.mock.clear_requests()
    calendar.mock.get(REJECT_URL, status=500)
    calendar.mock.get(CALENDAR_URL, text=make_feed())
    with pytest.raises(HomeAssistantError):
        await async_send_reply(hass, calendar.entry, ReplyAction.REJECT)
    await calendar.wait(seconds=40)
    assert calendar.calls == 0


async def test_no_additional_retrieval_when_it_has_to_rest(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """Neither during a pause of the server nor with polling turned off."""
    calendar.answer(status=429, headers={"Retry-After": "3600"})
    await calendar.set_up()
    assert calendar.calls == 1
    await calendar.alarm()
    await calendar.wait(minutes=3)
    assert calendar.calls == 1
    assert calendar.state.state == "unavailable"
    calendar.answer()
    await calendar.wait(minutes=58)
    assert calendar.calls == 1

    hass.config_entries.async_update_entry(calendar.entry, pref_disable_polling=True)
    calendar.answer()
    await calendar.alarm()
    await calendar.wait(minutes=3)
    assert calendar.calls == 0


async def test_unloading_cancels_the_waiting_retrieval(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """Nothing is retrieved for an entry that is not loaded."""
    await calendar.set_up()
    await calendar.alarm()
    calendar.answer()
    assert await hass.config_entries.async_unload(calendar.entry.entry_id)
    await calendar.wait(minutes=3)
    assert calendar.calls == 0


async def test_tests_and_simulations_are_no_missions(
    mock_config_entry: MockConfigEntry, calendar: Calendar
) -> None:
    """They leave no time and cause no retrieval."""
    calendar.entry = entry_with_calendar(
        entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    )
    await calendar.set_up()
    calendar.answer()
    await calendar.alarm()  # within the time of the scheduled test
    data = calendar.entry.runtime_data
    assert data.alarm.test_active
    await calendar.wait(hours=2)
    data.alarm.async_simulate()
    await calendar.wait(minutes=3)
    assert calendar.calls == 0
    assert data.store.calendar.alarms == []
    assert calendar.state.state == "unknown"


async def test_update_entity(calendar: Calendar) -> None:
    """The action homeassistant.update_entity retrieves, unless access was refused."""
    assert await async_setup_component(calendar.hass, "homeassistant", {})
    await calendar.set_up()
    await calendar.alarm()
    for status, state in ((200, "on"), (401, "unavailable")):
        # A second request within the cooldown is made up for at its end, and that
        # starts another cooldown.
        for _ in range(2):
            await calendar.wait(seconds=15)
        calendar.answer(MISSION, status=status)
        for _ in range(2):
            await calendar.hass.services.async_call(
                "homeassistant",
                "update_entity",
                {"entity_id": calendar.entity.entity_id},
                blocking=True,
            )
            await calendar.finish()
        assert calendar.calls == 1
        assert calendar.state.state == state


async def test_update_entity_respects_the_pause(calendar: Calendar) -> None:
    """The server asked to wait, so the action causes no request before that."""
    assert await async_setup_component(calendar.hass, "homeassistant", {})
    calendar.answer(status=429, headers={"Retry-After": "3600"})
    await calendar.set_up()
    assert calendar.calls == 1
    calendar.answer()

    async def _update() -> None:
        """Call the action."""
        await calendar.hass.services.async_call(
            "homeassistant",
            "update_entity",
            {"entity_id": calendar.entity.entity_id},
            blocking=True,
        )
        await calendar.finish()

    calendar.freezer.tick(timedelta(minutes=30))
    await _update()
    assert calendar.calls == 0
    # Only the clock moves on, so that the regular retrieval does not come first.
    calendar.freezer.tick(timedelta(minutes=31))
    await _update()
    assert calendar.calls == 1


# --- The check of the filter ------------------------------------------------------


async def test_the_filter_check(calendar: Calendar) -> None:
    """Three additional old missions at once pause the sensor, two do not."""
    calendar.answer(*OLD[:2])
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.retrieve(MISSION, *OLD[:4]) == "on"
    assert calendar.issue is None

    assert await calendar.retrieve(MISSION, *OLD[:7]) == "unknown"
    assert calendar.issue is not None
    assert calendar.issue.severity is ir.IssueSeverity.WARNING
    assert calendar.issue.translation_placeholders == {"title": calendar.entry.title}
    # It stays until the number fits again, also across a restart.
    calendar.answer(MISSION, *OLD[:7])
    await calendar.restart()
    assert calendar.issue is not None
    assert calendar.state.state == "unknown"

    assert await calendar.retrieve(MISSION, *OLD[:5]) == "on"
    assert calendar.issue is None


async def test_an_emptied_calendar_that_comes_back_is_no_issue(
    calendar: Calendar,
) -> None:
    """The number from before stays valid."""
    calendar.answer(*OLD)
    await calendar.set_up()
    await calendar.retrieve()
    await calendar.retrieve(*OLD)
    assert calendar.issue is None


async def test_confirming_the_missions_again_ends_the_issue(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """The user says that all missions are the own ones."""
    await calendar.set_up()
    await calendar.retrieve(*OLD)
    assert calendar.issue is not None

    menu = await open_options(hass, calendar.entry, "calendar")
    flow_id = menu["flow_id"]
    options = hass.config_entries.options
    await options.async_configure(flow_id, {"next_step_id": "calendar_setup"})
    await options.async_configure(flow_id, CALENDAR_INPUT)
    await options.async_configure(flow_id, {"next_step_id": "calendar_save"})
    await calendar.finish()
    assert calendar.issue is None
    assert not calendar.entry.runtime_data.store.calendar.filter_suspected


async def test_removing_the_entry_deletes_the_issue(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """Nothing is left behind."""
    await calendar.set_up()
    await calendar.retrieve(*OLD)
    assert calendar.issue is not None
    await hass.config_entries.async_remove(calendar.entry.entry_id)
    assert calendar.issue is None


# --- What is remembered -----------------------------------------------------------


async def test_the_state_survives_a_reload_and_a_restart(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """The first retrieval afterwards fails, so the state comes from the store."""
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.retrieve(MISSION) == "on"
    memory = calendar.entry.runtime_data.store.calendar

    calendar.answer(status=500)
    assert await hass.config_entries.async_reload(calendar.entry.entry_id)
    await calendar.finish()
    assert calendar.entry.runtime_data.store.calendar is memory

    await calendar.restart()
    restored = calendar.entry.runtime_data.store.calendar
    assert restored is not memory
    assert restored.as_dict() == memory.as_dict()
    assert restored.last_accepted is True
    assert restored.alarms[0].listed_after_minutes == 1


async def test_old_alarms_are_forgotten(calendar: Calendar) -> None:
    """After 14 days, but the latest one stays; and never more than 50."""
    await calendar.set_up()
    await calendar.alarm()
    first = calendar.entry.runtime_data.store.calendar.alarms[0]
    await calendar.wait(days=15)
    assert calendar.entry.runtime_data.store.calendar.alarms == [first]
    for _ in range(55):
        calendar.freezer.tick(timedelta(minutes=10))
        await calendar.alarm()
    alarms = calendar.entry.runtime_data.store.calendar.alarms
    assert len(alarms) == 50
    assert first not in alarms


@pytest.mark.parametrize("suspected", [False, True])
async def test_old_alarms_are_deleted_without_a_new_one(
    hass_storage: dict[str, Any], calendar: Calendar, suspected: bool
) -> None:
    """A retrieval deletes them, also while the filter is suspected."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.wait(hours=1)
    await calendar.alarm()
    memory = calendar.entry.runtime_data.store.calendar
    _, latest = memory.alarms
    if suspected:
        await calendar.retrieve(*OLD)
    assert memory.filter_suspected is suspected
    assert len(memory.alarms) == 2

    await calendar.wait(days=15)
    assert memory.filter_suspected is suspected
    assert memory.alarms == [latest]
    await calendar.wait(minutes=1)  # the delayed saving
    stored = hass_storage[f"{DOMAIN}.{calendar.entry.entry_id}"]["data"]["calendar"]
    assert [alarm["received_at"] for alarm in stored["alarms"]] == [
        latest.received_at.isoformat()
    ]


async def test_broken_stored_alarms_are_dropped(
    hass_storage: dict[str, Any], calendar: Calendar
) -> None:
    """Only the valid ones are taken over."""
    periods = {"day": "2026-10-14", "month": "2026-10-01", "year": "2026-01-01"}
    valid = {"received_at": "2026-10-14T16:59:00+00:00", "periods": periods}
    broken: list[Any] = [
        None,
        {},
        {**valid, "received_at": "never"},
        {**valid, "received_at": "2026-10-14T16:59:00"},
        {**valid, "periods": None},
        {**valid, "periods": {**periods, "day": "2026-02-31"}},
    ]
    key = f"{DOMAIN}.{calendar.entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {
            "calendar": {
                "alarms": [
                    *broken,
                    {**valid, "listed": "yes", "misses": -1, "mission_start": 5},
                ],
                "missions": "many",
                "cutoff": "2026-13-01T00:00:00+00:00",
                "count": True,
            }
        },
    }
    calendar.answer(status=500)
    await calendar.set_up()
    memory = calendar.entry.runtime_data.store.calendar
    (alarm,) = memory.alarms
    assert alarm.received_at == TEST_START - timedelta(minutes=1)
    assert (alarm.listed, alarm.misses, alarm.mission_start) == (None, 0, None)
    assert (memory.missions, memory.cutoff, memory.count) == (0, None, 0)
    assert await calendar.retrieve(MISSION) == "on"


# --- The entity follows the configuration -----------------------------------------


async def _configure(calendar: Calendar, *, enabled: bool) -> None:
    """Add or remove the calendar and reload."""
    entry = calendar.entry
    data = {k: v for k, v in entry.data.items() if k not in CALENDAR_DATA}
    if enabled:
        data |= CALENDAR_DATA
    calendar.hass.config_entries.async_update_entry(entry, data=data)
    assert await calendar.hass.config_entries.async_reload(entry.entry_id)
    await calendar.finish()


async def test_the_entity_follows_the_calendar(
    hass_storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
    calendar: Calendar,
) -> None:
    """Disabled without a calendar; removing it deletes the alarm times."""
    calendar.entry = mock_config_entry
    key = f"{DOMAIN}.{mock_config_entry.entry_id}"
    await calendar.set_up()
    assert calendar.entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    await calendar.alarm()
    await calendar.wait(seconds=2)
    assert "calendar" not in hass_storage[key]["data"]

    await _configure(calendar, enabled=True)
    assert calendar.entity.disabled_by is None
    assert calendar.state.state == "unknown"
    await calendar.wait(minutes=6)
    await calendar.alarm()
    await calendar.wait(seconds=2)
    assert len(hass_storage[key]["data"]["calendar"]["alarms"]) == 1

    await _configure(calendar, enabled=False)
    assert calendar.entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert calendar.hass.states.get(calendar.entity.entity_id) is None
    await calendar.wait(seconds=2)
    assert "calendar" not in hass_storage[key]["data"]


async def test_the_choice_of_the_user_stays(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """An entity that the user disabled stays disabled; the evaluation goes on."""
    await calendar.set_up()
    er.async_get(hass).async_update_entity(
        calendar.entity.entity_id, disabled_by=er.RegistryEntryDisabler.USER
    )
    for enabled in (False, True):
        await _configure(calendar, enabled=enabled)
        assert calendar.entity.disabled_by is er.RegistryEntryDisabler.USER

    await calendar.alarm()
    calendar.answer(MISSION)
    await calendar.wait(minutes=3)
    assert calendar.entry.runtime_data.store.calendar.last_accepted is True


# --- Refused access, pauses and replaced retrievals -------------------------------


@pytest.mark.parametrize("status", [401, 403, 404])
async def test_a_refused_access_rests(
    hass: HomeAssistant, calendar: Calendar, status: int
) -> None:
    """Neither an alarm nor a reply or the plan causes another request."""
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.retrieve(status=status) == "unavailable"
    calendar.answer()
    await calendar.alarm()
    await calendar.wait(minutes=3)
    assert (await async_send_reply(hass, calendar.entry, ReplyAction.ACCEPT)).success
    await calendar.wait(seconds=40)
    await calendar.wait(hours=7)
    assert calendar.calls == 0


async def test_the_pause_of_the_server_ends(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """A reply during the pause waits; afterwards the plan goes on."""
    calendar.answer(status=503, headers={"Retry-After": "600"})
    await calendar.set_up()
    await calendar.alarm()
    calendar.answer()
    assert (await async_send_reply(hass, calendar.entry, ReplyAction.ACCEPT)).success
    await calendar.wait(minutes=3)
    assert calendar.calls == 0
    await calendar.wait(minutes=8)
    assert calendar.calls == 1
    assert calendar.state.state == "off"
    await calendar.alarm()
    await calendar.wait(minutes=3)
    assert calendar.calls == 2


async def test_a_new_alarm_replaces_the_waiting_retrieval(calendar: Calendar) -> None:
    """Two alarms shortly after each other cause one additional retrieval."""
    await calendar.set_up()
    calendar.answer()
    await calendar.alarm()
    await calendar.wait(minutes=1)
    await calendar.alarm()
    await calendar.wait(seconds=100)  # the first one would be due
    assert calendar.calls == 0
    await calendar.wait(seconds=55)
    assert calendar.calls == 1


# --- More about what is remembered ------------------------------------------------


async def test_a_restart_between_the_two_misses(calendar: Calendar) -> None:
    """The first miss and the reply are kept in the store."""
    other = "20261013T100000Z"
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.retrieve(MISSION, other) == "on"
    assert await calendar.retrieve(other) == "on"
    calendar.answer(status=500)
    await calendar.restart()
    assert calendar.entry.runtime_data.store.calendar.alarms[0].misses == 1
    assert await calendar.retrieve(other) == "off"


async def test_removing_the_calendar_deletes_the_issue(calendar: Calendar) -> None:
    """Without a calendar there is nothing to check."""
    await calendar.set_up()
    await calendar.retrieve(*OLD)
    assert calendar.issue is not None
    await _configure(calendar, enabled=False)
    assert calendar.issue is None


# --- The calendar never disturbs the alarm ----------------------------------------


async def test_a_broken_memory_does_not_stop_the_alarm(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """The alarm gets active and can be answered."""
    await calendar.set_up()
    with patch(
        "custom_components.ff_agent.entry_store.CalendarMemory.add",
        side_effect=RuntimeError("Invented-Secret"),
    ):
        await calendar.alarm()
    assert calendar.entry.runtime_data.alarm.active
    assert (await async_send_reply(hass, calendar.entry, ReplyAction.ACCEPT)).success


# --- Nothing of the missions in log, diagnostics and state ------------------------


async def test_no_mission_data_leaves_the_parser(
    hass: HomeAssistant, calendar: Calendar, caplog: pytest.LogCaptureFixture
) -> None:
    """Texts and times of missions appear nowhere, also with errors and the filter."""
    caplog.set_level("DEBUG", logger="custom_components.ff_agent")
    await calendar.set_up()
    await calendar.alarm()

    def _feed(*starts: str) -> str:
        return make_feed(
            *(
                mission(start, "Marker-Keyword\r\nLOCATION:Marker-Street")
                for start in starts
            )
        )

    coordinator = calendar.entry.runtime_data.calendar
    for text, status in ((_feed(MISSION), 200), (_feed(MISSION), 500), (None, 200)):
        calendar.mock.clear_requests()
        calendar.mock.get(
            CALENDAR_URL, text=text or _feed(MISSION, *OLD), status=status
        )
        calendar.freezer.tick(timedelta(minutes=1))
        await coordinator.async_refresh()
        await calendar.finish()
    assert calendar.issue is not None

    diagnostics = coordinator.as_diagnostics()
    assert diagnostics["filter_suspected"] is True
    (alarm,) = diagnostics["alarms"]
    assert alarm == {
        "age_hours": 0.1,
        "listed": True,
        "listed_after_minutes": 1,
        "mission_offset_seconds": -60,
    }
    for text in (caplog.text, str(diagnostics), str(calendar.state.attributes)):
        for marker in ("Marker-", "20261014T16", "2026-10-14T16:59", "202609"):
            assert marker not in text.replace(diagnostics["last_success"], "")
