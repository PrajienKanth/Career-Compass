import secrets
from pathlib import Path
from types import SimpleNamespace

from flask import current_app, request

from degree_reco import DEGREE_LABEL, user_degree
from models import Course, Enrollment, CodingSolution, ProfileExtra
from page_data import aptitude_context
from skills import parse_skills

SIGNATURES = {b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpg", b"GIF8": "gif"}


def photo_path(user):
    return user.profile.profile_picture if user.profile else None


def save_photo():
    """Save an uploaded image. Returns (filename, error)."""
    upload = request.files.get("profile_photo")
    if not upload or not upload.filename:
        return None, None
    data = upload.read(2 * 1024 * 1024 + 1)
    kind = next((ext for sig, ext in SIGNATURES.items() if data.startswith(sig)), None)
    if kind is None or len(data) > 2 * 1024 * 1024:
        return None, "Photo must be a PNG, JPG or GIF up to 2 MB."
    folder = Path(current_app.static_folder) / "uploads"
    folder.mkdir(exist_ok=True)
    name = f"{secrets.token_hex(16)}.{kind}"
    (folder / name).write_bytes(data)
    return name, None


def person(user):
    extra = ProfileExtra.query.filter_by(user_id=user.id).first()
    profile = user.profile
    photo = photo_path(user)
    return SimpleNamespace(
        username=user.username, email=user.email, date_of_birth=user.dob,
        joined_date=user.created_at, academic_domain=user.major,
        specialization=profile.areas_of_interest if profile else None,
        extracurricular=profile.extracurricular_activities if profile else None,
        hobbies=extra.hobbies if extra else None,
        sports_achievements=extra.sports_achievements if extra else None,
        degree=user_degree(user)[0], degree_label=DEGREE_LABEL.get(user_degree(user)[0], ""),
        profile_photo=photo if photo and "/" not in photo else None)


def profile_context(user):
    courses = []
    for e in Enrollment.query.filter_by(user_id=user.id).all():
        c = Course.query.get(e.course_id)
        courses.append(SimpleNamespace(title=c.title, description=c.description, domain=c.department))
    subs = sorted(CodingSolution.query.filter_by(user_id=user.id).all(), key=lambda s: s.id, reverse=True)
    return {
        "me": person(user),
        "skills": parse_skills(user.profile.skills if user.profile else ""),
        "saved_courses": courses,
        "submissions": [SimpleNamespace(problem_id=s.problem_id, language=s.language, status=s.status,
                                        submitted_date=s.submitted_at) for s in subs],
        "aptitude_results": aptitude_context(user)["completed_tests"],
    }
