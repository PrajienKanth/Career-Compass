import os
import re
import time
import textwrap
from datetime import datetime, timedelta

from flask import (
    render_template,
    url_for,
    flash,
    redirect,
    request,
    jsonify,
    session,
)

from flask_login import (
    login_user,
    logout_user,
    current_user,
    login_required,
)

from sqlalchemy.exc import IntegrityError

from app import app, db, limiter, user_or_ip_key, IS_PRODUCTION
from uploads import save_profile_photo
from security import is_safe_redirect_target
import mailer
import otp
import tokens
from starters import (
    JAVA_STARTERS,
    JAVA_DEFAULT,
    C_STARTERS,
    C_DEFAULT,
)

from models import (
    User,
    UserCourse,
    CodeSubmission,
    AptitudeResult,
    ChatHistory,
    PasswordResetOtp,
    EmailVerifyOtp,
    utcnow,
)

from forms import (
    RegistrationForm,
    LoginForm,
    UpdateProfileForm,
    SkillsForm,
    ChatForm,
    CodeSubmissionForm,
    ChangePasswordForm,
    ChangePasswordOtpForm,
    DeleteAccountForm,
    ForgotPasswordForm,
    ResetPasswordForm,
    VerifyOtpForm,
)

from code_compiler import (
    compile_and_run,
    is_runner_enabled,
    RUNNER_DISABLED_MESSAGE,
)

from utils import (
    load_course_data,
    load_coding_problems,
    load_aptitude_questions,
    load_career_paths,
)

from collaborative_filtering import (
    get_recommendations,
    record_course_interaction,
)

from gemini_service import (
    generate_advisor_response,
    AI_UNAVAILABLE_MESSAGE,
)

# EMAIL VERIFICATION SETTINGS

# When true, unverified users cannot use the AI advisor.
REQUIRE_EMAIL_VERIFICATION = os.environ.get(
    "REQUIRE_EMAIL_VERIFICATION",
    "false"
).strip().lower() in {"1", "true", "yes", "on"}


def external_url(endpoint, **values):
    """
    Absolute URL used inside emails.

    APP_BASE_URL (for example https://careers.example.com) is used so a
    forged Host header can never put an attacker's domain in a reset
    link. It is required in production; in development the request's
    own host is used.
    """

    path = url_for(endpoint, **values)

    base = os.environ.get("APP_BASE_URL", "").strip().rstrip("/")

    if base:

        return base + path

    if IS_PRODUCTION:

        return None

    return url_for(endpoint, _external=True, **values)


def email_logo_url():
    """Public URL of the logo for emails (only when APP_BASE_URL is set,
    because mail clients cannot load localhost images)."""

    base = os.environ.get("APP_BASE_URL", "").strip().rstrip("/")

    if not base:

        return ""

    return base + url_for("static", filename="images/logo-email.png")


app.jinja_env.globals["email_logo_url"] = email_logo_url


def email_is_available():
    """True when a verification/reset email can really be delivered."""

    return mailer.is_mail_configured() or not IS_PRODUCTION


WELCOME_BACK_AFTER_DAYS = int(
    os.environ.get("WELCOME_BACK_AFTER_DAYS", "30")
)


def _otp_text(code, purpose):

    minutes = otp.OTP_TTL_SECONDS // 60

    what = (
        "reset your password"
        if purpose == "reset"
        else "verify your email address"
    )

    return (
        f"Your Career Compass code to {what} is: {code}\n\n"
        f"It expires in {minutes} minutes and can be used once. "
        "Never share this code with anyone.\n\n"
        "If you did not request this, you can ignore this email."
    )


def _create_otp(model, user, extra=None):
    """Void older unused codes for the user, store a new hash, return the code."""

    model.query.filter_by(
        user_id=user.id,
        used=False
    ).update({"used": True})

    code = otp.generate_otp()

    db.session.add(
        model(
            user_id=user.id,
            code_hash=otp.hash_otp(app.secret_key, user.id, code),
            expires_at=utcnow() + timedelta(seconds=otp.OTP_TTL_SECONDS),
            **(extra or {})
        )
    )

    db.session.commit()

    return code


def send_otp_email(user, code, purpose):

    subject = (
        "Your Career Compass password reset code"
        if purpose == "reset"
        else "Your Career Compass verification code"
    )

    minutes = otp.OTP_TTL_SECONDS // 60

    html = render_template(
        "emails/otp.html",
        subject=subject,
        preheader=f"Your code is {code}. It expires in {minutes} minutes.",
        code=code,
        purpose=purpose,
        minutes=minutes,
        year=utcnow().year
    )

    return mailer.send_email_async(
        user.email,
        subject,
        _otp_text(code, purpose),
        is_production=IS_PRODUCTION,
        html=html
    )


def issue_reset_otp(user):
    """Create a fresh reset code (older ones stop working) and email it."""

    code = _create_otp(PasswordResetOtp, user)

    return send_otp_email(user, code, "reset")


def issue_verify_otp(user):
    """Create a fresh email-verification code and email it."""

    code = _create_otp(
        EmailVerifyOtp,
        user,
        {"email": user.email.strip().lower()}
    )

    return send_otp_email(user, code, "verify")


def send_welcome_email(user):
    """Greeting for a brand-new account (no code: verification happens on the account page)."""

    subject = "Welcome to Career Compass!"

    login_url = external_url("login")

    account_url = external_url("account")

    html = render_template(
        "emails/welcome.html",
        subject=subject,
        preheader="Your account is ready - start exploring.",
        username=user.username,
        login_url=login_url,
        account_url=account_url,
        year=utcnow().year
    )

    text = (
        f"Welcome to Career Compass, {user.username}!\n\n"
        "Explore career paths, find courses, take aptitude tests, practise "
        "coding and chat with the AI advisor.\n\n"
        "Next step: sign in, open Account & Privacy and verify your email "
        "address there (we send the code when you ask for it)."
        + (f"\n\nSign in: {login_url}" if login_url else "")
    )

    return mailer.send_email_async(
        user.email,
        subject,
        text,
        is_production=IS_PRODUCTION,
        html=html
    )


def send_account_exists_email(user):
    """Sent to the real owner when someone tries to register their email."""

    subject = "Someone tried to create a Career Compass account with your email"

    login_url = external_url("login")

    forgot_url = external_url("forgot_password")

    html = render_template(
        "emails/account_exists.html",
        subject=subject,
        preheader="You already have an account - here is how to get in.",
        username=user.username,
        login_url=login_url,
        forgot_url=forgot_url,
        year=utcnow().year
    )

    text = (
        f"Hi {user.username},\n\n"
        "Someone (possibly you) tried to create a new Career Compass "
        "account using this email address, but you already have one.\n\n"
        + (f"Sign in: {login_url}\n" if login_url else "")
        + (f"Forgot your password? {forgot_url}\n" if forgot_url else "")
        + "\nIf this was not you, you can ignore this email - "
        "nothing has changed on your account."
    )

    return mailer.send_email_async(
        user.email,
        subject,
        text,
        is_production=IS_PRODUCTION,
        html=html
    )


# NOTIFICATION EMAILS (profile, email, password, account deletion)

NOTICES = {
    "profile_updated": {
        "emoji": "✏️",
        "subject": "Your Career Compass profile was updated",
        "heading": "Profile updated",
        "intro": "The following changes were just saved to your profile:",
        "cta": ("profile", "View profile"),
        "warn": True,
    },
    "email_verified": {
        "emoji": "✅",
        "subject": "Your email address is verified",
        "heading": "Email verified",
        "intro": "Thanks! Your email address is now verified, so you can "
                 "reset your password and receive account alerts here.",
        "cta": ("account", "Open account settings"),
        "warn": False,
    },
    "password_changed": {
        "emoji": "🔐",
        "subject": "Your Career Compass password was changed",
        "heading": "Password changed",
        "intro": "The password on your account was just changed and every "
                 "other signed-in device was signed out.",
        "cta": ("account", "Review account security"),
        "warn": True,
    },
    "email_changed_old": {
        "emoji": "📧",
        "subject": "The email address on your Career Compass account changed",
        "heading": "Email address changed",
        "intro": "The email address on your account was changed. This "
                 "message is sent to the old address so you always know.",
        "cta": None,
        "warn": True,
    },
    "account_deleted": {
        "emoji": "👋",
        "subject": "Your Career Compass account has been deleted",
        "heading": "Account deleted",
        "intro": "As you asked, your account and all its data (profile, "
                 "saved courses, test results, code submissions, chat "
                 "history and photo) have been permanently deleted. "
                 "Thank you for trying Career Compass.",
        "cta": ("register", "Create a new account"),
        "warn": False,
    },
}


def send_notice_email(to_email, username, kind, details=None):
    """
    One-line security/activity notices. Takes plain values (not a User)
    so it still works after the account row has been deleted.
    """

    cfg = NOTICES[kind]

    details = [str(item) for item in (details or [])]

    when = utcnow().strftime("%d %B %Y, %H:%M UTC")

    cta_url = None
    cta_label = None

    if cfg["cta"]:

        cta_url = external_url(cfg["cta"][0])
        cta_label = cfg["cta"][1]

    forgot_url = external_url("forgot_password") if cfg["warn"] else None

    html = render_template(
        "emails/notice.html",
        subject=cfg["subject"],
        preheader=cfg["intro"][:110],
        emoji=cfg["emoji"],
        heading=cfg["heading"],
        intro=cfg["intro"],
        username=username,
        details=details,
        when=when,
        cta_url=cta_url,
        cta_label=cta_label,
        warn=cfg["warn"],
        forgot_url=forgot_url,
        year=utcnow().year
    )

    text = (
        f"Hi {username},\n\n{cfg['intro']}\n"
        + "".join(f"  - {item}\n" for item in details)
        + f"\nWhen: {when}\n"
        + (f"\n{cta_label}: {cta_url}\n" if cta_url else "")
        + (
            "\nIf this was not you, reset your password right away"
            + (f": {forgot_url}" if forgot_url else ".")
            + "\n"
            if cfg["warn"] else ""
        )
    )

    return mailer.send_email_async(
        to_email,
        cfg["subject"],
        text,
        is_production=IS_PRODUCTION,
        html=html
    )


def notify(to_email, username, kind, details=None):
    """send_notice_email that can never break the request."""

    return safe_send(send_notice_email, to_email, username, kind, details)



def send_welcome_back_email(user, days_away):

    subject = "Welcome back to Career Compass!"

    dashboard_url = external_url("index")

    html = render_template(
        "emails/welcome_back.html",
        subject=subject,
        preheader=f"It's been {days_away} days - here is where to pick up.",
        username=user.username,
        days_away=days_away,
        dashboard_url=dashboard_url,
        year=utcnow().year
    )

    text = (
        f"Welcome back, {user.username}!\n\n"
        f"It has been {days_away} days since your last visit. Update "
        "your profile, check new course recommendations or ask the AI "
        "advisor for your next step."
        + (f"\n\nOpen your dashboard: {dashboard_url}" if dashboard_url else "")
        + "\n\nIf this wasn't you, change your password right away."
    )

    return mailer.send_email_async(
        user.email,
        subject,
        text,
        is_production=IS_PRODUCTION,
        html=html
    )


@app.context_processor
def inject_verification_state():

    show_banner = (
        current_user.is_authenticated
        and not current_user.email_verified
        and email_is_available()
    )

    photo_file = "default_profile.jpg"

    if current_user.is_authenticated:

        name = current_user.profile_photo or photo_file

        # Uploads live on the server disk. If that disk was reset (for
        # example a redeploy on a host without persistent storage), fall
        # back to the default avatar instead of a broken image.
        if os.path.isfile(os.path.join(app.static_folder, "uploads", name)):

            photo_file = name

    return {
        "show_verify_banner": show_banner,
        "photo_file": photo_file,
    }


# AI CHAT RATE LIMIT

CHAT_MAX_LENGTH = 2000
CHAT_MIN_INTERVAL = 3.0

_chat_last_request = {}


# CODING STARTER CODE

def get_code_starters(problem, language):
    """
    Return starter code with the indentation of the source
    literals removed (the literals are indented to match the
    surrounding Python code, which otherwise makes every Python
    starter fail with "unexpected indent").
    """

    raw = _raw_code_starters(problem, language)

    first_line, newline, rest = raw.partition("\n")

    return first_line + newline + textwrap.dedent(rest)


def _raw_code_starters(problem, language):
    """
    Return starter code for supported languages.

    Supported languages:
        - Python
        - JavaScript
        - Java
        - C

    The starter code contains the problem context but
    does not contain the complete solution.
    """

    problem_id = str(
        problem.get("id", "")
    ).lower()

    language = str(
        language or ""
    ).strip().lower()

    # PYTHON

    if language == "python":

        starters = {

            
            # P1 — TWO SUM
            

            "p1": '''# Two Sum
            # Return the indices of the two numbers
            # that add up to target.

            nums = test_input.get("nums", [])
            target = test_input.get("target")

            # Write your solution here.
            result = []
            ''',

            
            # P2 — REVERSE STRING
            

            "p2": '''# Reverse String
            # Reverse the given character array.

            s = test_input.get("s", [])

            # Write your solution here.
            result = []
            ''',

            
            # P3 — FIZZBUZZ
            

            "p3": '''# FizzBuzz
            # Return the FizzBuzz sequence from 1 to n.

            n = test_input.get("n", 0)

            # Write your solution here.
            result = []
            ''',

            
            # P4 — PALINDROME NUMBER
            

            "p4": '''# Palindrome Number
            # Determine whether x reads the same
            # backward as forward.

            x = test_input.get("x")

            # Write your solution here.
            result = False
            ''',

            
            # P5 — VALID PARENTHESES
            

            "p5": '''# Valid Parentheses
            # Determine whether the brackets in s are valid.

            s = test_input.get("s", "")

            # Write your solution here.
            result = False
            ''',
        }

        return starters.get(
            problem_id,
            '''# Write your solution below.
            #
            # The test input is available in:
            # test_input
            #
            # Store your final answer in:
            # result

            result = None
            '''
        )

    # JAVASCRIPT

    if language == "javascript":

        starters = {

            
            # P1 — TWO SUM
            

            "p1": '''// Two Sum
            // Return the indices of the two numbers
            // that add up to target.

            const nums = testInput.nums || [];
            const target = testInput.target;

            // Write your solution here.
            let result = [];
            ''',

            
            # P2 — REVERSE STRING
            

            "p2": '''// Reverse String
            // Reverse the given character array.

            const s = testInput.s || [];

            // Write your solution here.
            let result = [];
            ''',

            
            # P3 — FIZZBUZZ
            

            "p3": '''// FizzBuzz
            // Return the FizzBuzz sequence from 1 to n.

            const n = testInput.n || 0;

            // Write your solution here.
            let result = [];
            ''',

            
            # P4 — PALINDROME NUMBER
            

            "p4": '''// Palindrome Number
            // Determine whether x reads the same
            // backward as forward.

            const x = testInput.x;

            // Write your solution here.
            let result = false;
            ''',

            
            # P5 — VALID PARENTHESES
            

            "p5": '''// Valid Parentheses
            // Determine whether the brackets in s are valid.

            const s = testInput.s || "";

            // Write your solution here.
            let result = false;
            ''',
        }

        return starters.get(
            problem_id,
            '''// Write your solution below.
            //
            // The test input is available in:
            // testInput
            //
            // Store your final answer in:
            // result

            let result = null;
            '''
        )

    # JAVA

    if language == "java":

        return JAVA_STARTERS.get(
            problem_id,
            JAVA_DEFAULT
        )

    # C

    if language == "c":

        return C_STARTERS.get(
            problem_id,
            C_DEFAULT
        )

    # FALLBACK

    return ""


# AUTHENTICATION

@app.route("/", endpoint="index")
@login_required
def home():

    saved_course_records = (
        UserCourse.query
        .filter_by(user_id=current_user.id)
        .order_by(UserCourse.saved_date.desc())
        .all()
    )

    all_courses = load_course_data()

    course_lookup = {
        str(course.get("id")): course
        for course in all_courses
    }

    saved_courses = []

    for saved in saved_course_records:

        course = course_lookup.get(
            str(saved.course_id)
        )

        if course:

            saved.course = course

            saved_courses.append(saved)

    # Only the latest few rows are displayed; counts come from COUNT().

    submissions = (
        CodeSubmission.query
        .filter_by(user_id=current_user.id)
        .order_by(
            CodeSubmission.submitted_date.desc()
        )
        .limit(5)
        .all()
    )

    submission_count = (
        CodeSubmission.query
        .filter_by(user_id=current_user.id)
        .count()
    )

    aptitude_results = (
        AptitudeResult.query
        .filter_by(user_id=current_user.id)
        .order_by(
            AptitudeResult.completed_date.desc()
        )
        .limit(5)
        .all()
    )

    aptitude_count = (
        AptitudeResult.query
        .filter_by(user_id=current_user.id)
        .count()
    )

    recommendations = []

    try:

        recommendations = get_recommendations(
            current_user,
            limit=3
        )

    except Exception:

        app.logger.exception(
            "Dashboard recommendation error"
        )

    return render_template(
        "index.html",
        title="Dashboard | Career Compass",
        saved_courses=saved_courses,
        submissions=submissions,
        submission_count=submission_count,
        aptitude_results=aptitude_results,
        aptitude_count=aptitude_count,
        recommendations=recommendations
    )

def safe_send(send, *args):
    """
    Run an email-sending helper without ever letting it break the
    request: the account/login has already succeeded, so a mail or
    template problem is logged, not shown to the user as a 500 page.
    """

    try:

        return send(*args)

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Email step failed (the request itself succeeded)"
        )

        return False


@app.route(
    "/register",
    methods=["GET", "POST"]
)
@limiter.limit(
    "10 per hour",
    methods=["POST"]
)
def register():

    
    # Already logged in
    

    if current_user.is_authenticated:

        return redirect(
            url_for("index")
        )

    form = RegistrationForm()

    
    # Registration
    

    if form.validate_on_submit():

        email = form.email.data.strip().lower()

        existing = User.query.filter_by(email=email).first()

        created = None

        if existing is None:

            user = User(
                username=form.username.data.strip(),
                email=email,
                terms_accepted_at=utcnow()
            )

            user.set_password(
                form.password.data
            )

            db.session.add(user)

            try:

                db.session.commit()

                created = user

            except IntegrityError:

                # Lost a race with another sign-up for the same email
                # or username: behave exactly like "already exists".

                db.session.rollback()

        if created is not None:

            if email_is_available():

                safe_send(send_welcome_email, created)

        elif existing is not None and email_is_available():

            # Never reveal that the address is taken on the page; tell
            # the real owner by email instead.

            safe_send(send_account_exists_email, existing)

        # Identical answer in every case, so the form cannot be used
        # to discover which email addresses are registered.

        flash(
            "Thanks! Check your email, then log in.",
            "success"
        )

        return redirect(
            url_for("login")
        )

    return render_template(
        "register.html",
        title="Create Account | Career Compass",
        form=form
    )


# LEGAL PAGES (public)

LEGAL_LAST_UPDATED = "1 December 2026"


def _legal_context():

    return {
        "contact_email": os.environ.get("CONTACT_EMAIL", "").strip(),
        "operator_name": os.environ.get(
            "OPERATOR_NAME", "the operator of this Career Compass site"
        ).strip(),
        "last_updated": LEGAL_LAST_UPDATED,
        "mail_enabled": mailer.is_mail_configured(),
    }


@app.route("/privacy")
def privacy():

    return render_template(
        "privacy.html",
        title="Privacy Policy | Career Compass",
        **_legal_context()
    )


@app.route("/terms")
def terms():

    return render_template(
        "terms.html",
        title="Terms of Service | Career Compass",
        **_legal_context()
    )


# LOGIN

@app.route(
    "/login",
    methods=["GET", "POST"]
)
@limiter.limit(
    "10 per minute;50 per hour",
    methods=["POST"]
)
def login():

    
    # Already logged in
    

    if current_user.is_authenticated:

        return redirect(
            url_for("index")
        )

    form = LoginForm()

    
    # Login validation
    

    if form.validate_on_submit():

        email = (
            form.email.data
            .strip()
            .lower()
        )

        user = (
            User.query
            .filter_by(
                email=email
            )
            .first()
        )

        if user and user.check_password(
            form.password.data
        ):

            previous_login = user.last_login_at

            login_user(user)

            user.last_login_at = utcnow()

            db.session.commit()

            # "Welcome back" email after a long absence.

            if previous_login is not None:

                days_away = (utcnow() - previous_login).days

                if (
                    days_away >= WELCOME_BACK_AFTER_DAYS
                    and email_is_available()
                ):

                    safe_send(
                        send_welcome_back_email,
                        user,
                        days_away
                    )

            
            # Safe redirect
            

            next_page = request.args.get(
                "next"
            )

            # First sign-in of a brand-new account gets a "welcome",
            # only returning users get "welcome back".

            is_first_login = (
                previous_login is None
                and (
                    user.joined_date is None
                    or (utcnow() - user.joined_date).days < 2
                )
            )

            flash(
                (
                    f"Welcome to Career Compass, {user.username}!"
                    if is_first_login
                    else f"Welcome back, {user.username}!"
                ),
                "success"
            )

            if is_safe_redirect_target(next_page):

                return redirect(
                    next_page
                )

            return redirect(
                url_for("index")
            )

        
        # Invalid credentials
        

        flash(
            "Login unsuccessful. Please check your email "
            "and password.",
            "danger"
        )

    return render_template(
        "login.html",
        title="Login | Career Compass",
        form=form
    )


# LOGOUT

@app.route(
    "/logout",
    methods=["POST"]
)
def logout():

    logout_user()

    flash(
        "You have been logged out successfully.",
        "info"
    )

    return redirect(
        url_for("login")
    )


# PROFILE

@app.route("/profile")
@login_required
def profile():

    skills = current_user.get_skills()

    # APTITUDE RESULTS

    aptitude_results = (
        AptitudeResult.query
        .filter_by(
            user_id=current_user.id
        )
        .all()
    )

    # CODE SUBMISSIONS

    code_submissions = (
        CodeSubmission.query
        .filter_by(
            user_id=current_user.id
        )
        .all()
    )

    # SAVED COURSES

    saved_courses = (
        UserCourse.query
        .filter_by(
            user_id=current_user.id
        )
        .all()
    )

    courses_data = load_course_data()

    saved_course_details = []

    for saved in saved_courses:

        for course in courses_data:

            if course["id"] == saved.course_id:

                saved_course_details.append(
                    course
                )

                break

    return render_template(
        "profile.html",
        title="My Profile",
        skills=skills,
        aptitude_results=aptitude_results,
        submissions=code_submissions,
        saved_courses=saved_course_details
    )


# EDIT PROFILE

@app.route(
    "/profile/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_profile():

    form = UpdateProfileForm()

    skills_form = SkillsForm()

    # PRE-FILL

    if request.method == "GET":

        form.username.data = (
            current_user.username
        )

        form.email.data = (
            current_user.email
        )

        form.date_of_birth.data = (
            current_user.date_of_birth
        )

        form.academic_domain.data = (
            current_user.academic_domain
        )

        form.specialization.data = (
            current_user.specialization
        )

        form.sports_achievements.data = (
            current_user.sports_achievements
        )

        form.extracurricular.data = (
            current_user.extracurricular
        )

        form.hobbies.data = (
            current_user.hobbies
        )

        skills = current_user.get_skills()

        if skills:

            for field in skills_form:

                if (
                    field.name in skills
                    and field.name not in {
                        "submit",
                        "csrf_token",
                    }
                ):

                    field.data = (
                        skills[field.name]
                    )

    # PROFILE UPDATE

    if form.validate_on_submit():

        # Normalize email the same way registration/login do

        form.email.data = (
            form.email.data.strip().lower()
        )

        form.username.data = (
            form.username.data.strip()
        )

        # Validate skills (0-5 integers only)

        submitted_skills = {}

        skills_valid = True

        for field in skills_form:

            if field.name in {
                "submit",
                "csrf_token",
            }:

                continue

            value = field.data

            if value is None:

                # Field not submitted: keep the saved rating.

                value = current_user.get_skills().get(
                    field.name,
                    0
                )

            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or not 0 <= value <= 5
            ):

                skills_valid = False

                break

            submitted_skills[field.name] = value

        if not skills_valid:

            flash(
                "Invalid skill rating submitted. "
                "Please choose a value from 0 to 5.",
                "danger"
            )

            return render_template(
                "edit_profile.html",
                title="Edit Profile",
                form=form,
                skills_form=skills_form
            )

        
        # Username
        

        if (
            form.username.data
            != current_user.username
        ):

            user = (
                User.query
                .filter_by(
                    username=form.username.data
                )
                .first()
            )

            if user:

                flash(
                    "Username already taken.",
                    "danger"
                )

                return render_template(
                    "edit_profile.html",
                    title="Edit Profile",
                    form=form,
                    skills_form=skills_form
                )

        
        # Email
        

        if (
            form.email.data
            != current_user.email
        ):

            user = (
                User.query
                .filter_by(
                    email=form.email.data
                )
                .first()
            )

            if user:

                flash(
                    "Email already registered.",
                    "danger"
                )

                return render_template(
                    "edit_profile.html",
                    title="Edit Profile",
                    form=form,
                    skills_form=skills_form
                )

        
        # Remember what changes so the notification email can list it
        old_email = current_user.email
        profile_changes = []
        if form.username.data != current_user.username:
            profile_changes.append("Username")
        if form.email.data != current_user.email:
            profile_changes.append("Email address")
        for label, attr in (
            ("Date of birth", "date_of_birth"),
            ("Academic domain", "academic_domain"),
            ("Specialization", "specialization"),
            ("Sports achievements", "sports_achievements"),
            ("Extracurricular activities", "extracurricular"),
            ("Hobbies", "hobbies"),
        ):
            if getattr(form, attr).data != getattr(current_user, attr):
                profile_changes.append(label)
        if form.profile_photo.data:
            profile_changes.append("Profile photo")
        if submitted_skills != (current_user.get_skills() or {}):
            profile_changes.append("Skill ratings")

        # Save profile
        

        current_user.username = (
            form.username.data
        )

        email_changed = (
            form.email.data != current_user.email
        )

        current_user.email = (
            form.email.data
        )

        if email_changed:

            current_user.email_verified = False

        current_user.date_of_birth = (
            form.date_of_birth.data
        )

        current_user.academic_domain = (
            form.academic_domain.data
        )

        current_user.specialization = (
            form.specialization.data
        )

        current_user.sports_achievements = (
            form.sports_achievements.data
        )

        current_user.extracurricular = (
            form.extracurricular.data
        )

        current_user.hobbies = (
            form.hobbies.data
        )

        
        # Profile photo
        

        if form.profile_photo.data:

            filename = save_profile_photo(
                form.profile_photo.data
            )

            if filename:

                current_user.profile_photo = (
                    filename
                )

        
        # Skills
        

        current_user.set_skills(
            submitted_skills
        )

        db.session.commit()

        if profile_changes:

            notify(
                current_user.email,
                current_user.username,
                "profile_updated",
                profile_changes
            )

        if email_changed:

            notify(
                old_email,
                current_user.username,
                "email_changed_old",
                [f"New address: {mask_email(current_user.email)}"]
            )

        if email_changed and email_is_available():

            issue_verify_otp(current_user)

            flash(
                "Your email changed. We sent a verification "
                "code to the new address.",
                "info"
            )

        flash(
            "Your profile has been updated!",
            "success"
        )

        return redirect(
            url_for("profile")
        )

    return render_template(
        "edit_profile.html",
        title="Edit Profile",
        form=form,
        skills_form=skills_form
    )


# PASSWORD RESET AND EMAIL VERIFICATION

RESET_SESSION_KEYS = (
    "reset_email",
    "reset_sent_at",
    "reset_fail_count",
    "reset_user_id",
    "reset_fp",
    "reset_until",
)


def clear_reset_session():

    for key in RESET_SESSION_KEYS:

        session.pop(key, None)


def _now_ts():

    return int(time.time())


@app.route(
    "/forgot-password",
    methods=["GET", "POST"]
)
@limiter.limit(
    "5 per hour;20 per day",
    methods=["POST"]
)
def forgot_password():

    if current_user.is_authenticated:

        return redirect(url_for("account"))

    form = ForgotPasswordForm()

    if form.validate_on_submit():

        email = form.email.data.strip().lower()

        user = User.query.filter_by(
            email=email
        ).first()

        if user:

            issue_reset_otp(user)

        # Identical behaviour whether or not the account exists, so
        # the page cannot be used to discover registered emails.

        clear_reset_session()

        session["reset_email"] = email
        session["reset_sent_at"] = _now_ts()
        session["reset_fail_count"] = 0

        flash(
            "If an account exists for that email, a 6-digit code "
            "has been sent.",
            "info"
        )

        return redirect(url_for("verify_otp"))

    return render_template(
        "forgot_password.html",
        title="Forgot Password | Career Compass",
        form=form,
        step=1
    )


def _resend_wait_seconds():

    sent_at = session.get("reset_sent_at", 0)

    return max(
        0,
        otp.OTP_RESEND_COOLDOWN_SECONDS - (_now_ts() - sent_at)
    )


@app.route(
    "/verify-otp",
    methods=["GET", "POST"]
)
@limiter.limit(
    "20 per hour",
    methods=["POST"]
)
def verify_otp():

    if current_user.is_authenticated:

        return redirect(url_for("account"))

    email = session.get("reset_email")

    if not email:

        return redirect(url_for("forgot_password"))

    form = VerifyOtpForm()

    if form.validate_on_submit():

        user = User.query.filter_by(
            email=email
        ).first()

        record = None

        if user:

            record = (
                PasswordResetOtp.query
                .filter_by(user_id=user.id, used=False)
                .order_by(PasswordResetOtp.id.desc())
                .first()
            )

        ok = False

        if (
            record is not None
            and record.expires_at > utcnow()
            and record.attempts < otp.OTP_MAX_ATTEMPTS
        ):

            ok = otp.verify_otp(
                app.secret_key,
                user.id,
                form.code.data,
                record.code_hash
            )

            if not ok:

                record.attempts += 1

                db.session.commit()

        if ok:

            record.used = True

            db.session.commit()

            session["reset_user_id"] = user.id
            session["reset_fp"] = tokens.password_fingerprint(
                user.password_hash
            )
            session["reset_until"] = (
                _now_ts() + otp.RESET_GRANT_TTL_SECONDS
            )

            return redirect(url_for("reset_password"))

        fails = session.get("reset_fail_count", 0) + 1

        session["reset_fail_count"] = fails

        if fails >= otp.OTP_MAX_ATTEMPTS:

            clear_reset_session()

            flash(
                "Too many incorrect codes. Please request a new one.",
                "danger"
            )

            return redirect(url_for("forgot_password"))

        form.code.errors.append(
            "Invalid or expired code. "
            f"{otp.OTP_MAX_ATTEMPTS - fails} attempt(s) left."
        )

    return render_template(
        "verify_otp.html",
        title="Verify Code | Career Compass",
        form=form,
        step=2,
        masked_email=mask_email(email),
        resend_wait=_resend_wait_seconds(),
        ttl_seconds=otp.OTP_TTL_SECONDS
    )


def mask_email(email):

    name, _, domain = (email or "").partition("@")

    if not domain:

        return ""

    visible = name[:1]

    return f"{visible}{'*' * max(2, len(name) - 1)}@{domain}"


@app.route(
    "/forgot-password/resend",
    methods=["POST"]
)
@limiter.limit("10 per hour")
def resend_reset_otp():

    if current_user.is_authenticated:

        return redirect(url_for("account"))

    email = session.get("reset_email")

    if not email:

        return redirect(url_for("forgot_password"))

    # CSRF is enforced globally by CSRFProtect.

    if _resend_wait_seconds() > 0:

        flash(
            "Please wait a moment before requesting another code.",
            "warning"
        )

        return redirect(url_for("verify_otp"))

    user = User.query.filter_by(email=email).first()

    if user:

        issue_reset_otp(user)

    session["reset_sent_at"] = _now_ts()
    session["reset_fail_count"] = 0

    flash(
        "If an account exists for that email, a new code has "
        "been sent.",
        "info"
    )

    return redirect(url_for("verify_otp"))


@app.route(
    "/reset-password",
    methods=["GET", "POST"]
)
@limiter.limit(
    "10 per hour",
    methods=["POST"]
)
def reset_password():

    if current_user.is_authenticated:

        return redirect(url_for("account"))

    user = db.session.get(
        User,
        session.get("reset_user_id") or 0
    )

    # The grant exists only after a correct code, expires, and is tied
    # to the current password hash so it cannot be reused afterwards.

    if (
        user is None
        or session.get("reset_until", 0) < _now_ts()
        or tokens.password_fingerprint(user.password_hash)
        != session.get("reset_fp")
    ):

        clear_reset_session()

        flash(
            "Please verify your email with a code first.",
            "warning"
        )

        return redirect(url_for("forgot_password"))

    form = ResetPasswordForm()

    if form.validate_on_submit():

        user.set_password(form.new_password.data)

        user.invalidate_sessions()

        # Receiving the code proves control of the mailbox.

        user.email_verified = True

        PasswordResetOtp.query.filter_by(
            user_id=user.id,
            used=False
        ).update({"used": True})

        db.session.commit()

        clear_reset_session()

        notify(user.email, user.username, "password_changed")

        flash(
            "Your password has been reset. "
            "Please sign in with your new password.",
            "success"
        )

        return redirect(url_for("login"))

    return render_template(
        "reset_password.html",
        title="Reset Password | Career Compass",
        form=form,
        step=3
    )


@app.route(
    "/verify-email",
    methods=["GET", "POST"]
)
@login_required
@limiter.limit(
    "20 per hour",
    methods=["POST"],
    key_func=user_or_ip_key
)
def verify_email_code():

    if current_user.email_verified:

        flash("Your email address is already verified.", "info")

        return redirect(url_for("account"))

    form = VerifyOtpForm()

    if form.validate_on_submit():

        record = (
            EmailVerifyOtp.query
            .filter_by(user_id=current_user.id, used=False)
            .order_by(EmailVerifyOtp.id.desc())
            .first()
        )

        ok = False

        # A code is only valid for the address it was sent to.

        if (
            record is not None
            and record.expires_at > utcnow()
            and record.attempts < otp.OTP_MAX_ATTEMPTS
            and record.email == current_user.email.strip().lower()
        ):

            ok = otp.verify_otp(
                app.secret_key,
                current_user.id,
                form.code.data,
                record.code_hash
            )

            if not ok:

                record.attempts += 1

                db.session.commit()

        if ok:

            record.used = True

            current_user.email_verified = True

            db.session.commit()

            notify(current_user.email, current_user.username, "email_verified")

            flash(
                "Your email address has been verified. Thank you!",
                "success"
            )

            return redirect(url_for("account"))

        form.code.errors.append(
            "Invalid or expired code. You can request a new one below."
        )

    if request.method == "POST" and request.form.get("from_account"):

        flash(
            (form.code.errors or ["Invalid or expired code."])[0],
            "danger"
        )

        return redirect(url_for("account", verify=1))

    last = (
        EmailVerifyOtp.query
        .filter_by(user_id=current_user.id)
        .order_by(EmailVerifyOtp.id.desc())
        .first()
    )

    wait = 0

    if last is not None:

        wait = max(
            0,
            otp.OTP_RESEND_COOLDOWN_SECONDS
            - int((utcnow() - last.created_at).total_seconds())
        )

    return render_template(
        "verify_email.html",
        title="Verify Email | Career Compass",
        form=form,
        masked_email=mask_email(current_user.email),
        resend_wait=wait,
        ttl_seconds=otp.OTP_TTL_SECONDS
    )


@app.route(
    "/account/resend-verification",
    methods=["POST"]
)
@login_required
@limiter.limit(
    "3 per hour",
    key_func=user_or_ip_key
)
def resend_verification():

    if current_user.email_verified:

        flash(
            "Your email address is already verified.",
            "info"
        )

    elif email_is_available() and issue_verify_otp(current_user):

        flash(
            "Verification code sent. Please check your inbox.",
            "success"
        )

        return redirect(url_for("account", verify=1))

    else:

        flash(
            "We could not send the verification email right now. "
            "Please try again later.",
            "warning"
        )

    return redirect(url_for("account"))


# ACCOUNT, PASSWORD AND PRIVACY

PHOTO_FILENAME_PATTERN = re.compile(r"^[0-9a-f]{32}\.(png|jpg|jpeg|gif)$")


def delete_profile_photo_file(filename):
    """Remove an uploaded profile photo (never the shared default)."""

    if not filename or not PHOTO_FILENAME_PATTERN.match(filename):
        return

    path = os.path.join(
        app.root_path,
        "static",
        "uploads",
        filename
    )

    try:

        if os.path.isfile(path):
            os.remove(path)

    except OSError:

        app.logger.warning("Could not remove profile photo file")


def render_account_page(password_form=None, delete_form=None):

    return render_template(
        "account.html",
        title="Account & Privacy",
        password_form=password_form or ChangePasswordForm(),
        delete_form=delete_form or DeleteAccountForm(),
        chat_count=ChatHistory.query.filter_by(
            user_id=current_user.id
        ).count()
    )


@app.route("/account")
@login_required
def account():

    return render_account_page()


@app.route(
    "/account/password",
    methods=["POST"]
)
@login_required
@limiter.limit(
    "10 per hour",
    key_func=user_or_ip_key
)
def change_password():

    form = ChangePasswordForm()

    if form.validate_on_submit():

        if not current_user.check_password(
            form.current_password.data
        ):

            form.current_password.errors.append(
                "Current password is incorrect."
            )

        else:

            user = db.session.get(
                User,
                current_user.id
            )

            user.set_password(
                form.new_password.data
            )

            # Sign out every other session, then re-issue this one.

            user.invalidate_sessions()

            db.session.commit()

            login_user(user)

            notify(user.email, user.username, "password_changed")

            flash(
                "Your password has been changed and all other "
                "devices have been signed out.",
                "success"
            )

            return redirect(url_for("account"))

    return render_account_page(password_form=form)


def _consume_account_otp(user, code):
    """
    Check a reset code for a signed-in user. Returns (ok, error_message).
    Same rules as the sign-in recovery flow: 10-minute expiry, 5 tries,
    code bound to this account, single use.
    """

    record = (
        PasswordResetOtp.query
        .filter_by(user_id=user.id, used=False)
        .order_by(PasswordResetOtp.id.desc())
        .first()
    )

    if (
        record is None
        or record.expires_at <= utcnow()
        or record.attempts >= otp.OTP_MAX_ATTEMPTS
    ):

        return False, "That code has expired. Please request a new one."

    if not otp.verify_otp(
        app.secret_key,
        user.id,
        code,
        record.code_hash
    ):

        record.attempts += 1

        db.session.commit()

        left = max(0, otp.OTP_MAX_ATTEMPTS - record.attempts)

        return False, (
            "That code is not correct. "
            f"{left} attempt(s) left."
            if left
            else "Too many wrong codes. Please request a new one."
        )

    record.used = True

    db.session.commit()

    return True, None


@app.route(
    "/account/password/code",
    methods=["POST"]
)
@login_required
@limiter.limit(
    "6 per hour",
    key_func=user_or_ip_key
)
def send_password_change_code():
    """Email a code so a user who forgot the current password can set a new one."""

    wait = otp.OTP_RESEND_COOLDOWN_SECONDS - (
        _now_ts() - session.get("pwchg_sent_at", 0)
    )

    if wait > 0 and session.get("pwchg_sent_at"):

        flash(
            f"Please wait {wait} seconds before requesting another code.",
            "warning"
        )

        return redirect(url_for("change_password_with_code"))

    if not email_is_available():

        flash(
            "Email sending is not set up on this server, so a code "
            "cannot be sent.",
            "danger"
        )

        return redirect(url_for("account"))

    user = db.session.get(User, current_user.id)

    issue_reset_otp(user)

    session["pwchg_sent_at"] = _now_ts()

    flash(
        f"A 6-digit code was sent to {mask_email(user.email)}.",
        "info"
    )

    return redirect(url_for("change_password_with_code"))


@app.route(
    "/account/password/reset",
    methods=["GET", "POST"]
)
@login_required
@limiter.limit(
    "15 per hour",
    methods=["POST"],
    key_func=user_or_ip_key
)
def change_password_with_code():

    if not session.get("pwchg_sent_at"):

        flash("Request a code first.", "info")

        return redirect(url_for("account"))

    form = ChangePasswordOtpForm()

    if form.validate_on_submit():

        user = db.session.get(User, current_user.id)

        ok, error = _consume_account_otp(user, form.code.data)

        if ok:

            user.set_password(form.new_password.data)

            # Mailbox control proven by the code.
            user.email_verified = True

            user.invalidate_sessions()

            PasswordResetOtp.query.filter_by(
                user_id=user.id,
                used=False
            ).update({"used": True})

            db.session.commit()

            login_user(user)

            session.pop("pwchg_sent_at", None)

            notify(user.email, user.username, "password_changed")

            flash(
                "Your password has been changed and all other "
                "devices have been signed out.",
                "success"
            )

            return redirect(url_for("account"))

        form.code.errors.append(error)

    wait = max(
        0,
        otp.OTP_RESEND_COOLDOWN_SECONDS
        - (_now_ts() - session.get("pwchg_sent_at", 0))
    )

    return render_template(
        "account_password_code.html",
        title="Change password",
        form=form,
        masked_email=mask_email(current_user.email),
        resend_wait=wait,
        ttl_seconds=otp.OTP_TTL_SECONDS
    )


@app.route(
    "/account/sign-out-others",
    methods=["POST"]
)
@login_required
@limiter.limit(
    "10 per hour",
    key_func=user_or_ip_key
)
def sign_out_other_devices():
    """Revoke every other session but keep this one signed in."""

    user = db.session.get(User, current_user.id)

    user.invalidate_sessions()

    db.session.commit()

    login_user(user)

    flash(
        "All other devices have been signed out.",
        "success"
    )

    return redirect(url_for("account"))


@app.route(
    "/account/clear-chat",
    methods=["POST"]
)
@login_required
def clear_chat_history():

    ChatHistory.query.filter_by(
        user_id=current_user.id
    ).delete()

    db.session.commit()

    flash(
        "Your AI chat history has been deleted.",
        "success"
    )

    return redirect(url_for("account"))


@app.route(
    "/account/delete",
    methods=["POST"]
)
@login_required
@limiter.limit(
    "5 per hour",
    key_func=user_or_ip_key
)
def delete_account():

    form = DeleteAccountForm()

    if form.validate_on_submit():

        if not current_user.check_password(
            form.password.data
        ):

            form.password.errors.append(
                "Password is incorrect."
            )

            return render_account_page(delete_form=form)

        user = db.session.get(
            User,
            current_user.id
        )

        photo = user.profile_photo

        # Plain copies: the row is gone by the time the email is sent.
        gone_email = user.email
        gone_name = user.username

        logout_user()

        # Relationships cascade: courses, submissions, aptitude
        # results, chats and recommendation interactions.

        db.session.delete(user)

        db.session.commit()

        delete_profile_photo_file(photo)

        # Sent only AFTER the data is really deleted and committed.
        notify(gone_email, gone_name, "account_deleted")

        flash(
            "Your account and all associated data "
            "have been deleted.",
            "info"
        )

        return redirect(url_for("login"))

    return render_account_page(delete_form=form)


# AI ADVISOR SHARED HELPERS

def build_advisor_context(user):
    """
    Single source of truth for what the AI advisor knows about a
    user. Both the form page and the JSON API use this so answers
    are consistent. The username/email are deliberately NOT sent
    to the AI provider.
    """

    skills = user.get_skills() or {}

    # Latest aptitude result per test type

    latest_aptitude = {}

    results = (
        AptitudeResult.query
        .filter_by(user_id=user.id)
        .order_by(AptitudeResult.completed_date.asc())
        .all()
    )

    for result in results:

        latest_aptitude[result.test_type] = (
            f"{result.score}/{result.max_score}"
        )

    # Coding practice summary

    submissions = (
        CodeSubmission.query
        .filter_by(user_id=user.id)
        .all()
    )

    solved_problems = {
        item.problem_id
        for item in submissions
        if item.status == "Accepted"
    }

    # Saved courses (titles only)

    saved_ids = {
        record.course_id
        for record in UserCourse.query
        .filter_by(user_id=user.id)
        .all()
    }

    saved_titles = [
        course.get("title")
        for course in load_course_data()
        if str(course.get("id")) in saved_ids
        and course.get("title")
    ][:10]

    return {

        "academic_domain":
            user.academic_domain or "Not specified",

        "specialization":
            user.specialization or "Not specified",

        "self_rated_skills_0_to_5":
            skills or "No skills added",

        "latest_aptitude_scores":
            latest_aptitude or "No aptitude tests taken",

        "coding_practice": {
            "problems_attempted":
                len({item.problem_id for item in submissions}),
            "problems_solved":
                len(solved_problems),
        },

        "saved_courses":
            saved_titles or "None saved",
    }


def get_conversation_history(user, limit=10):
    """Return the user's last chats, oldest first, as role/content pairs."""

    previous_chats = (
        ChatHistory.query
        .filter_by(user_id=user.id)
        .order_by(ChatHistory.timestamp.desc())
        .limit(limit)
        .all()
    )

    previous_chats.reverse()

    history = []

    for chat in previous_chats:

        history.append({
            "role": "user",
            "content": chat.message[:CHAT_MAX_LENGTH]
        })

        history.append({
            "role": "assistant",
            "content": chat.response[:2000]
        })

    return history


# AI ADVISOR

@app.route(
    "/ai-advisor",
    methods=["GET", "POST"]
)
@login_required
@limiter.limit(
    "20 per minute;200 per day",
    methods=["POST"],
    key_func=user_or_ip_key
)
def ai_advisor():

    form = ChatForm()

    chat_history = (
        ChatHistory.query
        .filter_by(
            user_id=current_user.id
        )
        .order_by(
            ChatHistory.timestamp.desc()
        )
        .limit(10)
        .all()
    )

    if (
        form.validate_on_submit()
        and REQUIRE_EMAIL_VERIFICATION
        and not current_user.email_verified
    ):

        flash(
            "Please verify your email address to use the AI advisor.",
            "warning"
        )

    elif form.validate_on_submit():

        message = (
            form.message.data or ""
        ).strip()[:CHAT_MAX_LENGTH]

        response = generate_advisor_response(
            message=message,
            user_context=build_advisor_context(current_user),
            conversation_history=get_conversation_history(
                current_user
            )
        )

        if response == AI_UNAVAILABLE_MESSAGE:

            # Do not store failures as if they were AI answers.

            flash(
                AI_UNAVAILABLE_MESSAGE,
                "warning"
            )

        else:

            chat = ChatHistory(
                user_id=current_user.id,
                message=message[:CHAT_MAX_LENGTH],
                response=response[:8000]
            )

            db.session.add(chat)

            db.session.commit()

        chat_history = (
            ChatHistory.query
            .filter_by(
                user_id=current_user.id
            )
            .order_by(
                ChatHistory.timestamp.desc()
            )
            .limit(10)
            .all()
        )

        return render_template(
            "ai_advisor.html",
            title="AI Advisor",
            form=form,
            chat_history=chat_history
        )

    return render_template(
        "ai_advisor.html",
        title="AI Advisor",
        form=form,
        chat_history=chat_history
    )


# LEGACY API CHAT

@app.route(
    "/api/chat",
    methods=["POST"]
)
@login_required
@limiter.limit(
    "20 per minute;200 per day",
    key_func=user_or_ip_key
)
def api_chat():

    if (
        REQUIRE_EMAIL_VERIFICATION
        and not current_user.email_verified
    ):

        return jsonify({
            "success": False,
            "error": (
                "Please verify your email address "
                "to use the AI advisor."
            )
        }), 403

    # VALIDATE JSON

    if not request.is_json:

        return jsonify({
            "success": False,
            "error": "JSON request required."
        }), 415

    data = request.get_json(
        silent=True
    )

    if not isinstance(
        data,
        dict
    ):

        return jsonify({
            "success": False,
            "error": "Invalid request."
        }), 400

    # GET MESSAGE

    message = data.get(
        "message",
        ""
    )

    if not isinstance(
        message,
        str
    ):

        return jsonify({
            "success": False,
            "error": "Message must be text."
        }), 400

    message = message.strip()

    # EMPTY MESSAGE

    if not message:

        return jsonify({
            "success": False,
            "error": "Message is required."
        }), 400

    # MESSAGE LENGTH

    if len(message) > CHAT_MAX_LENGTH:

        return jsonify({
            "success": False,
            "error": (
                "Message is too long. "
                "Please keep it within 2000 characters."
            )
        }), 400

    # THROTTLE

    now = time.monotonic()

    last_request = _chat_last_request.get(
        current_user.id
    )

    if (
        last_request is not None
        and now - last_request
        < CHAT_MIN_INTERVAL
    ):

        return jsonify({
            "success": False,
            "error": (
                "Please wait a few seconds "
                "before sending another message."
            )
        }), 429

    _chat_last_request[
        current_user.id
    ] = now

    # USER CONTEXT AND HISTORY (shared with the form page)

    try:

        user_context = build_advisor_context(
            current_user
        )

        conversation_history = get_conversation_history(
            current_user
        )

    except Exception:

        app.logger.exception(
            "Unable to build advisor context"
        )

        user_context = {}

        conversation_history = []

    # GENERATE RESPONSE

    try:

        response = generate_advisor_response(
            message=message,
            user_context=user_context,
            conversation_history=conversation_history
        )

        if (
            not response
            or response == AI_UNAVAILABLE_MESSAGE
        ):

            return jsonify({
                "success": False,
                "error": AI_UNAVAILABLE_MESSAGE
            }), 503

        
        # SAVE CHAT
        

        chat = ChatHistory(
            user_id=current_user.id,
            message=message[:CHAT_MAX_LENGTH],
            response=response[:8000]
        )

        db.session.add(chat)

        db.session.commit()

        return jsonify({
            "success": True,
            "response": response
        })

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Legacy API chat failed"
        )

        return jsonify({
            "success": False,
            "error": (
                "Compass AI is temporarily unavailable."
            )
        }), 503


# CAREER PATH

@app.route("/career-path")
@login_required
def career_path():

    careers = load_career_paths()

    domain = current_user.academic_domain

    # Paths that match the user's academic domain come first.

    def relevance(career):

        if not domain:
            return 1

        if career.get("domain") == domain:
            return 0

        if domain in career.get("related_domains", []):
            return 0

        return 1

    career_paths_sorted = sorted(
        careers,
        key=relevance
    )

    return render_template(
        "career_path.html",
        title="Career Path",
        career_paths=career_paths_sorted,
        skills=current_user.get_skills()
    )


# COURSES

@app.route("/courses")
@login_required
def courses():

    # LOAD COURSES

    all_courses = load_course_data()

    if not isinstance(
        all_courses,
        list
    ):

        all_courses = []

    # DOMAIN FILTER

    domain_filter = request.args.get(
        "domain",
        ""
    ).strip().lower()

    filtered_courses = []

    if domain_filter:

        for course in all_courses:

            if not isinstance(
                course,
                dict
            ):

                continue

            main_domain = str(
                course.get(
                    "domain",
                    ""
                )
            ).strip().lower()

            related_domains = course.get(
                "related_domains",
                []
            )

            if isinstance(
                related_domains,
                str
            ):

                related_domains = [
                    item.strip()
                    for item in related_domains.split(",")
                    if item.strip()
                ]

            related_domains = [
                str(domain)
                .strip()
                .lower()
                for domain in related_domains
            ]

            if (
                main_domain == domain_filter
                or domain_filter in related_domains
            ):

                filtered_courses.append(
                    course
                )

    else:

        filtered_courses = all_courses

    # BUILD DOMAIN LIST

    domain_set = set()

    for course in all_courses:

        if not isinstance(
            course,
            dict
        ):

            continue

        domain = course.get(
            "domain",
            ""
        )

        if domain:

            domain_set.add(
                str(domain).strip()
            )

        related_domains = course.get(
            "related_domains",
            []
        )

        if isinstance(
            related_domains,
            str
        ):

            related_domains = [
                item.strip()
                for item in related_domains.split(",")
                if item.strip()
            ]

        for related_domain in related_domains:

            if related_domain:

                domain_set.add(
                    str(related_domain).strip()
                )

    domains = sorted(
        domain_set,
        key=lambda value: value.lower()
    )

    # RENDER

    return render_template(
        "courses.html",
        title="Courses",
        courses=filtered_courses,
        domains=domains,
        selected_domain=domain_filter
    )


# SAVE COURSE

@app.route(
    "/save-course/<course_id>",
    methods=["POST"]
)
@login_required
def save_course(course_id):

    valid_course = any(
        str(course.get("id")) == str(course_id)
        for course in load_course_data()
    )

    if not valid_course:

        flash(
            "Course not found.",
            "danger"
        )

        return redirect(
            url_for("courses")
        )

    existing = (
        UserCourse.query
        .filter_by(
            user_id=current_user.id,
            course_id=course_id
        )
        .first()
    )

    if existing:

        flash(
            "This course is already saved "
            "to your profile.",
            "info"
        )

    else:

        user_course = UserCourse(
            user_id=current_user.id,
            course_id=course_id
        )

        db.session.add(
            user_course
        )

        try:

            db.session.commit()

        except IntegrityError:

            # Another request saved the same course first.

            db.session.rollback()

            flash(
                "This course is already saved "
                "to your profile.",
                "info"
            )

            return redirect(
                url_for("courses")
            )

        record_course_interaction(
            user_id=current_user.id,
            course_id=course_id,
            interaction_type="save"
        )

        flash(
            "Course saved to your profile successfully!",
            "success"
        )

    return redirect(
        url_for("courses")
    )


# REMOVE COURSE

@app.route(
    "/remove-course/<course_id>",
    methods=["POST"]
)
@login_required
def remove_course(course_id):

    course = (
        UserCourse.query
        .filter_by(
            user_id=current_user.id,
            course_id=course_id
        )
        .first()
    )

    if course:

        db.session.delete(
            course
        )

        db.session.commit()

        flash(
            "Course removed from your profile.",
            "success"
        )

    else:

        flash(
            "Course not found in your saved courses.",
            "warning"
        )

    return redirect(
        url_for("profile")
    )


# APTITUDE TESTS

@app.route("/aptitude-test")
@login_required
def aptitude_test():

    test_types = {

        "logical":
            "Logical Reasoning",

        "verbal":
            "Verbal Ability",

        "quantitative":
            "Quantitative Aptitude",

        "technical":
            "Technical Knowledge",
    }

    completed_tests = (
        AptitudeResult.query
        .filter_by(
            user_id=current_user.id
        )
        .all()
    )

    completed_test_types = [
        test.test_type
        for test in completed_tests
    ]

    return render_template(
        "aptitude_test.html",
        title="Aptitude Tests",
        test_types=test_types,
        completed_tests=completed_tests
    )


# TAKE APTITUDE TEST

@app.route(
    "/aptitude-test/<test_type>",
    methods=["GET", "POST"]
)
@login_required
def take_aptitude_test(test_type):

    questions = (
        load_aptitude_questions()
        .get(
            test_type,
            []
        )
    )

    if not questions:

        flash(
            "Test not found or questions unavailable.",
            "danger"
        )

        return redirect(
            url_for("aptitude_test")
        )

    if request.method == "POST":

        score = 0

        for question in questions:

            question_id = str(
                question["id"]
            )

            if question_id in request.form:

                if (
                    request.form[question_id]
                    == question["correct_answer"]
                ):

                    score += 1

        max_score = len(
            questions
        )

        result = AptitudeResult(
            user_id=current_user.id,
            test_type=test_type,
            score=score,
            max_score=max_score
        )

        db.session.add(
            result
        )

        db.session.commit()

        flash(
            f"Test completed! "
            f"Your score: {score}/{max_score}",
            "success"
        )

        return redirect(
            url_for("aptitude_test")
        )

    return render_template(
        "take_aptitude_test.html",
        title=(
            f"Take "
            f"{test_type.capitalize()} Test"
        ),
        questions=questions,
        test_type=test_type
    )


# CODING PRACTICE — PROBLEM LIST

@app.route("/coding-practice")
@login_required
def coding_practice():

    problems = load_coding_problems()

    # COMPLETED PROBLEMS

    completed = (
        CodeSubmission.query
        .filter_by(
            user_id=current_user.id,
            status="Accepted"
        )
        .all()
    )

    completed_ids = {
        str(submission.problem_id)
        for submission in completed
    }

    # NORMALIZE PROBLEMS

    for problem in problems:

        problem_id = str(
            problem.get(
                "id",
                ""
            )
        )

        problem["completed"] = (
            problem_id in completed_ids
        )

        if not problem.get(
            "topic"
        ):

            problem["topic"] = "General"

    # PROGRESS

    solved_count = sum(
        1
        for problem in problems
        if problem.get("completed")
    )

    total_count = len(
        problems
    )

    progress_percentage = (

        round(
            (
                solved_count
                / total_count
            ) * 100,
            1
        )

        if total_count

        else 0
    )

    # RECENT SUBMISSIONS

    recent_submissions = (
        CodeSubmission.query
        .filter_by(
            user_id=current_user.id
        )
        .order_by(
            CodeSubmission.submitted_date.desc()
        )
        .limit(6)
        .all()
    )

    # TOPICS

    topics = sorted({

        str(
            problem.get(
                "topic",
                "General"
            )
        )

        for problem in problems

    })

    # RENDER

    return render_template(
        "coding_practice.html",
        title="Coding Practice",
        problems=problems,
        solved_count=solved_count,
        total_count=total_count,
        progress_percentage=progress_percentage,
        recent_submissions=recent_submissions,
        topics=topics
    )


# CODING PRACTICE — SOLVE PROBLEM

@app.route(
    "/coding-practice/<problem_id>",
    methods=["GET", "POST"]
)
@login_required
@limiter.limit(
    "20 per minute;300 per day",
    methods=["POST"],
    key_func=user_or_ip_key
)
def solve_problem(problem_id):

    # LOAD PROBLEMS

    problems = load_coding_problems()

    problem = next(
        (
            item
            for item in problems
            if str(
                item.get("id")
            ) == str(problem_id)
        ),
        None
    )

    # PROBLEM NOT FOUND

    if not problem:

        flash(
            "Problem not found.",
            "danger"
        )

        return redirect(
            url_for("coding_practice")
        )

    # DEFAULT TOPIC

    problem["topic"] = problem.get(
        "topic",
        "General"
    )

    # FORM

    form = CodeSubmissionForm()

    # SUPPORTED LANGUAGES
    #
    # Only these four languages are supported:
    #
    # Python → JavaScript → Java → C
    #
    # SQL has been completely removed.
    #

    supported_languages = [
        "python",
        "javascript",
        "java",
        "c",
    ]

    # STARTER CODE
    #
    # Every problem receives separate starter code
    # for every supported language.
    #
    # Example:
    #
    # p2
    # ├── python
    # ├── javascript
    # ├── java
    # └── c
    #

    starter_codes = {

        language: get_code_starters(
            problem,
            language
        )

        for language
        in supported_languages
    }

    # DEFAULT VALUES

    result = None

    action = "submit"

    # GET REQUEST

    if request.method == "GET":

        form.language.data = "python"

        form.code.data = (
            starter_codes.get(
                "python",
                ""
            )
        )

        form.action.data = "submit"

    # FORM SUBMISSION

    if form.validate_on_submit():

        
        # CODE
        

        code = (
            form.code.data or ""
        ).strip()

        
        # LANGUAGE
        

        language = (
            form.language.data or ""
        ).strip().lower()

        
        # ACTION
        

        action = (
            form.action.data or "submit"
        ).strip().lower()

        
        # CODE LENGTH
        

        if len(code) > 12000:

            flash(
                "Code must be 12000 characters or fewer.",
                "danger"
            )

            return render_template(
                "solve_problem.html",
                title=problem["title"],
                problem=problem,
                form=form,
                result=None,
                action=action,
                starter_codes=starter_codes,
                previous_submissions=[]
            )

        
        # LANGUAGE VALIDATION
        

        if language not in supported_languages:

            flash(
                "Unsupported programming language.",
                "danger"
            )

            return render_template(
                "solve_problem.html",
                title=problem["title"],
                problem=problem,
                form=form,
                result=None,
                action=action,
                starter_codes=starter_codes,
                previous_submissions=[]
            )

        
        # RUNNER DISABLED
        #
        # Nothing is executed or saved while the runner is off.

        if not is_runner_enabled():

            flash(
                RUNNER_DISABLED_MESSAGE
                + " Please try again later.",
                "warning"
            )

            return render_template(
                "solve_problem.html",
                title=problem["title"],
                problem=problem,
                form=form,
                result=None,
                action=action,
                starter_codes=starter_codes,
                previous_submissions=[]
            )

        # RUN COMPILER
        

        try:

            result = compile_and_run(
                code,
                language,
                problem.get(
                    "test_cases",
                    []
                )
            )

        except Exception as exc:

            app.logger.exception(
                "Code execution failed"
            )

            result = {

                "passed": False,

                "error": True,

                "message":
                    "Code execution failed.",

                "error_message":
                    str(exc),

                "passed_tests":
                    0,

                "total_tests":
                    len(
                        problem.get(
                            "test_cases",
                            []
                        )
                    ),
            }

        
        # NORMALIZE RESULT
        

        if not isinstance(
            result,
            dict
        ):

            result = {

                "passed": False,

                "error": True,

                "message":
                    "Invalid compiler response.",

                "error_message":
                    "The compiler returned an invalid result.",

                "passed_tests":
                    0,

                "total_tests":
                    len(
                        problem.get(
                            "test_cases",
                            []
                        )
                    ),
            }

        
        # DETERMINE STATUS
        

        if result.get(
            "error",
            False
        ):

            status = "Runtime Error"

        elif result.get(
            "passed",
            False
        ):

            status = "Accepted"

        else:

            status = "Wrong Answer"

        
        # RUN ONLY
        

        if action == "run":

            if result.get(
                "passed",
                False
            ):

                flash(
                    "All test cases passed.",
                    "success"
                )

            elif result.get(
                "error",
                False
            ):

                flash(
                    "Code execution failed. "
                    "Check the error details below.",
                    "danger"
                )

            else:

                flash(
                    "Code executed. "
                    "Check the test results below.",
                    "warning"
                )

        
        # SUBMIT
        

        else:

            try:

                submission = CodeSubmission(

                    user_id=current_user.id,

                    problem_id=str(
                        problem_id
                    ),

                    code=code,

                    language=language,

                    status=status
                )

                db.session.add(
                    submission
                )

                db.session.commit()

            except Exception:

                db.session.rollback()

                app.logger.exception(
                    "Unable to save code submission"
                )

                flash(
                    "Your code ran, but the "
                    "submission could not be saved.",
                    "warning"
                )

            
            # USER MESSAGE
            

            if status == "Accepted":

                flash(
                    (
                        "Accepted — "
                        f"{result.get('passed_tests', 0)}/"
                        f"{result.get('total_tests', 0)} "
                        "tests passed."
                    ),
                    "success"
                )

            elif status == "Runtime Error":

                flash(
                    "Runtime Error — "
                    "check your code and try again.",
                    "danger"
                )

            else:

                flash(
                    (
                        "Wrong Answer — "
                        f"{result.get('passed_tests', 0)}/"
                        f"{result.get('total_tests', 0)} "
                        "tests passed."
                    ),
                    "warning"
                )

        
        # PREVIOUS SUBMISSIONS
        

        previous_submissions = (
            CodeSubmission.query
            .filter_by(
                user_id=current_user.id,
                problem_id=str(
                    problem_id
                )
            )
            .order_by(
                CodeSubmission.submitted_date.desc()
            )
            .limit(8)
            .all()
        )

        
        # RENDER RESULT
        

        return render_template(
            "solve_problem.html",
            title=problem["title"],
            problem=problem,
            form=form,
            result=result,
            action=action,
            starter_codes=starter_codes,
            previous_submissions=previous_submissions
        )

    # PREVIOUS SUBMISSIONS — INITIAL PAGE

    previous_submissions = (
        CodeSubmission.query
        .filter_by(
            user_id=current_user.id,
            problem_id=str(
                problem_id
            )
        )
        .order_by(
            CodeSubmission.submitted_date.desc()
        )
        .limit(8)
        .all()
    )

    # INITIAL PAGE

    return render_template(
        "solve_problem.html",
        title=problem["title"],
        problem=problem,
        form=form,
        result=result,
        action=action,
        starter_codes=starter_codes,
        previous_submissions=previous_submissions
    )

# COLLABORATIVE FILTERING RECOMMENDATIONS

@app.route(
    "/recommendations"
)
@login_required
def recommendations():

    recommendations_data = (
        get_recommendations(
            current_user,
            limit=8
        )
    )

    return render_template(
        "recommendations.html",
        title="Recommended For You",
        recommendations=recommendations_data
    )

@app.route(
    "/api/recommendations/interaction",
    methods=["POST"]
)
@login_required
def recommendation_interaction():

    try:

        data = request.get_json(
            silent=True
        ) or {}

        course_id = str(
            data.get(
                "course_id",
                ""
            )
        ).strip()

        interaction_type = str(
            data.get(
                "interaction",
                ""
            )
        ).strip().lower()

        allowed_interactions = {
            "view",
            "click",
            "save",
            "started",
            "in_progress",
            "completed"
        }

        if not course_id:

            return jsonify({
                "success": False,
                "error": "Course ID is required."
            }), 400

        if interaction_type not in allowed_interactions:

            return jsonify({
                "success": False,
                "error": "Invalid interaction type."
            }), 400

        courses = load_course_data()

        valid_course = any(
            str(course.get("id")) == course_id
            for course in courses
        )

        if not valid_course:

            return jsonify({
                "success": False,
                "error": "Course not found."
            }), 404

        recorded = record_course_interaction(
            user_id=current_user.id,
            course_id=course_id,
            interaction_type=interaction_type
        )

        if not recorded:

            db.session.rollback()

            return jsonify({
                "success": False,
                "error": "Unable to record interaction."
            }), 500

        return jsonify({
            "success": True,
            "course_id": course_id,
            "interaction": interaction_type
        })

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Recommendation interaction error"
        )

        return jsonify({
            "success": False,
            "error": "Unable to record interaction."
        }), 500

# ERROR HANDLERS

# 400 — BAD REQUEST

@app.errorhandler(400)
def bad_request_error(error):

    app.logger.warning(
        "400 Bad Request: %s",
        error
    )

    return render_template(
        "400.html"
    ), 400


# 401 — UNAUTHORIZED

@app.errorhandler(401)
def unauthorized_error(error):

    return render_template(
        "401.html"
    ), 401


# 403 — FORBIDDEN

@app.errorhandler(403)
def forbidden_error(error):

    app.logger.warning(
        "403 Forbidden: %s",
        error
    )

    return render_template(
        "403.html"
    ), 403


# 404 — PAGE NOT FOUND

@app.errorhandler(404)
def not_found_error(error):

    app.logger.warning(
        "404 Not Found: %s",
        request.path
    )

    return render_template(
        "404.html"
    ), 404


# 405 — METHOD NOT ALLOWED

@app.errorhandler(405)
def method_not_allowed_error(error):

    app.logger.warning(
        "405 Method Not Allowed: %s %s",
        request.method,
        request.path
    )

    return render_template(
        "405.html"
    ), 405


# 413 — REQUEST ENTITY TOO LARGE

@app.errorhandler(413)
def request_entity_too_large_error(error):

    app.logger.warning(
        "413 Request Too Large: %s",
        request.path
    )

    return render_template(
        "413.html"
    ), 413


# 429 — TOO MANY REQUESTS

@app.errorhandler(429)
def too_many_requests_error(error):

    app.logger.warning(
        "429 Too Many Requests: %s",
        request.path
    )

    return render_template(
        "429.html"
    ), 429


# 500 — INTERNAL SERVER ERROR

@app.errorhandler(500)
def internal_error(error):

    db.session.rollback()

    app.logger.exception(
        "500 Internal Server Error"
    )

    return render_template(
        "500.html"
    ), 500
