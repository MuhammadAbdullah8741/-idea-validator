from __future__ import annotations

import hashlib
import json
import os
from typing import Any

from cryptography.fernet import Fernet, InvalidToken


def canonical_json(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")


class ArtifactCipher:
    def __init__(self, key: str | None = None) -> None:
        value = key if key is not None else os.getenv("ARTIFACT_ENCRYPTION_KEY")
        if not value:
            raise RuntimeError("ARTIFACT_ENCRYPTION_KEY is not configured")
        try:
            self.fernet = Fernet(value.encode())
        except (ValueError, TypeError) as exc:
            raise RuntimeError("ARTIFACT_ENCRYPTION_KEY is invalid") from exc

    def encrypt(self, payload: dict[str, Any]) -> tuple[str, str]:
        plaintext = canonical_json(payload)
        digest = hashlib.sha256(plaintext).hexdigest()
        return self.fernet.encrypt(plaintext).decode(), digest

    def decrypt(self, ciphertext: str, expected_hash: str) -> dict[str, Any]:
        try:
            plaintext = self.fernet.decrypt(ciphertext.encode())
        except InvalidToken as exc:
            raise ValueError("artifact authentication failed") from exc
        digest = hashlib.sha256(plaintext).hexdigest()
        if digest != expected_hash:
            raise ValueError("artifact integrity hash mismatch")
        payload = json.loads(plaintext)
        if not isinstance(payload, dict):
            raise ValueError("artifact payload is not an object")
        return payload
