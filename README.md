# DocVault

Secure document sharing app. Authors upload files, set a passkey, and share a link. Recipients enter the passkey to download.

## Local Run

```bash
pip install -r requirements.txt
python app.py
# → http://localhost:5000
```

## Deploy to Render.com

1. Push this repo to GitHub
2. Go to [render.com](https://render.com) → New → Web Service → connect repo
3. Render auto-detects `render.yaml` — just click **Deploy**
4. Add env vars in the Render dashboard:
   - `SMTP_USER` — Gmail address (e.g. `you@gmail.com`)
   - `SMTP_PASS` — Gmail App Password ([how to generate](https://support.google.com/accounts/answer/185833))

> **Note:** Render free tier has ephemeral storage. For persistent uploads, the `render.yaml` attaches a 5 GB disk at `/uploads`. Upgrade to a paid plan to use persistent disks.

## Email Setup (optional)

Set these environment variables for email notifications:

| Variable    | Default         | Description              |
|-------------|-----------------|--------------------------|
| `SMTP_HOST` | smtp.gmail.com  | SMTP server              |
| `SMTP_PORT` | 587             | SMTP port (TLS)          |
| `SMTP_USER` | —               | Your email address       |
| `SMTP_PASS` | —               | App password             |

If `SMTP_USER`/`SMTP_PASS` are not set, email is silently skipped.

## Features

- **Author upload**: title, description, up to 20 files, passkey, optional recipient email
- **User side**: browse authors → click author → see bundles → enter passkey → download
- **Passkey protection**: SHA-256 hashed, session-based unlock
- **Email notification**: HTML email with bundle link + passkey sent on upload
- **All file types accepted**: PDF, DOCX, ZIP, images, spreadsheets, etc.
- **Render.com compatible**: gunicorn + persistent disk config included
