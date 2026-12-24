"""Ping all hosts of a rack."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any

from icmplib import (
    ICMPLibError,
    NameLookupError,
    SocketPermissionError,
    async_ping,
    async_resolve,
)

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COUNT,
    CONF_GUESTS,
    CONF_INTERVAL,
    CONF_OFFLINE_MINUTES,
    CONF_TOLERATED,
    DOMAIN,
    STATUS_DEGRADED,
    STATUS_OFFLINE,
    STATUS_ONLINE,
)
from .guests import parse_guests

_LOGGER = logging.getLogger(__name__)
MAX_PARALLEL = 20
STORAGE_VERSION = 1
SAVE_DELAY = 10

type RackConfigEntry = ConfigEntry[RackCoordinator]


@dataclass
class RackCache:
    """What is known about the hosts of a rack. It outlives a reload of the rack."""

    store: Store[dict[str, list[Any]]]
    states: dict[str, PingState] = field(default_factory=dict)
    # Last answer, or the first check if there never was one
    since: dict[str, tuple[datetime, bool]] = field(default_factory=dict)
    # The silent hosts as written to disk, None until that was read
    saved: dict[str, list[Any]] | None = None


def _cache(hass: HomeAssistant, entry_id: str) -> RackCache:
    caches: dict[str, RackCache] = hass.data.setdefault(DOMAIN, {})
    if entry_id not in caches:
        caches[entry_id] = RackCache(
            Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")
        )
    return caches[entry_id]


async def async_forget(hass: HomeAssistant, entry_id: str) -> None:
    """Delete what is known about the hosts of a removed rack."""
    await _cache(hass, entry_id).store.async_remove()
    hass.data[DOMAIN].pop(entry_id)


@dataclass(frozen=True)
class PingState:
    """Result of one round of pings."""

    status: str
    sent: int
    received: int
    rtt: float | None
    last_seen: datetime | None
    # The IP address that was pinged, None if the name could not be resolved
    address: str | None


def rate(
    sent: int, received: int, tolerated: int, silent_for: timedelta, limit: timedelta
) -> str:
    """Turn a ping result into a status."""
    if received and sent - received <= tolerated:
        return STATUS_ONLINE
    # One second of slack, so that timer jitter does not cost a whole round
    if not received and silent_for + timedelta(seconds=1) >= limit:
        return STATUS_OFFLINE
    return STATUS_DEGRADED


async def _ping(host: str, count: int) -> tuple[int, float | None, str | None]:
    """Return the number of answers, the average round trip time and the address."""
    try:
        address = (await async_resolve(host))[0]
    except NameLookupError:
        _LOGGER.debug("Cannot resolve %s", host)
        return 0, None, None
    for privileged in (True, False):
        try:
            result = await async_ping(
                address, count=count, interval=0.5, timeout=2, privileged=privileged
            )
        except SocketPermissionError:
            continue
        except (ICMPLibError, OSError) as err:
            _LOGGER.debug("Ping to %s failed: %s", host, err)
            return 0, None, address
        received = result.packets_received
        return received, result.avg_rtt if received else None, address
    raise UpdateFailed("Home Assistant is not allowed to send pings (ICMP)")


class RackCoordinator(DataUpdateCoordinator[dict[str, PingState]]):
    """Ping every configured host once per interval."""

    config_entry: RackConfigEntry

    def __init__(self, hass: HomeAssistant, entry: RackConfigEntry) -> None:
        """Set up the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=timedelta(seconds=entry.options[CONF_INTERVAL]),
        )
        self.targets = {
            host
            for subentry in entry.subentries.values()
            for host in (
                subentry.data.get(CONF_HOST),
                *(g["host"] for g in parse_guests(subentry.data.get(CONF_GUESTS, []))),
            )
            if host
        }
        self._cache = _cache(hass, entry.entry_id)
        self.data = {h: s for h, s in self._cache.states.items() if h in self.targets}

    async def async_restore(self) -> None:
        """Read since when hosts are silent, so a restart does not reset that."""
        if self._cache.saved is not None:
            return
        self._cache.saved = await self._cache.store.async_load() or {}
        for host, (since, seen) in self._cache.saved.items():
            if when := dt_util.parse_datetime(since):
                self._cache.since.setdefault(host, (when, seen))

    async def _async_update_data(self) -> dict[str, PingState]:
        """Ping all hosts."""
        options = self.config_entry.options
        count = options[CONF_COUNT]
        limit = timedelta(minutes=options[CONF_OFFLINE_MINUTES])
        slots = asyncio.Semaphore(MAX_PARALLEL)

        async def check(host: str) -> PingState:
            async with slots:
                now = dt_util.utcnow()
                received, rtt, address = await _ping(host, count)
            if received:
                self._cache.since[host] = (now, True)
            since, seen = self._cache.since.setdefault(host, (now, False))
            return PingState(
                rate(count, received, options[CONF_TOLERATED], now - since, limit),
                count,
                received,
                rtt,
                since if seen else None,
                address,
            )

        hosts = list(self.targets)
        states = await asyncio.gather(*map(check, hosts))
        self._cache.states = dict(zip(hosts, states, strict=True))
        # Hosts that answer get a new time every round, so only silent ones are kept
        silent = {
            host: [self._cache.since[host][0].isoformat(), self._cache.since[host][1]]
            for host, state in self._cache.states.items()
            if not state.received
        }
        if silent != self._cache.saved:
            self._cache.saved = silent
            self._cache.store.async_delay_save(lambda: silent, SAVE_DELAY)
        return self._cache.states
