import os
import secrets
import logging
import time

from flask import Flask, jsonify, g
from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_login import LoginManager, current_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


# .env FILE
#
# Python does not read .env by itself: load it first so the settings
# written there (SMTP_*, SESSION_SECRET, ...) are really used. Variables
# already set in the real environment always win.

import envfile

_ENV_FILE_KEYS = envfile.load_env_file()


# ENVIRONMENT
#
# APP_ENV=production  -> strict settings (required secret, secure cookies, HSTS)
# APP_ENV=development -> relaxed settings for local work (default)

APP_ENV = os.environ.get(
    "APP_ENV",
    "development"
).strip().lower()

IS_PRODUCTION = APP_ENV == "production"


# LOGGING

logging.basicConfig(
    level=(
        logging.INFO
        if IS_PRODUCTION
        else logging.DEBUG
    )
)


# DATABASE BASE

class Base(DeclarativeBase):
    pass


db = SQLAlchemy(
    model_class=Base
)


# FLASK APPLICATION

app = Flask(__name__)


# SECRET KEY
#
# Production refuses to start without a real secret.
# Development uses a random per-process key (sessions are
# reset on restart, which is fine locally).

_secret_key = os.environ.get("SESSION_SECRET")

if not _secret_key:

    if IS_PRODUCTION:

        raise RuntimeError(
            "SESSION_SECRET environment variable is required "
            "when APP_ENV=production."
        )

    _secret_key = secrets.token_hex(32)

app.secret_key = _secret_key


# PROXY
#
# Only correct when exactly one reverse proxy sits in front of the app.

try:

    _proxy_hops = max(1, int(os.environ.get("PROXY_HOPS", "1")))

except ValueError:

    _proxy_hops = 1

app.wsgi_app = ProxyFix(
    app.wsgi_app,
    x_for=_proxy_hops,
    x_proto=_proxy_hops,
    x_host=_proxy_hops
)


# SESSION COOKIES

app.config["SESSION_COOKIE_HTTPONLY"] = True

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

app.config["SESSION_COOKIE_SECURE"] = IS_PRODUCTION

app.config["REMEMBER_COOKIE_HTTPONLY"] = True

app.config["REMEMBER_COOKIE_SAMESITE"] = "Lax"

app.config["REMEMBER_COOKIE_SECURE"] = IS_PRODUCTION

app.config["PERMANENT_SESSION_LIFETIME"] = 60 * 60 * 24 * 7


# DATABASE CONFIGURATION

_database_url = os.environ.get(
    "DATABASE_URL",
    "sqlite:///career_compass.db"
)

# Some hosts hand out "postgres://", which SQLAlchemy 2 rejects.
if _database_url.startswith("postgres://"):

    _database_url = "postgresql://" + _database_url[len("postgres://"):]

app.config["SQLALCHEMY_DATABASE_URI"] = _database_url

app.config[
    "SQLALCHEMY_ENGINE_OPTIONS"
] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

app.config[
    "SQLALCHEMY_TRACK_MODIFICATIONS"
] = False


# FILE UPLOAD LIMIT

app.config[
    "MAX_CONTENT_LENGTH"
] = 5 * 1024 * 1024


# CSRF CONFIGURATION

app.config[
    "WTF_CSRF_ENABLED"
] = True

app.config[
    "WTF_CSRF_TIME_LIMIT"
] = 3600


# INITIALIZE DATABASE

db.init_app(app)


# INITIALIZE CSRF

csrf = CSRFProtect(app)


# RATE LIMITING
#
# The default in-memory storage is per-process. For several
# gunicorn workers set RATELIMIT_STORAGE_URI (for example a
# Redis URL) so limits are shared.

def user_or_ip_key():

    try:

        if current_user and current_user.is_authenticated:

            return f"user:{current_user.get_id()}"

    except Exception:

        pass

    return get_remote_address()


limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=[],
    storage_uri=os.environ.get(
        "RATELIMIT_STORAGE_URI",
        "memory://"
    ),
)


# LOGIN MANAGER

login_manager = LoginManager()

login_manager.init_app(app)

login_manager.login_view = "login"

login_manager.login_message = (
    "Please log in to access this page."
)

login_manager.login_message_category = "info"


# SECURITY HEADERS
#
# The Content-Security-Policy is ENFORCED by default. Scripts must come
# from this site, the listed CDNs, or carry the per-request nonce, so
# injected inline scripts and inline event handlers do not run. Styles
# still allow 'unsafe-inline' (templates use style="..." attributes);
# that is far less dangerous than inline scripts.
#
# Roll back without a deploy of code: CSP_MODE=report-only (violations
# are only logged in the browser console) or CSP_MODE=off.

CSP_MODE = os.environ.get(
    "CSP_MODE",
    "enforce"
).strip().lower()


@app.before_request
def make_csp_nonce():

    g.csp_nonce = secrets.token_urlsafe(16)


@app.context_processor
def inject_csp_nonce():

    return {"csp_nonce": getattr(g, "csp_nonce", "")}


def build_csp(nonce):

    return (
        "default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}' "
        "https://cdn.jsdelivr.net https://cdnjs.cloudflare.com "
        "https://unpkg.com; "
        "style-src 'self' 'unsafe-inline' "
        "https://cdn.jsdelivr.net https://cdnjs.cloudflare.com "
        "https://unpkg.com https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com "
        "https://cdnjs.cloudflare.com; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )


@app.after_request
def set_security_headers(response):

    response.headers.setdefault(
        "X-Content-Type-Options",
        "nosniff"
    )

    response.headers.setdefault(
        "X-Frame-Options",
        "DENY"
    )

    response.headers.setdefault(
        "Referrer-Policy",
        "strict-origin-when-cross-origin"
    )

    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), geolocation=(), payment=()"
    )

    if CSP_MODE != "off":

        header = (
            "Content-Security-Policy-Report-Only"
            if CSP_MODE == "report-only"
            else "Content-Security-Policy"
        )

        response.headers.setdefault(
            header,
            build_csp(getattr(g, "csp_nonce", ""))
        )

    if IS_PRODUCTION:

        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains"
        )

    return response


# HEALTH CHECK

@app.route("/health")
@limiter.exempt
def health():

    try:

        db.session.execute(text("SELECT 1"))

        return jsonify({"status": "ok"}), 200

    except Exception:

        app.logger.exception("Health check failed")

        return jsonify({"status": "error"}), 503


# CREATE DATABASE TABLES

def create_tables():
    """
    Create missing tables. With several gunicorn workers starting at
    once, two of them can race to create the same table; the loser
    retries once (the tables then exist). A second failure is a real
    problem (bad DATABASE_URL, no permission) and stops the start.
    """

    last_error = None

    for attempt in (1, 2):

        try:

            with app.app_context():

                import models  # noqa: F401  (registers the tables)

                db.create_all()

            return

        except Exception as exc:

            last_error = exc

            app.logger.warning(
                "Table creation attempt %s failed (%s)",
                attempt,
                type(exc).__name__
            )

            time.sleep(1.5)

    raise last_error


create_tables()


# UPGRADE OLD DATABASES
#
# db.create_all() only creates MISSING TABLES; it never adds columns to a
# table that already exists. A database created by an older version of
# this app therefore lacks the columns added later, and every query on
# the user table fails with a server error ("no such column ...").
# These additive, idempotent statements add whatever is missing. Each
# one is the same as the matching file in migrations/.

SCHEMA_UPGRADES = (
    ("user", "session_version", "INTEGER NOT NULL DEFAULT 0"),
    ("user", "email_verified", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("user", "last_login_at", "TIMESTAMP NULL"),
    ("user", "terms_accepted_at", "TIMESTAMP NULL"),
)


def upgrade_schema():

    from sqlalchemy import inspect

    with app.app_context():

        try:

            inspector = inspect(db.engine)

        except Exception as exc:

            app.logger.error(
                "Could not inspect the database (%s).",
                type(exc).__name__
            )

            return

        for table, column, ddl in SCHEMA_UPGRADES:

            try:

                if not inspector.has_table(table):

                    continue

                existing = {
                    item["name"]
                    for item in inspector.get_columns(table)
                }

                if column in existing:

                    continue

                with db.engine.begin() as connection:

                    connection.execute(
                        text(
                            f'ALTER TABLE "{table}" '
                            f"ADD COLUMN {column} {ddl}"
                        )
                    )

                app.logger.warning(
                    "Database upgraded: added column %s.%s",
                    table,
                    column
                )

            except Exception as exc:

                # Another worker may have added it a moment ago, or the
                # database user lacks permission: apply migrations/*.sql.

                app.logger.error(
                    "Automatic upgrade of %s.%s failed (%s). "
                    "Apply the SQL in migrations/ manually.",
                    table,
                    column,
                    type(exc).__name__
                )


upgrade_schema()


# EMAIL STATUS (shown at every start so a missing SMTP setup is obvious)

import mailer

_mail_ok, _mail_text = mailer.describe_config()

if _ENV_FILE_KEYS:

    app.logger.info(
        ".env loaded (%s variables)", len(_ENV_FILE_KEYS)
    )

(app.logger.info if _mail_ok else app.logger.warning)(
    "EMAIL: %s", _mail_text
)


# PRODUCTION CONFIGURATION WARNINGS
#
# Not fatal (the app still works) but each one is a launch risk.

def log_production_warnings():

    if not IS_PRODUCTION:

        return

    problems = []

    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):

        problems.append(
            "DATABASE_URL is SQLite: use PostgreSQL in production."
        )

    if not mailer.is_mail_configured():

        problems.append(
            "No email provider: set BREVO_API_KEY (HTTPS API) or SMTP_HOST. "
            "Without it no verification/reset emails are sent."
        )

    elif os.environ.get("RENDER") and not mailer.uses_http_api():

        problems.append(
            "Running on Render with SMTP: Render free web services block "
            "SMTP ports 25/465/587. Use BREVO_API_KEY or a paid instance."
        )

    if not os.environ.get("APP_BASE_URL"):

        problems.append(
            "APP_BASE_URL is not set: links in emails are disabled."
        )

    if os.environ.get(
        "RATELIMIT_STORAGE_URI", "memory://"
    ).startswith("memory"):

        problems.append(
            "RATELIMIT_STORAGE_URI is not set: rate limits are "
            "per-process (use Redis with several workers)."
        )

    if not os.environ.get("CONTACT_EMAIL"):

        problems.append(
            "CONTACT_EMAIL is not set: the Privacy/Terms pages show "
            "no contact."
        )

    if os.environ.get("ENABLE_CODE_RUNNER", "").strip().lower() in {
        "1", "true", "yes", "on"
    }:

        problems.append(
            "ENABLE_CODE_RUNNER is ON: submitted code runs on this "
            "host. Only safe in an isolated, disposable sandbox."
        )

    for problem in problems:

        app.logger.warning("PRODUCTION CHECK: %s", problem)


log_production_warnings()


# IMPORT ROUTES

from routes import *


# LOCAL DEVELOPMENT ENTRY POINT
#
# Production must use a WSGI server, for example:
#   gunicorn app:app

if __name__ == "__main__":

    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=(
            not IS_PRODUCTION
            and os.environ.get("FLASK_DEBUG") == "1"
        )
    )
