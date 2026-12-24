"""Set up racks and their devices."""

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
)

from .const import (
    CONF_BATTERY,
    CONF_BAYS,
    CONF_COUNT,
    CONF_DISK_TEMPERATURE,
    CONF_GUESTS,
    CONF_HDD,
    CONF_HEIGHT,
    CONF_HIDDEN,
    CONF_INTERVAL,
    CONF_LOAD,
    CONF_NVME,
    CONF_OFFLINE_MINUTES,
    CONF_POSITION,
    CONF_POWER,
    CONF_RUNTIME,
    CONF_SSD,
    CONF_STYLE,
    CONF_SYMBOL,
    CONF_TEMPERATURE,
    CONF_TOLERATED,
    CONF_UNITS,
    CONF_UPS_STATUS,
    CONF_VALUE,
    DEFAULTS,
    DEVICE_TYPES,
    DOMAIN,
    MAX_BAYS,
    MAX_UNITS,
    MIN_UNITS,
    STYLES,
    SYMBOLS,
    TYPE_DEFAULTS,
    TYPE_NAS,
    TYPE_NETWORK,
    TYPE_PANEL,
    TYPE_SERVER,
    TYPE_SHELF,
    TYPE_UPS,
)
from .guests import parse_guests
from .layout import fits, highest_free, others, top_unit


def _number(low: int, high: int, unit: str | None = None) -> vol.All:
    config = NumberSelectorConfig(min=low, max=high, mode=NumberSelectorMode.BOX)
    if unit:
        config["unit_of_measurement"] = unit
    return vol.All(NumberSelector(config), vol.Coerce(int))


def _sensor(device_class: str | None = None) -> EntitySelector:
    config = EntitySelectorConfig(domain="sensor")
    if device_class:
        config["device_class"] = device_class
    return EntitySelector(config)


def _choice(key: str, options: tuple[str, ...]) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(options=list(options), translation_key=key)
    )


RACK_FIELDS = {
    vol.Required(CONF_UNITS): _number(MIN_UNITS, MAX_UNITS),
    vol.Required(CONF_INTERVAL): _number(10, 3600, "s"),
    vol.Required(CONF_COUNT): _number(1, 10),
    vol.Required(CONF_TOLERATED): _number(0, 9),
    vol.Required(CONF_OFFLINE_MINUTES): _number(1, 1440, "min"),
    vol.Optional(CONF_POWER): _sensor("power"),
    vol.Optional(CONF_TEMPERATURE): _sensor("temperature"),
}


def _rack_errors(values: dict[str, Any], lowest: int = 0) -> dict[str, str]:
    errors = {}
    if values[CONF_UNITS] < lowest:
        errors[CONF_UNITS] = "units_occupied"
    if values[CONF_TOLERATED] >= values[CONF_COUNT]:
        errors[CONF_TOLERATED] = "tolerated_too_high"
    return errors


class RackWatchConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a rack."""

    MINOR_VERSION = 2

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for name, size and ping settings."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _rack_errors(user_input)
            if not errors:
                name = user_input.pop(CONF_NAME)
                return self.async_create_entry(title=name, data={}, options=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_NAME): TextSelector(), **RACK_FIELDS}),
                user_input or {CONF_NAME: "Rack", **DEFAULTS},
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return RackOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the device types that can be added."""
        return dict.fromkeys(DEVICE_TYPES, DeviceFlow)


class RackOptionsFlow(OptionsFlow):
    """Change size and ping settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the settings."""
        errors: dict[str, str] = {}
        if user_input is not None:
            lowest = max(map(top_unit, others(self.config_entry)), default=0)
            errors = _rack_errors(user_input, lowest)
            if not errors:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(RACK_FIELDS), user_input or self.config_entry.options
            ),
            errors=errors,
        )


class DeviceFlow(ConfigSubentryFlow):
    """Add or change a device."""

    def _schema(self, units: int) -> vol.Schema:
        kind = self._subentry_type
        fields: dict[Any, Any] = {vol.Required(CONF_NAME): TextSelector()}
        if kind == TYPE_NETWORK:
            fields[vol.Required(CONF_SYMBOL)] = _choice(CONF_SYMBOL, SYMBOLS)
        if kind == TYPE_PANEL:
            fields[vol.Required(CONF_STYLE)] = _choice(CONF_STYLE, STYLES)
        if kind not in (TYPE_PANEL, TYPE_SHELF):
            fields[vol.Optional(CONF_HOST)] = TextSelector()
        fields[vol.Required(CONF_HEIGHT)] = _number(1, units)
        fields[vol.Required(CONF_POSITION)] = _number(1, units)
        if kind in (TYPE_SERVER, TYPE_NAS, TYPE_UPS):
            fields[vol.Optional(CONF_POWER)] = _sensor("power")
        if kind == TYPE_NAS:
            fields[vol.Required(CONF_BAYS)] = _number(1, MAX_BAYS)
            fields[vol.Optional(CONF_DISK_TEMPERATURE)] = _sensor("temperature")
            for key in (CONF_HDD, CONF_SSD, CONF_NVME):
                fields[vol.Optional(key)] = _sensor()
        if kind == TYPE_NETWORK:
            fields[vol.Optional(CONF_VALUE)] = _sensor()
        if kind in (TYPE_SERVER, TYPE_NAS, TYPE_SHELF):
            fields[vol.Optional(CONF_GUESTS)] = TextSelector(
                TextSelectorConfig(multiple=True)
            )
        if kind == TYPE_UPS:
            fields[vol.Optional(CONF_BATTERY)] = _sensor("battery")
            fields[vol.Optional(CONF_LOAD)] = _sensor()
            fields[vol.Optional(CONF_RUNTIME)] = _sensor()
            fields[vol.Optional(CONF_UPS_STATUS)] = _sensor()
        return vol.Schema(fields)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a device."""
        return await self._form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change a device."""
        return await self._form("reconfigure", user_input)

    async def _form(
        self, step: str, user_input: dict[str, Any] | None
    ) -> SubentryFlowResult:
        entry = self._get_entry()
        units = entry.options[CONF_UNITS]
        current = (
            self._get_reconfigure_subentry()
            if self.source == SOURCE_RECONFIGURE
            else None
        )
        devices = others(entry, current.subentry_id if current else None)
        errors: dict[str, str] = {}

        if user_input is not None:
            data = dict(user_input)
            name = data.pop(CONF_NAME).strip()
            data[CONF_HOST] = data.get(CONF_HOST, "").strip()
            if not name:
                errors[CONF_NAME] = "name_missing"
            if not fits(units, devices, data[CONF_POSITION], data[CONF_HEIGHT]):
                errors[CONF_POSITION] = "position_occupied"
            try:
                parse_guests(data.get(CONF_GUESTS, []))
            except ValueError:
                errors[CONF_GUESTS] = "guests_invalid"
            if not errors:
                data[CONF_HIDDEN] = current.data[CONF_HIDDEN] if current else False
                if current:
                    return self.async_update_and_abort(
                        entry, current, title=name, data=data
                    )
                return self.async_create_entry(title=name, data=data)
            values = user_input
        elif current:
            values = {CONF_NAME: current.title, **current.data}
        else:
            position = highest_free(units, devices)
            if position is None:
                return self.async_abort(reason="rack_full")
            values = {
                CONF_HEIGHT: 1,
                CONF_POSITION: position,
                **TYPE_DEFAULTS.get(self._subentry_type, {}),
            }

        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(
                self._schema(units), values
            ),
            errors=errors,
        )
