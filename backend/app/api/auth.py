from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response

from app.api.deps import CurrentUser, DbSession, limit_auth_attempts
from app.config import get_settings
from app.errors import AuthenticationError
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, SessionOut, UserOut
from app.security import create_access_token
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])
_COOKIE = "ctip_refresh"
_COOKIE_PATH = "/api/v1/auth"
RefreshCookie = Annotated[str | None, Cookie(alias=_COOKIE)]


def _start_session(response: Response, user: User, refresh_token: str) -> SessionOut:
    settings = get_settings()
    # JavaScript cannot read this cookie, and other sites cannot make the browser send it.
    response.set_cookie(
        _COOKIE,
        refresh_token,
        max_age=settings.refresh_token_days * 86400,
        path=_COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    return SessionOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/register", status_code=201, dependencies=[Depends(limit_auth_attempts)])
def register(data: RegisterRequest, response: Response, db: DbSession) -> SessionOut:
    """Create an account with the viewer role and log in."""
    user = auth.register(db, data)
    return _start_session(response, user, auth.issue_refresh_token(db, user))


@router.post("/login", dependencies=[Depends(limit_auth_attempts)])
def login(data: LoginRequest, response: Response, db: DbSession) -> SessionOut:
    """Return a short-lived access token and set the refresh token as an HttpOnly cookie."""
    user = auth.authenticate(db, data.email, data.password)
    return _start_session(response, user, auth.issue_refresh_token(db, user))


@router.post("/refresh")
def refresh(response: Response, db: DbSession, token: RefreshCookie = None) -> SessionOut:
    """Exchange the refresh cookie for a new access token. Each refresh token works once."""
    if token is None:
        raise AuthenticationError("You are not logged in.")
    user, new_token = auth.rotate_refresh_token(db, token)
    return _start_session(response, user, new_token)


@router.post("/logout", status_code=204)
def logout(response: Response, db: DbSession, token: RefreshCookie = None) -> None:
    if token:
        auth.end_session(db, token)
    response.delete_cookie(_COOKIE, path=_COOKIE_PATH)


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
