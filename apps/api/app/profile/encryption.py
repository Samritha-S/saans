import base64
import binascii
import json
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

_PLACEHOLDER_KEY = "change-me-32-byte-base64-key"


class EncryptionConfigError(RuntimeError):
    """Raised when application-level encryption keys are missing or invalid (fail closed)."""


@dataclass(frozen=True)
class KeyRing:
    """Active key ID and mapping of key_id -> Fernet cipher for key rotation."""

    active_key_id: str
    ciphers: dict[str, Fernet]


def _validate_fernet_key(raw_key: str) -> Fernet:
    if not raw_key or raw_key == _PLACEHOLDER_KEY:
        raise EncryptionConfigError(
            "PROFILE_ENCRYPTION_KEY is missing or set to the insecure placeholder."
        )
    try:
        decoded = base64.urlsafe_b64decode(raw_key.encode("ascii"))
    except (binascii.Error, ValueError) as exc:
        raise EncryptionConfigError(
            "PROFILE_ENCRYPTION_KEY must be valid URL-safe base64."
        ) from exc
    if len(decoded) != 32:
        raise EncryptionConfigError(
            "PROFILE_ENCRYPTION_KEY must decode to exactly 32 bytes for Fernet."
        )
    return Fernet(raw_key.encode("ascii"))


def load_keyring() -> KeyRing:
    """Load encryption key ring from environment settings; fail closed if unconfigured."""
    settings = get_settings()
    ciphers: dict[str, Fernet] = {}

    keys_json = getattr(settings, "profile_encryption_keys_json", "")
    if keys_json:
        try:
            parsed = json.loads(keys_json)
        except json.JSONDecodeError as exc:
            raise EncryptionConfigError(
                "PROFILE_ENCRYPTION_KEYS_JSON is invalid JSON."
            ) from exc
        if not isinstance(parsed, dict) or not parsed:
            raise EncryptionConfigError(
                "PROFILE_ENCRYPTION_KEYS_JSON must be a non-empty map."
            )
        for kid, k_val in parsed.items():
            ciphers[str(kid)] = _validate_fernet_key(str(k_val))

    active_id = getattr(settings, "profile_encryption_key_id", "k1") or "k1"
    if (
        settings.profile_encryption_key
        and settings.profile_encryption_key != _PLACEHOLDER_KEY
    ):
        ciphers[active_id] = _validate_fernet_key(settings.profile_encryption_key)

    if active_id not in ciphers:
        raise EncryptionConfigError(
            f"Active encryption key '{active_id}' is not configured. Failing closed."
        )

    return KeyRing(active_key_id=active_id, ciphers=ciphers)


def encrypt_bool(value: bool | None) -> str | None:
    """Encrypt an optional boolean sensitivity flag with key_id prefix for rotation."""
    if value is None:
        return None
    ring = load_keyring()
    cipher = ring.ciphers[ring.active_key_id]
    token = cipher.encrypt(b"1" if value else b"0").decode("ascii")
    return f"{ring.active_key_id}:{token}"


def decrypt_bool(ciphertext: str | None) -> bool | None:
    """Decrypt an optional boolean sensitivity flag using its embedded key_id."""
    if ciphertext is None:
        return None
    if ":" not in ciphertext:
        raise EncryptionConfigError(
            "Malformed encrypted sensitivity value (missing key_id)."
        )
    key_id, token = ciphertext.split(":", 1)
    ring = load_keyring()
    cipher = ring.ciphers.get(key_id)
    if cipher is None:
        raise EncryptionConfigError(
            f"Unknown encryption key_id '{key_id}' for decryption."
        )
    try:
        plain = cipher.decrypt(token.encode("ascii"))
    except InvalidToken as exc:
        raise EncryptionConfigError("Failed to decrypt sensitivity field.") from exc
    return plain == b"1"
