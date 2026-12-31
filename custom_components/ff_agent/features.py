# Copyright (c) 2026 Stefan Rauch
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hints about functions that came with an update and have to be set up.

A new entry knows all functions of its version, because its setup already is the time to
look at them. An entry that is older than a function gets a repair issue until the
function was set up once. The user can ignore it.

A new function needs an item in ``FEATURES`` and the texts of the issue
``new_feature_<key>``, nothing else. Only functions that do nothing without a setup
belong here, not optional checks or changed texts.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .calendar_feed import calendar_access
from .const import (
    CONF_KNOWN_FEATURES,
    CONF_TEST_SCHEDULES,
    DOMAIN,
    ISSUE_NEW_FEATURE,
    URL_INTEGRATION,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Feature:
    """A function that has to be set up."""

    key: str
    is_set_up: Callable[[ConfigEntry[Any]], bool]


FEATURES: Final = (
    # 1.1.0
    Feature(
        "test_schedules", lambda entry: bool(entry.options.get(CONF_TEST_SCHEDULES))
    ),
    # 1.2.0
    Feature("calendar", lambda entry: calendar_access(entry.data) is not None),
)


def all_feature_keys() -> list[str]:
    """Return what a new entry knows."""
    return [feature.key for feature in FEATURES]


def _issue_id(feature: Feature, entry: ConfigEntry[Any]) -> str:
    """Return the ID of the hint about a function."""
    return ISSUE_NEW_FEATURE.format(key=feature.key, entry_id=entry.entry_id)


@callback
def async_update_feature_issues(hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
    """Show the hints about functions that the entry does not know yet.

    A function that is set up becomes known. So its hint does not come back when the
    user deletes the setup later.

    A hint is never worth an alarm: no error leaves this function.
    """
    try:
        _async_update_issues(hass, entry)
    except Exception as err:
        _LOGGER.warning(
            "Updating the hints about new functions failed (%s)", type(err).__name__
        )


@callback
def _async_update_issues(hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
    """Create or delete the hints and store what became known."""
    stored = entry.data.get(CONF_KNOWN_FEATURES)
    known: list[str] = list(stored) if isinstance(stored, list) else []
    before = len(known)
    for feature in FEATURES:
        if feature.key not in known and feature.is_set_up(entry):
            known.append(feature.key)
        if feature.key in known:
            ir.async_delete_issue(hass, DOMAIN, _issue_id(feature, entry))
            continue
        # Never deleted before: Home Assistant remembers in the issue that the user
        # ignored it, also across a restart.
        ir.async_create_issue(
            hass,
            DOMAIN,
            _issue_id(feature, entry),
            is_fixable=False,
            is_persistent=False,
            learn_more_url=URL_INTEGRATION,
            severity=ir.IssueSeverity.WARNING,
            translation_key=f"new_feature_{feature.key}",
            translation_placeholders={"title": entry.title},
        )
    if len(known) != before:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_KNOWN_FEATURES: known}
        )


@callback
def async_delete_feature_issues(hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
    """Delete the hints of a removed entry; an error does not stop the removal."""
    try:
        for feature in FEATURES:
            ir.async_delete_issue(hass, DOMAIN, _issue_id(feature, entry))
    except Exception as err:
        _LOGGER.warning(
            "Deleting the hints about new functions failed (%s)", type(err).__name__
        )
