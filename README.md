<h1><img src="https://raw.githubusercontent.com/Matthis/HARackWatch/main/custom_components/rackwatch/brand/icon.png" alt="" width="72" align="center"> RackWatch</h1>

Shows your server rack as a card in Home Assistant: switches, servers with their VMs, NAS systems, network devices and UPSs, each with its reachability and, if you like, its power consumption.

- Racks from 4 to 42 U, and more than one if you need it
- Move devices by drag and drop, hide them or delete them
- Ping for devices and VMs with three states: online, pings lost and offline
- Power consumption per server or NAS from an existing power sensor, such as a Shelly, with a bar that compares the devices
- Total power of the rack, from its own sensor or added up from the devices
- NAS with drive bays, usage of the HDD, SSD and NVMe pools, disk temperature, VMs and apps
- Modem, router or access point with one value of your choice on the front
- Shelf with several small devices side by side, each with its own ping
- Patch panels and blank panels
- Temperature of the rack from an existing sensor
- UPS battery level, load, remaining runtime and own consumption, for example from the NUT integration
- Interface in English and German

![RackWatch card on a Home Assistant dashboard, next to gauges for temperature and UPS load](https://raw.githubusercontent.com/Matthis/HARackWatch/main/docs/dashboard.png)

## Screenshots

| Details in dark mode | Something is wrong | Edit mode |
|:---:|:---:|:---:|
| <img src="https://raw.githubusercontent.com/Matthis/HARackWatch/main/docs/details-dark.png" alt="Rack in dark mode with the details of a NAS, its storage pools and its apps" width="260"> | <img src="https://raw.githubusercontent.com/Matthis/HARackWatch/main/docs/problems.png" alt="Rack with an offline NAS, an offline VM, a server that loses pings and a UPS on battery" width="260"> | <img src="https://raw.githubusercontent.com/Matthis/HARackWatch/main/docs/edit.png" alt="Rack in edit mode with buttons to move, hide and delete a server" width="260"> |
| Select a device to see its status, power, storage and VMs. | Red is offline, orange is losing pings. The UPS runs on battery. | Drag devices to free units, hide them or delete them. |

The screenshots show sample data.

## Requirements

Home Assistant 2026.10 or newer.

## Installation

### Marketplace (Home Assistant 2026.11 or newer)

1. Go to **Settings > Marketplace** and select **Add**.
2. Paste `https://github.com/Matthis/HARackWatch`. Home Assistant may ask you to connect GitHub first.
3. Download RackWatch and restart Home Assistant.

### HACS (older versions)

1. In HACS, open **Custom repositories** from the menu.
2. Add `https://github.com/Matthis/HARackWatch` with the type **Integration**.
3. Download RackWatch and restart Home Assistant.

### Manually

Copy `custom_components/rackwatch` to the `custom_components` folder of your Home Assistant configuration and restart Home Assistant.

## Setup

1. Go to **Settings > Devices & services > Add integration**, search for RackWatch and create a rack.
2. On the integration page, add the devices. A firewall such as OPNsense is added as a server.
3. Add the **RackWatch** card to your dashboard. It becomes available once a rack exists. In the dialog, open the **By card** tab and search for RackWatch. If it is missing from the list, reload the page without the browser cache. If you have several racks, add one card per rack and choose the rack in the card settings.

Unit 1 is at the bottom. For a device that takes up several units, enter the lowest one.

**Total power and temperature** are set in the rack settings. Without a sensor for the total power, the card adds up the power sensors of the devices. A ≥ in front of the value means that one of them currently has no value.

**Power bar:** the blue bar at the bottom of a device shows its share of the power of all devices with a power sensor. It appears once at least two of them report a value.

**VMs** and apps are entered on the server or NAS, one per entry: either just the hostname or `name = IP address`. A server without VMs counts as bare metal. On the front of the server, hostnames are shortened to the first part. If a server with one unit has more VMs than fit, those with problems come first and a number shows how many are hidden.

**NAS storage:** select one sensor each for the HDD, SSD and NVMe pool, for example the used space that the integration of your NAS reports. A sensor in percent is drawn as a fill level, which turns orange from 90 %. The lights of the drive bays only show whether the NAS answers, not the health of the disks.

**Shelf:** enter what stands on it like VMs, either just the hostname or `name = IP address`. A shelf and a panel have no ping of their own.

**UPS with NUT:** the NUT integration creates the remaining runtime sensor disabled. Enable it there before you select it. A UPS without its own IP address counts as online as long as its sensors report values; the sensor for its own consumption does not count.

**Own consumption of a UPS:** select a sensor for what the UPS itself uses, without the devices connected to it. A meter in front of the UPS also measures those devices, so the total power would count them twice.

## Status

| Color | Meaning with the default settings |
|---|---|
| Green | at most 1 of 3 pings lost |
| Orange | at least 2 of 3 pings lost |
| Red | no answer for 5 minutes |

Pings are sent every 60 seconds. You can change all of these values in the rack settings.

Every device with an address and every VM, app and device on a shelf gets a binary sensor for automations. It is off when the device is offline. Its `status` attribute is `online`, `degraded` or `offline`.

RackWatch remembers since when a device has been silent, so a restart of Home Assistant does not make an offline device look reachable again.

## A device is offline although it is running

Select the device in the card and look at its address:

- **Hostname not found:** Home Assistant cannot resolve the name. Enter the IP address instead, or fix the DNS server that Home Assistant uses.
- **The card says that Home Assistant could not send pings:** Home Assistant lacks the permission to send ICMP packets. In a container, start it with the `NET_RAW` capability or in privileged mode.
- **An IP address is shown, but no pings are answered:** something blocks the pings between Home Assistant and the device, usually a firewall rule between networks. Allow ICMP echo requests from Home Assistant.

A ping from your own computer does not prove much, because it may be in a different network and use a different DNS server.

## Development

```sh
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python pytest-homeassistant-custom-component home-assistant-frontend icmplib
.venv/bin/python -m pytest
```

The versions must match `package_constraints.txt` of the installed Home Assistant version.
