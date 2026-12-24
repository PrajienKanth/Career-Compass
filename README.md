# Career Compass

A career guidance web app for students. It matches a student's skills and degree with career paths,
shows what to learn next, and gives courses, roadmaps, coding practice, aptitude tests and an AI advisor in one place.

## Features

- **Career paths** with a skill match percentage, skills you have, skills to learn, and a "for your degree" badge.
- **Degree and branch recommendations**: choose your degree (B.E / B.Tech, B.Sc, BCA, MBA ...) and branch in your profile, and the dashboard recommends careers and courses that fit.
- **Dashboard "Your next steps"** with buttons to the right course, roadmap or goal page.
- **Roadmaps** with four stages per career and your known skills ticked off.
- **Courses**: 25 courses, each with 4 modules. Every module has 13 sections (overview, objectives, prerequisites, topics, notes, examples, exercises, assignment, quiz, mini project, resources, assessment, summary). Completing a course adds its skills to your profile.
- **Coding practice**: 5 problems with a code editor (line numbers, auto-indent, auto-close brackets), run and submit.
- **Aptitude tests**: logical, verbal, quantitative and technical, 40 questions in total, with results and history.
- **AI advisor** powered by Gemini (optional). Without an API key it uses simple built-in replies.
- **Career goals** with target date and progress tracking.
- **Dashboard analytics**: activity status, streaks, a daily activity heatmap, weekly chart and recent activity, built from the student's own actions.
- **Skill tags**: pick skills from a drop-down or type your own.
- **Photo editor**: choose or upload, crop, zoom, rotate and straighten.
- Profile with photo upload, animated landing page, sticky navigation, mobile friendly layouts.

## How recommendations work

The recommender is rule-based and content-based. It does not train a model.

1. **Skills**: a student's skills are compared with each career's required skills. `match % = matched skills / required skills x 100`.
   Common words are mapped to the skills in the data (for example `python` and `js` count as `programming`; `sql` counts as `database`). See `SKILL_ALIASES` in `utils.py`.
2. **Degree and branch**: the branch text (for example "ECE") is mapped to a domain, and careers and courses in that domain or related domains are recommended (`degree_reco.py`).
3. The result is shown on the Career Paths page, the dashboard, the roadmaps and the goal page.

## Tech stack

Python 3.12, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, SQLite (local) or PostgreSQL (production), plain HTML, CSS and JavaScript.
Optional: Google Gemini (`google-genai`). Icons are bundled (Font Awesome Free). Bootstrap, Chart.js and CodeMirror are loaded from a CDN.

## Project structure

```
app.py              Flask app, configuration, CSRF, security settings
main.py             Entry point (python main.py or gunicorn main:app)
routes.py           All pages and API endpoints
models.py           Database tables
forms.py            Forms and validation
utils.py            Skill matching, safe redirects, code checking, email sending
degree_reco.py      Degree and branch recommendations
page_data.py        Data prepared for each page
profile_pages.py    Profile page data and photo upload
analytics.py        Dashboard activity analytics
skills.py           Skill tags and suggestions
recommend.py        Study and improvement cards on the dashboard
data_loader.py      Loads data/*.json into the database on first start
gemini_service.py   Gemini AI advisor
data/               courses, course modules, career paths, coding problems, aptitude questions (JSON)
templates/, static/ Pages, styles, scripts, images, icons
```

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then edit the values (or export them in your shell)
python main.py                   # opens on http://localhost:5000
```

The first start creates the database and loads the data from `data/`.
Locally it uses SQLite (`instance/career_compass.db`) unless `DATABASE_URL` is set.

### Environment variables

| Name | Needed | What it does |
| --- | --- | --- |
| `SESSION_SECRET` | production | Secret key for sessions. Use a long random string. If missing, a random key is saved in `instance/`. |
| `DATABASE_URL` | production | PostgreSQL connection string. `postgres://` is converted automatically. |
| `GEMINI_API_KEY` | optional | Turns on the Gemini AI advisor. Never commit this key. |
| `GEMINI_MODEL` | optional | Model name. Default `gemini-3.6-flash`. |
| `APP_BASE_URL` | production | Public URL, for example `https://your-app.onrender.com`. Used in password reset links. |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` | optional | SMTP settings for password reset emails. |
| `APP_TIMEZONE` | optional | Time zone used to count activity days. Default `Asia/Kolkata`. |
| `FLASK_DEBUG` | local only | `1` turns on debug mode. Keep it off in production. |
| `ENABLE_CODE_EXECUTION` | local only | `1` lets the app run submitted Python code to judge it. **Never enable on a public server**, because it is not sandboxed. Without it, code results show "Not Judged". |

## Deploy on Render

1. Push the project to GitHub.
2. In Render, create a **PostgreSQL** database (**New > PostgreSQL**). Copy its **Internal Database URL**.
3. Create a **Web Service** (**New > Web Service**) from your GitHub repository and set:
   - **Language / Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn main:app --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT`
   - **Health Check Path**: `/login`
4. Add environment variables: `PYTHON_VERSION` = `3.12.8`, `SESSION_SECRET` (random string), `DATABASE_URL` (the URL from step 2), and optionally `GEMINI_API_KEY` and the `MAIL_*` values.
5. Deploy. When the URL is known (`https://xxxx.onrender.com`), add it as `APP_BASE_URL` and redeploy.

Use one worker so the first-start data load cannot run twice. The long timeout is for slow AI answers.

Notes for Render's free plan (check Render's current docs):

- The service sleeps after 15 minutes without traffic and takes about a minute to wake.
- Local files are lost on redeploy or restart, so **uploaded profile photos disappear**. Use a paid plan with a disk or external storage if you need them.
- Free PostgreSQL databases expire after 30 days.
- Outgoing SMTP on ports 25, 465 and 587 is blocked. For password reset emails use a provider that supports port 2525 and set `MAIL_PORT=2525`.

## Security notes

- Forms and AJAX calls use CSRF tokens. Passwords are hashed. Login redirects only go to pages on this site.
- Uploaded photos are checked by file content (PNG, JPG, GIF) and limited to 2 MB.
- Do not commit `.env`, API keys or the `instance/` folder (they are in `.gitignore`).
- Privacy Policy and Terms pages are templates. Read them and change them to match how you really run the app.
- The project has no automated test suite yet.
