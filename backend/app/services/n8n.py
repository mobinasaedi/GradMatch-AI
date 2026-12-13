"""n8n integration (webhooks only).

Two small workflows live in ``n8n/workflows``:

* ``gradmatch-send-email``  : sends one email through the SMTP/Gmail credential configured in n8n.
* ``gradmatch-sheets``      : appends one row to a Google Sheet tab chosen by ``event``.

Rules of this module
- Sheet sync is best-effort: it must never break registration, uploads or sending.
- Only an allow-list of non-sensitive columns is ever sent to Sheets (no password hashes,
  no resume text).
- Email sending is explicit and user-triggered; failures are reported to the caller.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

import httpx

from ..config import get_settings

log = logging.getLogger(__name__)

# event -> columns written to the matching Google Sheet tab (order = column order)
SHEET_COLUMNS: dict[str, list[str]] = {
    "user_registered": ["created_at", "user_id", "email"],
    "profile_saved": [
        "created_at", "user_id", "email", "student_id", "name", "field", "gpa",
        "interests", "skills", "resume_filename",
    ],
    "email_sent": [
        "created_at", "user_id", "user_email", "outreach_id", "professor", "university",
        "to_email", "subject",
    ],
}


class N8nError(RuntimeError):
    pass


def is_configured() -> bool:
    return bool(get_settings().n8n_base_url.strip())


def _webhook_url(path: str) -> str:
    s = get_settings()
    mode = "webhook-test" if s.n8n_use_test_webhook else "webhook"
    return f"{s.n8n_base_url.rstrip('/')}/{mode}/{path.strip('/')}"


def _post(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    s = get_settings()
    headers = {"Content-Type": "application/json"}
    if s.n8n_webhook_secret:
        headers["X-Webhook-Secret"] = s.n8n_webhook_secret
    try:
        resp = httpx.post(url, json=payload, headers=headers, timeout=s.n8n_timeout_seconds)
    except httpx.HTTPError as exc:
        raise N8nError(f"Could not reach n8n: {exc.__class__.__name__}") from exc
    if resp.status_code in (401, 403):
        raise N8nError("n8n rejected the request (check N8N_WEBHOOK_SECRET and the Header Auth credential).")
    if resp.status_code == 404:
        raise N8nError("n8n webhook not found. Import the workflow and set it to Active.")
    if resp.status_code >= 400:
        raise N8nError(f"n8n returned HTTP {resp.status_code}.")
    try:
        return resp.json() if resp.content else {}
    except ValueError:
        return {}


def send_email(*, to: str, subject: str, body: str, reply_to: str | None, from_name: str | None = None) -> None:
    """Ask n8n to send one email. Raises N8nError on any failure."""
    if not is_configured():
        raise N8nError("n8n is not configured (set N8N_BASE_URL).")
    result = _post(
        _webhook_url(get_settings().n8n_email_path),
        {"to": to, "subject": subject, "body": body, "reply_to": reply_to or "", "from_name": from_name or ""},
    )
    if result.get("ok") is False:
        raise N8nError(str(result.get("error") or "n8n failed to send the email."))


def sync_sheet(event: str, row: dict[str, Any]) -> None:
    """Append one row to Google Sheets through n8n. Never raises."""
    if not is_configured() or event not in SHEET_COLUMNS:
        return
    clean: dict[str, Any] = {}
    for col in SHEET_COLUMNS[event]:
        value = row.get(col, "")
        if isinstance(value, (list, tuple)):
            value = ", ".join(str(v) for v in value)
        elif isinstance(value, datetime):
            value = value.astimezone(UTC).isoformat(timespec="seconds")
        clean[col] = "" if value is None else value
    try:
        _post(_webhook_url(get_settings().n8n_sheets_path), {"event": event, "row": clean})
    except N8nError as exc:
        log.warning("Google Sheets sync (%s) failed: %s", event, exc)
    except Exception:  # pragma: no cover - last-resort guard for a background task
        log.exception("Unexpected error during Google Sheets sync (%s)", event)
