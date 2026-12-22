from fastapi.testclient import TestClient

from app import store
from app.main import app, connection, embedder


def load(conn):
    store.save_page(conn, "https://example.edu/housing", "Campus housing", ["Submit the housing application online."])
    store.save_page(conn, "https://example.edu/parking", "Parking permits", ["Buy a parking permit before the semester."])


def test_best_match_comes_first(conn):
    load(conn)
    results = store.search(conn, "How do I apply for housing?")
    assert results[0]["url"] == "https://example.edu/housing"


def test_unrelated_question_finds_nothing(conn):
    load(conn)
    assert store.search(conn, "quantum chromodynamics") == []


def test_saving_again_replaces_old_passages(conn):
    load(conn)
    store.save_page(conn, "https://example.edu/parking", "Parking permits", ["Permits are now digital."])
    assert store.counts(conn) == {"pages": 2, "passages": 2}


def test_api_validates_input_and_returns_sources(conn):
    load(conn)
    app.dependency_overrides[connection] = lambda: conn
    app.dependency_overrides[embedder] = lambda: lambda question: None
    try:
        client = TestClient(app)
        assert client.get("/search", params={"q": "a"}).status_code == 422
        body = client.get("/search", params={"q": "parking permit"}).json()
        assert body["results"][0]["url"] == "https://example.edu/parking"
    finally:
        app.dependency_overrides.clear()


def test_following_text_is_added_from_the_same_page(conn):
    store.save_page(conn, "https://example.edu/h", "Housing", ["Housing quick links", "Log in to the portal."])
    hit = store.search(conn, "quick links", limit=1)
    assert store.with_following_text(conn, hit)[0]["passage"] == "Housing quick links\nLog in to the portal."


def test_one_page_cannot_fill_all_results(conn):
    store.save_page(conn, "https://example.edu/long", "Jobs", [f"Student jobs part {n}" for n in range(5)])
    store.save_page(conn, "https://example.edu/other", "Other", ["Student jobs elsewhere"])
    urls = [r["url"] for r in store.search(conn, "student jobs", limit=5)]
    assert urls.count("https://example.edu/long") == 2
    assert "https://example.edu/other" in urls


def test_meaning_search_finds_a_page_with_no_shared_words(conn):
    load(conn)
    conn.execute("UPDATE chunks SET embedding = CASE WHEN title = 'Campus housing' THEN '{1,0}'::real[] ELSE '{0,1}'::real[] END")
    assert store.search(conn, "where can I live") == []
    assert store.search(conn, "where can I live", vector=[0.9, 0.1])[0]["url"] == "https://example.edu/housing"


def test_passage_ranked_by_both_searches_wins():
    scores = store.combine([1, 2], [2, 3])
    assert max(scores, key=scores.get) == 2
