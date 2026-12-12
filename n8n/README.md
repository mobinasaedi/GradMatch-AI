# n8n workflows

| File | Webhook path | Does |
|---|---|---|
| `workflows/send_email.json` | `/webhook/gradmatch-send-email` | Sends one email through your SMTP credential (Reply-To = student's account email) |
| `workflows/sync_google_sheets.json` | `/webhook/gradmatch-sheets` | Appends a row to the `Users`, `Profiles` or `EmailsSent` tab depending on `event` |
| `sheets/*.csv` | | Header rows for the three Google Sheet tabs |

Step-by-step setup (Persian): [`../docs/N8N_SETUP_FA.md`](../docs/N8N_SETUP_FA.md).

Quick version: run n8n -> create credentials (Header Auth `X-Webhook-Secret`, SMTP, Google Sheets OAuth2) -> import both workflows -> set From Email + Sheet ID -> activate -> set `N8N_BASE_URL` and `N8N_WEBHOOK_SECRET` in the backend `.env`.
