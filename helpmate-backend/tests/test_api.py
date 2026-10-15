import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import URL_ADV, URL_SCH


@pytest.fixture()
def client(built):
    return TestClient(create_app(built)), built


def test_health_counts_ingested_and_curated_entries(client):
    c, _ = client
    body = c.get("/health").json()
    assert body["status"] == "ok" and body["kb_entries"] > 5


def test_lists_three_agents(client):
    c, _ = client
    assert {a["name"] for a in c.get("/agents").json()} == {"advising", "support", "learning"}


def test_answer_comes_from_the_ingested_page_and_cites_it(client):
    c, _ = client
    body = c.post("/chat", json={"message": "When do first-year students clear the advising hold?"}).json()
    assert body["agent"] == "advising"
    assert body["sources"][0]["url"] == URL_ADV
    assert body["sources"][0]["verified"] is True and body["sources"][0]["fetched_at"]
    # The chat page shows the links itself, so the answer text must not repeat raw URLs.
    assert "Source:" not in body["answer"] and "http" not in body["answer"]
    urls = [x["url"] for x in body["sources"]]
    assert len(urls) == len(set(urls))


def test_support_question_uses_support_pages(client):
    c, _ = client
    body = c.post("/chat", json={"message": "Are there scholarships and when is the deadline?"}).json()
    assert body["agent"] == "support" and body["sources"][0]["url"] == URL_SCH


def test_learning_question_uses_curated_entries(client):
    c, _ = client
    body = c.post("/chat", json={"message": "Can you explain how recursion works?"}).json()
    assert body["agent"] == "learning" and body["sources"][0]["title"] == "Recursion"


def test_followup_stays_with_previous_agent(client):
    c, _ = client
    first = c.post("/chat", json={"message": "Explain recursion please"}).json()
    second = c.post("/chat", json={"message": "Can you give me an example?", "session_id": first["session_id"]}).json()
    assert second["agent"] == "learning" and second["session_id"] == first["session_id"]


def test_unanswerable_question_points_to_advisor(client):
    c, _ = client
    body = c.post("/chat", json={"message": "xyzzy plugh"}).json()
    assert body["sources"] == [] and "advisor" in body["answer"].lower()


def test_app_starts_with_no_cache_and_says_it_does_not_know(built, tmp_path):
    empty = replace(built, cache_path=tmp_path / "missing.json")
    c = TestClient(create_app(empty))
    assert c.get("/health").json()["status"] == "ok"
    body = c.post("/chat", json={"message": "How do I register for classes?"}).json()
    assert body["sources"] == [] and "advisor" in body["answer"].lower()


def test_kb_status_reports_each_source(client):
    c, _ = client
    body = c.get("/kb/status").json()
    assert len(body["sources"]) == 3
    assert all(s["status"] == "updated" and s["entries"] > 0 and s["checked_at"] for s in body["sources"])


def test_admin_refresh_is_disabled_without_a_token(client):
    c, _ = client
    assert c.post("/admin/refresh").status_code == 403
    assert c.post("/admin/refresh", headers={"x-admin-token": "guess"}).status_code == 403


def test_admin_refresh_rejects_wrong_token(built):
    c = TestClient(create_app(replace(built, admin_token="secret")))
    assert c.post("/admin/refresh", headers={"x-admin-token": "wrong"}).status_code == 403


def test_blank_message_rejected(client):
    c, _ = client
    assert c.post("/chat", json={"message": "   "}).status_code == 422


def test_feedback_is_recorded(client):
    c, settings = client
    r = c.post("/feedback", json={"session_id": "abc", "rating": 5, "helpful": True})
    assert r.status_code == 200
    line = settings.feedback_path.read_text().strip().splitlines()[0]
    assert json.loads(line)["rating"] == 5


def test_feedback_rating_validated(client):
    c, _ = client
    assert c.post("/feedback", json={"session_id": "abc", "rating": 9}).status_code == 422


def test_cors_allows_any_local_port(built):
    c = TestClient(create_app(replace(built, cors_origins=["http://localhost:3000"])))
    for origin in ("http://127.0.0.1:5500", "http://localhost:8080"):
        r = c.options("/chat", headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        assert r.status_code == 200 and r.headers["access-control-allow-origin"] == origin
    r = c.options("/chat", headers={
        "Origin": "http://evil.example.com",
        "Access-Control-Request-Method": "POST",
    })
    assert "access-control-allow-origin" not in r.headers


def test_out_of_scope_question_with_apostrophe_finds_nothing(client):
    c, _ = client
    body = c.post("/chat", json={"message": "What's the cafeteria menu?"}).json()
    assert body["sources"] == [] and "advisor" in body["answer"].lower()


def test_sources_use_page_titles_and_are_deduped(client):
    c, _ = client
    body = c.post("/chat", json={"message": "How do I register for classes and advising?"}).json()
    titles = [s["title"] for s in body["sources"]]
    assert all(" - " not in t and "(part" not in t for t in titles if t != "Recursion")
