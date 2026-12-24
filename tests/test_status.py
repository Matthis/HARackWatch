"""Status rules and entities."""

from datetime import timedelta
from unittest.mock import patch

from icmplib import NameLookupError
import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.rackwatch.const import DOMAIN
from custom_components.rackwatch.coordinator import _ping as real_ping, rate

from .conftest import new_rack


@pytest.mark.parametrize(
    ("sent", "received", "minutes", "status"),
    [
        (3, 3, 0, "online"),
        (3, 2, 0, "online"),
        (3, 1, 0, "degraded"),
        (3, 0, 0, "degraded"),
        (3, 0, 4, "degraded"),
        (3, 0, 5, "offline"),
        (1, 0, 0, "degraded"),
    ],
)
def test_rate(sent, received, minutes, status):
    limit = timedelta(minutes=5)
    assert rate(sent, received, 1, timedelta(minutes=minutes), limit) == status


async def test_orange_then_red_then_green(hass, rack, answers, freezer):
    async def tick():
        freezer.tick(timedelta(seconds=61))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        state = hass.states.get("binary_sensor.pve_connectivity")
        return state.state, state.attributes["status"]

    answers["pve.lan"] = 0
    seen = [await tick() for _ in range(5)]
    assert seen == [("on", "degraded")] * 4 + [("off", "offline")]
    assert hass.states.get("binary_sensor.pve_web").state == "on"
    answers["pve.lan"] = 3
    assert await tick() == ("on", "online")


async def test_unknown_hostname():
    with patch(
        "custom_components.rackwatch.coordinator.async_resolve",
        side_effect=NameLookupError("nope.lan"),
    ):
        assert await real_ping("nope.lan", 3) == (0, None, None)


async def _tick(hass, freezer, seconds=61):
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_offline_survives_restart(hass, rack, answers, freezer, hass_storage):
    answers["pve.lan"] = 0
    for _ in range(5):
        await _tick(hass, freezer)
    assert hass.states.get("binary_sensor.pve_connectivity").state == "off"
    assert "pve.lan" in hass_storage[f"{DOMAIN}.{rack.entry_id}"]["data"]

    # A restart loses everything that was only in memory
    assert await hass.config_entries.async_unload(rack.entry_id)
    hass.data.pop(DOMAIN)
    assert await hass.config_entries.async_setup(rack.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("binary_sensor.pve_connectivity").state == "off"
    assert hass.states.get("binary_sensor.sw_connectivity").state == "on"

    # The storage of the tests does not drop a pending write when a file is removed
    await _tick(hass, freezer, 11)
    await hass.config_entries.async_remove(rack.entry_id)
    await _tick(hass, freezer)
    assert f"{DOMAIN}.{rack.entry_id}" not in hass_storage
    assert rack.entry_id not in hass.data[DOMAIN]


async def test_last_answer_survives_restart(hass, rack, answers, freezer):
    await _tick(hass, freezer)
    seen = hass.states.get("binary_sensor.pve_connectivity").attributes["last_seen"]
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await _tick(hass, freezer, 11)

    assert await hass.config_entries.async_unload(rack.entry_id)
    hass.data.pop(DOMAIN)
    answers["pve.lan"] = 0
    freezer.tick(timedelta(hours=1))
    assert await hass.config_entries.async_setup(rack.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    state = hass.states.get("binary_sensor.pve_connectivity")
    assert state.attributes["last_seen"] == seen
    # The network may come up after Home Assistant, so the silence starts now
    assert state.attributes["status"] == "degraded"


async def test_old_and_damaged_file(hass, answers, freezer, hass_storage):
    entry = new_rack(hass)
    silent = dt_util.utcnow() - timedelta(minutes=10)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {
            "pve.lan": [silent.isoformat(), True],
            "sw.lan": "oops",
            "web": [1, 2, 3],
            "10.0.0.5": {"since": "2026-13-45T00:00:00+00:00", "seen": 7},
        },
    }
    answers.update({"pve.lan": 0, "web": 0, "10.0.0.5": 0})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    state = hass.states.get("binary_sensor.pve_connectivity")
    assert (state.state, state.attributes["last_seen"]) == ("off", silent)
    assert hass.states.get("binary_sensor.sw_connectivity").state == "on"
    for guest in ("web", "db"):
        state = hass.states.get(f"binary_sensor.pve_{guest}")
        assert (state.attributes["status"], state.attributes["last_seen"]) == (
            "degraded",
            None,
        )


async def test_ping_not_allowed(hass, rack, freezer, hass_ws_client):
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "rackwatch/subscribe"})
    await ws.receive_json()
    assert (await ws.receive_json())["event"]["error"] is False

    with patch(
        "custom_components.rackwatch.coordinator._ping",
        side_effect=UpdateFailed("no"),
    ):
        await _tick(hass, freezer)
    shown = (await ws.receive_json())["event"]
    assert shown["error"] is True
    assert shown["devices"][0]["ping"] == {"status": "pending"}
    assert hass.states.get("binary_sensor.sw_connectivity").state == "unavailable"
