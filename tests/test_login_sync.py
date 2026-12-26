"""Tests for the login-sync webhook (used by the browser extension)."""

from __future__ import annotations

from typing import Any

from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.afvalcontainer_antwerpen.const import CONF_COOKIES
from tests.fake_site import SESSION, FakeSite


async def _post(
    hass_client_no_auth: ClientSessionGenerator, entry: MockConfigEntry, body: Any
) -> tuple[int, dict[str, Any]]:
    client = await hass_client_no_auth()
    response = await client.post(f"/api/webhook/{entry.data[CONF_WEBHOOK_ID]}", json=body)
    return response.status, await response.json()


async def test_new_login_replaces_the_stored_one(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    fresh = site.new_session()
    status, body = await _post(
        hass_client_no_auth, setup_integration, {"cookies": {SESSION: fresh, "other": "x"}}
    )
    assert (status, body) == (200, {"ok": True, "changed": True})
    await hass.async_block_till_done()
    stored = setup_integration.data[CONF_COOKIES]
    assert "other" not in stored
    assert stored[SESSION] in site.valid_sessions


async def test_rejects_bad_requests(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    before = dict(setup_integration.data[CONF_COOKIES])
    assert (await _post(hass_client_no_auth, setup_integration, ["x"]))[0] == 400
    assert (await _post(hass_client_no_auth, setup_integration, {"cookies": {"a": "b"}}))[1] == {
        "ok": False,
        "error": "no_session_cookie",
    }
    status, body = await _post(
        hass_client_no_auth, setup_integration, {"cookies": {SESSION: "expired"}}
    )
    assert (status, body["error"]) == (401, "not_logged_in")
    hass.config_entries.async_update_entry(setup_integration, unique_id="someone-else")
    status, body = await _post(
        hass_client_no_auth, setup_integration, {"cookies": {SESSION: site.new_session()}}
    )
    assert (status, body["error"]) == (409, "wrong_account")
    assert setup_integration.data[CONF_COOKIES] == before


async def test_same_login_is_a_no_op(
    hass: HomeAssistant,
    site: FakeSite,
    setup_integration: MockConfigEntry,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    hass.config_entries.async_update_entry(
        setup_integration,
        data={
            **setup_integration.data,
            CONF_COOKIES: {**setup_integration.data[CONF_COOKIES], "KEYCLOAK_IDENTITY": "kc"},
        },
    )
    requests = len(site.requests)
    status, body = await _post(
        hass_client_no_auth,
        setup_integration,
        {"cookies": {SESSION: "whatever", "KEYCLOAK_IDENTITY": "kc"}},
    )
    assert (status, body) == (200, {"ok": True, "changed": False})
    assert len(site.requests) == requests  # nothing was checked against the site
