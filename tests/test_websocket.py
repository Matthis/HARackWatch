"""Commands of the card."""

from .conftest import device


async def test_card(hass, rack, hass_ws_client, hass_client):
    ws = await hass_ws_client(hass)
    pve = device(rack, "pve").subentry_id
    before = rack.runtime_data

    await ws.send_json({"id": 1, "type": "rackwatch/subscribe", "entry_id": None})
    assert (await ws.receive_json())["success"]
    shown = (await ws.receive_json())["event"]
    assert shown["units"] == 12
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
    reply, _ = await call(3, "update", position=1, hidden=True)
    assert reply["success"]
    await hass.async_block_till_done()
    assert device(rack, "pve").data["position"] == 1
    assert device(rack, "pve").data["hidden"] is True
    assert rack.runtime_data is before, "moving must not reload"

    reply, _ = await call(4, "delete")
    assert reply["success"]
    await hass.async_block_till_done()
    assert len(rack.subentries) == 1
    assert hass.states.get("binary_sensor.pve_connectivity") is None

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
