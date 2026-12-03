"""
Helpers for binding a password-reset session to the current password.
(Password reset and email verification use one-time codes: see otp.py.)
"""

import hashlib


def password_fingerprint(password_hash):
    """Short, non-reversible marker of the current password hash."""

    return hashlib.sha256(
        (password_hash or "").encode("utf-8")
    ).hexdigest()[:16]
