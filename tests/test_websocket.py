"""Commands of the card."""

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rackwatch.const import DEFAULTS, DOMAIN

from .conftest import device, sub


async def test_card(hass, rack, hass_ws_client, hass_client):
    ws = await hass_ws_client(hass)
    pve = device(rack, "pve").subentry_id
    before = rack.runtime_data

    await ws.send_json({"id": 1, "type": "rackwatch/subscribe", "entry_id": None})
    assert (await ws.receive_json())["success"]
    shown = (await ws.receive_json())["event"]
    assert shown["units"] == 12
    assert shown["entities"] == {}
    assert [g["ping"]["status"] for g in shown["devices"][1]["guests"]] == ["online"] * 2

    async def call(id_, action, **data):
        await ws.send_json(
            {
                "id": id_,
                "type": f"rackwatch/device/{action}",
                "entry_id": rack.entry_id,
                "device_id": pve,
                **data,
            }
        )
        event = None
        while (reply := await ws.receive_json())["type"] != "result":
            event = reply["event"]
        return reply, event

    reply, _ = await call(2, "update", position=11)
    assert reply["error"]["code"] == "position_occupied"
    reply, _ = await call(3, "update", position=True)
    assert reply["error"]["code"] == "invalid_format"
    assert device(rack, "pve").data["position"] == 7
    reply, _ = await call(4, "update", position=1, hidden=True)
    assert reply["success"]
    await hass.async_block_till_done()
    assert device(rack, "pve").data["position"] == 1
    assert device(rack, "pve").data["hidden"] is True
    assert rack.runtime_data is before, "moving must not reload"

    reply, _ = await call(5, "delete")
    assert reply["success"]
    await hass.async_block_till_done()
    assert len(rack.subentries) == 1
    assert hass.states.get("binary_sensor.pve_connectivity") is None

    # A card that shows a removed rack must hear about it
    await hass.config_entries.async_remove(rack.entry_id)
    while (await ws.receive_json(timeout=2))["event"] is not None:
        pass

    http = await hass_client()
    response = await http.get("/rackwatch/rackwatch-card.js")
    assert response.status == 200


async def test_only_admins_edit(hass, rack, hass_ws_client, hass_read_only_access_token):
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    await ws.send_json(
        {
            "id": 1,
            "type": "rackwatch/device/delete",
            "entry_id": rack.entry_id,
            "device_id": device(rack, "pve").subentry_id,
        }
    )
    assert (await ws.receive_json())["error"]["code"] == "unauthorized"


async def test_firewall_becomes_server(hass, hass_ws_client):
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=1,
        options={**DEFAULTS, "temperature_entity": "sensor.rack"},
        subentries_data=[sub("firewall", "fw", 3)],
    )
    entry.add_to_hass(hass)
    before = device(entry, "fw")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    after = device(entry, "fw")
    assert after.subentry_type == "server"
    assert (after.subentry_id, after.data) == (before.subentry_id, before.data)
    assert hass.states.get("binary_sensor.fw_connectivity").state == "on"

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "rackwatch/subscribe"})
    await ws.receive_json()
    shown = (await ws.receive_json())["event"]
    assert shown["entities"] == {"temperature_entity": "sensor.rack"}
