from __future__ import annotations

import base64
import binascii
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_AAD = b"sadhana-labs/github-pat:v1"
_PREFIX = "v1:"
_KEY_BYTES = 32
_NONCE_BYTES = 12


class TokenEncryptionError(ValueError):
    pass


def _key_from_setting(value: str | None) -> bytes:
    if value is None:
        raise TokenEncryptionError("Token encryption is not configured.")
    try:
        key = base64.b64decode(value, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as error:
        raise TokenEncryptionError("TOKEN_ENCRYPTION_KEY must be URL-safe base64.") from error
    if len(key) != _KEY_BYTES:
        raise TokenEncryptionError("TOKEN_ENCRYPTION_KEY must decode to exactly 32 bytes.")
    return key


def encrypt_token(token: str, key_setting: str | None) -> str:
    key = _key_from_setting(key_setting)
    nonce = secrets.token_bytes(_NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, token.encode("utf-8"), _AAD)
    return _PREFIX + base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def decrypt_token(envelope: str, key_setting: str | None) -> str:
    key = _key_from_setting(key_setting)
    if not envelope.startswith(_PREFIX):
        raise TokenEncryptionError("The stored token uses an unsupported encryption version.")
    try:
        payload = base64.b64decode(
            envelope.removeprefix(_PREFIX),
            altchars=b"-_",
            validate=True,
        )
        if len(payload) <= _NONCE_BYTES:
            raise ValueError("The stored token envelope is incomplete.")
        token = AESGCM(key).decrypt(payload[:_NONCE_BYTES], payload[_NONCE_BYTES:], _AAD)
        return token.decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, InvalidTag, ValueError) as error:
        raise TokenEncryptionError("The stored token could not be decrypted.") from error
