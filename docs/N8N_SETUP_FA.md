# راه‌اندازی n8n (ارسال ایمیل + Google Sheets)

n8n در این پروژه فقط دو کار انجام می‌دهد:

| Workflow | کار | فایل |
|---|---|---|
| **GradMatch - Send email** | وقتی کاربر در سایت روی «Send email» می‌زند، ایمیل را با SMTP/Gmail خودت می‌فرستد | `n8n/workflows/send_email.json` |
| **GradMatch - Sync to Google Sheets** | با هر ثبت‌نام، آپلود رزومه و ایمیل ارسال‌شده، یک ردیف به Google Sheet اضافه می‌کند | `n8n/workflows/sync_google_sheets.json` |

بک‌اند با یک Webhook به n8n وصل می‌شود و با هدر `X-Webhook-Secret` احراز هویت می‌کند. اگر `N8N_BASE_URL` خالی باشد، همه‌چیز مثل قبل کار می‌کند و فقط دکمهٔ «Send email» غیرفعال است.

## چه داده‌ای به Google Sheets می‌رود؟

| تب | زمان | ستون‌ها |
|---|---|---|
| `Users` | ثبت‌نام | created_at, user_id, email |
| `Profiles` | آپلود رزومه | created_at, user_id, email, student_id, name, field, gpa, interests, skills, resume_filename |
| `EmailsSent` | ارسال ایمیل | created_at, user_id, user_email, outreach_id, professor, university, to_email, subject |

**هیچ‌وقت** رمز عبور (یا hash آن) و متن کامل رزومه به شیت فرستاده نمی‌شود. این فهرست در `backend/app/services/n8n.py` (`SHEET_COLUMNS`) ثابت است و تست دارد. چون در شیت ایمیل و مشخصات کاربران است، دسترسی Sheet را فقط به خودت بده.

## مراحل

### ۱. Google Sheet بساز
1. یک Google Sheet جدید بساز و **سه تب** با نام‌های دقیق `Users`، `Profiles`، `EmailsSent` بساز.
2. در هر تب، ردیف اول را با محتوای فایل متناظر در `n8n/sheets/*.csv` پر کن (یا `File → Import`).
3. شناسهٔ شیت را از آدرس بردار: `https://docs.google.com/spreadsheets/d/<این بخش>/edit`.

### ۲. n8n را اجرا کن
- با Docker: `docker compose up -d n8n` و بعد `http://localhost:5678`
- بدون Docker: `npx n8n` (Node 20+)

بار اول یک حساب Owner می‌سازد.

### ۳. Credentialها
در n8n: `Credentials → Create`:
1. **Header Auth** با نام `GradMatch webhook secret`: Name = `X-Webhook-Secret`، Value = یک رشتهٔ تصادفی بلند (همان را در `.env` به‌عنوان `N8N_WEBHOOK_SECRET` می‌گذاری).
2. **SMTP** با نام `SMTP account`: برای Gmail → host `smtp.gmail.com`، port `465`، SSL روشن، user = آدرس Gmail، password = **App Password** (نه رمز اصلی؛ از Google Account → Security → 2-Step Verification → App passwords).
3. **Google Sheets OAuth2 API** با نام `Google Sheets account`: طبق راهنمای n8n (Google Cloud → OAuth client). برای Docker محلی redirect URL همان آدرس نمایش‌داده‌شده در n8n است.

### ۴. Workflowها را import کن
`Workflows → Import from file` و هر دو فایل داخل `n8n/workflows/`. بعد:
- در **Send Email**: فیلد `From Email` را از `CHANGE_ME@your-domain.com` به همان آدرس SMTP خودت تغییر بده و Credential را انتخاب کن.
- در **Webhook** هر دو workflow: Credential = `GradMatch webhook secret`.
- در هر سه نود **Append to …**: `Document` = شناسهٔ شیت، Credential = Google Sheets account.
- هر دو workflow را **Active** کن (سوئیچ بالا-راست).

### ۵. بک‌اند را وصل کن
در `backend/.env` (یا `.env` کنار docker-compose):

```
N8N_BASE_URL=http://localhost:5678     # با docker compose: http://n8n:5678
N8N_WEBHOOK_SECRET=همان_مقدار_Header_Auth
```

بک‌اند را دوباره اجرا کن. در صفحهٔ «Keys & data» ردیف n8n باید سبز شود.

### ۶. تست
- یک حساب جدید بساز → یک ردیف در تب `Users` ظاهر می‌شود.
- رزومه آپلود کن → ردیف در `Profiles`.
- ایمیل رسمی یک استاد را تأیید کن (Shortlist → اسکن صفحهٔ رسمی)، `Draft email` → `Send email` → ردیف در `EmailsSent` و وضعیت استاد می‌شود «Email sent».

## نکات مهم
- ایمیل از **صندوق SMTP خودت** ارسال می‌شود؛ `Reply-To` ایمیل حساب کاربر است و در انتهای متن هم نوشته می‌شود که از طرف چه کسی فرستاده شده.
- فقط ایمیلی که کاربر از صفحهٔ رسمی دانشگاه تأیید کرده استفاده می‌شود؛ آدرس حدس زده نمی‌شود.
- Gmail رایگان حد ارسال روزانه دارد؛ برای ایمیل انبوه مناسب نیست.
- خطای Sheets هرگز ثبت‌نام یا آپلود را خراب نمی‌کند (فقط در لاگ بک‌اند warning می‌آید). خطای ارسال ایمیل به کاربر نشان داده می‌شود و وضعیت «sent» ثبت نمی‌شود.
- موقع ساخت workflow در n8n می‌توانی `N8N_USE_TEST_WEBHOOK=true` بگذاری و در ادیتور روی «Listen for test event» بزنی.
- این workflowها با نسخهٔ n8n زمان نگارش (۲۰۲۶) نوشته شده‌اند؛ اگر نسخهٔ نودها فرق کرد، n8n هنگام import هشدار می‌دهد و باید فقط همان نود را دوباره تنظیم کنی.
