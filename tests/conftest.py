"""Shared fixtures."""

from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rackwatch.const import DEFAULTS, DOMAIN


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    """Load integrations from this repository."""


@pytest.fixture(autouse=True)
def answers():
    """Fake the network: answers per host, 3 unless set."""
    values: dict[str, int] = {}

    async def ping(host, count):
        received = values.get(host, 3)
        return received, 1.0 if received else None, "10.0.0.1"

    with patch("custom_components.rackwatch.coordinator._ping", ping):
        yield values


def sub(kind, name, position, height=1, **data):
    """Return a device."""
    return {
        "subentry_type": kind,
        "title": name,
        "unique_id": None,
        "data": {
            "host": f"{name}.lan",
            "position": position,
            "height": height,
            "hidden": False,
            **data,
        },
    }


def new_rack(hass):
    """Return a rack that is not loaded yet."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Rack",
        minor_version=2,
        options=dict(DEFAULTS),
        subentries_data=[
            sub("switch", "sw", 12),
            sub("server", "pve", 7, 2, guests=["web", "db = 10.0.0.5"]),
        ],
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def rack(hass):
    """Return a loaded rack."""
    entry = new_rack(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


def device(entry, name):
    """Return a device by name."""
    return next(s for s in entry.subentries.values() if s.title == name)
