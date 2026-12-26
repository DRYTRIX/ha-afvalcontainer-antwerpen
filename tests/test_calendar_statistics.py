"""Tests for the emptyings calendar, the statistics import and the projected cost."""

from __future__ import annotations

from datetime import date, timedelta

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.afvalcontainer_antwerpen.api import HistoryRow
from custom_components.afvalcontainer_antwerpen.statistics import COST, daily_totals, statistic_id


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
    recorder_mock: Recorder, enable_custom_integrations: None
) -> None:
    """Start the recorder before hass (this module needs it for the statistics)."""


def _entity(hass: HomeAssistant, domain: str, suffix: str) -> str:
    return next(s.entity_id for s in hass.states.async_all(domain) if s.entity_id.endswith(suffix))


def test_daily_totals_group_per_day() -> None:
    day = date(2026, 3, 2)
    rows = [
        HistoryRow("a", day, "emptying", None, 10.0, -2.0, "C1", None, None),
        HistoryRow("b", day, "emptying", None, 5.0, -1.0, "C2", None, None),
        HistoryRow("c", day - timedelta(days=7), "emptying", None, 4.0, -1.5, "C1", None, None),
        HistoryRow("d", day, "topup", None, None, 50.0, None, None, None),
    ]
    assert daily_totals(rows) == [(day - timedelta(days=7), 4.0, 1.5), (day, 15.0, 3.0)]


async def test_calendar_lists_emptyings(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    entity_id = _entity(hass, "calendar", "_emptyings")
    now = dt_util.now()
    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": entity_id,
            "start_date_time": now - timedelta(days=3650),
            "end_date_time": now + timedelta(days=120),
        },
        blocking=True,
        return_response=True,
    )
    events = response[entity_id]["events"]
    data = setup_integration.runtime_data.data
    past = [row for row in data.history if row.service == "emptying" and row.date]
    assert len([e for e in events if not e["summary"].startswith(("Expected", "Verwacht"))]) == len(
        past
    )


async def test_projected_cost_sensor(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    state = hass.states.get(_entity(hass, "sensor", "_projected_cost_this_year"))
    assert state is not None
    assert float(state.state) >= 0


@pytest.mark.usefixtures("mock_site")
async def test_statistics_are_imported(
    recorder_mock: Recorder, hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    stat_id = statistic_id(config_entry.unique_id, COST)
    stats = await recorder_mock.async_add_executor_job(
        statistics_during_period,
        hass,
        dt_util.utc_from_timestamp(0),
        None,
        {stat_id},
        "day",
        None,
        {"sum"},
    )
    data = config_entry.runtime_data.data
    total = sum(row.cost_eur or 0 for row in data.history if row.service == "emptying" and row.date)
    assert stats[stat_id][-1]["sum"] == pytest.approx(total, abs=0.01)
