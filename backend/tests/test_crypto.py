from __future__ import annotations

import base64

import pytest

from app.core.crypto import TokenEncryptionError, decrypt_token, encrypt_token

KEY = base64.urlsafe_b64encode(b"a" * 32).decode("ascii")


def test_token_envelope_is_authenticated_and_round_trips() -> None:
    envelope = encrypt_token("github_pat_test-token-never-return-this", KEY)

    assert envelope.startswith("v1:")
    assert "github_pat_test-token-never-return-this" not in envelope
    assert decrypt_token(envelope, KEY) == "github_pat_test-token-never-return-this"


def test_token_encryption_rejects_bad_keys_and_tampered_envelopes() -> None:
    envelope = encrypt_token("secret", KEY)

    with pytest.raises(TokenEncryptionError, match="32 bytes"):
        encrypt_token("secret", "AA==")
    with pytest.raises(TokenEncryptionError, match="could not be decrypted"):
        decrypt_token(envelope, base64.urlsafe_b64encode(b"b" * 32).decode("ascii"))
