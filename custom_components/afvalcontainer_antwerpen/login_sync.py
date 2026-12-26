"""Receive fresh login cookies from the companion browser extension.

The extension (``browser-extension/`` in the repository) posts the site and
A-profiel cookies here right after you log in on afvalcontainer.antwerpen.be,
so a new login no longer means copying cookies by hand. The webhook id is the
secret; the cookies are checked against the site and must belong to the same
account before they replace the stored login.
"""

from __future__ import annotations

from http import HTTPStatus
import json
from typing import Any

from aiohttp import web
from homeassistant.components import webhook
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.network import NoURLAvailableError
from homeassistant.util import dt as dt_util

from .api import AfvalcontainerError, InvalidLoginDataError, NotLoggedInError
from .const import CONF_COOKIES, CONF_INERTIA_VERSION, CONF_LOGGED_IN_AT, DOMAIN, LOGGER
from .coordinator import AfvalcontainerConfigEntry


@callback
def async_setup_login_sync(hass: HomeAssistant, entry: AfvalcontainerConfigEntry) -> None:
    """Register the webhook of this entry (creating its id on first use)."""
    webhook_id = entry.data.get(CONF_WEBHOOK_ID)
    if not webhook_id:
        webhook_id = webhook.async_generate_id()
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_WEBHOOK_ID: webhook_id}
        )
    webhook.async_register(
        hass,
        DOMAIN,
        f"{entry.title} login sync",
        webhook_id,
        _async_handle,
        allowed_methods=["POST"],
        local_only=False,  # the browser may reach HA through Nabu Casa
    )
    entry.async_on_unload(lambda: webhook.async_unregister(hass, webhook_id))


def webhook_url(hass: HomeAssistant, entry: AfvalcontainerConfigEntry) -> str:
    """URL to paste in the browser extension."""
    webhook_id = entry.data.get(CONF_WEBHOOK_ID, "")
    try:
        return webhook.async_generate_url(hass, webhook_id)
    except NoURLAvailableError:
        return webhook.async_generate_path(webhook_id)


def _reply(status: HTTPStatus, **body: Any) -> web.Response:
    return web.json_response({"ok": status == HTTPStatus.OK, **body}, status=status)


async def _async_handle(hass: HomeAssistant, webhook_id: str, request: web.Request) -> web.Response:
    """Validate the posted cookies and replace the stored login."""
    # Imported here: config_flow imports this package's __init__.
    from .config_flow import async_validate_login_data  # noqa: PLC0415

    entry = next(
        (
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.data.get(CONF_WEBHOOK_ID) == webhook_id
        ),
        None,
    )
    if entry is None:
        return _reply(HTTPStatus.NOT_FOUND, error="unknown")
    try:
        body = await request.json()
    except ValueError:
        return _reply(HTTPStatus.BAD_REQUEST, error="invalid_json")
    cookies = body.get("cookies") if isinstance(body, dict) else None
    if not isinstance(cookies, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in cookies.items()
    ):
        return _reply(HTTPStatus.BAD_REQUEST, error="no_cookies")

    coordinator = getattr(entry, "runtime_data", None)
    stored = entry.data.get(CONF_COOKIES, {})
    if (
        not body.get("force")
        and coordinator is not None
        and not coordinator.offline
        and cookies.get("KEYCLOAK_IDENTITY")
        and cookies.get("KEYCLOAK_IDENTITY") == stored.get("KEYCLOAK_IDENTITY")
    ):
        return _reply(HTTPStatus.OK, changed=False)  # same login, already working

    text = json.dumps([{"name": name, "value": value} for name, value in cookies.items()])
    try:
        login = await async_validate_login_data(hass, text)
    except InvalidLoginDataError:
        return _reply(HTTPStatus.BAD_REQUEST, error="no_session_cookie")
    except NotLoggedInError:
        return _reply(HTTPStatus.UNAUTHORIZED, error="not_logged_in")
    except AfvalcontainerError as err:
        LOGGER.debug("Login sync could not check the cookies: %s", err)
        return _reply(HTTPStatus.BAD_GATEWAY, error="cannot_connect")
    if entry.unique_id is not None and login.data.account.account_id != entry.unique_id:
        return _reply(HTTPStatus.CONFLICT, error="wrong_account")

    hass.config_entries.async_update_entry(
        entry,
        data={
            **entry.data,
            CONF_COOKIES: login.cookies,
            CONF_INERTIA_VERSION: login.inertia_version,
            CONF_LOGGED_IN_AT: dt_util.utcnow().isoformat(),
        },
    )
    hass.config_entries.async_schedule_reload(entry.entry_id)
    LOGGER.info("New login data received from the browser extension")
    return _reply(HTTPStatus.OK, changed=True)
