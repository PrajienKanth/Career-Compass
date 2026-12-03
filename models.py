from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from sqlalchemy import false as sa_false

from app import db, login_manager
from security import parse_session_id

import json


def utcnow():
    """Naive UTC timestamp (replaces the deprecated datetime.utcnow)."""

    return datetime.now(timezone.utc).replace(tzinfo=None)


@login_manager.user_loader
def load_user(session_id):
    """
    Session ids look like "<user id>:<session version>". Changing a
    password bumps the version, which invalidates every other session
    of that user immediately.
    """

    parsed = parse_session_id(session_id)

    if parsed is None:

        return None

    user_id, version = parsed

    user = db.session.get(User, user_id)

    if user is None or (user.session_version or 0) != version:

        return None

    return user


class User(UserMixin, db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    username = db.Column(
        db.String(64),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(256),
        nullable=False
    )

    profile_photo = db.Column(
        db.String(255),
        default="default_profile.jpg"
    )

    date_of_birth = db.Column(
        db.Date,
        nullable=True
    )

    academic_domain = db.Column(
        db.String(120),
        nullable=True
    )

    specialization = db.Column(
        db.String(120),
        nullable=True
    )

    sports_achievements = db.Column(
        db.Text,
        nullable=True
    )

    extracurricular = db.Column(
        db.Text,
        nullable=True
    )

    hobbies = db.Column(
        db.Text,
        nullable=True
    )

    joined_date = db.Column(
        db.DateTime,
        default=utcnow
    )

    # Incremented on password change/reset to sign out all other sessions.
    session_version = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0"
    )

    email_verified = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=sa_false()
    )

    # When the user accepted the Terms / Privacy Policy at sign-up.
    terms_accepted_at = db.Column(
        db.DateTime,
        nullable=True
    )

    # Last successful login (used for the "welcome back" email).
    last_login_at = db.Column(
        db.DateTime,
        nullable=True
    )

    skills = db.Column(
        db.Text,
        default="{}"
    )

    # User's saved courses
    courses = db.relationship(
        "UserCourse",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    # User's code submissions
    submissions = db.relationship(
        "CodeSubmission",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    # User's aptitude test results
    aptitude_results = db.relationship(
        "AptitudeResult",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    # Email-verification one-time codes
    verify_otps = db.relationship(
        "EmailVerifyOtp",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )


    # Password-reset one-time codes
    reset_otps = db.relationship(
        "PasswordResetOtp",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    # User's AI chat history
    chats = db.relationship(
        "ChatHistory",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    # User's recommendation interactions
    recommendation_interactions = db.relationship(
        "RecommendationInteraction",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def get_id(self):

        return f"{self.id}:{self.session_version or 0}"

    def invalidate_sessions(self):
        """Sign out every existing session of this user."""

        self.session_version = (self.session_version or 0) + 1

    def set_password(self, password):

        self.password_hash = generate_password_hash(
            password
        )

    def check_password(self, password):

        return check_password_hash(
            self.password_hash,
            password
        )

    def set_skills(self, skills_dict):

        self.skills = json.dumps(
            skills_dict
        )

    def get_skills(self):

        try:

            return json.loads(
                self.skills
            )

        except Exception:

            return {}


class UserCourse(db.Model):

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "course_id",
            name="uq_user_course"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    course_id = db.Column(
        db.String(64),
        nullable=False
    )

    saved_date = db.Column(
        db.DateTime,
        default=utcnow
    )

    notes = db.Column(
        db.Text,
        nullable=True
    )


class CodeSubmission(db.Model):

    __table_args__ = (
        db.Index(
            "ix_code_submission_user_problem",
            "user_id",
            "problem_id"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    problem_id = db.Column(
        db.String(64),
        nullable=False
    )

    code = db.Column(
        db.Text,
        nullable=False
    )

    language = db.Column(
        db.String(50),
        nullable=False
    )

    status = db.Column(
        db.String(50),
        nullable=False
    )

    submitted_date = db.Column(
        db.DateTime,
        default=utcnow
    )


class AptitudeResult(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    test_type = db.Column(
        db.String(100),
        nullable=False
    )

    score = db.Column(
        db.Integer,
        nullable=False
    )

    max_score = db.Column(
        db.Integer,
        nullable=False
    )

    completed_date = db.Column(
        db.DateTime,
        default=utcnow
    )

    def get_percentage(self):

        return (
            self.score / self.max_score
        ) * 100 if self.max_score > 0 else 0


class ChatHistory(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    message = db.Column(
        db.Text,
        nullable=False
    )

    response = db.Column(
        db.Text,
        nullable=False
    )

    timestamp = db.Column(
        db.DateTime,
        default=utcnow
    )


class RecommendationInteraction(db.Model):

    __tablename__ = "recommendation_interactions"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    item_id = db.Column(
        db.String(100),
        nullable=False,
        index=True
    )

    item_type = db.Column(
        db.String(50),
        nullable=False,
        default="course",
        index=True
    )

    interaction_type = db.Column(
        db.String(50),
        nullable=False,
        index=True
    )

    weight = db.Column(
        db.Float,
        nullable=False,
        default=1.0
    )

    created_at = db.Column(
        db.DateTime,
        default=utcnow,
        nullable=False,
        index=True
    )

    def __repr__(self):

        return (
            f"<RecommendationInteraction "
            f"user={self.user_id} "
            f"item={self.item_id} "
            f"type={self.interaction_type}>"
        )


class PasswordResetOtp(db.Model):
    """
    A password-reset one-time code. Only a keyed hash of the code is
    stored (see otp.py). The table is created automatically by
    db.create_all(), so no migration is needed.
    """

    __tablename__ = "password_reset_otp"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    code_hash = db.Column(
        db.String(64),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=utcnow,
        nullable=False
    )

    expires_at = db.Column(
        db.DateTime,
        nullable=False
    )

    attempts = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    used = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )


class EmailVerifyOtp(db.Model):
    """One-time code that proves control of the account's email address."""

    __tablename__ = "email_verify_otp"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    # The address the code was sent to (a code is void if the email changes)
    email = db.Column(db.String(120), nullable=False)

    code_hash = db.Column(db.String(64), nullable=False)

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    expires_at = db.Column(db.DateTime, nullable=False)

    attempts = db.Column(db.Integer, nullable=False, default=0)

    used = db.Column(db.Boolean, nullable=False, default=False)
