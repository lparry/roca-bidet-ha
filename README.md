# Roca InWash — Home Assistant Integration

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A custom [Home Assistant](https://www.home-assistant.io/) integration for **Roca InWash** smart toilets, providing local control over Bluetooth Low Energy (BLE). No cloud, no account required.

The entire BLE protocol was reverse-engineered from the official [Roca Connect](https://play.google.com/store/apps/details?id=com.roca.rocaconnect) Android app.

---

## Features

- **Automatic BLE discovery** — finds your toilet by manufacturer ID broadcast
- **AES-128-ECB challenge authentication** — secure pairing, no passwords to configure
- **Lazy BLE connection** — connects on first poll, doesn't block HA startup
- **Raw register access** — built-in services for reading/writing any register
- **Diagnostics** — full bus tree and register dump via HA diagnostics panel

### Entities

| Platform    | Entities                                                                 |
|-------------|--------------------------------------------------------------------------|
| **Number**  | Water temperature (0-3), air temperature (0-3), rear/front wash pressure (1-5), rear/front nozzle position (1-5), air dryer level (1-3) |
| **Switch**  | Rear/front oscillating, rear/front pulsating, dryer oscillating          |
| **Button**  | Rear wash, front wash, stop, air dry, nozzle manual/auto clean, cleaning mode, descaling |

### Register Architecture

Settings are stored in **DEFAULT registers** (`0x0500`+offset) — persistent saved preferences. The integration reads and writes these registers. Level values match the Roca Connect app's slider ranges.

There are also **INUSE registers** (`0x050C`+offset) which contain active values during a wash, but return null when idle.

**Oscillating/pulsating** modes are stored as bit flags in register `0x056D`.

> **Note:** Physical button/remote changes on the toilet are not reflected in HA — the toilet's BLE module does not expose remote control state changes. The integration controls the toilet in one direction (HA → toilet).

### Services

| Service                        | Description                                      |
|--------------------------------|--------------------------------------------------|
| `roca_inwash.read_register`    | Read raw register value from any node             |
| `roca_inwash.write_register`   | Write a value to any register                     |
| `roca_inwash.scan_registers`   | Scan a range of registers and log results          |

---

## Installation

### HACS (recommended)

1. Open **HACS** → **Integrations**
2. Click the three-dot menu → **Custom repositories**
3. Add `https://github.com/mikolajkurcin/roca-connect-ha` as **Integration**
4. Search for "Roca InWash" and install
5. Restart Home Assistant

### Manual

1. Copy `custom_components/roca_inwash/` to your Home Assistant `config/custom_components/` directory
2. Restart Home Assistant

---

## Setup

1. **Settings** → **Devices & Services** → **Add Integration**
2. Search for **Roca InWash**
3. Select your toilet from discovered BLE devices, or enter the BLE MAC address manually
4. The integration connects and authenticates automatically via the AES challenge handshake

No credentials or cloud account needed — authentication is device-local.

---

## Requirements

- Home Assistant 2024.1.0 or newer
- A Bluetooth adapter on your HA host, **or** a BLE proxy (e.g. [ESPHome Bluetooth Proxy](https://esphome.io/components/bluetooth_proxy.html)) placed within range of the toilet
- `bleak` and `pycryptodome` Python packages (installed automatically by HA)

---

## How It Works

### BLE Protocol

The toilet exposes a custom GATT service (`FABAEE02-4910-473C-BE46-960948C2F59C`) with three characteristics:

| Characteristic | UUID | Direction |
|---|---|---|
| Command | `FABAE002-...` | Write |
| State | `FABAE004-...` | Notify (status flags) |
| Data | `FABAE006-...` | Notify (response payload) |

### Authentication Flow

1. Read device MAC via `GET_PRODUCT_INFO` command
2. Derive AES key: XOR the hardcoded Roca challenge key with the device MAC
3. Receive encrypted challenge from the device, decrypt with AES-128-ECB, send back
4. Encrypt our own challenge, send to device, verify the decrypted response matches

### Command Structure

| Command | Prefix | Payload |
|---|---|---|
| Read registers | `0301` | `NodeAddr(1B) + Register(2B) + Count(1B)` |
| Write registers | `0302` | `NodeAddr(1B) + Register(2B) + Count(1B) + Values(2B each)` |
| Action | `0400` | `NodeAddr(1B) + ActionKey(2B)` |

### Internal Bus

The toilet has an internal RS-485-like bus with multiple nodes:

| Node | Address | Component |
|---|---|---|
| System controller | `0x00` | Main board, firmware version |
| Wash module | `0x0A` | Bidet nozzles, water heater, dryer |
| Seat | `0x14` | Seat heater (if present) |
| Dryer | `0x15` | Dedicated dryer (if present) |
| Deodorizer | `0x16` | Deodorizer fan (if present) |
| Night light | `0x17` | LED light (if present) |
| Flush valve | `0x18` | Electronic flush (if present) |

Not all nodes are present on every model. The integration discovers the actual bus topology at setup.

---

## Confirmed Register Map (Node 0x0A — Wash Module)

Based on testing with InWash firmware 3.29:

### Settings (DEFAULT 0x0500+)

| Offset | Register | Description | Range |
|---|---|---|---|
| 0 | `0x0500` | Water temperature level | 0-3 |
| 1 | `0x0501` | Air temperature level | 0-3 |
| 2 | `0x0502` | Rear wash pressure | 1-5 |
| 3 | `0x0503` | Front wash pressure | 1-5 |
| 4 | `0x0504` | Rear nozzle position | 1-5 |
| 5 | `0x0505` | Front nozzle position | 1-5 |
| 6 | `0x0506` | Air dryer level | 1-3 |
| 7 | `0x0507` | Wash type | 0=Soft, 1=Intense, 2=Massage |

### Oscillating (0x056D) — bit flags

| Bit | Description |
|---|---|
| 8 | Front pulsating |
| 9 | Rear pulsating |
| 12 | Front oscillating |
| 13 | Rear oscillating |
| 14 | Dryer oscillating |

### Hardware Status (0x000F+)

| Register | Description | Notes |
|---|---|---|
| `0x000F` | Status byte | — |
| `0x0010` | Water heater temperature | °F, read-only |
| `0x0011` | Air / ambient temperature | °F, read-only |

> Register mappings may vary between device models and firmware versions. Use the `scan_registers` service to explore your device.

---

## Limitations

- **One-way control** — physical button/remote changes on the toilet are not visible via BLE. The toilet's BLE module does not update registers when the physical remote is used.
- **BLE range** — the toilet's BLE radio is weak. An ESPHome BLE proxy in the bathroom is recommended.
- **Polling interval** — registers are read every 30 seconds.

---

## Troubleshooting

**Entities show "Unavailable"**
- Check BLE range — place an ESPHome BLE proxy in or near the bathroom.
- Check HA logs for authentication errors.

**Stale entities after update**
- After updating the integration, old entities may linger as "Unavailable". Remove the integration entry and re-add it.

**Debug logging**

```yaml
logger:
  logs:
    custom_components.roca_inwash: debug
```

---

## Contributing

This integration was built by reverse-engineering the Roca Connect app's React Native JavaScript modules. Contributions from other InWash owners testing different models are welcome.

To help map registers on your device:

1. Use `Developer Tools` → `Services` → `roca_inwash.scan_registers` to scan register ranges
2. Compare raw values with what the Roca Connect app shows
3. Open an issue or PR with your findings and device model

---

## License

[MIT](LICENSE)
