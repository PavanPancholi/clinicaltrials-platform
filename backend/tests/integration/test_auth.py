from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Role, User
from tests.integration.conftest import PASSWORD

AUTH = "/api/v1/auth"
ACCOUNT = {"email": "Ada@Example.com", "full_name": "Ada", "password": PASSWORD}
Login = Callable[..., dict[str, str]]


def test_register_then_use_the_session(api: TestClient) -> None:
    response = api.post(f"{AUTH}/register", json=ACCOUNT)
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "viewer"
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie

    token = response.json()["access_token"]
    me = api.get(f"{AUTH}/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "ada@example.com"


def test_a_role_cannot_be_chosen_at_sign_up(api: TestClient) -> None:
    response = api.post(f"{AUTH}/register", json={**ACCOUNT, "role": "admin"})
    assert response.json()["user"]["role"] == "viewer"


def test_email_is_unique_regardless_of_case(api: TestClient) -> None:
    api.post(f"{AUTH}/register", json=ACCOUNT)
    response = api.post(f"{AUTH}/register", json={**ACCOUNT, "email": "ADA@example.com"})
    assert response.status_code == 409


def test_wrong_password_and_unknown_email_look_the_same(api: TestClient) -> None:
    api.post(f"{AUTH}/register", json=ACCOUNT)
    wrong = api.post(f"{AUTH}/login", json={"email": ACCOUNT["email"], "password": "nope"})
    unknown = api.post(f"{AUTH}/login", json={"email": "x@example.com", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_validation_errors_do_not_echo_the_password(api: TestClient) -> None:
    response = api.post(f"{AUTH}/register", json={**ACCOUNT, "password": "short-pw"})
    assert response.status_code == 422
    assert "short-pw" not in response.text


def test_refresh_rotates_and_reuse_revokes_the_whole_login(api: TestClient) -> None:
    api.post(f"{AUTH}/register", json=ACCOUNT)
    stolen = api.cookies["ctip_refresh"]
    assert api.post(f"{AUTH}/refresh").status_code == 200
    current = api.cookies["ctip_refresh"]
    assert current != stolen

    # The thief replays the old token, which also ends the owner's session.
    api.cookies.clear()
    header = {"Cookie": f"ctip_refresh={stolen}"}
    assert api.post(f"{AUTH}/refresh", headers=header).status_code == 401
    header = {"Cookie": f"ctip_refresh={current}"}
    assert api.post(f"{AUTH}/refresh", headers=header).status_code == 401


def test_logout_ends_the_session_on_the_server(api: TestClient) -> None:
    api.post(f"{AUTH}/register", json=ACCOUNT)
    token = api.cookies["ctip_refresh"]
    assert api.post(f"{AUTH}/logout").status_code == 204
    header = {"Cookie": f"ctip_refresh={token}"}
    assert api.post(f"{AUTH}/refresh", headers=header).status_code == 401


def test_deactivation_takes_effect_at_once(api: TestClient, login: Login, db: Session) -> None:
    headers = login()
    db.execute(update(User).values(is_active=False))
    db.commit()
    assert api.get(f"{AUTH}/me", headers=headers).status_code == 401


def test_admin_changes_roles_but_not_their_own(api: TestClient, login: Login) -> None:
    viewer, admin = login(), login(Role.ADMIN)
    users = api.get("/api/v1/admin/users", headers=admin).json()["items"]
    ids = {u["role"]: u["id"] for u in users}

    promoted = api.patch(
        f"/api/v1/admin/users/{ids['viewer']}", json={"role": "researcher"}, headers=admin
    )
    assert promoted.json()["role"] == "researcher"
    assert api.get("/api/v1/imports", headers=viewer).status_code == 200

    own = api.patch(f"/api/v1/admin/users/{ids['admin']}", json={"role": "viewer"}, headers=admin)
    assert own.status_code == 409


def test_role_requirements(api: TestClient, login: Login) -> None:
    viewer, researcher = login(), login(Role.RESEARCHER)
    assert api.get("/api/v1/imports").status_code == 401
    assert api.get("/api/v1/imports", headers=viewer).status_code == 403
    assert api.get("/api/v1/imports", headers=researcher).status_code == 200
    assert api.get("/api/v1/admin/users", headers=researcher).status_code == 403
