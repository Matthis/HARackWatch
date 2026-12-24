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

CONF_VALUE = "value_entity"
CONF_DISK_TEMPERATURE = "disk_temperature_entity"
CONF_HDD = "hdd_entity"
CONF_SSD = "ssd_entity"
CONF_NVME = "nvme_entity"

# How a device looks on the front
CONF_SYMBOL = "symbol"
CONF_STYLE = "style"
CONF_BAYS = "bays"
LOOK_KEYS = (CONF_SYMBOL, CONF_STYLE, CONF_BAYS)

CONF_TEMPERATURE = "temperature_entity"

ENTITY_KEYS = (
    CONF_POWER,
    CONF_BATTERY,
    CONF_LOAD,
    CONF_RUNTIME,
    CONF_UPS_STATUS,
    CONF_VALUE,
    CONF_DISK_TEMPERATURE,
    CONF_HDD,
    CONF_SSD,
    CONF_NVME,
)
RACK_ENTITY_KEYS = (CONF_POWER, CONF_TEMPERATURE)

MIN_UNITS = 4
MAX_UNITS = 42
MAX_BAYS = 24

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
TYPE_NAS = "nas"
TYPE_NETWORK = "network"
TYPE_SHELF = "shelf"
TYPE_PANEL = "panel"
DEVICE_TYPES = (
    TYPE_SWITCH,
    TYPE_SERVER,
    TYPE_NAS,
    TYPE_NETWORK,
    TYPE_UPS,
    TYPE_SHELF,
    TYPE_PANEL,
)

SYMBOLS = ("modem", "router", "access_point")
STYLES = ("patch", "blank")
# Suggested when a device of this type is added
TYPE_DEFAULTS = {
    TYPE_NAS: {CONF_BAYS: 4},
    TYPE_NETWORK: {CONF_SYMBOL: "modem"},
    TYPE_PANEL: {CONF_STYLE: "patch"},
}

STATUS_ONLINE = "online"
STATUS_DEGRADED = "degraded"
STATUS_OFFLINE = "offline"
