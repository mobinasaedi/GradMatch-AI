import pytest

from app.config import get_settings
from app.services import n8n

PW = "a-long-test-password-123"
RESUME = (
    "Sara Ahmadi\nsara@example.com\n\nResearch Interests\nNatural Language Processing, Large Language Models\n\n"
    "Skills\nPython, PyTorch\n\nResearch Experience\nThesis on transformer models for question answering.\n"
)


@pytest.fixture()
def n8n_calls(monkeypatch):
    """Enable n8n and capture every webhook call instead of touching the network."""
    s = get_settings()
    monkeypatch.setattr(s, "n8n_base_url", "http://n8n.test:5678")
    monkeypatch.setattr(s, "n8n_webhook_secret", "s3cret")
    calls: list[tuple[str, dict]] = []

    def fake_post(url, payload):
        calls.append((url, payload))
        return {"ok": True}

    monkeypatch.setattr(n8n, "_post", fake_post)
    return calls


def _make_contact(client):
    """Student + recommendations (demo data) -> first outreach record."""
    import io

    import docx

    d = docx.Document()
    for line in RESUME.splitlines():
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    r = client.post("/api/students", files={"file": ("cv.docx", buf.getvalue())})
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    r = client.post(f"/api/students/{sid}/recommendations", json={"countries": ["CA"], "university_keys": ["uoft"]})
    assert r.status_code == 200, r.text
    return sid, r.json()["results"][0]


def test_disabled_by_default_is_silent(client):
    assert n8n.is_configured() is False
    n8n.sync_sheet("user_registered", {"user_id": 1})  # must not raise
    assert client.post("/api/auth/register", json={"email": "a@example.com", "password": PW}).status_code == 201


def test_register_mirrors_only_safe_columns(client, n8n_calls):
    assert client.post("/api/auth/register", json={"email": "new@example.com", "password": PW}).status_code == 201
    url, payload = n8n_calls[0]
    assert url == "http://n8n.test:5678/webhook/gradmatch-sheets"
    assert payload["event"] == "user_registered"
    assert payload["row"]["email"] == "new@example.com"
    assert set(payload["row"]) == set(n8n.SHEET_COLUMNS["user_registered"])
    assert PW not in str(payload) and "hash" not in str(payload).lower()


def test_resume_upload_mirrors_profile_without_resume_text(client, n8n_calls):
    _make_contact(client)
    events = [p["event"] for _, p in n8n_calls]
    assert "profile_saved" in events
    row = next(p["row"] for _, p in n8n_calls if p["event"] == "profile_saved")
    assert "Natural Language Processing" in row["interests"]
    assert "raw_text" not in row and "transformer models for question answering" not in str(row)


def test_sheet_failure_never_breaks_the_request(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "n8n_base_url", "http://n8n.test:5678")

    def boom(url, payload):
        raise n8n.N8nError("down")

    monkeypatch.setattr(n8n, "_post", boom)
    assert client.post("/api/auth/register", json={"email": "ok@example.com", "password": PW}).status_code == 201


def test_send_email_requires_confirmed_address(client, n8n_calls):
    _, top = _make_contact(client)
    pid, oid = top["professor"]["id"], top["outreach_id"]
    client.delete(f"/api/professors/{pid}/email")
    r = client.post(f"/api/outreach/{oid}/send-email", json={"subject": "Hello professor", "body": "x" * 40})
    assert r.status_code == 400 and "email" in r.json()["detail"].lower()


def test_send_email_happy_path(client, n8n_calls, db_set_email):
    _, top = _make_contact(client)
    oid = top["outreach_id"]
    db_set_email(top["professor"]["id"], "prof@utoronto.ca")
    r = client.post(
        f"/api/outreach/{oid}/send-email",
        json={"subject": "Prospective MSc student", "body": "Dear Professor, I am interested in your work on NLP."},
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "sent_to": "prof@utoronto.ca", "status": "sent"}

    sent = next(p for u, p in n8n_calls if u.endswith("/gradmatch-send-email"))
    assert sent["to"] == "prof@utoronto.ca" and sent["reply_to"] == "test@example.com"
    assert "Sent via GradMatch AI" in sent["body"]
    events = client.get(f"/api/outreach/{oid}/events").json()
    assert events[-1]["status"] == "sent" and "n8n" in events[-1]["note"]
    logged = next(p for _, p in n8n_calls if p.get("event") == "email_sent")
    assert logged["row"]["to_email"] == "prof@utoronto.ca"


def test_send_email_reports_n8n_failure_and_keeps_status(client, monkeypatch, db_set_email):
    s = get_settings()
    monkeypatch.setattr(s, "n8n_base_url", "http://n8n.test:5678")

    def boom(url, payload):
        raise n8n.N8nError("SMTP auth failed")

    monkeypatch.setattr(n8n, "_post", boom)
    _, top = _make_contact(client)
    oid = top["outreach_id"]
    db_set_email(top["professor"]["id"], "prof@utoronto.ca")
    r = client.post(f"/api/outreach/{oid}/send-email", json={"subject": "Hello professor", "body": "y" * 40})
    assert r.status_code == 502 and "SMTP auth failed" in r.json()["detail"]
    sid = client.get("/api/students/mine").json()["id"]
    rows = client.get(f"/api/students/{sid}/outreach").json()
    assert next(x for x in rows if x["id"] == oid)["status"] != "sent"


def test_send_email_503_when_not_configured(client, db_set_email):
    _, top = _make_contact(client)
    db_set_email(top["professor"]["id"], "prof@utoronto.ca")
    r = client.post(f"/api/outreach/{top['outreach_id']}/send-email", json={"subject": "Hello professor", "body": "z" * 40})
    assert r.status_code == 503


def test_send_email_blocks_unfilled_template_placeholder(client, n8n_calls, db_set_email):
    _, top = _make_contact(client)
    db_set_email(top["professor"]["id"], "prof@utoronto.ca")
    body = "Dear Professor,\n\n[Add 2-3 sentences about your most relevant project.]\n\nBest regards"
    r = client.post(f"/api/outreach/{top['outreach_id']}/send-email", json={"subject": "Hello professor", "body": body})
    assert r.status_code == 400 and "placeholder" in r.json()["detail"]
    assert not any(u.endswith("/gradmatch-send-email") for u, _ in n8n_calls)
