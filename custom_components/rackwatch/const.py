"""Constants for RackWatch."""

DOMAIN = "rackwatch"
SIGNAL_CHANGED = f"{DOMAIN}_changed"

CONF_UNITS = "units"
CONF_INTERVAL = "interval"
CONF_COUNT = "count"
CONF_TOLERATED = "tolerated"
CONF_OFFLINE_MINUTES = "offline_minutes"

CONF_POSITION = "position"
CONF_HEIGHT = "height"
CONF_HIDDEN = "hidden"
CONF_GUESTS = "guests"
CONF_POWER = "power_entity"
CONF_BATTERY = "battery_entity"
CONF_LOAD = "load_entity"
CONF_RUNTIME = "runtime_entity"
CONF_UPS_STATUS = "ups_status_entity"

CONF_TEMPERATURE = "temperature_entity"

ENTITY_KEYS = (CONF_POWER, CONF_BATTERY, CONF_LOAD, CONF_RUNTIME, CONF_UPS_STATUS)
RACK_ENTITY_KEYS = (CONF_POWER, CONF_TEMPERATURE)

MIN_UNITS = 4
MAX_UNITS = 42

DEFAULTS = {
    CONF_UNITS: 12,
    CONF_INTERVAL: 60,
    CONF_COUNT: 3,
    CONF_TOLERATED: 1,
    CONF_OFFLINE_MINUTES: 5,
}

TYPE_SWITCH = "switch"
TYPE_SERVER = "server"
TYPE_UPS = "ups"
DEVICE_TYPES = (TYPE_SWITCH, TYPE_SERVER, TYPE_UPS)

STATUS_ONLINE = "online"
STATUS_DEGRADED = "degraded"
STATUS_OFFLINE = "offline"
