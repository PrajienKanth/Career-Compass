"""
Minimal SMTP mailer (standard library only).

Environment variables:
    SMTP_HOST, SMTP_PORT (default 587), SMTP_USERNAME, SMTP_PASSWORD,
    SMTP_STARTTLS (default true), SMTP_USE_SSL (default: true on port 465,
    otherwise false), MAIL_FROM (default: SMTP_USERNAME)

If SMTP_HOST is not set, mail is "not configured":
    - development: the message (including codes) is written to the log
      so the flow can be tried without a mail server. NOTHING is sent;
    - production: nothing is sent and an error is logged.

Test your settings from a terminal (prints the exact problem):
    python mailer.py you@example.com
"""

import json
import logging
import os
import re
import smtplib
import ssl
import threading
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 15


def _env(name, default=""):
    """Environment value without surrounding spaces or quotes."""

    value = os.environ.get(name, default)

    value = (value or "").strip()

    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":

        value = value[1:-1].strip()

    return value


def _flag(name, default):

    return _env(name, default).lower() in {"1", "true", "yes", "on"}


BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def uses_http_api():
    """True when a provider HTTPS API (Brevo) is configured.

    Some hosts (for example Render free web services) block outgoing
    SMTP ports, so an HTTPS API is the way to send mail there.
    """

    return bool(_env("BREVO_API_KEY"))


def is_mail_configured():

    return uses_http_api() or bool(_env("SMTP_HOST"))


def smtp_settings():
    """The effective connection settings (never includes the password)."""

    host = _env("SMTP_HOST")

    try:

        port = int(_env("SMTP_PORT", "587") or "587")

    except ValueError:

        logger.error("SMTP_PORT is not a number; using 587.")

        port = 587

    # Port 465 is "implicit TLS" (SMTPS). Using STARTTLS there just hangs,
    # so it is switched on automatically unless explicitly disabled.
    ssl_default = "true" if port == 465 else "false"

    use_ssl = _flag("SMTP_USE_SSL", ssl_default)

    starttls = (not use_ssl) and _flag("SMTP_STARTTLS", "true")

    username = _env("SMTP_USERNAME")

    password = _env("SMTP_PASSWORD")

    if "gmail.com" in host.lower():

        # Google shows app passwords as "abcd efgh ijkl mnop"
        password = password.replace(" ", "")

    sender = _env("MAIL_FROM") or username

    return {
        "host": host,
        "port": port,
        "use_ssl": use_ssl,
        "starttls": starttls,
        "username": username,
        "password": password,
        "sender": sender,
    }


def describe_config():
    """One line for the start-up log. Returns (configured, text)."""

    if uses_http_api():

        sender = parseaddr(_env("MAIL_FROM"))[1]

        return True, (
            "Brevo HTTPS API, "
            f"from={sender if sender else 'MISSING (set MAIL_FROM to a verified sender)'}"
        )

    if not is_mail_configured():

        return False, (
            "SMTP_HOST is not set: emails are NOT sent, they are only "
            "printed in this log (development) or dropped (production)."
        )

    cfg = smtp_settings()

    mode = (
        "SSL" if cfg["use_ssl"]
        else "STARTTLS" if cfg["starttls"]
        else "plain (no encryption)"
    )

    return True, (
        f"SMTP {cfg['host']}:{cfg['port']} ({mode}), "
        f"login={'yes' if cfg['username'] and cfg['password'] else 'no'}, "
        f"from={'set' if cfg['sender'] else 'MISSING (set MAIL_FROM or SMTP_USERNAME)'}"
    )


_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")

_ANY_ADDRESS = re.compile(r"\S+@[\w.-]+")


def explain_error(exc):
    """Short, secret-free reason for a failed send, with a hint."""

    kind = type(exc).__name__

    detail = ""

    code = getattr(exc, "smtp_code", None)

    if code is not None:

        raw = getattr(exc, "smtp_error", b"")

        if isinstance(raw, bytes):

            raw = raw.decode("utf-8", "replace")

        detail = f"{code} {_ADDRESS.sub('<address>', str(raw))[:140]}"

    else:

        detail = _ADDRESS.sub("<address>", str(exc))[:140]

    hint = ""

    if isinstance(exc, smtplib.SMTPAuthenticationError) or code in (534, 535):

        hint = (
            "Login rejected: check SMTP_USERNAME / SMTP_PASSWORD "
            "(Gmail needs an App Password, not the normal password)."
        )

    elif isinstance(exc, smtplib.SMTPSenderRefused):

        hint = "Sender rejected: MAIL_FROM must be an address your SMTP account may send from."

    elif isinstance(exc, smtplib.SMTPRecipientsRefused):

        hint = "The recipient address was refused by the server."

    elif isinstance(exc, (ssl.SSLError, smtplib.SMTPNotSupportedError)):

        hint = (
            "TLS problem: port 587 -> SMTP_STARTTLS=true, SMTP_USE_SSL=false; "
            "port 465 -> SMTP_USE_SSL=true."
        )

    elif isinstance(exc, (TimeoutError, ConnectionError, OSError)):

        hint = (
            "Could not connect: check SMTP_HOST and SMTP_PORT, and that "
            "your host/firewall allows outgoing SMTP."
        )

    elif isinstance(exc, smtplib.SMTPServerDisconnected):

        hint = "The server closed the connection: wrong port or TLS mode."

    return f"{kind}: {detail}" + (f" -> {hint}" if hint else "")


def build_message(sender, to_address, subject, body, html=None):

    message = EmailMessage()

    message["From"] = sender

    message["To"] = to_address

    message["Subject"] = subject

    message.set_content(body)

    if html:

        message.add_alternative(html, subtype="html")

    return message


def _send_via_brevo(to_address, subject, body, html):
    """POST to the Brevo transactional API. Raises on failure."""

    name, address = parseaddr(_env("MAIL_FROM"))

    if not address:

        raise ValueError("MAIL_FROM must be set to a sender verified in Brevo")

    payload = {
        "sender": {"email": address, **({"name": name} if name else {})},
        "to": [{"email": to_address}],
        "subject": subject,
    }

    # The API takes one body type per request: HTML when we have it.
    if html:

        payload["htmlContent"] = html

    else:

        payload["textContent"] = body

    request = urllib.request.Request(
        BREVO_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "api-key": _env("BREVO_API_KEY"),
            "content-type": "application/json",
            "accept": "application/json",
        },
    )

    with urllib.request.urlopen(request, timeout=SMTP_TIMEOUT_SECONDS) as reply:

        if not 200 <= reply.status < 300:

            raise RuntimeError(f"Brevo answered HTTP {reply.status}")


def explain_api_error(exc):
    """Readable, secret-free reason for an API failure."""

    if isinstance(exc, urllib.error.HTTPError):

        try:

            detail = exc.read(300).decode("utf-8", "replace")

        except Exception:

            detail = ""

        hint = {
            401: "BREVO_API_KEY is wrong or revoked.",
            403: "The sender (MAIL_FROM) is not a verified sender, or the IP is not allowed in Brevo.",
            400: "Brevo rejected the request: check MAIL_FROM and the recipient address.",
            429: "Brevo rate/quota limit reached.",
        }.get(exc.code, "")

        return f"HTTP {exc.code} from Brevo. {hint} {_ANY_ADDRESS.sub('<address>', detail)}".strip()

    if isinstance(exc, urllib.error.URLError):

        return f"Could not reach api.brevo.com ({exc.reason}). Check the network."

    return f"{type(exc).__name__}: {_ADDRESS.sub('<address>', str(exc))}"


def send_email(to_address, subject, body, is_production=False, html=None):
    """
    Send an email: plain text, plus an optional HTML alternative.
    Returns True if it was handed to the SMTP server (or logged in
    development), False otherwise. Never raises.
    """

    if not to_address:

        return False

    if not is_mail_configured():

        if is_production:

            logger.error("Email not sent: set BREVO_API_KEY or SMTP_HOST.")

            return False

        logger.warning(
            "SMTP not configured - DEVELOPMENT email (NOT actually sent) to %s\n"
            "Subject: %s\n\n%s",
            to_address,
            subject,
            body,
        )

        return True

    if uses_http_api():

        try:

            _send_via_brevo(to_address, subject, body, html)

            logger.info("Email sent (API): '%s'", subject)

            return True

        except Exception as exc:

            logger.error("EMAIL SENDING FAILED - %s", explain_api_error(exc))

            return False

    try:

        cfg = smtp_settings()

        if not cfg["sender"]:

            logger.error("Email not sent: set MAIL_FROM or SMTP_USERNAME.")

            return False

        message = build_message(cfg["sender"], to_address, subject, body, html)

        context = ssl.create_default_context()

        if cfg["use_ssl"]:

            server = smtplib.SMTP_SSL(
                cfg["host"], cfg["port"],
                timeout=SMTP_TIMEOUT_SECONDS, context=context
            )

        else:

            server = smtplib.SMTP(
                cfg["host"], cfg["port"], timeout=SMTP_TIMEOUT_SECONDS
            )

        with server:

            if cfg["starttls"]:

                server.starttls(context=context)

            if cfg["username"] and cfg["password"]:

                server.login(cfg["username"], cfg["password"])

            server.send_message(message)

        logger.info("Email sent: '%s'", subject)

        return True

    except Exception as exc:

        logger.error("EMAIL SENDING FAILED - %s", explain_error(exc))

        return False


def send_email_async(to_address, subject, body, is_production=False, html=None):
    """
    Send in a background thread so the page is not held up by a slow
    SMTP server (and so a known and an unknown address take equally long,
    which stops response timing from revealing which accounts exist).
    Without SMTP configured it runs inline (it only logs). Failures are
    logged as "EMAIL SENDING FAILED". Returns True when handed off.
    """

    if not to_address:

        return False

    if not is_mail_configured():

        return send_email(
            to_address, subject, body, is_production=is_production, html=html
        )

    threading.Thread(
        target=send_email,
        args=(to_address, subject, body),
        kwargs={"is_production": is_production, "html": html},
        daemon=True,
        name="send-email",
    ).start()

    return True


if __name__ == "__main__":

    import sys

    from envfile import load_env_file

    load_env_file()

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    target = sys.argv[1] if len(sys.argv) > 1 else None

    configured, text = describe_config()

    print("Settings:", text)

    if not configured:

        print("\nSMTP_HOST is not set (is it in .env or exported?). Nothing can be sent.")

        sys.exit(1)

    if not target:

        print("\nUsage: python mailer.py you@example.com")

        sys.exit(2)

    ok = send_email(
        target,
        "Career Compass test email",
        "If you can read this, your SMTP settings work.",
        html="<h2>Career Compass</h2><p>If you can read this, your SMTP settings work.</p>",
    )

    print("\nRESULT:", "sent - check the inbox (and spam)" if ok else "FAILED - see the reason above")

    sys.exit(0 if ok else 1)
