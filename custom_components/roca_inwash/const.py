"""Constants for the Roca integration."""

DOMAIN = "roca_inwash"

# BLE Company Identifier (0x0B1A = 2842 decimal)
MANUFACTURER_ID = 0x0B1A

# ─── GATT Service & Characteristics ────────────────────────────────────────────

SERVICE_UUID = "fabaee02-4910-473c-be46-960948c2f59c"
CHAR_COMMAND_WRITE = "fabae002-4910-473c-be46-960948c2f59c"
CHAR_STATE_NOTIFY = "fabae004-4910-473c-be46-960948c2f59c"
CHAR_DATA_NOTIFY = "fabae006-4910-473c-be46-960948c2f59c"

SERVICE_FWU_UUID = "fabaff02-4910-473c-be46-960948c2f59c"
CHAR_FWU = "fabaf002-4910-473c-be46-960948c2f59c"

# ─── Authentication ────────────────────────────────────────────────────────────

CHALLENGE_KEY = "Ke$cRuNS&MGy2Upb"

# ─── Command Prefixes ─────────────────────────────────────────────────────────

CMD_READ = "0301"
CMD_WRITE = "0302"
CMD_ACTION = "0400"

# ─── System Commands ──────────────────────────────────────────────────────────

CMD_GET_VERSION = "0000"
CMD_GET_PRODUCT_INFO = "0003"
CMD_GET_STATUS = "0005"
CMD_CHALLENGE_DEVICE = "0006"
CMD_CHALLENGE_APP = "0007"

# ─── Max registers per single read ────────────────────────────────────────────

MAX_REGISTERS_PER_COMMAND = 8

# ─── Default timeouts (seconds) ───────────────────────────────────────────────

BLE_COMMAND_TIMEOUT = 5.0
POLL_INTERVAL = 60  # full poll
STATUS_POLL_INTERVAL = 15  # live status (presence, running) between full polls; 5 s may have hung the seat's BLE (22 Dec 2026)
