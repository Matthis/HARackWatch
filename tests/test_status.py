"""Status rules and entities."""

from datetime import timedelta
from unittest.mock import patch

from icmplib import NameLookupError
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.rackwatch.coordinator import _ping as real_ping, rate


@pytest.mark.parametrize(
    ("sent", "received", "minutes", "status"),
    [
        (3, 3, 0, "online"),
        (3, 2, 0, "online"),
        (3, 1, 0, "degraded"),
        (3, 0, 0, "degraded"),
        (3, 0, 4, "degraded"),
        (3, 0, 5, "offline"),
        (1, 0, 0, "degraded"),
    ],
)
def test_rate(sent, received, minutes, status):
    limit = timedelta(minutes=5)
    assert rate(sent, received, 1, timedelta(minutes=minutes), limit) == status


async def test_orange_then_red_then_green(hass, rack, answers, freezer):
    async def tick():
        freezer.tick(timedelta(seconds=61))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        state = hass.states.get("binary_sensor.pve_connectivity")
        return state.state, state.attributes["status"]

    answers["pve.lan"] = 0
    seen = [await tick() for _ in range(5)]
    assert seen == [("on", "degraded")] * 4 + [("off", "offline")]
    assert hass.states.get("binary_sensor.pve_web").state == "on"
    answers["pve.lan"] = 3
    assert await tick() == ("on", "online")


async def test_unknown_hostname():
    with patch(
        "custom_components.rackwatch.coordinator.async_resolve",
        side_effect=NameLookupError("nope.lan"),
    ):
        assert await real_ping("nope.lan", 3) == (0, None, None)
