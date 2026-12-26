from collections.abc import Callable
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

COLLECTIONS = "/api/v1/collections"
Login = Callable[..., dict[str, str]]
pytestmark = pytest.mark.usefixtures("three_trials")


def create(api: TestClient, headers: dict[str, str], name: str = "Oncology") -> str:
    response = api.post(COLLECTIONS, json={"name": name}, headers=headers)
    assert response.status_code == 201, response.text
    return f"{COLLECTIONS}/{response.json()['id']}"


def test_save_annotate_and_remove(api: TestClient, login: Login) -> None:
    headers = login()
    url = create(api, headers)
    for _ in range(2):  # saving twice is fine
        saved = api.post(f"{url}/trials", json={"nct_id": "nct00000002"}, headers=headers)
        assert saved.status_code == 204
    api.patch(f"{url}/trials/NCT00000002", json={"note": "Check dosing"}, headers=headers)

    items = api.get(url, headers=headers).json()["items"]
    assert [(i["trial"]["nct_id"], i["note"]) for i in items] == [("NCT00000002", "Check dosing")]
    assert api.get(COLLECTIONS, headers=headers).json()[0]["trial_ids"] == ["NCT00000002"]

    assert api.delete(f"{url}/trials/NCT00000002", headers=headers).status_code == 204
    assert api.get(url, headers=headers).json()["items"] == []


def test_rename_and_unique_names(api: TestClient, login: Login) -> None:
    headers = login()
    create(api, headers, "One")
    url = create(api, headers, "Two")
    assert api.post(COLLECTIONS, json={"name": "One"}, headers=headers).status_code == 409
    assert api.patch(url, json={"name": "One"}, headers=headers).status_code == 409
    renamed = api.patch(url, json={"description": "Notes"}, headers=headers).json()
    assert (renamed["name"], renamed["description"]) == ("Two", "Notes")


def test_other_users_see_nothing(api: TestClient, login: Login) -> None:
    owner, other = login(email="owner@example.com"), login(email="other@example.com")
    url = create(api, owner)
    api.post(f"{url}/trials", json={"nct_id": "NCT00000001"}, headers=owner)

    assert api.get(COLLECTIONS, headers=other).json() == []
    assert api.get(url, headers=other).status_code == 404
    assert api.get(f"{url}/report", headers=other).status_code == 404
    assert api.patch(url, json={"name": "Mine"}, headers=other).status_code == 404
    add = api.post(f"{url}/trials", json={"nct_id": "NCT00000002"}, headers=other)
    assert add.status_code == 404
    assert api.delete(f"{url}/trials/NCT00000001", headers=other).status_code == 404
    assert api.delete(url, headers=other).status_code == 404
    assert api.get(url, headers=owner).status_code == 200


def test_report(api: TestClient, login: Login) -> None:
    headers = login()
    url = create(api, headers, 'Müller "A/B" <review>')
    item = {"nct_id": "NCT00000001", "note": "Primary <comparator>"}
    api.post(f"{url}/trials", json=item, headers=headers)
    response = api.get(f"{url}/report", headers=headers)
    assert response.headers["content-disposition"] == 'attachment; filename="m-ller-a-b-review.pdf"'
    text = PdfReader(BytesIO(response.content)).pages[0].extract_text()
    assert "Müller" in text and "<comparator>" in text


def test_unknown_trial_cannot_be_saved(api: TestClient, login: Login) -> None:
    headers = login()
    url = create(api, headers)
    response = api.post(f"{url}/trials", json={"nct_id": "NCT55555555"}, headers=headers)
    assert response.status_code == 404
