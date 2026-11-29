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
    MemberOut,
    ProfileExportOut,
    ProfileOut,
    ProfileUpdateIn,
    SensitivityLevel,
)


def derive_sensitivity_level(members: list[MemberOut]) -> SensitivityLevel:
    """Derive household sensitivity level from member age bands and health flags."""
    for m in members:
        if (
            m.age_band in ("0-5", "6-12", "60+")
            or m.pregnant
            or m.respiratory
            or m.cardiac
        ):
            return "elevated"
    return "general"


def derive_alert_threshold(sensitivity_level: SensitivityLevel) -> int:
    """Return default AQI alert threshold (100 elevated, 200 general)."""
    return 100 if sensitivity_level == "elevated" else 200


def _has_active_consent(consents: list[ConsentOut], consent_type: ConsentType) -> bool:
    matching = [c for c in consents if c.type == consent_type]
    if not matching:
        return False
    return matching[-1].granted


def hash_device_secret(device_secret: str) -> str:
    """Hash a client-held device secret with SHA-256 for server-side verification."""
    return hashlib.sha256(device_secret.encode("utf-8")).hexdigest()


class ProfileService:
    """Business logic for profile, consent enforcement, encryption, export, and deletion."""

    def __init__(self, repo: ProfileRepository) -> None:
        self.repo = repo

    async def create_anonymous_user(self) -> tuple[StoredUser, str]:
        device_secret = secrets.token_urlsafe(32)
        user = await self.repo.create_user(
            anonymous=True,
            device_secret_hash=hash_device_secret(device_secret),
        )
        return user, device_secret

    async def verify_device_secret(
        self, user_id: UUID, device_secret: str
    ) -> StoredUser:
        user = await self.repo.get_user(user_id)
        if user is None or user.device_secret_hash is None:
            raise HTTPException(status_code=401, detail="Invalid or revoked session.")
        candidate = hash_device_secret(device_secret)
        if not hmac.compare_digest(candidate, user.device_secret_hash):
            raise HTTPException(
                status_code=401, detail="Invalid or revoked device secret."
            )
        return user

    async def record_consent(self, user_id: UUID, consent: ConsentIn) -> ConsentOut:
        user = await self.repo.get_user(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found.")
        record = await self.repo.add_consent(user_id, consent)
        # Consent withdrawal removes the covered data immediately
        if not consent.granted:
            if consent.type == "location":
                await self.repo.clear_locations(user_id)
            elif consent.type == "health_sensitivity":
                await self.repo.clear_member_sensitivity(user_id)
        return record

    async def get_consents(self, user_id: UUID) -> list[ConsentOut]:
        user = await self.repo.get_user(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found.")
        return await self.repo.get_consents(user_id)

    async def get_profile(self, user_id: UUID) -> ProfileOut:
        user = await self.repo.get_user(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found.")
        return self._to_profile_out(user)

    async def update_profile(
        self, user_id: UUID, payload: ProfileUpdateIn
    ) -> ProfileOut:
        user = await self.repo.get_user(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found.")

        consents = await self.repo.get_consents(user_id)

        # Enforce explicit consent at write time (R2.5, R14.7)
        if payload.locations and not _has_active_consent(consents, "location"):
            raise HTTPException(
                status_code=403,
                detail="Explicit 'location' consent is required before saving locations.",
            )

        # DPDP Act 2023: households with children under 13 default to on-device member storage
        # unless explicit parental confirmation (child_data_confirmed=True) is provided.
        has_under_13 = any(m.age_band in ("0-5", "6-12") for m in payload.members)
        device_only_members = has_under_13 and not payload.child_data_confirmed

        if device_only_members:
            encrypted_members: list[StoredMember] = []
        else:
            has_sensitivity_flags = any(
                m.pregnant is not None
                or m.respiratory is not None
                or m.cardiac is not None
                for m in payload.members
            )
            if has_sensitivity_flags and not _has_active_consent(
                consents, "health_sensitivity"
            ):
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "Explicit 'health_sensitivity' consent is required "
                        "before saving health sensitivity flags."
                    ),
                )

            encrypted_members = [
                StoredMember(
                    id=uuid4(),
                    age_band=m.age_band,
                    pregnant_enc=encrypt_bool(m.pregnant),
                    respiratory_enc=encrypt_bool(m.respiratory),
                    cardiac_enc=encrypt_bool(m.cardiac),
                )
                for m in payload.members
            ]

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
        profile = await self.get_profile(user_id)
        return ProfileExportOut(exported_at=datetime.now(UTC), profile=profile)

    async def delete_profile(self, user_id: UUID) -> DeleteProfileOut:
        deleted = await self.repo.delete_user_cascade(user_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="User not found.")
        return DeleteProfileOut(
            deleted=True, user_id=user_id, backup_purge_within_days=30
        )

    def _to_profile_out(self, user: StoredUser) -> ProfileOut:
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
