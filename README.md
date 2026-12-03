# Career Compass

An AI-assisted career guidance web app. Users build a profile and skill ratings, explore career paths and courses, get personalised course recommendations (collaborative filtering), take aptitude tests, practise coding and chat with an AI advisor powered by Google Gemini.

## Features

- **Accounts:** register, login, profile and photo, change or reset password, email verification, sign out other devices, delete account
- **Careers and courses:** browse career paths and courses, save courses
- **Recommendations:** hybrid course recommender with user-based collaborative filtering at its core
- **AI advisor:** Gemini chat about careers, courses and learning paths
- **Aptitude tests:** logical, verbal, quantitative and technical
- **Coding practice:** Python, JavaScript, Java and C problems (runner is off by default)
- **Emails:** welcome, verification and reset codes, welcome back, and notifications for profile update, email verified, password change and account deletion
- **UI:** dark glass theme, gradient scrollbar, top-centre toast alerts, popups for password change and account deletion, responsive layout

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, Flask 3, Flask-Login, Flask-SQLAlchemy, Flask-WTF, Flask-Limiter |
| Database | SQLite (development), PostgreSQL (production) |
| AI | Google Gemini (`google-genai`) |
| Recommendations | Pure Python cosine-similarity engine (`collaborative_filtering.py`) |
| Frontend | Jinja templates, vanilla JavaScript, CSS, Bootstrap, Font Awesome |
| Email | SMTP (SSL or STARTTLS), plain + HTML |

## Recommendation engine

User-based collaborative filtering: each user's course interactions (view, click, save, started, completed, ...) are weighted into a vector, cosine similarity finds similar users, and courses they engaged with are scored for you. Profile keyword matching and popularity back it up, which also covers new users with no history. There is no trained ML model; it is plain Python.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # edit; loaded automatically
FLASK_DEBUG=1 python main.py  # http://127.0.0.1:5000
```

- Tables are created automatically (SQLite unless `DATABASE_URL` is set).
- Without `SMTP_HOST`, development only **prints** emails in the console; nothing is delivered. Test real delivery with `python mailer.py you@example.com`.
- Without `GEMINI_API_KEY` the advisor shows a fallback message.

## Configuration

Environment variables (see `.env.example`):

| Variable | Purpose |
|---|---|
| `APP_ENV` | `production` enables strict mode |
| `SESSION_SECRET` | Required in production |
| `DATABASE_URL` | PostgreSQL URL (default: SQLite) |
| `APP_BASE_URL` | Public site URL, used for links and the logo in emails |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `MAIL_FROM` | Outgoing email over SMTP (Gmail needs an App Password) |
| `BREVO_API_KEY`, `MAIL_FROM` | Outgoing email over HTTPS (Brevo API). Takes priority over SMTP. Needed on hosts that block SMTP |
| `PROXY_HOPS` | Reverse proxies in front of the app (default 1) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | AI advisor |
| `ENABLE_CODE_RUNNER` | Default `false`; not a sandbox |
| `RATELIMIT_STORAGE_URI` | Redis URL when running several workers |

## Security

CSRF protection on every form, enforced Content-Security-Policy, hashed passwords, rate limits, one-time email codes (6 digits, 10 minutes, 5 tries, single use), no account enumeration, every password change signs out other devices, validated image uploads.

## Deployment (Render)

1. Push this folder to a GitHub repository (`git remote add origin <url>` then `git push -u origin main`).
2. In Render: **New > Blueprint**, pick the repository. `render.yaml` creates the web service and a PostgreSQL database and generates `SESSION_SECRET`.
3. Fill the prompted variables: `APP_BASE_URL` (your `https://....onrender.com` URL), `BREVO_API_KEY`, `MAIL_FROM`, `CONTACT_EMAIL`, `OPERATOR_NAME`, optionally `GEMINI_API_KEY` and `GEMINI_MODEL`.
4. Open `/health` (should say healthy), then register and click through every flow once.

Things to know about Render:
- **Free web services block outgoing SMTP (ports 25, 465, 587)**, so Gmail/SMTP mail will not work there. Use `BREVO_API_KEY` (HTTPS), or a paid instance. In Brevo, verify the address used in `MAIL_FROM` as a sender.
- The free web service filesystem is not persistent: **uploaded profile photos disappear on redeploy or restart** (the app falls back to the default avatar). Use a paid instance with a disk if photos matter.
- Free instances sleep when idle, and free-database limits change; check Render's current plan limits.
- If every visitor gets "Too many requests" together, set `PROXY_HOPS=2`.

Generic hosting: `gunicorn app:app --workers 1 --threads 8 --bind 0.0.0.0:8000` behind one HTTPS proxy, PostgreSQL, and `APP_ENV=production`. Old databases are upgraded automatically on start; manual SQL is in `migrations/`.

## Project structure

```
app.py, main.py             App setup, security headers, entry point
routes.py                   All routes and email helpers
models.py, forms.py         Database models, form validation
collaborative_filtering.py  Recommendation engine
gemini_service.py           AI advisor
mailer.py, envfile.py       Email (SMTP or Brevo API), .env loader
otp.py, tokens.py           One-time codes, signed tokens
code_compiler.py            Code runner (off by default)
data/                       Starter catalog (JSON)
migrations/                 Manual SQL upgrades
render.yaml                 Render Blueprint (web service + PostgreSQL)
templates/                  Jinja pages and emails/
static/                     css/, js/, images/, uploads/
```

## Status

Feature-complete and hardened, but **not yet run end-to-end against a real database, SMTP server or Gemini key**. Before going live, set up SMTP and click through every flow once (register, verify, login, reset, profile, account popups, delete). There is no automated test suite in this package.
