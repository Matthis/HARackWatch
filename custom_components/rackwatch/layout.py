"""Rack layout rules. Units are counted from the bottom, starting at 1."""

from collections.abc import Iterable, Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry

from .const import CONF_HEIGHT, CONF_POSITION


def top_unit(data: Mapping[str, Any]) -> int:
    """Return the highest unit a device occupies."""
    return data[CONF_POSITION] + data[CONF_HEIGHT] - 1


def others(entry: ConfigEntry, skip: str | None = None) -> list[Mapping[str, Any]]:
    """Return the data of all devices except one."""
    return [s.data for s in entry.subentries.values() if s.subentry_id != skip]


def fits(
    units: int, devices: Iterable[Mapping[str, Any]], position: int, height: int
) -> bool:
    """Return whether the given units exist and are free."""
    top = position + height - 1
    return (
        position >= 1
        and top <= units
        and all(top < d[CONF_POSITION] or position > top_unit(d) for d in devices)
    )


def highest_free(
    units: int, devices: list[Mapping[str, Any]], height: int = 1
) -> int | None:
    """Return the highest free position for a device."""
    for position in range(units - height + 1, 0, -1):
        if fits(units, devices, position, height):
            return position
    return None
