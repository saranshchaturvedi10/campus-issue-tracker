import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture
def client(tmp_path):
    # Use a fresh temporary database for every test
    main.DB_NAME = str(tmp_path / "test.db")
    main.init_db()
    return TestClient(main.app)


def register_and_login(client, username, password="secret123"):
    client.post("/register", json={"username": username, "password": password})
    response = client.post("/login", data={"username": username, "password": password})
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_admin(username):
    conn = main.get_connection()
    conn.execute("UPDATE users SET role='admin' WHERE username=?", (username,))
    conn.commit()
    conn.close()


def create_ticket(client, headers, title, description="details"):
    return client.post(
        "/tickets", json={"title": title, "description": description}, headers=headers
    ).json()


def test_register_success(client):
    response = client.post(
        "/register", json={"username": "alice", "password": "secret123"}
    )
    assert response.status_code == 200
    assert response.json()["role"] == "student"


def test_register_duplicate_username(client):
    client.post("/register", json={"username": "alice", "password": "secret123"})
    response = client.post(
        "/register", json={"username": "alice", "password": "secret123"}
    )
    assert response.status_code == 400


def test_login_wrong_password(client):
    client.post("/register", json={"username": "alice", "password": "secret123"})
    response = client.post("/login", data={"username": "alice", "password": "wrong"})
    assert response.status_code == 401


def test_tickets_require_login(client):
    response = client.get("/tickets")
    assert response.status_code == 401


def test_student_can_create_and_see_own_ticket(client):
    headers = register_and_login(client, "alice")
    created = client.post(
        "/tickets", json={"title": "WiFi", "description": "Library"}, headers=headers
    )
    assert created.status_code == 200
    tickets = client.get("/tickets", headers=headers).json()["tickets"]
    assert len(tickets) == 1
    assert tickets[0]["title"] == "WiFi"


def test_student_cannot_see_other_students_ticket(client):
    alice = register_and_login(client, "alice")
    bob = register_and_login(client, "bob")
    ticket = client.post(
        "/tickets", json={"title": "WiFi", "description": "Library"}, headers=alice
    ).json()
    response = client.get(f"/tickets/{ticket['id']}", headers=bob)
    assert response.status_code == 403
    assert client.get("/tickets", headers=bob).json()["tickets"] == []


def test_student_cannot_change_status(client):
    headers = register_and_login(client, "alice")
    ticket = client.post(
        "/tickets", json={"title": "WiFi", "description": "Library"}, headers=headers
    ).json()
    response = client.put(
        f"/tickets/{ticket['id']}/status", json={"status": "closed"}, headers=headers
    )
    assert response.status_code == 403


def test_admin_can_change_status_and_see_all(client):
    alice = register_and_login(client, "alice")
    register_and_login(client, "boss")
    make_admin("boss")
    admin = register_and_login(client, "boss")  # log in again to refresh
    ticket = client.post(
        "/tickets", json={"title": "WiFi", "description": "Library"}, headers=alice
    ).json()
    response = client.put(
        f"/tickets/{ticket['id']}/status", json={"status": "closed"}, headers=admin
    )
    assert response.status_code == 200
    assert response.json()["status"] == "closed"
    assert len(client.get("/tickets", headers=admin).json()["tickets"]) == 1


def test_missing_ticket_returns_404(client):
    headers = register_and_login(client, "alice")
    response = client.get("/tickets/999", headers=headers)
    assert response.status_code == 404


def test_filter_by_status(client):
    alice = register_and_login(client, "alice")
    register_and_login(client, "boss")
    make_admin("boss")
    admin = register_and_login(client, "boss")
    t1 = create_ticket(client, alice, "WiFi down")
    create_ticket(client, alice, "Projector broken")
    client.put(f"/tickets/{t1['id']}/status", json={"status": "closed"}, headers=admin)
    result = client.get("/tickets?status=closed", headers=alice).json()
    assert result["total"] == 1
    assert result["tickets"][0]["title"] == "WiFi down"


def test_search_by_keyword(client):
    alice = register_and_login(client, "alice")
    create_ticket(client, alice, "WiFi down")
    create_ticket(client, alice, "Projector broken")
    result = client.get("/tickets?search=projector", headers=alice).json()
    assert result["total"] == 1
    assert result["tickets"][0]["title"] == "Projector broken"


def test_pagination(client):
    alice = register_and_login(client, "alice")
    for i in range(5):
        create_ticket(client, alice, f"Issue {i}")
    page1 = client.get("/tickets?page=1&page_size=2", headers=alice).json()
    page3 = client.get("/tickets?page=3&page_size=2", headers=alice).json()
    assert page1["total"] == 5
    assert len(page1["tickets"]) == 2
    assert len(page3["tickets"]) == 1


def test_invalid_status_filter(client):
    alice = register_and_login(client, "alice")
    response = client.get("/tickets?status=banana", headers=alice)
    assert response.status_code == 400

def test_home_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Campus Issue Tracker" in response.text


def test_admin_cannot_create_ticket(client):
    register_and_login(client, "boss")
    make_admin("boss")
    admin = register_and_login(client, "boss")
    response = client.post(
        "/tickets", json={"title": "x", "description": "y"}, headers=admin
    )
    assert response.status_code == 403
