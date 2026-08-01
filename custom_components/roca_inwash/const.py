"""Constants for Roca InWash integration."""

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
CMD_GET_FW_DATE = "0001"
CMD_GET_FW_TIME = "0002"
CMD_GET_PRODUCT_INFO = "0003"
CMD_RESET = "0004"
CMD_GET_STATUS = "0005"
CMD_CHALLENGE_DEVICE = "0006"
CMD_CHALLENGE_APP = "0007"
CMD_BUS_TREE = "0300"

# ─── State Channel Flags ──────────────────────────────────────────────────────

STATE_COMMAND_PENDING = 0
STATE_EXEC_OK = 1
STATE_EXEC_ERROR = 2
STATE_DATA_NOTIFY = 3
STATE_STATUS_NOTIFY = 4

# ─── Node Addresses ───────────────────────────────────────────────────────────

NODE_SYSTEM = "00"
NODE_WASH = "0A"
NODE_SEAT = "14"
NODE_DRYER = "15"
NODE_DEODORIZER = "16"
NODE_LIGHT = "17"
NODE_FLUSH = "18"
NODE_PRESENCE = "28"
NODE_WIFI = "8C"
NODE_GATEWAY = "A0"

# ─── System ID to Product Type ────────────────────────────────────────────────

SYSTEM_ID_MAP = {
    "A1": "InWash",
    "A2": "L20",
    "A5": "UF",
    "AB": "LOFT-E",
}

SYSTEM_ID_WHITELIST = ["A0", "A1", "A2", "A3", "A4", "A5", "A7", "A8", "A9", "AA", "AB"]

# ─── Max registers per single read ────────────────────────────────────────────

MAX_REGISTERS_PER_COMMAND = 8

# ─── Default timeouts (seconds) ───────────────────────────────────────────────

BLE_CONNECT_TIMEOUT = 10.0
BLE_COMMAND_TIMEOUT = 5.0
BLE_AUTH_TIMEOUT = 10.0
POLL_INTERVAL = 30
