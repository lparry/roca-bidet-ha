"""Per-model register maps.

The Roca Seat map comes from the Roca Connect app (v0.0.119) command library.
Only some of it has been tried on a real Multiclean M4 (see docs/M4_PROTOCOL.md).
Registers are 16-bit words on a bus node; all the M4's functions live on
node 0x0A.
"""

from __future__ import annotations

from dataclasses import dataclass, field

NODE_SYSTEM = 0x00
NODE_WASH = 0x0A

# Product references the app treats as an M4 / C4 / In-Wash Calma ("Roca Seat",
# system id AC). The app's DeviceHelper.isM4 list.
ROCA_SEAT_REFERENCES = {
    "A804081001", "A804081002", "A804081009", "A804082001", "A804082000",
    "A804083001", "A804083000", "A804081021", "A804084001", "A804084021",
    "A804054001", "A804054002", "A804054009", "A804054S01", "A804054S02",
    "A804054S09", "A804054021", "A804054022", "A804054029", "A804054S21",
    "A804054S22", "A804054S29", "A804057001", "A804057002", "A804057009",
    "A804057021", "A804057022", "A804057029",
}
ROCA_SEAT_SYSTEM_IDS = {"AC"}


@dataclass(frozen=True)
class Block:
    """Registers the device (and the app) always writes together."""

    start: int
    count: int

    def contains(self, register: int) -> bool:
        return self.start <= register < self.start + self.count


@dataclass(frozen=True)
class Field:
    """A value inside a register: the whole word, or `width` bits at `bit`."""

    register: int
    bit: int = 0
    width: int = 16

    def get(self, data: dict[int, int]) -> int | None:
        word = data.get(self.register)
        if word is None:
            return None
        return (word >> self.bit) & ((1 << self.width) - 1)

    def put(self, word: int, value: int) -> int:
        mask = ((1 << self.width) - 1) << self.bit
        return (word & ~mask & 0xFFFF) | ((value << self.bit) & mask)


@dataclass(frozen=True)
class NumberDesc:
    key: str
    name: str
    field: Field
    min: int
    max: int
    step: int = 1
    unit: str | None = None
    icon: str | None = None
    control: bool = False  # False: shown under Configuration


@dataclass(frozen=True)
class SwitchDesc:
    key: str
    name: str
    field: Field
    icon: str | None = None
    # Extra bits to clear when switching (e.g. other light modes)
    clear_on_write: tuple[Field, ...] = ()
    control: bool = False  # False: shown under Configuration


@dataclass(frozen=True)
class LightDesc:
    """An on/off light backed by a settings bit."""

    key: str
    name: str
    field: Field
    icon: str | None = None
    # Extra (field, value) writes when turning on, e.g. an all-day window
    on_extra: tuple[tuple[Field, int], ...] = ()
    control: bool = True


@dataclass(frozen=True)
class ActivitySwitchDesc:
    """A running function: on while `state` is set; on/off send actions."""

    key: str
    name: str
    state: Field
    on_action: str
    off_action: str
    icon: str | None = None
    control: bool = True


@dataclass(frozen=True)
class SelectDesc:
    key: str
    name: str
    field: Field
    options: dict[int, str]
    icon: str | None = None
    control: bool = False  # False: shown under Configuration


@dataclass(frozen=True)
class ButtonDesc:
    key: str
    name: str
    action: str
    icon: str | None = None
    control: bool = False  # False: shown under Configuration


@dataclass(frozen=True)
class BinarySensorDesc:
    key: str
    name: str
    fields: tuple[Field, ...]  # on if any field is non-zero
    device_class: str | None = None
    icon: str | None = None
    diagnostic: bool = False


@dataclass(frozen=True)
class SensorDesc:
    key: str
    name: str
    field: Field
    unit: str | None = None
    icon: str | None = None
    options: dict[int, str] | None = None
    diagnostic: bool = False


@dataclass(frozen=True)
class StatusSensorDesc:
    """Enum sensor: the first (name, field) whose field is non-zero, else idle."""

    key: str
    name: str
    states: tuple[tuple[str, Field], ...]
    idle: str = "Idle"
    icon: str | None = None


@dataclass(frozen=True)
class ModelProfile:
    name: str
    poll: tuple[Block, ...]
    write_blocks: tuple[Block, ...]
    # Read every STATUS_POLL_INTERVAL seconds between full polls (live status)
    fast_poll: tuple[Block, ...] = ()
    numbers: tuple[NumberDesc, ...] = ()
    switches: tuple[SwitchDesc, ...] = ()
    lights: tuple[LightDesc, ...] = ()
    activity_switches: tuple[ActivitySwitchDesc, ...] = ()
    selects: tuple[SelectDesc, ...] = ()
    buttons: tuple[ButtonDesc, ...] = ()
    binary_sensors: tuple[BinarySensorDesc, ...] = ()
    sensors: tuple[SensorDesc, ...] = ()
    status_sensors: tuple[StatusSensorDesc, ...] = ()
    errors: dict[int, str] = field(default_factory=dict)
    error_register: int | None = None
    # In-Wash: writes to the DEFAULT block are mirrored to INUSE (+0x0C) so
    # they take effect at once (behaviour of the original integration).
    mirror_block: Block | None = None
    mirror_offset: int = 0

    def block_for(self, register: int) -> Block:
        for block in self.write_blocks:
            if block.contains(register):
                return block
        return Block(register, 1)


# ─── Roca Seat (Multiclean M4 / C4, In-Wash Calma; system id AC) ────────────

REG_SETTINGS_0 = 0x021F
REG_SETTINGS_1 = 0x0220
REG_TIMEOUTS = 0x0508
REG_INUSE = 0x050C
REG_LIGHT_WINDOW = 0x0542  # night light programme: start, end as (h<<8)|m
REG_OSCILLATION = 0x056D
REG_ERRORS = 0x0600
REG_STATUS = 0x0703  # 0x0703-0x070A live status (also pushed as 0x0701-0x070A)

LEVEL_OPTIONS = {0: "Off", 1: "Low", 2: "Medium", 3: "High"}

ROCA_SEAT = ModelProfile(
    name="Multiclean M4",
    poll=(
        Block(REG_SETTINGS_0, 2),
        Block(REG_TIMEOUTS, 4),
        Block(REG_INUSE, 8),
        Block(REG_OSCILLATION, 1),
        Block(REG_ERRORS, 1),
        Block(REG_STATUS, 8),
        Block(REG_LIGHT_WINDOW, 2),
    ),
    fast_poll=(Block(REG_STATUS, 8),),
    write_blocks=(
        Block(REG_TIMEOUTS, 4),
        Block(REG_INUSE, 8),
        Block(REG_SETTINGS_0, 1),
        Block(REG_SETTINGS_1, 1),
        Block(REG_OSCILLATION, 1),
        Block(REG_LIGHT_WINDOW, 2),
    ),
    selects=(
        SelectDesc("seat_warmer", "Seat warmer", Field(REG_TIMEOUTS), LEVEL_OPTIONS, "mdi:heat-wave", control=True),
    ),
    # The app's "Programming of night light" is what actually switches the
    # light: on with a 00:00-23:59 window = on. "Automatic night light" (021F
    # b6) is a separate sensor-driven mode.
    lights=(
        LightDesc(
            "night_light", "Night light", Field(REG_SETTINGS_1, 3, 1), "mdi:lightbulb-night",
            on_extra=((Field(REG_LIGHT_WINDOW), 0x0000), (Field(REG_LIGHT_WINDOW + 1), 0x173B)),
        ),
    ),
    activity_switches=(
        ActivitySwitchDesc("rear_wash", "Rear wash", Field(0x0707, 1, 3), "0400", "0401", "mdi:water"),
        ActivitySwitchDesc("front_wash", "Front wash", Field(0x0707, 0, 1), "0500", "0501", "mdi:water-outline"),
        ActivitySwitchDesc("dryer", "Dryer", Field(0x0707, 5, 1), "0600", "0601", "mdi:fan"),
    ),
    switches=(
        SwitchDesc(
            "auto_night_light", "Automatic night light", Field(REG_SETTINGS_0, 6, 1), "mdi:lightbulb-auto",
            clear_on_write=(Field(REG_SETTINGS_0, 7, 2),),
        ),
        SwitchDesc("night_light_bowl", "Night light bowl LED", Field(REG_SETTINGS_1, 1, 1), "mdi:lightbulb-outline"),
        SwitchDesc("night_light_ambient", "Night light ambient LED", Field(REG_SETTINGS_1, 0, 1), "mdi:lightbulb-outline"),
        SwitchDesc("seat_warmer_schedule", "Seat warmer schedule", Field(REG_SETTINGS_0, 12, 1), "mdi:calendar-clock"),
        SwitchDesc("silent_mode", "Silent mode", Field(REG_SETTINGS_0, 9, 1), "mdi:volume-off"),
        SwitchDesc("user_sensor", "User sensor", Field(REG_SETTINGS_0, 10, 1), "mdi:motion-sensor"),
        SwitchDesc("rear_auto_dryer", "Rear wash auto dryer", Field(REG_SETTINGS_0, 13, 1), "mdi:fan-auto"),
        SwitchDesc("front_auto_dryer", "Front wash auto dryer", Field(REG_SETTINGS_0, 14, 1), "mdi:fan-auto"),
        SwitchDesc("front_oscillating", "Front wash oscillating", Field(REG_OSCILLATION, 0, 1), "mdi:sine-wave"),
        SwitchDesc("rear_oscillating", "Rear wash oscillating", Field(REG_OSCILLATION, 1, 1), "mdi:sine-wave"),
        SwitchDesc("dryer_oscillating", "Dryer oscillating", Field(REG_OSCILLATION, 2, 1), "mdi:sine-wave"),
        SwitchDesc("front_pulsating", "Front wash pulsating", Field(REG_OSCILLATION, 3, 1), "mdi:pulse"),
        SwitchDesc("rear_pulsating", "Rear wash pulsating", Field(REG_OSCILLATION, 4, 1), "mdi:pulse"),
    ),
    numbers=(
        NumberDesc("water_temperature", "Water temperature", Field(REG_INUSE + 0), 0, 3, icon="mdi:thermometer-water"),
        NumberDesc("dryer_temperature", "Dryer temperature", Field(REG_INUSE + 1), 0, 3, icon="mdi:thermometer"),
        NumberDesc("rear_pressure", "Rear wash pressure", Field(REG_INUSE + 2), 1, 5, icon="mdi:gauge"),
        NumberDesc("front_pressure", "Front wash pressure", Field(REG_INUSE + 3), 1, 5, icon="mdi:gauge"),
        NumberDesc("rear_position", "Rear nozzle position", Field(REG_INUSE + 4), 1, 5, icon="mdi:arrow-left-right"),
        NumberDesc("front_position", "Front nozzle position", Field(REG_INUSE + 5), 1, 5, icon="mdi:arrow-left-right"),
        NumberDesc("dryer_level", "Dryer level", Field(REG_INUSE + 6), 1, 3, icon="mdi:fan"),
        NumberDesc("rear_wash_time", "Rear wash time", Field(REG_TIMEOUTS + 1), 30, 120, 10, "s", "mdi:timer-outline"),
        NumberDesc("front_wash_time", "Front wash time", Field(REG_TIMEOUTS + 2), 30, 120, 10, "s", "mdi:timer-outline"),
        NumberDesc("dryer_time", "Dryer time", Field(REG_TIMEOUTS + 3), 30, 300, 10, "s", "mdi:timer-outline"),
    ),
    buttons=(
        ButtonDesc("cleaning_mode", "Cleaning mode", "000C", "mdi:broom"),
        ButtonDesc("nozzle_clean", "Nozzle clean", "040C", "mdi:spray"),
        ButtonDesc("deep_nozzle_clean", "Deep nozzle clean", "040D", "mdi:auto-fix"),
        ButtonDesc("descaling", "Descaling", "000D", "mdi:water-remove"),
    ),
    binary_sensors=(
        # 0x0706 b0 (the app calls it "standing") is the seat's presence sensor: seen on
        # the seat going on as someone approaches and sits, off ~1 min after they leave.
        # b1 ("seated") stayed 0 the whole time.
        BinarySensorDesc("presence", "Presence", (Field(0x0706, 0, 1),), "occupancy"),
        BinarySensorDesc("problem", "Problem", (Field(REG_ERRORS, 0, 13),), "problem", diagnostic=True),
    ),
    sensors=(
        SensorDesc("time_remaining", "Time remaining", Field(0x070A), "s", "mdi:timer-sand"),
    ),
    status_sensors=(
        StatusSensorDesc(
            "status", "Status",
            (
                ("Rear wash", Field(0x0707, 1, 3)),
                ("Front wash", Field(0x0707, 0, 1)),
                ("Drying", Field(0x0707, 5, 1)),
                ("Nozzle cleaning", Field(0x0707, 4, 1)),
                ("Nozzle cleaning", Field(0x0708, 14, 1)),
                ("Cleaning mode", Field(0x0708, 13, 1)),
                ("Descaling", Field(0x0708, 15, 1)),
                ("Self-check", Field(0x0708, 12, 1)),
            ),
            icon="mdi:toilet",
        ),
    ),
    error_register=REG_ERRORS,
    errors={
        0: "No water", 1: "Pump", 2: "Level sensor", 3: "Water overheat",
        4: "Seat heater", 5: "Water not heating", 6: "Temperature sensor",
        7: "Drying", 8: "User sensor", 9: "Flushing blower", 10: "Water inlet",
        11: "Solenoid valve", 12: "Flushing clog",
    },
)


# ─── In-Wash (system id A1): the original integration's map, unchanged ─────

INWASH_DEFAULTS = 0x0500

INWASH = ModelProfile(
    name="In-Wash",
    poll=(Block(INWASH_DEFAULTS, 8), Block(REG_OSCILLATION, 1)),
    write_blocks=(),
    mirror_block=Block(INWASH_DEFAULTS, 8),
    mirror_offset=0x0C,
    numbers=(
        NumberDesc("water_temperature", "Water temperature", Field(INWASH_DEFAULTS + 0), 0, 3, icon="mdi:thermometer-water"),
        NumberDesc("dryer_temperature", "Air temperature", Field(INWASH_DEFAULTS + 1), 0, 3, icon="mdi:thermometer"),
        NumberDesc("rear_pressure", "Rear wash pressure", Field(INWASH_DEFAULTS + 2), 1, 5, icon="mdi:gauge"),
        NumberDesc("front_pressure", "Front wash pressure", Field(INWASH_DEFAULTS + 3), 1, 5, icon="mdi:gauge"),
        NumberDesc("rear_position", "Rear nozzle position", Field(INWASH_DEFAULTS + 4), 1, 5, icon="mdi:arrow-left-right"),
        NumberDesc("front_position", "Front nozzle position", Field(INWASH_DEFAULTS + 5), 1, 5, icon="mdi:arrow-left-right"),
        NumberDesc("dryer_level", "Air dryer level", Field(INWASH_DEFAULTS + 6), 1, 3, icon="mdi:fan"),
    ),
    switches=(
        SwitchDesc("rear_oscillating", "Rear oscillating", Field(REG_OSCILLATION, 13, 1), "mdi:sine-wave"),
        SwitchDesc("front_oscillating", "Front oscillating", Field(REG_OSCILLATION, 12, 1), "mdi:sine-wave"),
        SwitchDesc("rear_pulsating", "Rear pulsating", Field(REG_OSCILLATION, 9, 1), "mdi:pulse"),
        SwitchDesc("front_pulsating", "Front pulsating", Field(REG_OSCILLATION, 8, 1), "mdi:pulse"),
        SwitchDesc("dryer_oscillating", "Dryer oscillating", Field(REG_OSCILLATION, 14, 1), "mdi:sine-wave"),
    ),
    buttons=(
        ButtonDesc("rear_wash", "Rear wash", "0400", "mdi:water", control=True),
        ButtonDesc("front_wash", "Front wash", "0500", "mdi:water-outline", control=True),
        ButtonDesc("stop", "Stop", "0003", "mdi:stop-circle", control=True),
        ButtonDesc("dryer", "Air dry", "0600", "mdi:fan", control=True),
        ButtonDesc("nozzle_clean", "Nozzle manual clean", "040C", "mdi:spray"),
        ButtonDesc("deep_nozzle_clean", "Nozzle auto clean", "040D", "mdi:auto-fix"),
        ButtonDesc("cleaning_mode", "Cleaning mode", "000C", "mdi:broom"),
        ButtonDesc("descaling", "Descaling", "000D", "mdi:water-remove"),
    ),
)


def pick_profile(system_id: str | None, reference: str | None) -> ModelProfile:
    if (system_id or "").upper() in ROCA_SEAT_SYSTEM_IDS:
        return ROCA_SEAT
    if reference and reference.upper() in ROCA_SEAT_REFERENCES:
        return ROCA_SEAT
    return INWASH
