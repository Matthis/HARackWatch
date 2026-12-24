"""RackWatch: a server rack for Home Assistant."""

from pathlib import Path
from typing import Any

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import CONF_HIDDEN, CONF_POSITION, DOMAIN, SIGNAL_CHANGED, TYPE_SERVER
from .coordinator import RackConfigEntry, RackCoordinator, async_forget
from .entity import targets, unique_ids
from .websocket import async_register_commands

PLATFORMS = [Platform.BINARY_SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_URL = f"/{DOMAIN}/rackwatch-card.js"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the card and register the commands it uses."""
    card = Path(__file__).parent / "frontend" / "rackwatch-card.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card), False)]
    )
    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")
    async_register_commands(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: RackConfigEntry) -> bool:
    """Turn firewalls, which had their own type up to 0.1.0, into servers."""
    if entry.version == 1 and entry.minor_version < 2:
        for old in list(entry.subentries.values()):
            if old.subentry_type != "firewall":
                continue
            # The type of a subentry cannot be changed, so replace it
            hass.config_entries.async_remove_subentry(entry, old.subentry_id)
            hass.config_entries.async_add_subentry(
                entry,
                ConfigSubentry(
                    data=old.data,
                    subentry_id=old.subentry_id,
                    subentry_type=TYPE_SERVER,
                    title=old.title,
                    unique_id=old.unique_id,
                ),
            )
        hass.config_entries.async_update_entry(entry, minor_version=2)
    return True


def _relevant(entry: RackConfigEntry) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return everything that needs a reload when it changes."""
    return dict(entry.options), {
        s.subentry_id: (
            s.title,
            {k: v for k, v in s.data.items() if k not in (CONF_POSITION, CONF_HIDDEN)},
        )
        for s in entry.subentries.values()
    }


async def async_setup_entry(hass: HomeAssistant, entry: RackConfigEntry) -> bool:
    """Set up a rack."""
    before = _relevant(entry)

    async def changed(hass: HomeAssistant, entry: RackConfigEntry) -> None:
        # Moving or hiding a device must not restart the pings
        if _relevant(entry) != before:
            hass.config_entries.async_schedule_reload(entry.entry_id)
        async_dispatcher_send(hass, SIGNAL_CHANGED)

    entry.async_on_unload(entry.add_update_listener(changed))

    coordinator = RackCoordinator(hass, entry)
    await coordinator.async_restore()
    entry.runtime_data = coordinator
    entry.async_on_unload(
        hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, coordinator.async_save)
    )

    # Drop entities of virtual machines and hosts that were removed
    registry = er.async_get(hass)
    current = unique_ids(entry)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id not in current:
            registry.async_remove(entity.entity_id)
    # A device without a host has no entities, so it needs no entry either
    devices = dr.async_get(hass)
    pinged = {(DOMAIN, s.subentry_id) for s in entry.subentries.values() if targets(s)}
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if not device.identifiers & pinged:
            devices.async_update_device(
                device.id, remove_config_entry_id=entry.entry_id
            )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    @callback
    def notify() -> None:
        async_dispatcher_send(hass, SIGNAL_CHANGED)

    entry.async_on_unload(coordinator.async_add_listener(notify))
    entry.async_on_unload(entry.async_on_state_change(notify))

    # Hosts that are down take seconds to time out, so do not wait for them
    entry.async_create_background_task(
        hass, coordinator.async_refresh(), f"{DOMAIN} first ping"
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RackConfigEntry) -> bool:
    """Unload a rack."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: RackConfigEntry) -> None:
    """Forget the ping history of a removed rack and tell the cards."""
    await async_forget(hass, entry.entry_id)
    async_dispatcher_send(hass, SIGNAL_CHANGED)
