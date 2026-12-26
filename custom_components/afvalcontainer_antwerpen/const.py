"""Constants for the Afvalcontainer Antwerpen integration."""

from __future__ import annotations

from datetime import timedelta
import logging
import os
from typing import Final

from .api import BALANCE_URL, BASE_URL, SSO_REALM_URL, Endpoints

DOMAIN: Final = "afvalcontainer_antwerpen"
LOGGER = logging.getLogger(__package__)

MANUFACTURER: Final = "Stad Antwerpen"
CONFIGURATION_URL: Final = BALANCE_URL

# Config entry data
CONF_COOKIES: Final = "cookies"
CONF_INERTIA_VERSION: Final = "inertia_version"
CONF_LOGGED_IN_AT: Final = "logged_in_at"
CONF_LAST_SUCCESS: Final = "last_success"
# Config flow field
CONF_LOGIN_DATA: Final = "login_data"
# Options
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_LOW_BALANCE_THRESHOLD: Final = "low_balance_threshold"
CONF_ENABLE_CENSUS: Final = "enable_census"

# Polling interval in minutes.
DEFAULT_SCAN_INTERVAL: Final = 30
MIN_SCAN_INTERVAL: Final = 10
MAX_SCAN_INTERVAL: Final = 90
CONTAINERS_REFRESH_INTERVAL: Final = timedelta(hours=24)
# Silent SSO keepalive. The app session ends after ~2 h whatever we poll, but a
# silent SSO starts a new one for as long as the A-profiel (Keycloak) session
# lives. Keycloak also ends that session after an idle time that is not visible
# from outside (its default is 30 min), so touch it more often than that. The
# hard cap is KEYCLOAK_SESSION's Max-Age: 12 h after the login.
SSO_KEEPALIVE_INTERVAL: Final = timedelta(minutes=20)
# Offline mode: once the session is gone the last data stays visible (with an
# estimated balance); polling slows down until new login data is pasted.
OFFLINE_SCAN_INTERVAL: Final = timedelta(hours=6)
# Measured login lifetimes (docs/site-notes.md): the app ends a login after
# ~2 h; A-profiel's KEYCLOAK_SESSION has a 12 h Max-Age from the itsme/eID login.
APP_SESSION_MAX: Final = timedelta(hours=2)
SSO_SESSION_MAX: Final = timedelta(hours=12)
# Consecutive refused keepalives before giving up (one may be a hiccup).
KEEPALIVE_MAX_REFUSALS: Final = 2
# Without A-profiel's identity cookie a silent SSO cannot succeed.
RENEW_COOKIES: Final = ("KEYCLOAK_IDENTITY", "KEYCLOAK_IDENTITY_LEGACY")
DOCS_SESSION_URL: Final = (
    "https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen#when-the-session-ends"
)

EVENT_NEW_EMPTYING: Final = f"{DOMAIN}_new_emptying"
EVENT_NEW_TOPUP: Final = f"{DOMAIN}_new_topup"

TRIGGER_NEW_EMPTYING: Final = "new_emptying"
TRIGGER_NEW_TOPUP: Final = "new_topup"
TRIGGER_EVENTS: Final = {
    TRIGGER_NEW_EMPTYING: EVENT_NEW_EMPTYING,
    TRIGGER_NEW_TOPUP: EVENT_NEW_TOPUP,
}

# Anonymous install census (census.py). Off for entries made before it existed.
CENSUS_URL: Final = "https://analytics.timetracker.drytrix.com"

STORAGE_VERSION: Final = 1
HISTORY_ATTRIBUTE_ROWS: Final = 20

# Development only: point the integration at a fake site (see CONTRIBUTING.md).
ENV_BASE_URL: Final = "AFVALCONTAINER_ANTWERPEN_BASE_URL"
ENV_SSO_URL: Final = "AFVALCONTAINER_ANTWERPEN_SSO_URL"


def get_endpoints() -> Endpoints:
    """Return the site endpoints (overridable through env vars for development)."""
    return Endpoints(
        base_url=os.environ.get(ENV_BASE_URL, BASE_URL),
        sso_url=os.environ.get(ENV_SSO_URL, SSO_REALM_URL),
    )
