"""Which entities a rack has."""

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import CONF_HOST

from .const import CONF_GUESTS
from .guests import parse_guests


@dataclass(frozen=True)
class Target:
    """A host that is pinged. Guest is None for the device itself."""

    unique_id: str
    host: str
    guest: str | None = None


def targets(subentry: ConfigSubentry) -> list[Target]:
    """Return all pinged hosts of a device."""
    result = []
    if host := subentry.data.get(CONF_HOST):
        result.append(Target(subentry.subentry_id, host))
    result.extend(
        Target(f"{subentry.subentry_id}_vm_{g['name']}", g["host"], g["name"])
        for g in parse_guests(subentry.data.get(CONF_GUESTS, []))
    )
    return result


def unique_ids(entry: ConfigEntry) -> set[str]:
    """Return the unique ids of all entities of a rack."""
    return {t.unique_id for s in entry.subentries.values() for t in targets(s)}
