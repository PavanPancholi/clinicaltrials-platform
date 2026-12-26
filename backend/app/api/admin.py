import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import Admin, DbSession
from app.models import User
from app.schemas.auth import UserOut, UserUpdate
from app.schemas.common import Page
from app.services import auth

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users")
def list_users(
    _: Admin,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> Page[UserOut]:
    total = db.scalar(select(func.count()).select_from(User)) or 0
    users = db.scalars(
        select(User)
        .order_by(User.created_at, User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return Page(
        items=[UserOut.model_validate(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/users/{user_id}")
def update_user(user_id: uuid.UUID, data: UserUpdate, admin: Admin, db: DbSession) -> UserOut:
    """Change a user's role or deactivate them. Admins cannot change themselves."""
    return UserOut.model_validate(auth.update_user(db, user_id, data, admin))
