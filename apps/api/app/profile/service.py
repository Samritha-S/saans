"""Business logic for household profiles, DPDP consent enforcement, encryption, and deletion."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.profile.encryption import decrypt_bool, encrypt_bool
from app.profile.repository import ProfileRepository, StoredMember, StoredUser
from app.profile.schemas import (
    ConsentIn,
    ConsentOut,
    ConsentType,
    DeleteProfileOut,
    MemberIn,
    MemberOut,
    ProfileExportOut,
    ProfileOut,
    ProfileUpdateIn,
    SensitivityLevel,
)

ELEVATED_THRESHOLD_AQI = 100
GENERAL_THRESHOLD_AQI = 200
CHILD_AGE_BANDS = ("0-5", "6-12")
SENSITIVE_AGE_BANDS = ("0-5", "6-12", "60+")


def derive_sensitivity_level(members: list[MemberOut]) -> SensitivityLevel:
    """Derive household sensitivity level from member age bands and health flags."""
    for m in members:
        if m.age_band in SENSITIVE_AGE_BANDS or m.pregnant or m.respiratory or m.cardiac:
            return "elevated"
    return "general"


def derive_alert_threshold(sensitivity_level: SensitivityLevel) -> int:
    """Return default AQI alert threshold (100 elevated, 200 general)."""
    return ELEVATED_THRESHOLD_AQI if sensitivity_level == "elevated" else GENERAL_THRESHOLD_AQI


def _has_active_consent(consents: list[ConsentOut], consent_type: ConsentType) -> bool:
    """Return True if the latest consent record for consent_type is granted."""
    matching = [c for c in consents if c.type == consent_type]
    if not matching:
        return False
    return matching[-1].granted


def hash_device_secret(device_secret: str) -> str:
    """Hash a client-held device secret with SHA-256 for server-side verification."""
    return hashlib.sha256(device_secret.encode("utf-8")).hexdigest()


def _encrypt_members_with_consent(
    members: list[MemberIn],
    consents: list[ConsentOut],
    *,
    child_data_confirmed: bool,
) -> tuple[list[StoredMember], bool]:
    """Validate health consent and encrypt member sensitivity flags (DPDP under-13 rule)."""
    has_under_13 = any(m.age_band in CHILD_AGE_BANDS for m in members)
    device_only_members = has_under_13 and not child_data_confirmed
    if device_only_members:
        return [], True

    has_sensitivity_flags = any(
        m.pregnant is not None or m.respiratory is not None or m.cardiac is not None
        for m in members
    )
    if has_sensitivity_flags and not _has_active_consent(consents, "health_sensitivity"):
        raise HTTPException(
            status_code=403,
            detail=(
                "Explicit 'health_sensitivity' consent is required "
                "before saving health sensitivity flags."
            ),
        )

    encrypted = [
        StoredMember(
            id=uuid4(),
            age_band=m.age_band,
            pregnant_enc=encrypt_bool(m.pregnant),
            respiratory_enc=encrypt_bool(m.respiratory),
            cardiac_enc=encrypt_bool(m.cardiac),
        )
        for m in members
    ]
    return encrypted, False


class ProfileService:
    """Business logic for profile, consent enforcement, encryption, export, and deletion."""

    def __init__(self, repo: ProfileRepository) -> None:
        """Initialize ProfileService with a ProfileRepository implementation."""
        self.repo = repo

    async def _require_user(self, user_id: UUID) -> StoredUser:
        """Return user by UUID or raise HTTP 404."""
        user = await self.repo.get_user(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found.")
        return user

    async def create_anonymous_user(self) -> tuple[StoredUser, str]:
        """Create an anonymous user and return (StoredUser, raw_device_secret)."""
        device_secret = secrets.token_urlsafe(32)
        user = await self.repo.create_user(
            anonymous=True,
            device_secret_hash=hash_device_secret(device_secret),
        )
        return user, device_secret

    async def verify_device_secret(self, user_id: UUID, device_secret: str) -> StoredUser:
        """Verify a client-held device secret in constant time or raise HTTP 401."""
        user = await self.repo.get_user(user_id)
        if user is None or user.device_secret_hash is None:
            raise HTTPException(status_code=401, detail="Invalid or revoked session.")
        candidate = hash_device_secret(device_secret)
        if not hmac.compare_digest(candidate, user.device_secret_hash):
            raise HTTPException(status_code=401, detail="Invalid or revoked device secret.")
        return user

    async def record_consent(self, user_id: UUID, consent: ConsentIn) -> ConsentOut:
        """Record a consent grant or withdrawal and immediately purge withdrawn data."""
        await self._require_user(user_id)
        record = await self.repo.add_consent(user_id, consent)
        if not consent.granted:
            if consent.type == "location":
                await self.repo.clear_locations(user_id)
            elif consent.type == "health_sensitivity":
                await self.repo.clear_member_sensitivity(user_id)
        return record

    async def get_consents(self, user_id: UUID) -> list[ConsentOut]:
        """Return all consent records for user_id."""
        await self._require_user(user_id)
        return await self.repo.get_consents(user_id)

    async def get_profile(self, user_id: UUID) -> ProfileOut:
        """Return decrypted household profile for user_id."""
        user = await self._require_user(user_id)
        return self._to_profile_out(user)

    async def update_profile(self, user_id: UUID, payload: ProfileUpdateIn) -> ProfileOut:
        """Validate consents, encrypt member flags, and update household profile."""
        await self._require_user(user_id)
        consents = await self.repo.get_consents(user_id)

        if payload.locations and not _has_active_consent(consents, "location"):
            raise HTTPException(
                status_code=403,
                detail="Explicit 'location' consent is required before saving locations.",
            )

        encrypted_members, device_only_members = _encrypt_members_with_consent(
            payload.members,
            consents,
            child_data_confirmed=payload.child_data_confirmed,
        )
        updated = await self.repo.upsert_profile(
            user_id,
            language=payload.language,
            quiet_start=payload.quiet_start,
            quiet_end=payload.quiet_end,
            household_size=payload.household_size,
            members=encrypted_members,
            device_only_members=device_only_members,
            lifestyle=payload.lifestyle,
            locations=payload.locations,
        )
        return self._to_profile_out(updated)

    async def export_profile(self, user_id: UUID) -> ProfileExportOut:
        """Export full household profile and consent records with UTC timestamp."""
        profile = await self.get_profile(user_id)
        return ProfileExportOut(exported_at=datetime.now(UTC), profile=profile)

    async def delete_profile(self, user_id: UUID) -> DeleteProfileOut:
        """Permanently delete user and all cascading records."""
        deleted = await self.repo.delete_user_cascade(user_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="User not found.")
        return DeleteProfileOut(deleted=True, user_id=user_id, backup_purge_within_days=30)

    def _to_profile_out(self, user: StoredUser) -> ProfileOut:
        """Decrypt StoredUser members and compute sensitivity level and alert threshold."""
        members_out = [
            MemberOut(
                id=m.id,
                age_band=m.age_band,
                pregnant=decrypt_bool(m.pregnant_enc),
                respiratory=decrypt_bool(m.respiratory_enc),
                cardiac=decrypt_bool(m.cardiac_enc),
            )
            for m in user.members
        ]
        sensitivity = derive_sensitivity_level(members_out)
        threshold = derive_alert_threshold(sensitivity)
        return ProfileOut(
            user_id=user.id,
            anonymous=user.anonymous,
            language=user.language,
            quiet_start=user.quiet_start,
            quiet_end=user.quiet_end,
            household_size=user.household_size,
            members=members_out,
            device_only_members=user.device_only_members,
            lifestyle=user.lifestyle,
            locations=user.locations,
            sensitivity_level=sensitivity,
            alert_threshold_aqi=threshold,
            consents=user.consents,
        )
