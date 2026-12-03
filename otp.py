"""
One-time passcodes (OTP) for password reset.

Pure helpers (no Flask/database) so they can be unit-tested.

Design:
- 6 random digits from the OS CSPRNG (``secrets``).
- Never stored in plain text: an HMAC-SHA256 keyed with the app secret
  and bound to the user id is stored instead.
- Valid for 10 minutes, at most 5 wrong guesses, single use.
- At least 60 seconds between two codes for the same account.
"""

import hashlib
import hmac
import re
import secrets

OTP_LENGTH = 6
OTP_TTL_SECONDS = 10 * 60
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60

# After a correct code the user has this long to choose a new password.
RESET_GRANT_TTL_SECONDS = 10 * 60

_FORMAT = re.compile(rf"^\d{{{OTP_LENGTH}}}$")


def generate_otp():
    """Return a zero-padded random code such as '048213'."""

    return f"{secrets.randbelow(10 ** OTP_LENGTH):0{OTP_LENGTH}d}"


def normalize_otp(value):
    """Strip spaces/dashes users may type or paste ('123 456' -> '123456')."""

    return re.sub(r"[\s-]+", "", str(value or ""))


def is_valid_format(value):

    return bool(_FORMAT.match(normalize_otp(value)))


def hash_otp(secret_key, user_id, code):

    message = f"{int(user_id)}:{normalize_otp(code)}".encode("utf-8")

    return hmac.new(
        str(secret_key).encode("utf-8"),
        message,
        hashlib.sha256
    ).hexdigest()


def verify_otp(secret_key, user_id, code, expected_hash):
    """Constant-time check of a submitted code against the stored hash."""

    if not is_valid_format(code) or not expected_hash:

        return False

    return hmac.compare_digest(
        hash_otp(secret_key, user_id, code),
        str(expected_hash)
    )
