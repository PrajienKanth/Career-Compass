"""Small, dependency-free security helpers (unit-testable without the app)."""

from urllib.parse import urlparse


def is_safe_redirect_target(target):
    """
    Allow only same-site relative paths such as "/courses".
    Rejects "//host", "/\\host", absolute URLs and anything with
    a scheme or network location.
    """

    if not target or not isinstance(target, str):
        return False

    if not target.startswith("/"):
        return False

    if target.startswith("//") or target.startswith("/\\"):
        return False

    parsed = urlparse(target)

    return not parsed.scheme and not parsed.netloc


def parse_session_id(raw):
    """
    Split a Flask-Login session id into (user_id, session_version).

    New sessions store "<id>:<version>". Sessions created before the
    version existed store just "<id>" and count as version 0, so
    existing logins keep working until the first password change.
    Returns None for malformed values.
    """

    try:

        text = str(raw)

        if ":" in text:

            user_part, version_part = text.split(":", 1)

            return int(user_part), int(version_part)

        return int(text), 0

    except (TypeError, ValueError):

        return None
