"""Tests of the sensor "last acceptance" and what feeds it."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ff_agent.acceptance import match_missions
from custom_components.ff_agent.calendar_feed import CalendarFeed
from custom_components.ff_agent.const import DOMAIN, SIGNAL_ACCEPTED_COUNT
from custom_components.ff_agent.coordinator import interval_after
from custom_components.ff_agent.entry_store import DATA_STORES, CalendarMemory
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
    from pytest_homeassistant.test_util.aiohttp import (
        AiohttpClientMocker,
    )

pytestmark = pytest.mark.usefixtures("berlin")

KEY = "last_acceptance"
FETCH = "custom_components.ff_agent.coordinator.CalendarClient.async_fetch"
MISSION = "20261014T165900Z"  # one minute before the first alarm
MISSION_STATE = "2026-10-14T16:59:00+00:00"
OTHER = "20261013T100000Z"
OTHER_STATE = "2026-10-13T10:00:00+00:00"
NO_MISSION = "Updated MissionStatus: kein passender Einsatz aktiv"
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

    async def find(self, *starts: str) -> bool | None:
        """Retrieve the given missions; return whether the last alarm has one."""
        await self.retrieve(*starts)
        return self.listed

    @property
    def listed(self) -> bool | None:
        """Return whether the mission of the last alarm is in the calendar."""
        return self.entry.runtime_data.store.calendar.alarms[-1].listed

    async def reply(self, action: ReplyAction) -> str:
        """Reply through Home Assistant and return the time of it as a state."""
        now = dt_util.utcnow().isoformat(timespec="seconds")
        assert (await async_send_reply(self.hass, self.entry, action)).success
        await self.hass.async_block_till_done()
        return now

    async def skip_planned(self) -> None:
        """Let the additional retrievals after an alarm and a reply fail.

        Otherwise one of them can run together with the next step and count as well.
        """
        self.answer(status=500)
        await self.wait(minutes=3)

    async def retrieve_during(self, action: ReplyAction) -> None:
        """Reply while an answer without the mission of the alarm is on its way."""

        async def _fetch(client: Any) -> CalendarFeed:
            self.freezer.tick(timedelta(seconds=1))
            await self.reply(action)
            return CalendarFeed((datetime.fromisoformat(OTHER_STATE),), 1, 0)

        self.freezer.tick(timedelta(minutes=1))
        with patch(FETCH, new=_fetch):
            await self.entry.runtime_data.calendar.async_refresh()
        await self.finish()

    @property
    def counts(self) -> tuple[int, ...]:
        """Return the accepted missions: total, today, this month, this year."""
        registry = er.async_get(self.hass)
        counts = []
        for key in ("total", "day", "month", "year"):
            entity_id = registry.async_get_entity_id(
                "sensor", DOMAIN, f"{self.entry.entry_id}_accepted_{key}"
            )
            assert entity_id is not None
            state = self.hass.states.get(entity_id)
            assert state is not None
            counts.append(int(state.state))
        return tuple(counts)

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
            "sensor", DOMAIN, f"{self.entry.entry_id}_{KEY}"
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


async def test_the_state_follows_the_calendar(calendar: Calendar) -> None:
    """The start of the latest mission; a new alarm alone changes nothing."""
    await calendar.set_up()
    assert calendar.state.state == "unknown"
    assert dict(calendar.state.attributes) == {
        "device_class": "timestamp",
        "friendly_name": calendar.state.name,
    }

    await calendar.alarm()
    assert await calendar.retrieve() == "unknown"
    assert calendar.listed is False
    assert await calendar.retrieve(MISSION) == MISSION_STATE
    assert calendar.listed is True

    await calendar.wait(minutes=20)
    await calendar.alarm()
    assert calendar.state.state == MISSION_STATE
    assert calendar.listed is None
    # The mission still belongs to the alarm before.
    assert await calendar.retrieve(MISSION) == MISSION_STATE
    assert calendar.listed is False
    latest = await calendar.retrieve(MISSION, "20261014T172100Z")
    assert latest == "2026-10-14T17:21:00+00:00"
    assert calendar.listed is True


async def test_the_history_counts_right_away(calendar: Calendar) -> None:
    """Accepted on the 18th, not on the 28th; Home Assistant saw none of the alarms."""
    calendar.freezer.move_to("2026-12-30 12:00:00+00:00")
    accepted = "20261218T173012Z"
    calendar.answer(accepted, *OLD)
    await calendar.set_up()
    assert calendar.state.state == "2026-12-18T17:30:12+00:00"
    # Neither does a new alarm without an acceptance change it.
    await calendar.alarm()
    assert await calendar.retrieve(accepted, *OLD) == "2026-12-18T17:30:12+00:00"
    await calendar.restart()
    assert calendar.state.state == "2026-12-18T17:30:12+00:00"


async def test_a_future_entry_does_not_count(calendar: Calendar) -> None:
    """Only a difference of the clocks of a few minutes is accepted."""
    future = ("20261014T170600Z", "20261224T180000Z")
    calendar.answer(MISSION, *future)
    await calendar.set_up()  # at 17:00
    assert calendar.state.state == MISSION_STATE
    assert await calendar.retrieve(MISSION, *future) == "2026-10-14T17:06:00+00:00"
    assert await calendar.retrieve(future[1]) == "unknown"


async def test_a_mission_that_leaves_the_calendar(calendar: Calendar) -> None:
    """The one before is the last acceptance again."""
    calendar.answer(MISSION, OTHER)
    await calendar.set_up()
    assert await calendar.retrieve(OTHER) == OTHER_STATE
    # A single empty answer is not enough.
    assert await calendar.retrieve() == OTHER_STATE
    assert await calendar.retrieve() == "unknown"


async def test_an_emptied_calendar_keeps_the_last_acceptance(
    calendar: Calendar,
) -> None:
    """Several missions gone at once are a changed setting, however long it takes."""
    calendar.answer(MISSION, OTHER, OLD[0])
    await calendar.set_up()
    for _ in range(5):
        assert await calendar.retrieve() == MISSION_STATE
    assert await calendar.retrieve(OTHER, OLD[0]) == OTHER_STATE


async def test_a_single_mission_has_to_be_missing_twice_in_a_row(
    calendar: Calendar,
) -> None:
    """Its return starts the count again, and a failure does not count."""
    calendar.answer(MISSION)
    await calendar.set_up()
    assert await calendar.retrieve() == MISSION_STATE
    assert await calendar.retrieve(MISSION) == MISSION_STATE
    assert await calendar.retrieve() == MISSION_STATE
    assert await calendar.retrieve(status=500) == "unavailable"
    assert calendar.entry.runtime_data.store.calendar.empty == 1
    assert await calendar.retrieve() == "unknown"


# --- An acceptance through Home Assistant -----------------------------------------


async def test_the_later_acceptance_wins(calendar: Calendar) -> None:
    """The one here shows up at once and stays until the calendar has a later one."""
    calendar.answer(OTHER)
    await calendar.set_up()
    await calendar.alarm()
    accepted = await calendar.reply(ReplyAction.ACCEPT)
    assert calendar.state.state == accepted == "2026-10-14T17:00:00+00:00"
    # The calendar does not have the mission yet, then with its earlier start.
    assert await calendar.retrieve(OTHER) == accepted
    assert await calendar.retrieve(OTHER, MISSION) == accepted
    await calendar.wait(minutes=30)
    later = await calendar.retrieve(OTHER, MISSION, "20261014T173000Z")
    assert later == "2026-10-14T17:30:00+00:00"


async def test_only_what_ff_agent_took_counts(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """Neither an error nor the answer that no mission is open."""
    calendar.answer(OTHER)
    await calendar.set_up()
    await calendar.alarm()
    for answer in ({"status": 500}, {"text": NO_MISSION}):
        calendar.mock.clear_requests()
        calendar.mock.get(ACCEPT_URL, **answer)
        with pytest.raises(HomeAssistantError):
            await async_send_reply(hass, calendar.entry, ReplyAction.ACCEPT)
        await hass.async_block_till_done()
        assert calendar.state.state == OTHER_STATE


@pytest.mark.parametrize("restart", [False, True])
async def test_a_rejection_takes_the_acceptance_back(
    calendar: Calendar, restart: bool
) -> None:
    """Only the one to the same alarm; also after a restart."""
    await calendar.set_up()
    await calendar.alarm()
    first = await calendar.reply(ReplyAction.ACCEPT)
    await calendar.wait(minutes=40)
    await calendar.alarm()
    assert calendar.state.state == first
    second = await calendar.reply(ReplyAction.ACCEPT)
    assert calendar.state.state == second != first
    if restart:
        await calendar.restart()
        assert calendar.state.state == second
    await calendar.reply(ReplyAction.REJECT)
    assert calendar.state.state == first


async def test_an_acceptance_that_was_taken_back_in_the_app(calendar: Calendar) -> None:
    """The mission was in the calendar and is missing twice."""
    await calendar.set_up()
    await calendar.alarm()
    accepted = await calendar.reply(ReplyAction.ACCEPT)
    # The planned retrievals are over, so the following ones are the only ones.
    await calendar.wait(minutes=3)
    assert await calendar.retrieve(MISSION, OTHER) == accepted
    assert await calendar.retrieve(OTHER) == accepted
    assert await calendar.retrieve(OTHER) == OTHER_STATE


@pytest.mark.parametrize("restart", [False, True])
async def test_accepting_again_after_a_miss(calendar: Calendar, restart: bool) -> None:
    """What was missing before does not count against the new acceptance."""
    await calendar.set_up()
    await calendar.alarm()
    first = await calendar.reply(ReplyAction.ACCEPT)
    await calendar.wait(minutes=3)
    assert await calendar.retrieve(MISSION, OTHER) == first
    assert await calendar.retrieve(OTHER) == first
    if restart:
        calendar.answer(status=500)
        await calendar.restart()
    assert calendar.entry.runtime_data.store.calendar.alarms[0].misses == 1

    second = await calendar.reply(ReplyAction.ACCEPT)
    assert second != first
    await calendar.skip_planned()
    assert await calendar.retrieve(OTHER) == second
    assert await calendar.retrieve(OTHER) == OTHER_STATE


async def test_a_rejection_keeps_the_misses(calendar: Calendar) -> None:
    """Only an acceptance starts the count again."""
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.find(MISSION, OTHER) is True
    assert await calendar.find(OTHER) is True
    await calendar.reply(ReplyAction.REJECT)
    assert calendar.entry.runtime_data.store.calendar.alarms[0].misses == 1


async def test_accepting_during_a_retrieval(calendar: Calendar) -> None:
    """The answer is older than the acceptance, so the mission is not missing."""
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.find(MISSION, OTHER) is True
    await calendar.retrieve_during(ReplyAction.ACCEPT)
    alarm = calendar.entry.runtime_data.store.calendar.alarms[0]
    assert (alarm.listed, alarm.misses) == (True, 0)
    await calendar.skip_planned()
    await calendar.find(OTHER)
    assert alarm.misses == 1


async def test_an_acceptance_survives_a_reload_and_a_restart(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """It is there without the calendar, unlike what only the calendar knows."""
    calendar.answer(OTHER)
    await calendar.set_up()
    await calendar.alarm()
    accepted = await calendar.reply(ReplyAction.ACCEPT)
    calendar.answer(status=500)
    assert await hass.config_entries.async_reload(calendar.entry.entry_id)
    await calendar.finish()
    assert calendar.state.state == accepted
    await calendar.restart()
    assert calendar.state.state == accepted

    await calendar.reply(ReplyAction.REJECT)
    assert calendar.state.state == "unavailable"


async def test_without_a_calendar_nothing_is_remembered(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, calendar: Calendar
) -> None:
    """Enabled by hand, the sensor stays unknown."""
    mock_config_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    entity_id = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{mock_config_entry.entry_id}_{KEY}",
        config_entry=mock_config_entry,
    ).entity_id
    calendar.entry = mock_config_entry
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await calendar.finish()
    await calendar.alarm()
    await calendar.reply(ReplyAction.ACCEPT)
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "unknown"
    assert mock_config_entry.runtime_data.store.calendar is None


async def test_an_older_acceptance_does_not_hide_a_failure(calendar: Calendar) -> None:
    """The calendar had a later mission, so its failure matters after a restart."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.reply(ReplyAction.ACCEPT)
    await calendar.wait(minutes=30)
    latest = await calendar.retrieve("20261014T173000Z")
    assert latest == "2026-10-14T17:30:00+00:00"
    calendar.answer(status=500)
    await calendar.restart()
    assert calendar.state.state == "unavailable"


async def test_an_acceptance_while_the_filter_is_suspected(calendar: Calendar) -> None:
    """It is certain, only the calendar is not."""
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.retrieve(*OLD) == "unknown"
    accepted = await calendar.reply(ReplyAction.ACCEPT)
    assert calendar.state.state == accepted
    assert await calendar.retrieve(MISSION, *OLD) == accepted


async def test_an_acceptance_without_an_active_alarm(
    mock_config_entry: MockConfigEntry, calendar: Calendar
) -> None:
    """FF Agent took it, so there was a mission; but not during a scheduled test."""
    calendar.entry = entry_with_calendar(
        entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    )
    await calendar.set_up()
    await calendar.alarm()
    assert calendar.entry.runtime_data.alarm.test_active
    await calendar.reply(ReplyAction.ACCEPT)
    assert calendar.state.state == "unknown"

    await calendar.wait(hours=2)
    assert not calendar.entry.runtime_data.alarm.test_active
    assert calendar.state.state == "unknown"
    accepted = await calendar.reply(ReplyAction.ACCEPT)
    assert calendar.state.state == accepted


def _memory(*alarms: float) -> CalendarMemory:
    """Return a memory with alarms at these minutes."""
    memory = CalendarMemory()
    memory.alarms = [
        CountedAlarm({}, TEST_START + timedelta(minutes=at)) for at in alarms
    ]
    return memory


@pytest.mark.parametrize(
    ("alarms", "replies", "expected"),
    [
        ([0], [(1, True)], [1]),
        # The last reply to an alarm decides.
        ([0], [(1, True), (2, True)], [2]),
        ([0], [(1, True), (2, False)], []),
        ([0], [(1, True), (2, False), (3, True)], [3]),
        # The answer arrived after the next alarm, but the reply was sent before.
        ([0, 10], [(9, True), (11, True), (12, False)], [9]),
        # Never more than two.
        ([0, 10, 20], [(1, True), (11, True), (21, True)], [11, 21]),
        # Without any known alarm there is nothing to tell them apart.
        ([], [(1, True), (2, False)], []),
    ],
)
def test_replies_replace_the_one_to_the_same_alarm(
    alarms: list[float], replies: list[tuple[float, bool]], expected: list[float]
) -> None:
    """Everything since an alarm belongs to it."""
    memory = _memory(*alarms)
    for at, accepted in replies:
        memory.note_reply(accepted, TEST_START + timedelta(minutes=at))
    assert memory.acceptances == [TEST_START + timedelta(minutes=at) for at in expected]


@pytest.mark.parametrize(("index", "expected"), [(0, [11]), (1, [1])])
def test_withdrawing_concerns_one_alarm(index: int, expected: list[float]) -> None:
    """The acceptance of the other alarm stays."""
    memory = _memory(0, 10)
    for at in (1, 11):
        memory.note_reply(True, TEST_START + timedelta(minutes=at))
    memory.withdraw(memory.alarms[index])
    assert memory.acceptances == [TEST_START + timedelta(minutes=at) for at in expected]


# --- Which alarms have their mission in the calendar ------------------------------


async def test_taken_back_after_two_retrievals(calendar: Calendar) -> None:
    """One retrieval without the mission is not enough, and an error does not count."""
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.find(MISSION, OTHER) is True
    assert await calendar.find(OTHER) is True
    assert await calendar.find(MISSION, OTHER) is True
    for _ in range(2):
        assert await calendar.retrieve(status=500) == "unavailable"
    assert await calendar.find(OTHER) is True
    assert await calendar.find(OTHER) is False
    assert await calendar.find(MISSION, OTHER) is True


async def test_an_empty_calendar_takes_nothing_back(calendar: Calendar) -> None:
    """Everything gone at once is a changed setting; a single mission may go."""
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.find(MISSION, OTHER) is True
    for _ in range(3):
        assert await calendar.find() is True
    assert await calendar.find(MISSION) is True
    assert await calendar.find() is True
    assert await calendar.find() is False


async def test_an_alarm_during_a_retrieval_stays_unknown(calendar: Calendar) -> None:
    """The answer cannot contain its mission yet."""
    await calendar.set_up()

    async def _fetch(client: Any) -> CalendarFeed:
        await calendar.alarm()
        return CalendarFeed((), 0, 0)

    with patch(FETCH, new=_fetch):
        await calendar.entry.runtime_data.calendar.async_refresh()
    await calendar.finish()
    assert calendar.listed is None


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
        assert await calendar.find(MISSION) is None
    assert "Evaluating the calendar failed (RuntimeError)" in caplog.text
    assert "Invented-Secret" not in caplog.text
    assert await calendar.find(MISSION) is True


# --- The calendar counts the accepted missions ------------------------------------


NONE = (0, 0, 0, 0)
ONE = (1, 1, 1, 1)


async def test_an_acceptance_in_the_app_counts(
    hass: HomeAssistant, calendar: Calendar
) -> None:
    """Once for each alarm, and the sensors are told once for each retrieval."""
    await calendar.set_up()
    signals: list[None] = []

    @callback
    def _changed() -> None:
        signals.append(None)

    async_dispatcher_connect(
        hass, SIGNAL_ACCEPTED_COUNT.format(entry_id=calendar.entry.entry_id), _changed
    )
    await calendar.alarm()
    await calendar.wait(minutes=40)
    await calendar.alarm()
    assert calendar.counts == NONE
    for _ in range(2):
        await calendar.retrieve(MISSION, "20261014T174000Z")
        assert calendar.counts == (2, 2, 2, 2)
    assert len(signals) == 1


async def test_both_ways_count_once(calendar: Calendar) -> None:
    """The mission of an alarm that was accepted here shows up in the calendar."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.reply(ReplyAction.ACCEPT)
    # A mission that is not in the calendar yet takes nothing back.
    for _ in range(3):
        await calendar.retrieve()
        assert calendar.counts == ONE
    await calendar.retrieve(MISSION)
    assert calendar.counts == ONE


@pytest.mark.parametrize("through_ha", [False, True])
async def test_a_mission_that_disappears_is_taken_back(
    calendar: Calendar, through_ha: bool
) -> None:
    """After two retrievals, also with a restart in between; it can come back."""
    await calendar.set_up()
    await calendar.alarm()
    if through_ha:
        await calendar.reply(ReplyAction.ACCEPT)
        await calendar.wait(minutes=3)
    await calendar.retrieve(MISSION, OTHER)
    assert calendar.counts == ONE
    await calendar.retrieve(OTHER)
    assert calendar.counts == ONE
    calendar.answer(status=500)
    await calendar.restart()
    assert calendar.counts == ONE
    await calendar.retrieve(OTHER)
    assert calendar.counts == NONE
    await calendar.retrieve(MISSION, OTHER)
    assert calendar.counts == ONE


@pytest.mark.parametrize("when", ["active", "after the end", "after a restart"])
async def test_a_rejection_outweighs_the_calendar(
    calendar: Calendar, when: str
) -> None:
    """The mission only counts again after it has been missing once."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.retrieve(MISSION, OTHER)
    assert calendar.counts == ONE
    if when == "after the end":
        await calendar.wait(minutes=40)
        assert not calendar.entry.runtime_data.alarm.active
    elif when == "after a restart":
        await calendar.restart()

    await calendar.reply(ReplyAction.REJECT)
    assert calendar.counts == NONE
    await calendar.restart()
    await calendar.retrieve(MISSION, OTHER)
    assert calendar.counts == NONE
    await calendar.retrieve(OTHER)
    await calendar.retrieve(MISSION, OTHER)
    assert calendar.counts == ONE


async def test_accepting_again_ends_the_rejection(calendar: Calendar) -> None:
    """The last reply decides, and the calendar agrees."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.retrieve(MISSION)
    await calendar.reply(ReplyAction.REJECT)
    assert calendar.counts == NONE
    await calendar.reply(ReplyAction.ACCEPT)
    assert calendar.counts == ONE
    await calendar.retrieve(MISSION)
    assert calendar.counts == ONE


async def test_rejecting_during_a_retrieval(calendar: Calendar) -> None:
    """An answer from before the rejection does not release the mission."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.retrieve(MISSION, OTHER)
    await calendar.retrieve_during(ReplyAction.REJECT)
    alarm = calendar.entry.runtime_data.store.calendar.alarms[0]
    assert alarm.hold is True
    await calendar.retrieve(MISSION, OTHER)
    assert calendar.counts == NONE
    await calendar.retrieve(OTHER)
    assert alarm.hold is False


async def test_a_late_mission_counts_for_the_day_of_its_alarm(
    calendar: Calendar,
) -> None:
    """Here it is in the month before; the counts of today stay."""
    calendar.freezer.move_to("2026-10-31 18:00:00+00:00")
    await calendar.set_up()
    await calendar.alarm()
    await calendar.wait(hours=24)
    await calendar.alarm()
    await calendar.reply(ReplyAction.ACCEPT)
    assert calendar.counts == ONE
    await calendar.retrieve("20261031T175900Z")
    assert calendar.counts == (2, 1, 1, 2)


@pytest.mark.parametrize("rejected", [False, True])
@pytest.mark.parametrize(
    ("missions", "kwargs"), [((), {}), (OLD, {}), ((), {"status": 500})]
)
async def test_what_cannot_be_trusted_changes_no_count(
    calendar: Calendar,
    missions: tuple[str, ...],
    kwargs: dict[str, Any],
    rejected: bool,
) -> None:
    """Everything gone at once, missions of others and a failure."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.retrieve(MISSION, OTHER)
    if rejected:
        await calendar.reply(ReplyAction.REJECT)
    alarm = calendar.entry.runtime_data.store.calendar.alarms[0]
    for _ in range(3):
        await calendar.retrieve(*missions, **kwargs)
        assert calendar.counts == (NONE if rejected else ONE)
        assert alarm.hold is rejected


async def test_one_mission_counts_for_one_alarm(calendar: Calendar) -> None:
    """Two alarms shortly after each other."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.wait(minutes=1)
    await calendar.alarm()
    for _ in range(2):
        await calendar.retrieve(MISSION)
        assert calendar.counts == ONE


async def test_a_scheduled_test_does_not_count(
    mock_config_entry: MockConfigEntry, calendar: Calendar
) -> None:
    """Not even with a mission at that time."""
    calendar.entry = entry_with_calendar(
        entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    )
    await calendar.set_up()
    await calendar.alarm()
    await calendar.retrieve(MISSION)
    assert calendar.counts == NONE


@pytest.mark.parametrize("answer", [{"status": 500}, {"text": NO_MISSION}])
async def test_a_rejection_ff_agent_did_not_take_changes_no_count(
    hass: HomeAssistant, calendar: Calendar, answer: dict[str, Any]
) -> None:
    """Also after the end of the mission, where the memory knows the alarm."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.retrieve(MISSION)
    await calendar.wait(minutes=40)
    calendar.mock.clear_requests()
    calendar.mock.get(REJECT_URL, **answer)
    with pytest.raises(HomeAssistantError):
        await async_send_reply(hass, calendar.entry, ReplyAction.REJECT)
    await hass.async_block_till_done()
    assert calendar.counts == ONE
    assert calendar.entry.runtime_data.store.calendar.alarms[0].hold is False


async def test_an_acceptance_after_the_end_counts_with_its_mission(
    calendar: Calendar,
) -> None:
    """The reply alone does not count, the calendar does."""
    await calendar.set_up()
    await calendar.alarm()
    await calendar.wait(minutes=40)
    await calendar.reply(ReplyAction.ACCEPT)
    assert calendar.counts == NONE
    await calendar.retrieve(MISSION)
    assert calendar.counts == ONE


async def test_a_rejection_during_a_scheduled_test_takes_nothing_back(
    mock_config_entry: MockConfigEntry, calendar: Calendar
) -> None:
    """It belongs to the test, not to the real alarm of the day before."""
    calendar.freezer.move_to(TEST_START - timedelta(days=1))
    calendar.entry = entry_with_calendar(
        entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    )
    await calendar.set_up()
    await calendar.alarm()
    await calendar.retrieve("20261013T165900Z")
    assert calendar.counts[0] == 1

    await calendar.wait(days=1, minutes=-1)
    await calendar.alarm()
    assert calendar.entry.runtime_data.alarm.test_active
    await calendar.reply(ReplyAction.REJECT)
    assert calendar.counts[0] == 1
    assert calendar.entry.runtime_data.store.calendar.alarms[0].hold is False


async def test_a_rejection_after_a_scheduled_test_leaves_an_old_alarm_alone(
    mock_config_entry: MockConfigEntry, calendar: Calendar
) -> None:
    """The window of the test is over, and the real alarm was days before."""
    calendar.freezer.move_to(TEST_START - timedelta(days=2))
    calendar.entry = entry_with_calendar(
        entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    )
    await calendar.set_up()
    await calendar.alarm()
    accepted = await calendar.reply(ReplyAction.ACCEPT)
    await calendar.retrieve("20261012T165900Z")
    memory = calendar.entry.runtime_data.store.calendar

    await calendar.wait(days=2, minutes=-1)
    await calendar.alarm()
    assert calendar.entry.runtime_data.alarm.test_active
    await calendar.wait(minutes=30)
    assert not calendar.entry.runtime_data.alarm.test_active
    await calendar.reply(ReplyAction.REJECT)
    assert calendar.counts[0] == 1
    assert memory.alarms[0].hold is False
    assert [at.isoformat() for at in memory.acceptances] == [accepted]


@pytest.mark.parametrize(
    ("hours", "active", "kept"),
    [(24, False, False), (24.1, False, True), (24.1, True, False)],
)
def test_the_age_limit_of_a_rejection(hours: float, active: bool, kept: bool) -> None:
    """It only applies to an alarm that is no longer active."""
    memory = _memory(0)
    accepted_at = TEST_START + timedelta(minutes=1)
    memory.note_reply(True, accepted_at)
    sent_at = TEST_START + timedelta(hours=hours)
    alarm = memory.note_reply(False, sent_at, active=active)
    assert alarm is (None if kept else memory.alarms[0])
    assert memory.alarms[0].hold is not kept
    assert memory.acceptances == ([accepted_at] if kept else [])


def test_a_late_rejection_takes_a_late_acceptance_back() -> None:
    """Both are for a mission whose alarm did not reach Home Assistant."""
    memory = _memory(0)
    memory.note_reply(True, TEST_START + timedelta(hours=50))
    assert memory.note_reply(False, TEST_START + timedelta(hours=51)) is None
    assert memory.acceptances == []


async def test_the_first_retrieval_after_the_update_makes_up_for_the_past(
    hass_storage: dict[str, Any], calendar: Calendar
) -> None:
    """The missions were already found by 1.2.3, but it did not count them."""
    alarms = [
        {
            "received_at": received_at,
            "periods": {"day": day, "month": "2026-10-01", "year": "2026-01-01"},
            "accepted": False,
            "listed": True,
            "misses": 0,
            "mission_start": start,
            "listed_after_minutes": 7,
        }
        for received_at, day, start in (
            ("2026-10-13T10:00:03+00:00", "2026-10-13", OTHER_STATE),
            ("2026-10-14T16:59:03+00:00", "2026-10-14", MISSION_STATE),
        )
    ]
    key = f"{DOMAIN}.{calendar.entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"calendar": {"alarms": alarms, "missions": 2}},
    }
    calendar.answer(MISSION, OTHER)
    await calendar.set_up()
    assert calendar.counts == (2, 1, 2, 2)
    await calendar.restart()
    assert calendar.counts == (2, 1, 2, 2)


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
    assert calendar.listed is True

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
    for status, state in ((200, MISSION_STATE), (401, "unavailable")):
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
    assert await calendar.retrieve(MISSION, *OLD[:4]) == MISSION_STATE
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

    assert await calendar.retrieve(MISSION, *OLD[:5]) == MISSION_STATE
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
    """The first retrieval afterwards fails, but the store has everything."""
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.retrieve(MISSION) == MISSION_STATE
    memory = calendar.entry.runtime_data.store.calendar

    calendar.answer(status=500)
    assert await hass.config_entries.async_reload(calendar.entry.entry_id)
    await calendar.finish()
    assert calendar.entry.runtime_data.store.calendar is memory
    assert calendar.state.state == "unavailable"

    await calendar.restart()
    restored = calendar.entry.runtime_data.store.calendar
    assert restored is not memory
    assert restored.as_dict() == memory.as_dict()
    assert restored.alarms[0].listed is True
    assert restored.last_mission == TEST_START - timedelta(minutes=1)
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
                    {
                        **valid,
                        "listed": "yes",
                        "hold": "yes",
                        "misses": -1,
                        "mission_start": 5,
                    },
                ],
                "missions": "many",
                "cutoff": "2026-13-01T00:00:00+00:00",
                "count": True,
                "last_mission": 5,
                "acceptances": ["never", 5, "2026-10-14T16:59:00"],
            }
        },
    }
    calendar.answer(status=500)
    await calendar.set_up()
    memory = calendar.entry.runtime_data.store.calendar
    (alarm,) = memory.alarms
    assert alarm.received_at == TEST_START - timedelta(minutes=1)
    assert (alarm.listed, alarm.misses, alarm.mission_start) == (None, 0, None)
    assert alarm.hold is False
    assert (memory.missions, memory.cutoff, memory.count) == (0, None, 0)
    assert (memory.last_mission, memory.acceptances) == (None, [])
    assert await calendar.find(MISSION) is True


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
    assert calendar.listed is True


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


async def test_the_pause_of_the_server_ends(calendar: Calendar) -> None:
    """A reply during the pause waits; afterwards the plan goes on."""
    calendar.answer(status=503, headers={"Retry-After": "600"})
    await calendar.set_up()
    await calendar.alarm()
    calendar.answer()
    accepted = await calendar.reply(ReplyAction.ACCEPT)
    await calendar.wait(minutes=3)
    assert calendar.calls == 0
    await calendar.wait(minutes=8)
    assert calendar.calls == 1
    assert calendar.listed is False
    assert calendar.state.state == accepted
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
    await calendar.set_up()
    await calendar.alarm()
    assert await calendar.find(MISSION, OTHER) is True
    assert await calendar.find(OTHER) is True
    calendar.answer(status=500)
    await calendar.restart()
    assert calendar.entry.runtime_data.store.calendar.alarms[0].misses == 1
    assert await calendar.find(OTHER) is False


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
        "hold": False,
        "listed_after_minutes": 1,
        "mission_offset_seconds": -60,
    }
    for text in (caplog.text, str(diagnostics), str(calendar.state.attributes)):
        for marker in ("Marker-", "20261014T16", "2026-10-14T16:59", "202609"):
            assert marker not in text.replace(diagnostics["last_success"], "")


# --- The dialogs of the calendar --------------------------------------------------


async def _choose_calendar(calendar: Calendar, *steps: dict[str, Any]) -> None:
    """Go through the dialogs of the calendar in the options."""
    menu = await open_options(calendar.hass, calendar.entry, "calendar")
    for step in steps:
        result = await calendar.hass.config_entries.options.async_configure(
            menu["flow_id"], step
        )
        await calendar.finish()
    assert result["type"] is FlowResultType.CREATE_ENTRY


SAVE_CALENDAR = (
    {"next_step_id": "calendar_setup"},
    CALENDAR_INPUT,
    {"next_step_id": "calendar_save"},
)
REMOVE_CALENDAR = ({"next_step_id": "calendar_remove"}, {})


async def test_confirming_the_calendar_again_keeps_the_acceptances(
    calendar: Calendar,
) -> None:
    """Only what the last calendar said is forgotten, not what was sent from here."""
    calendar.answer(OTHER)
    await calendar.set_up()
    await calendar.alarm()
    first = await calendar.reply(ReplyAction.ACCEPT)
    await calendar.wait(minutes=40)
    await calendar.alarm()
    second = await calendar.reply(ReplyAction.ACCEPT)
    acceptances = list(calendar.entry.runtime_data.store.calendar.acceptances)

    # The retrieval after saving fails, so the value cannot come from the calendar.
    with patch(FETCH, side_effect=[CalendarFeed((), 0, 0), RuntimeError()]):
        await _choose_calendar(calendar, *SAVE_CALENDAR)
    memory = calendar.entry.runtime_data.store.calendar
    assert memory.acceptances == acceptances
    assert memory.last_mission is None
    assert calendar.state.state == second

    calendar.answer(OTHER)
    await calendar.restart()
    assert calendar.state.state == second
    # Also the one before is still there.
    await calendar.reply(ReplyAction.REJECT)
    assert calendar.state.state == first


async def test_confirming_an_emptied_calendar_forgets_the_mission(
    calendar: Calendar,
) -> None:
    """It may be another calendar, so the value is gone at once."""
    calendar.answer(MISSION, OTHER)
    await calendar.set_up()
    assert await calendar.retrieve() == MISSION_STATE
    await _choose_calendar(calendar, *SAVE_CALENDAR)
    assert calendar.state.state == "unknown"


async def test_removing_the_calendar_deletes_the_times(
    hass_storage: dict[str, Any], calendar: Calendar
) -> None:
    """Nothing comes back when the calendar is set up again."""
    key = f"{DOMAIN}.{calendar.entry.entry_id}"
    calendar.answer(OTHER)
    await calendar.set_up()
    await calendar.alarm()
    await calendar.reply(ReplyAction.ACCEPT)
    await calendar.wait(seconds=2)
    stored = hass_storage[key]["data"]["calendar"]
    assert stored["last_mission"] == OTHER_STATE
    assert len(stored["acceptances"]) == 1

    await _choose_calendar(calendar, *REMOVE_CALENDAR)
    await calendar.wait(seconds=2)
    assert "calendar" not in hass_storage[key]["data"]
    assert calendar.entry.runtime_data.store.calendar is None
    assert calendar.entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert calendar.hass.states.get(calendar.entity.entity_id) is None

    calendar.answer()
    await _choose_calendar(calendar, *SAVE_CALENDAR[1:])
    assert calendar.state.state == "unknown"
    assert calendar.entry.runtime_data.store.calendar.acceptances == []


async def test_a_mission_in_the_calendar_outlasts_a_rejection(
    calendar: Calendar,
) -> None:
    """The rejection takes the own time back, the calendar still has the mission."""
    await calendar.set_up()
    await calendar.alarm()
    accepted = await calendar.reply(ReplyAction.ACCEPT)
    data = calendar.entry.runtime_data
    assert await calendar.retrieve(MISSION) == accepted
    assert data.calendar.as_diagnostics()["last_acceptance_source"] == "home_assistant"

    await calendar.reply(ReplyAction.REJECT)
    assert calendar.state.state == MISSION_STATE
    assert data.calendar.as_diagnostics()["last_acceptance_source"] == "calendar"
