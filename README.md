# Roca InWash — Home Assistant Integration

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A custom [Home Assistant](https://www.home-assistant.io/) integration for **Roca InWash** smart toilets, providing local control over Bluetooth Low Energy (BLE). No cloud, no account required.

The entire BLE protocol was reverse-engineered from the official [Roca Connect](https://play.google.com/store/apps/details?id=com.roca.rocaconnect) Android app. Full protocol documentation is included in [`docs/`](docs/).

---

## Features

- **Automatic BLE discovery** — finds your toilet by manufacturer ID broadcast
- **AES-128-ECB challenge authentication** — secure pairing, no passwords to configure
- **Local polling** — reads sensor data every 30 seconds over BLE
- **Raw register access** — built-in services for reading/writing any register (for experimentation and calibration)
- **Diagnostics** — full bus tree and register dump via HA diagnostics panel

### Entities

| Platform    | Entities                                                                 |
|-------------|--------------------------------------------------------------------------|
| **Sensor**  | Water temperature, air temperature, cold water inlet, wash pressures, nozzle positions, dryer level, wash mode |
| **Number**  | Water temperature setpoint, air temperature setpoint (in °C)            |
| **Button**  | Rear wash, front wash, stop wash, air dry                               |
| **Select**  | Wash type (Off / Rear / Front / Oscillating / Pulsating)                |

> **Note:** Available entities depend on your specific device model. The integration reads the internal bus tree on setup and only creates entities for components that are actually present. Devices with additional modules (seat heater, night light, deodorizer, flush valve) will have more entities in future versions.

### Services

| Service                        | Description                                      |
|--------------------------------|--------------------------------------------------|
| `roca_inwash.read_register`    | Read raw register value from any node             |
| `roca_inwash.write_register`   | Write a value to any register                     |
| `roca_inwash.scan_registers`   | Scan a range of registers and log results          |

These services are useful for discovering register mappings on your specific device model.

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

The toilet has an internal RS-485-like bus with multiple nodes. Each node is a hardware module:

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

### Temperature Encoding

Temperature registers store values in **Fahrenheit**. The integration automatically converts to Celsius for display and accepts Celsius for setpoints.

---

## Confirmed Register Map (Node 0x0A — Wash Module)

Based on testing with InWash firmware 3.29:

| Register | Description | Unit / Range |
|---|---|---|
| `0x000F` | Cold water inlet temperature | °F |
| `0x0010` | Water heater temperature | °F |
| `0x0011` | Air / ambient temperature | °F |
| `0x0012` | Rear wash pressure | Raw value |
| `0x0013` | Front wash pressure | Raw value |
| `0x0014` | Rear nozzle position | Raw value |
| `0x0015` | Front nozzle position | Raw value |
| `0x0016` | Air dryer level | Raw value |
| `0x0017` | Wash mode | 0 = Off |
| `0x001E` | Unknown | — |

> Register mappings may vary between device models and firmware versions. Use the `scan_registers` service to explore your device.

---

## Troubleshooting

**Entities show "Unavailable"**
- Check BLE range — the toilet's BLE radio is weak. Place an ESPHome BLE proxy in or near the bathroom.
- Check HA logs for authentication errors.

**Wrong temperature values**
- If temperatures look way off, the register mapping may differ on your model. Use the `scan_registers` service to dump all registers and compare with expected values.

**Stale entities after update**
- After updating the integration, old entities may linger as "Unavailable". Remove the integration entry and re-add it to get a clean set of entities.

**Debug logging**

```yaml
logger:
  logs:
    custom_components.roca_inwash: debug
```

---

## Contributing

This integration was built by reverse-engineering the Roca Connect app's React Native JavaScript modules. The register-to-parameter mapping is still incomplete — contributions from other InWash owners testing different models are welcome.

To help map registers on your device:

1. Enable the integration's diagnostic sensors (disabled by default)
2. Use `Developer Tools` → `Services` → `roca_inwash.scan_registers` to scan register ranges
3. Compare raw values with what the Roca Connect app shows
4. Open an issue or PR with your findings and device model

---

## License

[MIT](LICENSE)
