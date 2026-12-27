"""Tests of the dialogs for the regular test times in the options flow."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult, FlowResultType, InvalidData
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ff_agent.const import CONF_RESET_MINUTES

from .common import async_setup_entry, entry_with_schedules, open_options
from .const import WEEKLY

SATURDAY = {
    "frequency": "last",
    "weekday": "sat",
    "time": "11:00:00",
    "duration": 10,
}
FORM = {**SATURDAY, "limit_enabled": False}


@pytest.fixture(params=["mock_config_entry", "ntfy_entry"])
def entry(request: pytest.FixtureRequest) -> MockConfigEntry:
    """Return an entry of each alarm source."""
    return request.getfixturevalue(request.param)


async def _choose(hass: HomeAssistant, flow: FlowResult, step: str) -> FlowResult:
    return await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": step}
    )


async def _submit(
    hass: HomeAssistant, flow: FlowResult, values: dict[str, Any]
) -> FlowResult:
    result = await hass.config_entries.options.async_configure(flow["flow_id"], values)
    await hass.async_block_till_done()
    return result


def _suggested(result: FlowResult) -> dict[str, Any]:
    return {
        str(key): key.description["suggested_value"]
        for key in result["data_schema"].schema
        if key.description
    }


async def test_add_the_first_one(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Without a test time the menu only offers to add one."""
    await async_setup_entry(hass, entry)
    before = dict(entry.options)

    menu = await open_options(hass, entry, "test_schedules")
    assert menu["type"] is FlowResultType.MENU
    assert menu["menu_options"] == ["add_schedule"]
    assert menu["description_placeholders"] == {"schedules": "No time set up yet"}

    form = await _choose(hass, menu, "add_schedule")
    assert form["type"] is FlowResultType.FORM
    assert _suggested(form) == {"frequency": "weekly", "duration": 5}
    result = await _submit(hass, form, FORM)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {**before, "test_schedules": {"1": SATURDAY}}
    assert isinstance(entry.options["test_schedules"]["1"]["duration"], int)
    # Saving loaded the entry again, with the new test time.
    assert list(entry.runtime_data.schedules) == [1]


async def test_a_limit_needs_a_number(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The switch without a number is an error, and so is a number without it."""
    await async_setup_entry(hass, mock_config_entry)
    menu = await open_options(hass, mock_config_entry, "test_schedules")
    form = await _choose(hass, menu, "add_schedule")

    form = await _submit(hass, form, {**FORM, "limit_enabled": True})
    assert form["errors"] == {"test_calls": "test_calls_required"}
    assert _suggested(form)["weekday"] == "sat"
    form = await _submit(hass, form, {**FORM, "test_calls": 4})
    assert form["errors"] == {"test_calls": "test_calls_without_limit"}
    assert _suggested(form)["test_calls"] == 4
    assert "test_schedules" not in mock_config_entry.options
    await _submit(hass, form, {**FORM, "limit_enabled": True, "test_calls": 4})
    stored = mock_config_entry.options["test_schedules"]
    assert stored == {"1": {**SATURDAY, "test_calls": 4}}

    menu = await open_options(hass, mock_config_entry, "test_schedules")
    form = await _choose(hass, menu, "edit_schedule")
    assert _suggested(form) == {**SATURDAY, "limit_enabled": True, "test_calls": 4}
    # A changed number is a new one; the number that was filled in is just dropped.
    form = await _submit(hass, form, {**FORM, "test_calls": 6})
    assert form["errors"] == {"test_calls": "test_calls_without_limit"}
    await _submit(hass, form, {**FORM, "test_calls": 4})
    assert mock_config_entry.options["test_schedules"] == {"1": SATURDAY}


@pytest.mark.parametrize(
    ("field", "value"),
    [("duration", 0), ("duration", 61), ("test_calls", 0), ("test_calls", 51)],
)
async def test_limits_of_the_numbers(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, field: str, value: int
) -> None:
    """Values out of range are refused."""
    await async_setup_entry(hass, mock_config_entry)
    menu = await open_options(hass, mock_config_entry, "test_schedules")
    form = await _choose(hass, menu, "add_schedule")

    with pytest.raises(InvalidData):
        await _submit(hass, form, {**FORM, "limit_enabled": True, field: value})
    assert "test_schedules" not in mock_config_entry.options


async def test_several(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """With three nothing can be added; the numbers stay and the free one is reused."""
    entry = entry_with_schedules(
        entry, {"1": WEEKLY, "2": SATURDAY, "3": {**SATURDAY, "time": "12:00:30"}}
    )
    await async_setup_entry(hass, entry)

    menu = await open_options(hass, entry, "test_schedules")
    assert menu["menu_options"] == ["edit_schedule", "delete_schedule"]
    assert menu["description_placeholders"]["schedules"].split("\n") == [
        "- Time 1: every week, Wednesday, 19:00, 5 min, up to 4 calls",
        "- Time 2: last of the month, Saturday, 11:00, 10 min",
        "- Time 3: last of the month, Saturday, 12:00:30, 10 min",
    ]

    choice = await _choose(hass, menu, "delete_schedule")
    assert choice["step_id"] == "choose_schedule"
    confirm = await _submit(hass, choice, {"schedule": "2"})
    assert confirm["step_id"] == "delete_schedule"
    assert confirm["description_placeholders"] == {
        "schedule": "Time 2: last of the month, Saturday, 11:00, 10 min"
    }
    await _submit(hass, confirm, {})
    assert list(entry.options["test_schedules"]) == ["1", "3"]

    menu = await open_options(hass, entry, "test_schedules")
    assert menu["menu_options"] == ["add_schedule", "edit_schedule", "delete_schedule"]
    choice = await _choose(hass, menu, "edit_schedule")
    form = await _submit(hass, choice, {"schedule": "3"})
    assert form["step_id"] == "edit_schedule"
    assert _suggested(form)["time"] == "12:00:30"
    await _submit(hass, form, {**FORM, "weekday": "sun"})
    assert entry.options["test_schedules"]["3"] == {**SATURDAY, "weekday": "sun"}
    assert entry.options["test_schedules"]["1"] == WEEKLY

    menu = await open_options(hass, entry, "test_schedules")
    form = await _choose(hass, menu, "add_schedule")
    await _submit(hass, form, FORM)
    assert list(entry.options["test_schedules"]) == ["1", "2", "3"]


async def test_deleting_the_last_one_removes_the_option(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """A single test time needs no choice."""
    entry = entry_with_schedules(entry, {"2": WEEKLY})
    await async_setup_entry(hass, entry)

    menu = await open_options(hass, entry, "test_schedules")
    confirm = await _choose(hass, menu, "delete_schedule")
    assert confirm["step_id"] == "delete_schedule"
    await _submit(hass, confirm, {})

    assert "test_schedules" not in entry.options
    assert entry.runtime_data.schedules == {}


@pytest.mark.parametrize("step", ["add_schedule", "edit_schedule", "delete_schedule"])
async def test_cancel_changes_nothing(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, step: str
) -> None:
    """Closing a dialog keeps the options."""
    entry = entry_with_schedules(mock_config_entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)
    before = dict(entry.options)

    menu = await open_options(hass, entry, "test_schedules")
    dialog = await _choose(hass, menu, step)
    hass.config_entries.options.async_abort(dialog["flow_id"])
    await hass.async_block_till_done()

    assert entry.options == before


async def test_settings_keep_the_test_times(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """The general settings change their own options only."""
    entry = entry_with_schedules(entry, {"1": WEEKLY})
    await async_setup_entry(hass, entry)

    form = await open_options(hass, entry, "settings")
    await _submit(hass, form, {CONF_RESET_MINUTES: 7})

    assert entry.options[CONF_RESET_MINUTES] == 7
    assert entry.options["test_schedules"] == {"1": WEEKLY}


@pytest.mark.parametrize(
    ("before", "step", "after"),
    [
        ({"1": WEEKLY}, "add_schedule", {str(slot): WEEKLY for slot in (1, 2, 3)}),
        ({"1": WEEKLY}, "edit_schedule", {}),
        ({"1": WEEKLY}, "delete_schedule", {}),
    ],
)
async def test_another_dialog_was_faster(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    before: dict[str, Any],
    step: str,
    after: dict[str, Any],
) -> None:
    """If the step is no longer possible, the current overview comes back."""
    entry = entry_with_schedules(mock_config_entry, before)
    await async_setup_entry(hass, entry)
    menu = await open_options(hass, entry, "test_schedules")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "test_schedules": after}
    )

    result = await _choose(hass, menu, step)

    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "test_schedules"
