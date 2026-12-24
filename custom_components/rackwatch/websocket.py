"""Commands used by the dashboard card."""

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import (
    CONF_GUESTS,
    CONF_HEIGHT,
    CONF_HIDDEN,
    CONF_POSITION,
    CONF_UNITS,
    DOMAIN,
    ENTITY_KEYS,
    LOOK_KEYS,
    RACK_ENTITY_KEYS,
    SIGNAL_CHANGED,
)
from .coordinator import PingState, RackConfigEntry
from .guests import parse_guests
from .layout import fits, others


def _whole(value: Any) -> int:
    """Accept whole numbers only; true and false are numbers to Python."""
    if type(value) is not int:
        raise vol.Invalid("expected a whole number")
    return value


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register all commands."""
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_update_device)
    websocket_api.async_register_command(hass, ws_delete_device)


def _ping(pings: dict[str, PingState], host: str | None) -> dict[str, Any] | None:
    if not host:
        return None
    if (state := pings.get(host)) is None:
        return {"status": "pending"}
    return {
        "host": host,
        "address": state.address,
        "status": state.status,
        "sent": state.sent,
        "received": state.received,
        "last_seen": state.last_seen.isoformat() if state.last_seen else None,
    }


def _rack(hass: HomeAssistant, entry_id: str | None) -> dict[str, Any] | None:
    """Return a rack as shown by the card; the first one without an id."""
    entry: RackConfigEntry | None = next(
        (
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if entry_id in (None, e.entry_id)
        ),
        None,
    )
    if entry is None:
        return None
    coordinator = (
        entry.runtime_data if entry.state is ConfigEntryState.LOADED else None
    )
    # After a failed round the old results say nothing about now
    failed = coordinator is not None and not coordinator.last_update_success
    pings = coordinator.data if coordinator and not failed else {}
    return {
        "entry_id": entry.entry_id,
        "name": entry.title,
        "units": entry.options[CONF_UNITS],
        "error": failed,
        "entities": {
            k: entry.options[k] for k in RACK_ENTITY_KEYS if entry.options.get(k)
        },
        "devices": [
            {
                "id": s.subentry_id,
                "type": s.subentry_type,
                "name": s.title,
                "position": s.data[CONF_POSITION],
                "height": s.data[CONF_HEIGHT],
                "hidden": s.data[CONF_HIDDEN],
                **{k: s.data[k] for k in LOOK_KEYS if k in s.data},
                "ping": _ping(pings, s.data.get(CONF_HOST)),
                "guests": [
                    {"name": g["name"], "ping": _ping(pings, g["host"])}
                    for g in parse_guests(s.data.get(CONF_GUESTS, []))
                ],
                "entities": {k: s.data[k] for k in ENTITY_KEYS if s.data.get(k)},
            }
            for s in entry.subentries.values()
        ],
    }


@websocket_api.websocket_command(
    {
        vol.Required("type"): "rackwatch/subscribe",
        vol.Optional("entry_id"): vol.Any(str, None),
    }
)
@callback
def ws_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send the rack now and after every change."""

    @callback
    def send() -> None:
        connection.send_event(msg["id"], _rack(hass, msg.get("entry_id")))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_CHANGED, send
    )
    connection.send_result(msg["id"])
    send()


def _find(
    hass: HomeAssistant, msg: dict[str, Any]
) -> tuple[RackConfigEntry, ConfigSubentry] | None:
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        return None
    subentry = entry.subentries.get(msg["device_id"])
    return (entry, subentry) if subentry else None


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "rackwatch/device/update",
        vol.Required("entry_id"): str,
        vol.Required("device_id"): str,
        vol.Optional(CONF_POSITION): _whole,
        vol.Optional(CONF_HIDDEN): bool,
    }
)
@callback
def ws_update_device(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Move, hide or show a device."""
    if (found := _find(hass, msg)) is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown device")
        return
    entry, subentry = found
    data = dict(subentry.data)
    data.update({k: msg[k] for k in (CONF_POSITION, CONF_HIDDEN) if k in msg})
    if not fits(
        entry.options[CONF_UNITS],
        others(entry, subentry.subentry_id),
        data[CONF_POSITION],
        data[CONF_HEIGHT],
    ):
        connection.send_error(msg["id"], "position_occupied", "Position is not free")
        return
    hass.config_entries.async_update_subentry(entry, subentry, data=data)
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "rackwatch/device/delete",
        vol.Required("entry_id"): str,
        vol.Required("device_id"): str,
    }
)
@callback
def ws_delete_device(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a device."""
    if (found := _find(hass, msg)) is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown device")
        return
    hass.config_entries.async_remove_subentry(found[0], found[1].subentry_id)
    connection.send_result(msg["id"])
