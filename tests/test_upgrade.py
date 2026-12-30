"""Updates from 1.1.0 and 1.2.0: entry, stored file and entity IDs stay."""

from __future__ import annotations

from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.ff_agent.const import DOMAIN

from .common import async_setup_entry, entry_with_calendar, make_feed, mission
from .const import CALENDAR_URL, TEST_START

# The entities of 1.1.0 (platform and key of the unique ID).
ENTITIES_1_1_0 = {
    "binary_sensor": ("alarm", "scheduled_test", "alarm_path_connected"),
    "button": (
        "accept",
        "reject",
        "reset_alarm",
        "reset_scheduled_test",
        "simulate_alarm",
        "simulate_scheduled_test",
    ),
    "event": ("alarm", "scheduled_test"),
    "select": ("transport",),
    "sensor": (
        "last_alarm",
        "last_scheduled_test",
        "scheduled_test_calls_1",
        "scheduled_test_calls_2",
        "scheduled_test_calls_3",
        "alarms_total",
        "alarms_day",
        "alarms_month",
        "alarms_year",
        "accepted_total",
        "accepted_day",
        "accepted_month",
        "accepted_year",
        "last_reply",
    ),
}


def _counter(total: int) -> dict[str, Any]:
    """Return a counter as 1.1.0 wrote it."""
    return {
        "total": total,
        "periods": {
            "day": {"start": "2026-10-14", "count": 1},
            "month": {"start": "2026-10-01", "count": 2},
            "year": {"start": "2026-01-01", "count": total},
        },
    }


def _hints(hass: HomeAssistant) -> set[str | None]:
    """Return the repair issues of the integration."""
    return {
        issue.translation_key
        for issue in ir.async_get(hass).issues.values()
        if issue.domain == DOMAIN and issue.active
    }


async def test_update_from_1_1_0(
    hass: HomeAssistant,
    berlin: None,
    freezer: FrozenDateTimeFactory,
    storage: dict[str, Any],
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Entity IDs, counts and the choice stay; the calendar sensor starts disabled."""
    entry = mock_config_entry
    key = f"{DOMAIN}.{entry.entry_id}"
    data = {
        "configured": [],
        "windows": {},
        "transport": {"value": "feet", "default": "car"},
        "alarms": _counter(7),
        "accepted": _counter(3),
    }
    storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": data}
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    before = {
        (platform, name): registry.async_get_or_create(
            platform,
            DOMAIN,
            f"{entry.entry_id}_{name}",
            config_entry=entry,
            suggested_object_id=f"installed_{name}",
            original_name="Last reply" if name == "last_reply" else None,
        ).entity_id
        for platform, names in ENTITIES_1_1_0.items()
        for name in names
    }
    entry_data, entry_options = dict(entry.data), dict(entry.options)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, 2)
    assert (dict(entry.data), dict(entry.options)) == (entry_data, entry_options)
    assert not list(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))
    for (platform, name), entity_id in before.items():
        unique_id = f"{entry.entry_id}_{name}"
        assert registry.async_get_entity_id(platform, DOMAIN, unique_id) == entity_id

    # The user learns what can be set up now.
    assert _hints(hass) == {"new_feature_test_schedules", "new_feature_calendar"}

    # The only new entity is the one of the calendar, disabled without a calendar.
    new = [
        item
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        if item.entity_id not in before.values()
    ]
    assert [item.unique_id for item in new] == [f"{entry.entry_id}_last_acceptance"]
    assert new[0].disabled_by is er.RegistryEntryDisabler.INTEGRATION

    renamed = registry.async_get(before["sensor", "last_reply"])
    assert renamed is not None
    assert renamed.original_name == "Last reply via Home Assistant"

    def state(platform: str, name: str) -> str:
        current = hass.states.get(before[platform, name])
        assert current is not None
        return current.state

    assert state("sensor", "alarms_total") == "7"
    assert state("sensor", "accepted_total") == "3"
    assert state("sensor", "alarms_month") == "2"
    assert state("select", "transport") == "feet"
    # Without a calendar nothing is added to the file and nothing is requested.
    assert storage[key]["data"] == data
    assert aioclient_mock.call_count == 0


async def test_update_from_1_1_0_with_a_scheduled_test(
    hass: HomeAssistant,
    berlin: None,
    storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
) -> None:
    """The count of a running test window of 1.1.0 is taken over."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=2,
        title=mock_config_entry.title,
        unique_id=mock_config_entry.unique_id,
        data=dict(mock_config_entry.data),
        options={
            **mock_config_entry.options,
            "test_schedules": {
                "1": {
                    "frequency": "weekly",
                    "weekday": "wed",
                    "time": "19:00:00",
                    "duration": 5,
                    "test_calls": 4,
                }
            },
        },
    )
    key = f"{DOMAIN}.{entry.entry_id}"
    storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {
            "configured": [1],
            "windows": {"1": {"start": TEST_START.isoformat(), "calls": 3}},
        },
    }

    await async_setup_entry(hass, entry)

    store = entry.runtime_data.store
    assert store.configured == {1}
    assert store.count(1) == 3
    assert store.calendar is None
    # The test times are in use already, so only the calendar is new.
    assert _hints(hass) == {"new_feature_calendar"}


@pytest.mark.parametrize("with_calendar", [True, False])
async def test_update_from_1_2_0(
    hass: HomeAssistant,
    berlin: None,
    storage: dict[str, Any],
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    with_calendar: bool,
) -> None:
    """The binary sensor of 1.2.0 disappears, the sensor with the time replaces it."""
    entry = mock_config_entry
    data: dict[str, Any] = {"configured": [], "windows": {}}
    if with_calendar:
        entry = entry_with_calendar(entry)
        # The mission of the last alarm was not accepted.
        alarm = {
            "received_at": "2026-10-12T10:00:00+00:00",
            "periods": {
                "day": "2026-10-12",
                "month": "2026-10-01",
                "year": "2026-01-01",
            },
            "accepted": False,
            "listed": False,
            "misses": 0,
            "mission_start": None,
            "listed_after_minutes": None,
        }
        data["calendar"] = {
            "alarms": [alarm],
            "missions": 1,
            "cutoff": "2026-09-30T16:00:00+00:00",
            "count": 0,
            "filter_suspected": False,
        }
    key = f"{DOMAIN}.{entry.entry_id}"
    storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": data}
    aioclient_mock.get(CALENDAR_URL, text=make_feed(mission("20261002T183000Z")))
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        f"{entry.entry_id}_last_mission_accepted",
        config_entry=entry,
        disabled_by=None if with_calendar else er.RegistryEntryDisabler.INTEGRATION,
    ).entity_id

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert registry.async_get(old) is None
    assert hass.states.get(old) is None
    entity_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_last_acceptance"
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    if with_calendar:
        assert state is not None
        assert state.state == "2026-10-02T18:30:00+00:00"
    else:
        new = registry.async_get(entity_id)
        assert new is not None
        assert new.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert state is None
