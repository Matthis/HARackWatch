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
from homeassistant.core import Event, HomeAssistant, callback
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

    store: Store[dict[str, Any]]
    states: dict[str, PingState] = field(default_factory=dict)
    # Last answer, or the first check if there was none since the start
    since: dict[str, datetime] = field(default_factory=dict)
    # Last answer, also from before a restart
    seen: dict[str, datetime] = field(default_factory=dict)
    # The hosts that were silent when the times were last written to disk
    silent: set[str] | None = None
    restored: bool = False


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


def _time(value: Any) -> datetime | None:
    """Return a saved time, None if there is none or it is damaged."""
    try:
        when = dt_util.parse_datetime(value) if isinstance(value, str) else None
    except ValueError:
        return None
    return when if when and when.tzinfo else None


def _snapshot(cache: RackCache) -> dict[str, dict[str, str | None]]:
    """Return what a restart must not lose: the times of all hosts."""
    result = {}
    for host, state in cache.states.items():
        # A host that answers starts a new silence after the restart, so that
        # a network that comes up late does not turn everything offline at once
        since = None if state.received else cache.since.get(host)
        seen = cache.seen.get(host)
        result[host] = {
            "since": since and since.isoformat(),
            "seen": seen and seen.isoformat(),
        }
    return result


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
        if self._cache.restored:
            return
        self._cache.restored = True
        saved = await self._cache.store.async_load()
        # A damaged file must not keep the rack from loading
        for host, value in saved.items() if isinstance(saved, dict) else ():
            if isinstance(value, dict):
                since, seen = _time(value.get("since")), _time(value.get("seen"))
            elif isinstance(value, list) and len(value) == 2:
                # Up to 0.5.0: a time, and whether it was an answer
                since = _time(value[0])
                seen = since if value[1] else None
            else:
                continue
            if since:
                self._cache.since.setdefault(host, since)
            if seen:
                self._cache.seen.setdefault(host, seen)

    @callback
    def async_save(self, _: Event | None = None) -> None:
        """Write the times to disk soon; they are read when that happens."""
        cache = self._cache
        cache.store.async_delay_save(lambda: _snapshot(cache), SAVE_DELAY)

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
                self._cache.since[host] = self._cache.seen[host] = now
            since = self._cache.since.setdefault(host, now)
            return PingState(
                rate(count, received, options[CONF_TOLERATED], now - since, limit),
                count,
                received,
                rtt,
                self._cache.seen.get(host),
                address,
            )

        hosts = list(self.targets)
        states = await asyncio.gather(*map(check, hosts))
        self._cache.states = dict(zip(hosts, states, strict=True))
        # Hosts that answer get a new time every round, so writing all of them
        # every time would never end. Home Assistant stopping writes them too.
        silent = {h for h, state in self._cache.states.items() if not state.received}
        if silent != self._cache.silent:
            self._cache.silent = silent
            self.async_save()
        return self._cache.states
