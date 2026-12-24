"""Reachability of rack devices and virtual machines."""

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, STATUS_OFFLINE
from .coordinator import PingState, RackConfigEntry, RackCoordinator
from .entity import Target, targets


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RackConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one entity per pinged host."""
    for subentry in entry.subentries.values():
        async_add_entities(
            [
                ReachableSensor(entry.runtime_data, subentry, target)
                for target in targets(subentry)
            ],
            config_subentry_id=subentry.subentry_id,
        )


class ReachableSensor(CoordinatorEntity[RackCoordinator], BinarySensorEntity):
    """On until the host counts as offline; the status attribute has the details."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    # These change with every ping and would fill the database
    _unrecorded_attributes = frozenset(
        {"packets_sent", "packets_received", "round_trip_time_ms", "last_seen"}
    )

    def __init__(
        self, coordinator: RackCoordinator, subentry: ConfigSubentry, target: Target
    ) -> None:
        """Set up the entity."""
        super().__init__(coordinator)
        self._host = target.host
        self._attr_unique_id = target.unique_id
        if target.guest:
            self._attr_name = target.guest
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, subentry.subentry_id)}, name=subentry.title
        )

    @property
    def _state(self) -> PingState:
        return self.coordinator.data[self._host]

    @property
    def available(self) -> bool:
        """Return whether the host was checked yet."""
        return super().available and self._host in self.coordinator.data

    @property
    def is_on(self) -> bool:
        """Return whether the host is reachable."""
        return self._state.status != STATUS_OFFLINE

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the ping details."""
        state = self._state
        return {
            "status": state.status,
            "packets_sent": state.sent,
            "packets_received": state.received,
            "round_trip_time_ms": state.rtt,
            "last_seen": state.last_seen,
            "ip_address": state.address,
        }
