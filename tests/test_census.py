"""Install census tests: what is sent, and when nothing may be sent."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
import uuid

import aiohttp
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.afvalcontainer_antwerpen.census import DATA_CENSUS, _locale
from custom_components.afvalcontainer_antwerpen.const import (
    CENSUS_URL,
    CONF_ENABLE_CENSUS,
    CONF_LOW_BALANCE_THRESHOLD,
    CONF_SCAN_INTERVAL,
    DOMAIN,
)
from tests.conftest import EMAIL, FROZEN_NOW

URL = f"{CENSUS_URL}/v1/ping"


@pytest.fixture
def receiver(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """Fake census receiver."""
    aioclient_mock.post(URL, status=204)
    return aioclient_mock


@pytest.fixture
async def entry(
    hass: HomeAssistant,
    mock_site: None,
    receiver: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> MockConfigEntry:
    """Return a loaded entry that shares statistics."""
    freezer.move_to(FROZEN_NOW)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SCAN_INTERVAL: 30, CONF_ENABLE_CENSUS: True}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await settle(hass)
    return config_entry


async def settle(hass: HomeAssistant) -> None:
    """Also wait for the background census task."""
    await hass.async_block_till_done(wait_background_tasks=True)


async def restart(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Reload with a fresh census client, like a restart of Home Assistant."""
    if census := hass.data.pop(DATA_CENSUS, None):
        census._stop_timer()
    await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)


def sent(receiver: AiohttpClientMocker) -> list[dict[str, Any]]:
    return [call[2] for call in receiver.mock_calls if str(call[1]) == URL]


def events(receiver: AiohttpClientMocker) -> list[str]:
    return [payload["event"] for payload in sent(receiver)]


async def test_payload(
    hass: HomeAssistant, receiver: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    (payload,) = sent(receiver)
    assert set(payload) == {
        "schema_version",
        "app",
        "install_id",
        "event",
        "app_version",
        "install_method",
        "platform",
        "architecture",
        "release_channel",
        "locale",
        "dims",
    }
    assert payload["event"] == "first_seen"
    assert payload["app"] == DOMAIN
    assert uuid.UUID(payload["install_id"]).version == 4
    assert payload["dims"]["session"] == "active"
    assert payload["dims"]["container_count_bucket"] == str(len(entry.runtime_data.data.containers))
    # Nothing that identifies the account.
    text = json.dumps(payload)
    data = entry.runtime_data.data
    private = [EMAIL, "Jan", entry.unique_id, *entry.data["cookies"].values()]
    private += [str(number) for number in data.containers]
    assert not [value for value in private if value and value in text]


async def test_one_ping_a_day(
    hass: HomeAssistant,
    receiver: AiohttpClientMocker,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    for _ in range(3):
        await restart(hass, entry)
    assert events(receiver) == ["first_seen"]
    freezer.tick(timedelta(hours=21))
    await restart(hass, entry)
    assert events(receiver) == ["first_seen", "heartbeat"]
    assert len({payload["install_id"] for payload in sent(receiver)}) == 1


async def test_upgraded(
    hass: HomeAssistant, receiver: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    await hass.data[DATA_CENSUS]._async_save(version="0.0.1")
    await restart(hass, entry)
    await restart(hass, entry)
    assert events(receiver) == ["first_seen", "upgraded"]
    assert sent(receiver)[-1]["previous_version"] == "0.0.1"


async def test_goodbye_once_when_turned_off(
    hass: HomeAssistant, receiver: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    hass.config_entries.async_update_entry(entry, options={CONF_ENABLE_CENSUS: False})
    await restart(hass, entry)
    await restart(hass, entry)
    assert events(receiver) == ["first_seen", "goodbye"]
    hass.config_entries.async_update_entry(
        entry, options={CONF_ENABLE_CENSUS: True, CONF_LOW_BALANCE_THRESHOLD: 5}
    )
    await restart(hass, entry)
    assert events(receiver) == ["first_seen", "goodbye", "heartbeat"]
    assert "low_balance_threshold" in sent(receiver)[-1]["dims"]["features"]
    assert len({payload["install_id"] for payload in sent(receiver)}) == 1


async def test_goodbye_when_removed(
    hass: HomeAssistant, receiver: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    await hass.config_entries.async_remove(entry.entry_id)
    await settle(hass)
    assert events(receiver) == ["first_seen", "goodbye"]


async def test_existing_entry_sends_nothing(
    hass: HomeAssistant, receiver: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    await settle(hass)
    await hass.config_entries.async_remove(setup_integration.entry_id)
    await settle(hass)
    assert events(receiver) == []


async def test_unreachable_receiver_is_harmless_and_retried(
    hass: HomeAssistant, receiver: AiohttpClientMocker, entry: MockConfigEntry
) -> None:
    await hass.data[DATA_CENSUS]._async_save(first_seen=False)
    receiver.clear_requests()
    receiver.post(URL, exc=aiohttp.ClientError())
    await restart(hass, entry)
    assert entry.state.recoverable
    receiver.clear_requests()
    receiver.post(URL, status=204)
    await restart(hass, entry)
    assert events(receiver) == ["first_seen"]


@pytest.mark.parametrize(
    ("language", "expected"), [("nl", "nl"), ("en-GB", "en_GB"), (None, "unknown")]
)
def test_locale(language: str | None, expected: str) -> None:
    assert _locale(language) == expected
