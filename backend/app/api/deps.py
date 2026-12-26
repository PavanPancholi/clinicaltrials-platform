"""Shared FastAPI dependencies: sessions, the current user, roles and rate limits."""

from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ctgov.client import CtGovClient
from app.db import get_db
from app.errors import AuthenticationError, PermissionDeniedError
from app.models import Role, User
from app.rate_limit import check_rate_limit
from app.security import read_access_token

DbSession = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def get_current_user(
    db: DbSession, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    if credentials is None:
        raise AuthenticationError("Log in to do this.", headers={"WWW-Authenticate": "Bearer"})
    # Load the user every time instead of trusting a role inside the token, so that a role change
    # or deactivation takes effect at once.
    user = db.get(User, read_access_token(credentials.credentials))
    if user is None or not user.is_active:
        raise AuthenticationError("This account is no longer active.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(minimum: Role) -> Callable[[User], User]:
    def dependency(user: CurrentUser) -> User:
        if Role(user.role).rank < minimum.rank:
            raise PermissionDeniedError(f"This needs the {minimum.value} role.")
        return user

    return dependency


Researcher = Annotated[User, Depends(require_role(Role.RESEARCHER))]
Admin = Annotated[User, Depends(require_role(Role.ADMIN))]


def limit_requests(request: Request) -> None:
    check_rate_limit("api", _client_ip(request), get_settings().rate_limit_per_minute)


def limit_auth_attempts(request: Request) -> None:
    """A much lower limit on password endpoints, to slow down password guessing."""
    check_rate_limit("auth", _client_ip(request), get_settings().auth_rate_limit_per_minute)


def get_ctgov_client() -> Iterator[CtGovClient]:
    # A person is waiting for this one, so give up sooner than a background import does.
    with CtGovClient(max_attempts=2) as client:
        yield client


CtGov = Annotated[CtGovClient, Depends(get_ctgov_client)]
