# Roca Seat / Multiclean M4 BLE map

Source: Roca Connect Android app v0.0.119 (command library for system id `AC`), checked against a
Multiclean M4 (system node 0x00 = smart component 18, wash node 0x0A = smart component 39).
Everything is on node `0x0A`.

**Tried on a real M4 (FW 3.29):** seat warmer `0x0508`, night light `0x021F` b6, rear pressure
(`0x050C` block), front pulsating `0x056D` b3, product reference `0x0123` (node 0x00 and 0x0A both
return it), and the values in `0x0509-0x050B` (60/60/30). Everything else in this file is from the
app's code only and has not been checked on the device. Wash, dryer and cleaning actions have not
been run.

## Frames

- Read: `03 01 <node> <reg16> <count>` → data notify `<node> <reg16> <count> <words...>`
- Write: `03 02 <node> <reg16> <count> <words...>`
- Action: `04 00 <node> <action16>` padded to 13 bytes
- State notify byte 0: b0 pending, b1 exec OK, b2 exec error, b3 data, b4 status. With b4 set the
  notification carries `<node16>` then registers `0x0701..0x070A` (live status).

The app always writes whole blocks: `0x0508` x4, `0x050C` x8, `0x021F`, `0x0220`, `0x056D`.
Read-modify-write them.

## Registers

| Register | Meaning |
|---|---|
| 0x0508 | Seat warmer level: 0 off, 1-3 |
| 0x0509 / 0x050A / 0x050B | Rear wash / front wash / dryer time limit, s (30-120, 30-120, 30-300) |
| 0x050C-0x0513 | In-use: water temp 0-3, dryer temp 0-3, rear pressure 1-5, front pressure 1-5, rear position 1-5, front position 1-5, dryer level 1-3, rear wash type (In-Wash only) |
| 0x0500-0x0507 | Defaults (same order); not used by the app for the M4 |
| 0x0516-0x0517 | Self-clean schedule |
| 0x0518 + 6·day | Seat warmer schedule (Mon first): start/stop x3, `(h<<8)|m` |
| 0x0542 / 0x0543 | Night light programme window start / end, `(h<<8)|m` (seen on the seat: one window, 0x0000-0x173B = 00:00-23:59; the rest of 0x0544-0x056B was zero) |
| 0x056D | b0 front oscillating, b1 rear oscillating, b2 dryer oscillating, b3 front pulsating, b4 rear pulsating |
| 0x021F | Settings: b0 lid auto open, b1 lid auto close, b2 periodic self clean, b3 pre-flush, b4 auto flush, b5 auto deodoriser, b6-8 light mode (M4: b6 = "Automatic night light", the sensor-driven mode; seen on the seat), b9 silent, b10 user (IR/ToF) sensor, b11 exhibition, b12 seat warmer schedule, b13 rear auto dryer, b14 front auto dryer, b15 auto flush type |
| 0x0220 | b0 ambient (corner) LED, b1 bowl LED, b3 night light programme (with an all-day window this is the on/off switch for the light; seen on the seat), b4 has seat heater, b7 has dryer, b10 has flushing |
| 0x0221 | Function status (same as 0x0705) |
| 0x0600 | Errors: b0 no water, b1 pump, b2 level sensor, b3 water overheat, b4 seat heater, b5 water not heating, b6 temp sensor, b7 drying, b8 user sensor, b9 flushing blower, b10 water inlet, b11 solenoid valve, b12 flushing clog |
| 0x0703 | Mirror of 0x021F |
| 0x0705 | b0 solenoid valve, b1 water heater, b2 pump, b3 distribution valve, b4 air heater, b5 nozzle motor, b6 working level, b7 safety level, b8 dryer fan, b9 UVC, b10 seat heater on, b11 corner LED lit, b12 bowl LED lit, b13 buzzer |
| 0x0706 | b0 user present (app: "standing"; seen on the seat: on while someone is at or on the seat, clears ~1 min after they leave), b1 user seated (stayed 0 while seated), b2 lid status, b3/b4 lid motor opening/closing, b5 seat status, b6/b7 seat motor |
| 0x0707 | b0 front wash on, b1/b2/b3 rear wash on (soft/intense/massage), b4 nozzle self-clean, b5 dryer on, b7-9 water temp, b10-12 dryer temp, b13-15 dryer level |
| 0x0708 | b0-2 rear pressure, b3-5 front pressure, b6-8 rear position, b9-11 front position, b12 self-check, b13 cleaning mode, b14 manual nozzle clean, b15 descaling |
| 0x0709 | b0 seat heater on, b1-3 level, b4-6 oscillation movement |
| 0x070A | Seconds left in the running function |
| 0x0123 (x8) / 0x0133 (x5) / 0x016B | Product reference / serial / system id (ASCII) |

## Actions

`0400`/`0401` start/stop rear wash, `0500`/`0501` front wash, `0600`/`0601` dryer, `0003` stop all,
`000C` cleaning mode, `040C` nozzle manual clean, `040D` nozzle auto (deep) clean, `000D` descaling,
`0420` self-check, `000B` get ready, `0700`/`0701` open/close lid (not on M4).
