"""Coordinator: session keep-alive, SSO retry, reauth, backoff and events."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.afvalcontainer_antwerpen.const import (
    CONF_COOKIES,
    CONF_INERTIA_VERSION,
    CONF_LAST_SUCCESS,
    DOMAIN,
    EVENT_NEW_EMPTYING,
    EVENT_NEW_TOPUP,
    OFFLINE_SCAN_INTERVAL,
)
from tests.conftest import FROZEN_NOW
from tests.fake_site import SESSION, VERSION, FakeSite


async def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: int = 31) -> None:
    """Fire the next scheduled poll (timers are relative to the loop clock)."""
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def _reauth_flows(hass: HomeAssistant) -> list[dict[str, Any]]:
    return [
        flow
        for flow in hass.config_entries.flow.async_progress()
        if flow["context"]["source"] == SOURCE_REAUTH
    ]


async def test_setup_persists_renewed_session(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    entry = setup_integration
    assert entry.state is ConfigEntryState.LOADED
    first = entry.data[CONF_COOKIES][SESSION]
    assert first in site.valid_sessions
    assert entry.data[CONF_INERTIA_VERSION] == VERSION

    await _tick(hass, freezer)
    second = entry.data[CONF_COOKIES][SESSION]
    assert second != first
    # second poll used the Inertia JSON endpoint with the stored version
    saldo = [r for r in site.requests if r[1] == "/mijn-containers/saldo"]
    assert saldo[-1][2] is True


async def test_no_entry_write_when_cookies_unchanged(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    site.renew = False
    with patch.object(
        hass.config_entries,
        "async_update_entry",
        wraps=hass.config_entries.async_update_entry,
    ) as update:
        await _tick(hass, freezer)  # jar unchanged since the last write
        await _tick(hass, freezer)
    assert update.call_count == 0


async def test_restart_resumes_with_persisted_cookies(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
) -> None:
    entry = setup_integration
    stored = entry.data[CONF_COOKIES][SESSION]
    site.valid_sessions = {stored}  # only the latest renewed cookie is valid
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def test_silent_sso_on_setup(
    hass: HomeAssistant,
    site: FakeSite,
    mock_site: None,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to(FROZEN_NOW)
    site.valid_sso.add("kc")
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=config_entry.unique_id,
        title=config_entry.title,
        data={CONF_COOKIES: {SESSION: "expired", "KEYCLOAK_IDENTITY": "kc"}},
    )
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.data[CONF_COOKIES][SESSION] in site.valid_sessions
    assert config_entry.data[CONF_COOKIES]["KEYCLOAK_IDENTITY"] == "kc"
    assert any("digipolis/individual/callback" in path for _, path, _ in site.requests)


async def test_auth_failure_on_setup_starts_reauth(
    hass: HomeAssistant,
    mock_site: None,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to(FROZEN_NOW)
    entry = MockConfigEntry(domain=DOMAIN, unique_id="x", data={CONF_COOKIES: {SESSION: "gone"}})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert len(_reauth_flows(hass)) == 1


async def test_session_dies_later_starts_reauth(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    site.valid_sessions.clear()
    await _tick(hass, freezer)
    flows = _reauth_flows(hass)
    assert len(flows) == 1
    assert flows[0]["context"]["entry_id"] == setup_integration.entry_id
    # SSO was tried once before giving up
    assert any(path.endswith("/openid-connect/auth") for _, path, _ in site.requests)


async def test_session_loss_is_logged_with_timing(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await _tick(hass, freezer)  # one more successful poll, 31 min after setup
    site.valid_sessions.clear()
    await _tick(hass, freezer)
    message = next(r.getMessage() for r in caplog.records if "no longer valid" in r.getMessage())
    assert "silent SSO failed" in message
    assert "Last successful update: 0h 31m ago" in message
    assert "Login data pasted: 1h 02m ago" in message
    assert setup_integration.runtime_data.last_auth_failure
    # why SSO failed: the conftest entry holds only the app session cookie
    assert "ended on the A-profiel login page" in message
    assert "SSO cookies available: none" in message


async def test_last_success_survives_restart(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    entry = setup_integration
    await _tick(hass, freezer)
    assert entry.data[CONF_LAST_SUCCESS]
    site.valid_sessions = {entry.data[CONF_COOKIES][SESSION]}
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    site.valid_sessions.clear()
    await _tick(hass, freezer)
    message = next(r.getMessage() for r in caplog.records if "no longer valid" in r.getMessage())
    assert "Last successful update: 0h 31m ago" in message


async def test_server_error_backoff_and_recovery(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    coordinator = setup_integration.runtime_data
    site.fail_with = 503
    await _tick(hass, freezer)
    assert coordinator.last_update_success is False
    assert coordinator.update_interval == timedelta(minutes=60)
    state = hass.states.get("sensor.afvalcontainer_antwerpen_jan_balance")
    assert state.state == "unavailable"

    # The site recovers within the 2 h session lifetime: the session is still valid.
    site.fail_with = None
    await _tick(hass, freezer, 61)
    assert coordinator.last_update_success is True, coordinator.last_exception
    assert coordinator.update_interval == timedelta(minutes=30)
    assert not _reauth_flows(hass)


async def test_server_error_backoff_is_capped(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    coordinator = setup_integration.runtime_data
    site.fail_with = 500
    intervals = []
    for minutes in (31, 61, 91, 91):
        await _tick(hass, freezer, minutes)
        intervals.append(coordinator.update_interval)
    assert intervals == [timedelta(minutes=m) for m in (60, 90, 90, 90)]
    assert not _reauth_flows(hass)  # server errors never trigger reauth


async def test_unload_and_remove(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    entry = setup_integration
    key = f"{DOMAIN}.{entry.entry_id}.seen"
    await hass.async_block_till_done()
    assert key in hass_storage
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


# --------------------------------------------------------------------------- #
# Events
# --------------------------------------------------------------------------- #
NEW_EMPTYING = {
    "id": "emptying-228590000",
    "date": "19/11/2026",
    "date_sort_value": "2026-11-19",
    "service": "Lediging",
    "location": "Voorbeeldstraat 1, 2000 Antwerpen",
    "weight": "9,1 kg",
    "amount": "1,77 euro",
    "containerNumber": "0040000000000002",
    "orderId": "-",
}
NEW_TOPUP = {
    "id": "110599999",
    "date": "19/11/2026",
    "date_sort_value": "2026-11-19",
    "service": "Provisie",
    "location": "-",
    "weight": "-",
    "amount": "25,00 euro",
    "containerNumber": "-",
    "orderId": "ASTD0000001",
}


def _add_rows(site: FakeSite, *rows: dict[str, Any]) -> None:
    props = site.balance_page["props"]
    site.balance_page = {
        **site.balance_page,
        "props": {**props, "historyRows": [*rows, *props["historyRows"]]},
    }


async def test_events_fire_once_and_not_for_backlog(
    hass: HomeAssistant,
    site: FakeSite,
    mock_site: None,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    emptyings = async_capture_events(hass, EVENT_NEW_EMPTYING)
    topups = async_capture_events(hass, EVENT_NEW_TOPUP)
    freezer.move_to(FROZEN_NOW)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert emptyings == []  # backlog is not announced on first setup
    assert topups == []

    _add_rows(site, NEW_EMPTYING, NEW_TOPUP)
    await _tick(hass, freezer)
    assert len(emptyings) == 1
    assert len(topups) == 1
    data = emptyings[0].data
    [device] = dr.async_entries_for_config_entry(dr.async_get(hass), config_entry.entry_id)
    assert data["device_id"] == device.id
    assert data["id"] == "emptying-228590000"
    assert data["date"] == "2026-11-19"
    assert data["weight_kg"] == 9.1
    assert data["cost_eur"] == 1.77
    assert data["container"] == "0040000000000002"
    assert data["service"] == "emptying"
    assert topups[0].data["amount_eur"] == 25.0

    await _tick(hass, freezer)
    assert len(emptyings) == 1  # not re-fired on the next poll

    # A restart must not re-fire either (seen IDs are persisted) ...
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert len(emptyings) == 1

    # ... but rows that appeared while HA was down are announced after restart.
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    _add_rows(site, {**NEW_EMPTYING, "id": "emptying-228590001"})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert len(emptyings) == 2


@pytest.mark.usefixtures("setup_integration")
async def test_refresh_button(hass: HomeAssistant, site: FakeSite) -> None:
    before = len(site.requests)
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.afvalcontainer_antwerpen_jan_refresh"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert len(site.requests) > before


def _state(hass: HomeAssistant, suffix: str) -> str:
    return next(s.state for s in hass.states.async_all("sensor") if s.entity_id.endswith(suffix))


async def test_offline_keeps_last_data(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    coordinator = setup_integration.runtime_data
    balance = _state(hass, "_balance")
    site.valid_sessions.clear()
    await _tick(hass, freezer)
    assert setup_integration.state is ConfigEntryState.LOADED
    assert coordinator.offline
    assert coordinator.update_interval == OFFLINE_SCAN_INTERVAL
    assert len(_reauth_flows(hass)) == 1
    assert _state(hass, "_balance") == balance
    assert _state(hass, "_estimated_balance") not in ("unavailable", "unknown")
    # a later poll does not start a second reauth flow
    await _tick(hass, freezer, minutes=6 * 60 + 1)
    assert len(_reauth_flows(hass)) == 1


async def test_offline_after_restart_uses_cached_data(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
) -> None:
    site.valid_sessions.clear()
    assert await hass.config_entries.async_reload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert setup_integration.state is ConfigEntryState.LOADED
    assert setup_integration.runtime_data.offline
    assert len(_reauth_flows(hass)) == 1


async def _setup_with_sso(hass: HomeAssistant, site: FakeSite, freezer: FrozenDateTimeFactory):
    freezer.move_to(FROZEN_NOW)
    site.valid_sso.add("kc")
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="sso",
        data={CONF_COOKIES: {SESSION: site.new_session(), "KEYCLOAK_IDENTITY": "kc"}},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _sso_requests(site: FakeSite) -> int:
    return sum(path.endswith("/openid-connect/auth") for _, path, _ in site.requests)


@pytest.mark.usefixtures("mock_site")
async def test_keepalive_renews_session_through_sso(
    hass: HomeAssistant, site: FakeSite, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _setup_with_sso(hass, site, freezer)
    assert _sso_requests(site) == 0
    await _tick(hass, freezer, minutes=21)
    assert _sso_requests(site) == 1
    assert entry.runtime_data.last_keepalive is not None
    # the new app session from the SSO callback was stored
    assert entry.data[CONF_COOKIES][SESSION] in site.valid_sessions
    assert entry.data[CONF_COOKIES]["KEYCLOAK_IDENTITY"] == "kc"


@pytest.mark.usefixtures("mock_site")
async def test_keepalive_stops_when_sso_session_ends(
    hass: HomeAssistant,
    site: FakeSite,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    entry = await _setup_with_sso(hass, site, freezer)
    site.valid_sso.clear()
    await _tick(hass, freezer, minutes=21)
    assert entry.runtime_data.keepalive_stopped is None  # one refusal may be a hiccup
    await _tick(hass, freezer, minutes=21)
    assert "A-profiel login page" in (entry.runtime_data.keepalive_stopped or "")
    assert "SSO keepalive stops" in caplog.text
    # the app session still works, so polls keep succeeding and no reauth starts
    assert not _reauth_flows(hass)
    tried = _sso_requests(site)
    await _tick(hass, freezer, minutes=21)
    assert _sso_requests(site) == tried


@pytest.mark.usefixtures("mock_site")
async def test_keepalive_skipped_without_sso_cookies(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _tick(hass, freezer, minutes=21)
    assert _sso_requests(site) == 0


@pytest.mark.usefixtures("mock_site")
async def test_keepalive_recovers_after_one_refusal(
    hass: HomeAssistant, site: FakeSite, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _setup_with_sso(hass, site, freezer)
    site.valid_sso.clear()
    await _tick(hass, freezer, minutes=21)
    site.valid_sso.add("kc")
    await _tick(hass, freezer, minutes=21)
    assert entry.runtime_data.keepalive_stopped is None
    assert entry.runtime_data.last_keepalive is not None


async def test_offline_raises_and_clears_repair_issue(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    issues = ir.async_get(hass)
    issue_id = f"session_ended_{setup_integration.entry_id}"
    valid = set(site.valid_sessions)
    site.valid_sessions.clear()
    await _tick(hass, freezer)
    issue = issues.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders["limit"] == "2"  # no SSO cookies pasted
    site.valid_sessions |= valid | {setup_integration.data[CONF_COOKIES][SESSION]}
    await setup_integration.runtime_data.async_refresh()
    assert not setup_integration.runtime_data.offline
    assert issues.async_get_issue(DOMAIN, issue_id) is None


async def test_low_balance_uses_estimate_while_offline(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    coordinator = setup_integration.runtime_data
    site.valid_sessions.clear()
    await _tick(hass, freezer)
    assert coordinator.offline
    with patch.object(type(coordinator), "estimate") as estimate:
        estimate.return_value.value = -5.0
        assert coordinator.balance_now() == -5.0
        coordinator.async_update_listeners()
        state = next(
            s for s in hass.states.async_all("binary_sensor") if s.entity_id.endswith("low_balance")
        )
        assert state.state == "on"
        assert state.attributes["estimated"] is True


@pytest.mark.usefixtures("mock_site")
async def test_login_valid_until(
    hass: HomeAssistant, site: FakeSite, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _setup_with_sso(hass, site, freezer)
    coordinator = entry.runtime_data
    logged_in = coordinator.logged_in_at()
    if logged_in is None:  # entries made in tests have no paste time
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, "logged_in_at": FROZEN_NOW}
        )
        logged_in = coordinator.logged_in_at()
    assert coordinator.login_valid_until() == logged_in + timedelta(hours=12)


async def test_repair_issue_cleared_after_reauth_reload(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    issue_id = f"session_ended_{setup_integration.entry_id}"
    site.valid_sessions.clear()
    await _tick(hass, freezer)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    # what the reauth flow does: new cookies, then a reload (new coordinator)
    hass.config_entries.async_update_entry(
        setup_integration,
        data={**setup_integration.data, CONF_COOKIES: {SESSION: site.new_session()}},
    )
    assert await hass.config_entries.async_reload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_only_identity_cookie_counts_for_renewal(
    hass: HomeAssistant, site: FakeSite, mock_site: None, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(FROZEN_NOW)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="dgp",
        data={
            CONF_COOKIES: {SESSION: site.new_session(), "dgp.auth.ssokey": "k"},
            "logged_in_at": FROZEN_NOW,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert not coordinator.can_renew()
    assert coordinator.login_valid_until() == coordinator.logged_in_at() + timedelta(hours=2)


@pytest.mark.usefixtures("mock_site")
async def test_login_valid_until_after_keepalive_stops(
    hass: HomeAssistant, site: FakeSite, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _setup_with_sso(hass, site, freezer)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "logged_in_at": FROZEN_NOW})
    coordinator = entry.runtime_data
    await _tick(hass, freezer, minutes=21)  # one good keepalive
    renewed = coordinator.last_keepalive
    assert renewed is not None
    site.valid_sso.clear()
    await _tick(hass, freezer, minutes=21)
    await _tick(hass, freezer, minutes=21)
    assert coordinator.keepalive_stopped
    assert coordinator.login_valid_until() == renewed + timedelta(hours=2)


@pytest.mark.usefixtures("mock_site")
async def test_keepalive_resumes_when_a_poll_relogs_in(
    hass: HomeAssistant, site: FakeSite, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _setup_with_sso(hass, site, freezer)
    coordinator = entry.runtime_data
    coordinator.keepalive_stopped = "hiccup"
    site.valid_sessions.clear()  # the next poll needs a silent SSO, which works
    await coordinator.async_refresh()
    assert not coordinator.offline
    assert coordinator.keepalive_stopped is None
