"""API tests: role-based ticket views and the analyst ask / reply / regenerate flow.

Runs the real FastAPI app on a throwaway SQLite database (see conftest.py). The two Groq
calls are replaced with deterministic fakes, so these tests make no AI calls.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.pipeline import service as pipeline_service
from app.modules.pipeline.draft import WARNING_PREFIX

# Fields a role "user" must never receive (point 3 of the change request).
HIDDEN_FROM_USER = {
    "evidence", "top_score", "matched_terms", "r_total", "match_threshold",
    "classification_confidence", "classification_reason", "contradiction",
    "ai_draft", "draft_is_grounded", "steps", "final_reply",
}

CLEAR = {
    "description": "Since morning I can't log into HR Portal, it keeps saying invalid session AUTH-401. The whole team is blocked.",
    "app": "HR Portal",
    "error_text": "AUTH-401",
}
NO_MATCH = {"description": "Outlook keeps asking for my password every few minutes since this morning"}


def fake_classify(text, app, error_code, categories):
    if error_code == "AUTH-401" or "auth-401" in text:
        pair, team = ("Access", "Login failure"), "IAM Team"
    else:
        pair, team = ("Data", "Missing records"), "Data Support Team"
    return {"category": pair[0], "subcategory": pair[1], "team": team, "confidence": 0.9, "reason": "fake"}


def fake_grounded_draft(ticket_text, top_articles):
    kb = top_articles[0]["id"]
    return {
        "status": "OK",
        "reply": "Please try the steps below.",
        "steps": [{"text": "Clear the browser cache", "source": f"{kb} §Steps"},
                  {"text": "Sign in again", "source": f"{kb} §Steps"}],
        "contradiction": None,
    }


def fake_suggested_draft(ticket_text, classification, missing_info):
    return f"{WARNING_PREFIX}\n\nThanks for reporting this. An analyst is looking into it."


@pytest.fixture(scope="module")
def client():
    mp = pytest.MonkeyPatch()
    mp.setattr(pipeline_service, "classify", fake_classify)
    mp.setattr(pipeline_service, "grounded_draft", fake_grounded_draft)
    mp.setattr(pipeline_service, "suggested_draft", fake_suggested_draft)
    with TestClient(app) as c:  # runs startup: create tables, seed users + articles, build index
        yield c
    mp.undo()


def auth(client, username, password):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def user1(client):
    return auth(client, "user1", "user123")


@pytest.fixture(scope="module")
def tester1(client):
    return auth(client, "tester1", "tester123")


@pytest.fixture(scope="module")
def analyst(client):
    return auth(client, "analyst1", "analyst123")


def all_keys(obj) -> set[str]:
    if isinstance(obj, dict):
        return set(obj) | {k for v in obj.values() for k in all_keys(v)}
    if isinstance(obj, list):
        return {k for v in obj for k in all_keys(v)}
    return set()


def test_user_ticket_view_hides_rag_fields(client, user1, analyst):
    created = client.post("/api/tickets", json=CLEAR, headers=user1)
    assert created.status_code == 200, created.text
    ticket_id = created.json()["id"]

    for response in (created, client.get(f"/api/tickets/{ticket_id}", headers=user1)):
        body = response.json()
        assert body["view"] == "user"
        assert body["status"] == "RESOLVED_AUTO"
        assert not all_keys(body) & HIDDEN_FROM_USER
        assert "KB-" not in response.text and "§" not in response.text
        assert body["resolution"].startswith("Please try the steps below.")
        assert "1. Clear the browser cache" in body["resolution"]
        assert body["kb_article_title"]

    listed = client.get("/api/tickets", headers=user1).json()
    assert not all_keys(listed) & HIDDEN_FROM_USER

    full = client.get(f"/api/tickets/{ticket_id}", headers=analyst).json()
    assert full["view"] == "full"
    assert full["evidence"] and "matched_terms" in full["evidence"][0]
    assert full["top_score"] >= full["match_threshold"]
    assert full["steps"][0]["source"].endswith("§Steps")


def test_ask_reply_regenerate_approve(client, user1, tester1, analyst):
    ticket_id = client.post("/api/tickets", json=NO_MATCH, headers=user1).json()["id"]
    ticket = client.get(f"/api/tickets/{ticket_id}", headers=user1).json()
    assert ticket["status"] == "UNDER_EVALUATION" and ticket["resolution"] is None

    # Users cannot ask; replying before a question is asked is rejected.
    assert client.post(f"/api/analyst/{ticket_id}/ask", json={"question": "x"}, headers=user1).status_code == 403
    assert client.post(f"/api/tickets/{ticket_id}/reply", json={"reply": "x"}, headers=user1).status_code == 400

    # A) one clarifying question
    asked = client.post(f"/api/analyst/{ticket_id}/ask",
                        json={"question": "Which application and error code do you see?"}, headers=analyst)
    assert asked.status_code == 200, asked.text
    assert asked.json()["status"] == "AWAITING_USER"
    assert asked.json()["asked_by_name"]
    again = client.post(f"/api/analyst/{ticket_id}/ask", json={"question": "Another?"}, headers=analyst)
    assert again.status_code == 400

    seen = client.get(f"/api/tickets/{ticket_id}", headers=user1).json()
    assert seen["analyst_question"] == "Which application and error code do you see?"

    # Only the owner may answer.
    assert client.post(f"/api/tickets/{ticket_id}/reply", json={"reply": "x"}, headers=tester1).status_code == 404

    replied = client.post(f"/api/tickets/{ticket_id}/reply",
                          json={"reply": "It is HR Portal, error AUTH-401"}, headers=user1)
    assert replied.status_code == 200, replied.text
    body = replied.json()
    assert body["status"] == "UNDER_EVALUATION" and body["user_reply"] == "It is HR Portal, error AUTH-401"
    assert body["resolution"] is None  # grounded draft is NOT sent automatically
    assert not all_keys(body) & HIDDEN_FROM_USER
    assert client.post(f"/api/tickets/{ticket_id}/reply", json={"reply": "x"}, headers=user1).status_code == 400

    # Re-analysis: new classification, evidence and a grounded draft for the analyst; queue top.
    queue = client.get("/api/analyst/queue", headers=analyst).json()
    top = queue[0]
    assert top["id"] == ticket_id and top["user_reply"]
    assert (top["category"], top["subcategory"]) == ("Access", "Login failure")
    assert top["draft_is_grounded"] is True and top["final_reply"] is None
    assert top["top_score"] >= top["match_threshold"]

    # B) regenerate with an analyst-chosen category, then approve.
    bad = client.post(f"/api/analyst/{ticket_id}/regenerate",
                      json={"category": "Access", "subcategory": "Timeout"}, headers=analyst)
    assert bad.status_code == 400
    regen = client.post(f"/api/analyst/{ticket_id}/regenerate",
                        json={"category": "Access", "subcategory": "Password reset"}, headers=analyst)
    assert regen.status_code == 200, regen.text
    assert regen.json()["subcategory"] == "Password reset"
    assert regen.json()["classification_confidence"] == 1.0
    assert regen.json()["status"] == "UNDER_EVALUATION"

    approved = client.post(f"/api/analyst/{ticket_id}/approve",
                           json={"final_reply": regen.json()["ai_draft"]}, headers=analyst)
    assert approved.status_code == 200, approved.text
    final = client.get(f"/api/tickets/{ticket_id}", headers=user1)
    assert final.json()["status"] == "RESOLVED_ANALYST"
    assert "KB-" not in final.text and final.json()["resolution"]


def test_regenerate_rejects_ticket_waiting_for_user(client, user1, analyst):
    ticket_id = client.post("/api/tickets", json=NO_MATCH, headers=user1).json()["id"]
    client.post(f"/api/analyst/{ticket_id}/ask", json={"question": "When did it start?"}, headers=analyst)
    r = client.post(f"/api/analyst/{ticket_id}/regenerate", json={}, headers=analyst)
    assert r.status_code == 400
    queue_ids = [t["id"] for t in client.get("/api/analyst/queue", headers=analyst).json()]
    assert ticket_id in queue_ids  # still visible to the analyst, as "waiting for user"
