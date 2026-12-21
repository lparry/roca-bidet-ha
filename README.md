# Roca InWash — Home Assistant Integration

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A custom [Home Assistant](https://www.home-assistant.io/) integration for **Roca InWash** smart toilets, providing local control over Bluetooth Low Energy (BLE). No cloud, no account required.

The entire BLE protocol was reverse-engineered from the official [Roca Connect](https://play.google.com/store/apps/details?id=com.roca.connect) Android app.

---

## Fork notes

This fork (lparry/roca-bidet-ha) adds proper support for the **Roca Multiclean M4** shower seat
(and other "Roca Seat" products, system id `AC`: Multiclean C4, In-Wash Calma), and fixes the BLE
client so concurrent commands no longer receive each other's replies.

The model is detected at setup (system id register `0x016B`, product reference `0x0123`). The
original In-Wash entities are kept for In-Wash toilets (system id `A1`).

### Multiclean M4 entities

Day-to-day controls show under **Controls**; settings show under **Configuration**.

| Section | Entities |
|---|---|
| Controls | Seat warmer (Off / Low / Medium / High), night light (a light: the app's "Programming of night light" with an all-day window), rear wash, front wash, dryer (switches: on while running; turn off to stop) |
| Configuration | Water / dryer temperature, rear / front pressure and nozzle position, dryer level, wash and dryer times, silent mode, auto dryers, oscillating / pulsating, automatic night light, bowl / ambient LEDs, seat warmer schedule, user sensor, cleaning mode, nozzle clean, deep nozzle clean, descaling |
| Sensors | Status (Idle / Rear wash / Front wash / Drying / Nozzle cleaning / Cleaning mode / Descaling / Self-check), time remaining, presence |
| Diagnostic | Problem (with error list) |

The register map comes from the Roca Connect Android app (v0.0.119) and is documented in
[docs/M4_PROTOCOL.md](docs/M4_PROTOCOL.md), which also lists the parts tried on a real M4. The
wash, dryer and cleaning buttons have not been tested on a real seat.

### Services

| Service | Description |
|---|---|
| `roca_inwash.read_register` | Read up to 8 registers from a node (returns the values) |
| `roca_inwash.write_register` | Write one value or a list of values |
| `roca_inwash.scan_registers` | Read a range of registers (returns the values) |

While Home Assistant holds the BLE connection, the Roca Connect phone app cannot connect.

## Installation

### HACS (recommended)

1. Open **HACS** → **Integrations**
2. Click the three-dot menu → **Custom repositories**
3. Add `https://github.com/lparry/roca-bidet-ha` as **Integration**
4. Search for "Roca Smart Toilet" and install
5. Restart Home Assistant

### Manual

1. Copy `custom_components/roca_inwash/` to your Home Assistant `config/custom_components/` directory
2. Restart Home Assistant

---

## Setup

1. **Settings** → **Devices & Services** → **Add Integration**
2. Search for **Roca Smart Toilet**
3. Select your toilet from discovered BLE devices, or enter the BLE MAC address manually
4. The integration connects and authenticates automatically via the AES challenge handshake

No credentials or cloud account needed — authentication is device-local.

---

## Requirements

- Home Assistant 2025.1.0 or newer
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

This node table is from the original integration and hasn't been checked. A Multiclean M4 only
has nodes `0x00` and `0x0A`. The integration reads the actual bus topology at setup (see
diagnostics).

---

## In-Wash Register Map (Node 0x0A — Wash Module)

From the original integration, for In-Wash toilets (not used for the M4):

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

- **Remote changes (In-Wash)** — the original author found that physical remote changes on an In-Wash are not visible over BLE. Not yet checked on the M4.
- **BLE range** — the toilet's BLE radio is weak. An ESPHome BLE proxy in the bathroom is recommended.
- **Polling** — live status (presence, running functions) every 15 seconds; everything else every 60 seconds (faster polling seemed to hang the seat's Bluetooth after ~19 h).

---

## Troubleshooting

**Entities show "Unavailable"**
- Check BLE range — place an ESPHome BLE proxy in or near the bathroom.
- Check HA logs for authentication errors.

**Stale entities after update**
- Entities the detected model doesn't have are removed at setup. If any linger, remove the integration entry and re-add it.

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
