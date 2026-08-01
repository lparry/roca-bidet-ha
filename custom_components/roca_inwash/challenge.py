"""AES-ECB challenge authentication for Roca InWash devices."""

from __future__ import annotations

import logging

from Crypto.Cipher import AES

from .const import CHALLENGE_KEY

_LOGGER = logging.getLogger(__name__)


def _string_to_hex(s: str) -> str:
    return s.encode("utf-8").hex()


def _xor_hex_strings(a: str, b: str) -> str:
    if len(a) % 2:
        a = "0" + a
    if len(b) % 2:
        b = "0" + b
    result = ""
    for i in range(len(a) // 2):
        byte_a = int(a[2 * i : 2 * i + 2], 16)
        byte_b = int(b[2 * i : 2 * i + 2], 16)
        result += format(byte_a ^ byte_b, "02x")
    return result


def derive_key(mac: str) -> bytes:
    password_hex = _string_to_hex(CHALLENGE_KEY)
    if mac:
        repeated_mac = (mac * ((len(password_hex) // len(mac)) + 1))[: len(password_hex)]
    else:
        repeated_mac = "0" * len(password_hex)
    key_hex = _xor_hex_strings(password_hex, repeated_mac).ljust(32, "0")
    return bytes.fromhex(key_hex)


def decrypt_challenge(encrypted_hex: str, key: bytes) -> str:
    data = bytes.fromhex(encrypted_hex[:32])
    cipher = AES.new(key, AES.MODE_ECB)
    decrypted = cipher.decrypt(data)
    return decrypted.hex()


def encrypt_challenge(plaintext_hex: str, key: bytes) -> str:
    data = bytes.fromhex(plaintext_hex.ljust(32, "0")[:32])
    cipher = AES.new(key, AES.MODE_ECB)
    encrypted = cipher.encrypt(data)
    return encrypted.hex()
