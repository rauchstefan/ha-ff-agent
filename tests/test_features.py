"""Tests of the hints about functions that came with an update."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    flush_store,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.ff_agent import features
from custom_components.ff_agent.const import DOMAIN
from custom_components.ff_agent.features import FEATURES, Feature, all_feature_keys

from .common import async_setup_entry, make_feed
from .const import CALENDAR_DATA, CALENDAR_URL, WEEKLY

TRANSLATIONS = Path(features.__file__).parent / "translations"
SET_UP: dict[str, dict[str, Any]] = {
    "test_schedules": {"options": {"test_schedules": {"1": WEEKLY}}},
    "calendar": {"data": CALENDAR_DATA},
}


@pytest.fixture(autouse=True)
def calendar_answer(aioclient_mock: AiohttpClientMocker) -> None:
    """Answer with an empty calendar."""
    aioclient_mock.get(CALENDAR_URL, text=make_feed())


def _issue(
    hass: HomeAssistant, entry: MockConfigEntry, key: str
) -> ir.IssueEntry | None:
    """Return the hint about a function."""
    issue_id = f"new_feature_{key}_{entry.entry_id}"
    return ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


def _hints(hass: HomeAssistant, entry: MockConfigEntry) -> list[str]:
    """Return the functions with a hint."""
    return [
        feature.key
        for feature in features.FEATURES
        if _issue(hass, entry, feature.key) is not None
    ]


async def _change(hass: HomeAssistant, entry: MockConfigEntry, **parts: Any) -> None:
    """Change the entry and reload it."""
    hass.config_entries.async_update_entry(entry, **parts)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_an_older_entry_gets_the_hints(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """They can be ignored and lead to the page with "Configure"."""
    await async_setup_entry(hass, mock_config_entry)
    assert _hints(hass, mock_config_entry) == ["test_schedules", "calendar"]
    for key in all_feature_keys():
        issue = _issue(hass, mock_config_entry, key)
        assert issue is not None
        assert issue.severity is ir.IssueSeverity.WARNING
        assert issue.is_fixable is False
        assert issue.translation_key == f"new_feature_{key}"
        assert issue.translation_placeholders == {"title": mock_config_entry.title}
        assert issue.learn_more_url == (
            "homeassistant://config/integrations/integration/ff_agent"
        )
    assert "known_features" not in mock_config_entry.data


async def test_a_new_entry_gets_no_hint(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """The setup stores all functions as known."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=2,
        data={**mock_config_entry.data, "known_features": all_feature_keys()},
        options=dict(mock_config_entry.options),
    )
    await async_setup_entry(hass, entry)
    assert _hints(hass, entry) == []


@pytest.mark.parametrize("key", all_feature_keys())
async def test_the_setup_ends_the_hint(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, key: str
) -> None:
    """Only its own one, and it does not come back when the setup is deleted."""
    entry = mock_config_entry
    await async_setup_entry(hass, entry)
    before = {"data": dict(entry.data), "options": dict(entry.options)}
    others = [other for other in all_feature_keys() if other != key]

    change = {part: {**before[part], **value} for part, value in SET_UP[key].items()}
    await _change(hass, entry, **change)
    assert _hints(hass, entry) == others
    assert entry.data["known_features"] == [key]

    if key == "calendar":
        before["data"]["known_features"] = [key]
        await _change(hass, entry, data=before["data"])
    else:
        await _change(hass, entry, options=before["options"])
    assert not any(feature.is_set_up(entry) for feature in FEATURES)
    assert _hints(hass, entry) == others


async def test_ignored_stays_ignored(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
) -> None:
    """Across a reload and a restart; the other hint stays visible."""
    entry = mock_config_entry
    await async_setup_entry(hass, entry)
    registry = ir.async_get(hass)
    ir.async_ignore_issue(hass, DOMAIN, f"new_feature_calendar_{entry.entry_id}", True)

    async def _check() -> None:
        """Check both hints."""
        ignored = _issue(hass, entry, "calendar")
        assert ignored is not None
        assert ignored.active
        assert ignored.dismissed_version is not None
        visible = _issue(hass, entry, "test_schedules")
        assert visible is not None
        assert visible.dismissed_version is None

    await _change(hass, entry)
    await _check()

    # A restart: the registry starts with what its file contains.
    assert await hass.config_entries.async_unload(entry.entry_id)
    await flush_store(registry._store)
    registry.issues.clear()
    await registry._async_load()
    loaded = _issue(hass, entry, "calendar")
    assert loaded is not None
    assert not loaded.active
    assert await hass.config_entries.async_setup(entry.entry_id)
    await _check()


async def test_removing_the_entry_deletes_the_hints(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """An ignored one as well."""
    await async_setup_entry(hass, mock_config_entry)
    ir.async_ignore_issue(
        hass, DOMAIN, f"new_feature_calendar_{mock_config_entry.entry_id}", True
    )
    await hass.config_entries.async_remove(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert _hints(hass, mock_config_entry) == []


async def test_a_future_function_needs_only_an_item(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An entry that knows everything of today gets the hint about the next one."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=2,
        data={**mock_config_entry.data, "known_features": all_feature_keys()},
        options=dict(mock_config_entry.options),
    )
    future = Feature("future", lambda entry: False)
    monkeypatch.setattr(features, "FEATURES", (*FEATURES, future))
    await async_setup_entry(hass, entry)
    assert _hints(hass, entry) == ["future"]


async def test_an_error_never_stops_the_entry(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    mock_config_entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Neither its setup nor its removal; only the type of the error is logged."""

    def _broken(entry: ConfigEntry[Any]) -> bool:
        """Fail with a text that must not be logged."""
        raise ValueError("invented secret")

    monkeypatch.setattr(features, "FEATURES", (Feature("broken", _broken),))
    entry = mock_config_entry
    await async_setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert "Updating the hints about new functions failed (ValueError)" in caplog.text

    with patch.object(
        features.ir, "async_delete_issue", side_effect=ValueError("invented secret")
    ) as delete:
        features.async_delete_feature_issues(hass, entry)
    delete.assert_called_once()
    assert "Deleting the hints about new functions failed (ValueError)" in caplog.text
    assert "invented secret" not in caplog.text


@pytest.mark.parametrize("stored", [None, 5, "calendar"])
async def test_broken_known_functions(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, stored: Any
) -> None:
    """An invalid value counts as "knows nothing"."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=2,
        data={**mock_config_entry.data, "known_features": stored},
        options=dict(mock_config_entry.options),
    )
    await async_setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert _hints(hass, entry) == all_feature_keys()


@pytest.mark.parametrize("language", ["de", "en"])
def test_every_function_has_its_texts(language: str) -> None:
    """The text names the entry and the menu item that leads to the setup."""
    texts = json.loads((TRANSLATIONS / f"{language}.json").read_text("utf-8"))
    menu = texts["options"]["step"]["init"]["menu_options"]
    for key in all_feature_keys():
        issue = texts["issues"][f"new_feature_{key}"]
        assert issue["title"].startswith("FF Agent: ")
        assert "{title}" in issue["description"]
        assert menu[key] in issue["description"]
