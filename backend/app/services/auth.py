"""Accounts and login sessions."""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import AuthenticationError, ConflictError, NotFoundError
from app.models import RefreshToken, Role, User
from app.schemas.auth import RegisterRequest, UserUpdate
from app.security import hash_password, hash_token, new_refresh_token, verify_password

logger = logging.getLogger(__name__)


def register(db: Session, data: RegisterRequest, role: Role = Role.VIEWER) -> User:
    user = User(
        email=data.email,
        full_name=data.full_name,
        password_hash=hash_password(data.password),
        role=role.value,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        # Rely on the unique constraint: checking first would leave a race between two sign-ups.
        db.rollback()
        raise ConflictError("An account with this email already exists.") from exc
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    valid = verify_password(password, user.password_hash if user else None)
    if user is None or not valid or not user.is_active:
        raise AuthenticationError("The email or password is incorrect.")
    return user


def issue_refresh_token(db: Session, user: User, family_id: uuid.UUID | None = None) -> str:
    token = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id or uuid.uuid4(),
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + timedelta(days=get_settings().refresh_token_days),
        )
    )
    db.commit()
    return token


def rotate_refresh_token(db: Session, token: str) -> tuple[User, str]:
    """Swap a refresh token for a new one. Each token works once.

    If a token that was already used comes back, someone copied it: either the thief or the owner is
    holding the old one. We cannot tell which, so every token from that login is revoked.
    """
    now = datetime.now(UTC)
    # The row lock makes two simultaneous uses of one token run one after the other.
    row = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(token)).with_for_update()
    )
    expired = AuthenticationError("Your session has expired. Log in again.")
    if row is None or row.expires_at <= now:
        raise expired
    if row.revoked_at is not None:
        logger.warning("refresh token reused", extra={"user_id": row.user_id})
        _revoke_family(db, row.family_id)
        raise expired

    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise expired
    row.revoked_at = now
    return user, issue_refresh_token(db, user, row.family_id)


def end_session(db: Session, token: str) -> None:
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(token)))
    if row:
        _revoke_family(db, row.family_id)


def _revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()


def update_user(db: Session, user_id: uuid.UUID, data: UserUpdate, acting: User) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("There is no such user.")
    if user.id == acting.id:
        # Also guarantees that at least one active admin always remains.
        raise ConflictError("You cannot change your own role or deactivate yourself.")
    if data.role is not None:
        user.role = data.role.value
    if data.is_active is not None:
        user.is_active = data.is_active
    db.commit()
    return user
