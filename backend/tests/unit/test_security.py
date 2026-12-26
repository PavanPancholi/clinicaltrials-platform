import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import ValidationError

from app.config import INSECURE_DEV_SECRET, Settings
from app.errors import AuthenticationError
from app.security import create_access_token, hash_password, read_access_token, verify_password


def test_password_round_trip() -> None:
    hashed = hash_password("correct horse battery")
    assert "correct" not in hashed
    assert verify_password("correct horse battery", hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password("anything", None)


def test_access_token_round_trip() -> None:
    user_id = uuid.uuid4()
    assert read_access_token(create_access_token(user_id)) == user_id


@pytest.mark.parametrize(
    ("claims", "secret"),
    [
        ({"type": "access", "exp": datetime.now(UTC) - timedelta(seconds=1)}, INSECURE_DEV_SECRET),
        ({"type": "other"}, INSECURE_DEV_SECRET),
        ({"type": "access"}, "a-different-secret-a-different-secret"),
    ],
    ids=["expired", "wrong type", "wrong signature"],
)
def test_bad_tokens_are_rejected(claims: dict[str, object], secret: str) -> None:
    payload = {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) + timedelta(hours=1), **claims}
    with pytest.raises(AuthenticationError):
        read_access_token(jwt.encode(payload, secret, algorithm="HS256"))


def test_production_refuses_the_development_secret() -> None:
    with pytest.raises(ValidationError, match="CTIP_JWT_SECRET"):
        Settings(environment="production", jwt_secret=INSECURE_DEV_SECRET)
