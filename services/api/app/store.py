from __future__ import annotations

import hashlib
import hmac
import os
from secrets import token_urlsafe

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .database import (
    IdeaRequestRow,
    ProfileRow,
    RunRow,
    SessionLocal,
    TokenRow,
    UserRow,
    initialize_database,
)
from .models import RunRecord, StudentProfile, ValidateRequest, VerdictResult


def _password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return f"{salt.hex()}:{digest.hex()}"


def _password_matches(password: str, encoded: str) -> bool:
    salt_hex, digest_hex = encoded.split(":", 1)
    candidate = _password_hash(password, bytes.fromhex(salt_hex)).split(":", 1)[1]
    return hmac.compare_digest(candidate, digest_hex)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class SqlStore:
    """SQLAlchemy repository backed by PostgreSQL in deployed environments."""

    def __init__(self) -> None:
        initialize_database()

    def register(self, email: str, password: str) -> tuple[str, str]:
        normalized = email.strip().lower()
        user_id = f"user_{token_urlsafe(8)}"
        token = token_urlsafe(32)
        profile = StudentProfile(user_id=user_id)
        try:
            with SessionLocal.begin() as session:
                session.add(
                    UserRow(
                        id=user_id,
                        email=normalized,
                        password_hash=_password_hash(password),
                    )
                )
                session.add(TokenRow(token_hash=_token_hash(token), user_id=user_id))
                session.add(
                    ProfileRow(user_id=user_id, payload=profile.model_dump(mode="json"))
                )
        except IntegrityError as error:
            raise ValueError("email is already registered") from error
        return user_id, token

    def login(self, email: str, password: str) -> tuple[str, str]:
        with SessionLocal() as session:
            user = session.scalar(
                select(UserRow).where(UserRow.email == email.strip().lower())
            )
            if not user or not _password_matches(password, user.password_hash):
                raise ValueError("invalid email or password")
            token = token_urlsafe(32)
            session.add(TokenRow(token_hash=_token_hash(token), user_id=user.id))
            session.commit()
            return user.id, token

    def user_for_token(self, token: str) -> str | None:
        with SessionLocal() as session:
            return session.scalar(
                select(TokenRow.user_id).where(
                    TokenRow.token_hash == _token_hash(token)
                )
            )

    def get_profile(self, user_id: str) -> StudentProfile | None:
        with SessionLocal() as session:
            row = session.get(ProfileRow, user_id)
            return StudentProfile.model_validate(row.payload) if row else None

    def save_profile(self, profile: StudentProfile) -> StudentProfile:
        with SessionLocal.begin() as session:
            row = session.get(ProfileRow, profile.user_id)
            payload = profile.model_dump(mode="json")
            if row:
                row.payload = payload
            else:
                session.add(ProfileRow(user_id=profile.user_id, payload=payload))
        return profile

    def save_run(self, record: RunRecord, original: ValidateRequest | None = None) -> None:
        idea_id = record.result.idea_id if record.result else None
        with SessionLocal.begin() as session:
            if original is not None:
                session.add(IdeaRequestRow(idea_id=idea_id, payload=original.model_dump(mode="json")))
            session.add(
                RunRow(
                    run_id=record.run_id,
                    idea_id=idea_id,
                    status=record.status,
                    payload=record.model_dump(mode="json"),
                )
            )

    def get_run(self, run_id: str) -> RunRecord | None:
        with SessionLocal() as session:
            row = session.get(RunRow, run_id)
            return RunRecord.model_validate(row.payload) if row else None

    def get_request(self, idea_id: str) -> ValidateRequest | None:
        with SessionLocal() as session:
            row = session.get(IdeaRequestRow, idea_id)
            return ValidateRequest.model_validate(row.payload) if row else None

    def list_ideas(self, idea_id: str | None = None) -> list[VerdictResult]:
        with SessionLocal() as session:
            statement = select(RunRow).where(RunRow.idea_id.is_not(None))
            if idea_id:
                statement = statement.where(RunRow.idea_id == idea_id)
            rows = session.scalars(statement.order_by(RunRow.created_at.desc())).all()
            results: list[VerdictResult] = []
            for row in rows:
                record = RunRecord.model_validate(row.payload)
                if record.result:
                    results.append(record.result)
            return results

    def count_runs(self) -> int:
        with SessionLocal() as session:
            return int(session.scalar(select(func.count()).select_from(RunRow)) or 0)

    def count_users(self) -> int:
        with SessionLocal() as session:
            return int(session.scalar(select(func.count()).select_from(UserRow)) or 0)


store = SqlStore()
