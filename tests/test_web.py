import pytest
from fastapi.testclient import TestClient

from app import answer, store, web
from app.main import app, connection, embedder, model

ACCOUNT = {"email": "student@example.edu", "password": "a-test-password"}


def reply(prompt):
    return {"answered": True, "answer": "Ten dollars.", "sources": [1]}


@pytest.fixture
def make_client(conn):
    store.save_page(conn, "https://example.edu/a", "Parking", ["Parking permits cost ten dollars."])
    app.dependency_overrides[connection] = lambda: conn
    app.dependency_overrides[embedder] = lambda: lambda question: None
    app.dependency_overrides[model] = lambda: reply
    web.failures.clear()
    yield lambda: TestClient(app)
    app.dependency_overrides.clear()


def test_asking_needs_sign_in(make_client):
    assert make_client().post("/api/ask", json={"question": "parking permit"}).status_code == 401


def test_register_ask_history_and_sign_out(make_client, conn):
    client = make_client()
    assert client.post("/api/register", json=ACCOUNT).status_code == 201
    first = client.post("/api/ask", json={"question": "parking permit"}).json()
    assert first["message"]["answer"] == "Ten dollars."
    client.post("/api/ask", json={"question": "permit cost", "conversation_id": first["conversation_id"]})
    assert len(client.get(f"/api/conversations/{first['conversation_id']}").json()) == 2
    assert len(client.get("/api/conversations").json()) == 1
    stored = conn.execute("SELECT password_hash FROM users").fetchone()["password_hash"]
    assert ACCOUNT["password"] not in stored
    assert client.post("/api/logout").status_code == 204
    assert client.get("/api/me").status_code == 401


def test_one_user_cannot_read_another_users_chat(make_client):
    owner, other = make_client(), make_client()
    owner.post("/api/register", json=ACCOUNT)
    number = owner.post("/api/ask", json={"question": "parking permit"}).json()["conversation_id"]
    other.post("/api/register", json={**ACCOUNT, "email": "other@example.edu"})
    assert other.get(f"/api/conversations/{number}").status_code == 404
    assert other.post("/api/ask", json={"question": "permit", "conversation_id": number}).status_code == 404


def test_repeated_wrong_passwords_are_blocked(make_client):
    client = make_client()
    client.post("/api/register", json=ACCOUNT)
    wrong = {**ACCOUNT, "password": "not-the-password"}
    assert [client.post("/api/login", json=wrong).status_code for _ in range(6)] == [401] * 5 + [429]


def test_missing_model_is_reported(make_client):
    def down(prompt):
        raise answer.ModelUnavailable("no model")

    client = make_client()
    client.post("/api/register", json=ACCOUNT)
    app.dependency_overrides[model] = lambda: down
    assert client.post("/api/ask", json={"question": "parking permit"}).status_code == 503
    assert client.get("/api/conversations").json() == []
