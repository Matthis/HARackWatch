"""Adding and changing racks and devices."""

import asyncio
from types import MappingProxyType
from unittest.mock import patch

from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.rackwatch.const import DEFAULTS, DOMAIN

from .conftest import device, sub


async def test_add_rack(hass):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    bad = {"name": "R", **DEFAULTS, "tolerated": 3}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], bad)
    assert result["errors"] == {"tolerated": "tolerated_too_high"}
    good = {"name": "R", **DEFAULTS, "units": 42}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], good)
    assert result["type"] == "create_entry"
    assert result["options"]["units"] == 42


async def test_shrink_below_devices(hass, rack):
    flow = await hass.config_entries.options.async_init(rack.entry_id)
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], {**DEFAULTS, "units": 8}
    )
    assert result["errors"] == {"units": "units_occupied"}


async def test_add_device(hass, rack):
    flows = hass.config_entries.subentries
    flow = await flows.async_init((rack.entry_id, "ups"), context={"source": "user"})
    values = {
        "name": "usv",
        "height": 2,
        "position": 7,
        "power_entity": "sensor.usv_power",
    }
    result = await flows.async_configure(flow["flow_id"], values)
    assert result["errors"] == {"position": "position_occupied"}
    result = await flows.async_configure(flow["flow_id"], {**values, "position": 1})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert device(rack, "usv").data["position"] == 1
    assert device(rack, "usv").data["power_entity"] == "sensor.usv_power"


async def test_edit_removes_old_guests(hass, rack):
    pve = device(rack, "pve")
    flows = hass.config_entries.subentries
    flow = await flows.async_init(
        (rack.entry_id, "server"),
        context={"source": "reconfigure", "subentry_id": pve.subentry_id},
    )
    values = {"name": "pve", "host": "pve.lan", "height": 2, "position": 7}
    result = await flows.async_configure(
        flow["flow_id"], {**values, "guests": ["a", "a=1.1.1.1"]}
    )
    assert result["errors"] == {"guests": "guests_invalid"}
    result = await flows.async_configure(flow["flow_id"], {**values, "guests": ["web"]})
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    names = {
        e.entity_id
        for e in er.async_entries_for_config_entry(registry, rack.entry_id)
    }
    assert names == {
        "binary_sensor.sw_connectivity",
        "binary_sensor.pve_connectivity",
        "binary_sensor.pve_web",
    }


async def test_device_without_host_leaves_no_trace(hass, rack):
    sw = device(rack, "sw")
    flows = hass.config_entries.subentries
    flow = await flows.async_init(
        (rack.entry_id, "switch"),
        context={"source": "reconfigure", "subentry_id": sw.subentry_id},
    )
    values = {"name": "sw", "height": 1, "position": 12}
    result = await flows.async_configure(flow["flow_id"], values)
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("binary_sensor.sw_connectivity") is None
    registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(registry, rack.entry_id)
    assert [d.name for d in devices] == ["pve"]


async def test_status_survives_adding_a_device(hass, rack):
    go = asyncio.Event()

    async def slow(host, count):
        await go.wait()
        return count, 1.0, host

    with patch("custom_components.rackwatch.coordinator._ping", slow):
        new = sub("server", "late", 1)
        new["data"] = MappingProxyType(new["data"])
        hass.config_entries.async_add_subentry(rack, ConfigSubentry(**new))
        await hass.async_block_till_done()
        assert hass.states.get("binary_sensor.pve_connectivity").state == "on"
        assert hass.states.get("binary_sensor.late_connectivity").state == "unavailable"
        go.set()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("binary_sensor.late_connectivity").state == "on"


async def _add(hass, rack, kind, **values):
    flows = hass.config_entries.subentries
    flow = await flows.async_init((rack.entry_id, kind), context={"source": "user"})
    result = await flows.async_configure(flow["flow_id"], {"height": 1, **values})
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def test_nas_network_shelf_and_panel(hass, rack, answers, hass_ws_client):
    answers["10.0.0.7"] = 0
    for kind, values in {
        "nas": {
            "name": "nas",
            "host": "nas.lan",
            "position": 1,
            "bays": 6,
            "hdd_entity": "sensor.hdd",
            "guests": ["plex"],
        },
        "network": {"name": "dsl", "position": 2, "symbol": "modem"},
        "shelf": {"name": "tray", "position": 3, "guests": ["pi", "ap = 10.0.0.7"]},
        "panel": {"name": "cover", "position": 4, "style": "blank"},
    }.items():
        assert (await _add(hass, rack, kind, **values))["type"] == "create_entry"

    # Only what has an address is pinged
    assert hass.states.get("binary_sensor.nas_plex").state == "on"
    assert hass.states.get("binary_sensor.tray_pi").state == "on"
    assert hass.states.get("binary_sensor.tray_ap").attributes["status"] == "degraded"
    assert hass.states.get("binary_sensor.dsl_connectivity") is None
    assert hass.states.get("binary_sensor.cover_connectivity") is None

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "rackwatch/subscribe"})
    await ws.receive_json()
    shown = {d["name"]: d for d in (await ws.receive_json())["event"]["devices"]}
    assert shown["nas"]["bays"] == 6
    assert shown["nas"]["entities"] == {"hdd_entity": "sensor.hdd"}
    assert shown["dsl"]["symbol"] == "modem"
    assert shown["cover"]["style"] == "blank"
    assert [g["ping"]["status"] for g in shown["tray"]["guests"]] == [
        "online",
        "degraded",
    ]


async def test_shelf_names_are_unique(hass, rack):
    result = await _add(
        hass, rack, "shelf", name="tray", position=3, guests=["pi", "pi = 10.0.0.7"]
    )
    assert result["errors"] == {"guests": "guests_invalid"}
