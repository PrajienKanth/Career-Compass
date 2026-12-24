import json
from types import SimpleNamespace
from data_loader import label, read
from models import AiChatMessage, AptitudeQuestion, AptitudeTestResult, CareerPath, CodingProblem, CodingSolution, Course, Enrollment
from degree_reco import DEGREE_LABEL, degree_domains, domain_title, fit_level, user_degree
from skills import parse_skills
from utils import canonical_skills, get_career_match_score, parse_json_string, starter_code


def by_title(name, key="title"):
    return {item[key]: item for item in read(name)}


def courses_context(user, skill="", domain=""):
    extra = by_title("courses")
    modules = read("course_modules")
    status = {e.course_id: e.status for e in Enrollment.query.filter_by(user_id=user.id).all()}
    courses = []
    for row in Course.query.all():
        item = dict(extra.get(row.title, {}))
        item.update(id=row.id, title=row.title, level=row.level, status=status.get(row.id))
        item.setdefault("description", row.description)
        item.setdefault("domain", (row.department or "").lower().replace(" ", "_"))
        syllabus = modules.get((row.code or "").lower(), {})
        item["modules"] = syllabus.get("modules", [])
        item["project"] = syllabus.get("project", "")
        courses.append(item)
    skill = (skill or "").strip().lower()
    domain = (domain or "").strip().lower()
    if domain:
        courses = [c for c in courses if c.get("domain") == domain]
    if skill:
        courses = [c for c in courses if skill in canonical_skills(",".join(c.get("skills", [])))]
    domains = sorted({label(c["domain"]) for c in courses if c["domain"]})
    return {"courses": courses, "domains": domains, "selected_domain": "", "selected_skill": skill,
            "domain_filter": domain_title(domain) if domain else ""}


def career_context(user):
    extra = by_title("career_paths")
    skills = (user.profile.skills if user.profile else "") or ""
    key, branch = user_degree(user)
    domains = degree_domains(key, branch)
    careers = []
    for row in CareerPath.query.all():
        item = dict(extra.get(row.name, {}))
        item.update(id=row.id, title=row.name, match=round(get_career_match_score(skills, row.required_skills)))
        item.setdefault("description", row.description)
        item.setdefault("skills", (row.required_skills or "").split(","))
        item["skills"] = [s.replace("_", " ") for s in item["skills"]]
        mine = canonical_skills(skills)
        item["degree_fit"] = fit_level(item, domains)
        item["have"] = [s for s in item["skills"] if s.lower() in mine]
        item["missing"] = [s for s in item["skills"] if s.lower() not in mine]
        careers.append(item)
    careers.sort(key=lambda c: c["match"], reverse=True)
    return {"career_paths": careers, "skills": [s.strip() for s in skills.split(",") if s.strip()]}


def coding_context(user):
    solutions = sorted(CodingSolution.query.filter_by(user_id=user.id).all(),
                       key=lambda s: s.id, reverse=True)
    solved = {s.problem_id for s in solutions if s.status == "Accepted"}
    problems = [{"id": p.id, "title": p.title, "description": p.description,
                 "difficulty": p.difficulty, "topic": p.topic,
                 "test_cases": parse_json_string(p.test_cases),
                 "completed": p.id in solved} for p in CodingProblem.query.all()]
    total = len(problems)
    return {"problems": problems, "topics": sorted({p["topic"] for p in problems}),
            "solved_count": len(solved), "total_count": total,
            "progress_percentage": round(len(solved) * 100 / total) if total else 0,
            "recent_submissions": solutions[:5]}


def aptitude_context(user):
    history = []
    results = sorted(AptitudeTestResult.query.filter_by(user_id=user.id).all(),
                     key=lambda r: r.id, reverse=True)
    for r in results:
        total = len(AptitudeQuestion.query.filter_by(test_id=r.test_id).all())
        history.append(SimpleNamespace(
            test_type=r.test.category.lower(), score=r.score, max_score=total,
            completed_date=r.completed_at, get_percentage=lambda p=r.score_percentage: p))
    return {"completed_tests": history, "completed_test_types": [h.test_type for h in history]}


def test_context(test):
    questions = [{"id": f"q{q.id}", "question": q.question_text, "options": json.loads(q.options)}
                 for q in AptitudeQuestion.query.filter_by(test_id=test.id).all()]
    return {"test_type": test.category.lower(), "test_id": test.id, "questions": questions}


def solve_context(problem, user):
    cases = [{"input": c["input"], "expected": c["output"]}
             for c in parse_json_string(problem.test_cases)]
    example = f"Input: {problem.example_input}\nOutput: {problem.example_output}"
    submissions = sorted(CodingSolution.query.filter_by(user_id=user.id, problem_id=problem.id).all(),
                         key=lambda s: s.id, reverse=True)
    return {
        "problem": SimpleNamespace(id=problem.id, title=problem.title, difficulty=problem.difficulty,
                                   topic=problem.topic, description=problem.description,
                                   example=example, test_cases=cases),
        "starter_codes": {"python": starter_code(problem)},
        "previous_submissions": [SimpleNamespace(status=s.status, language=s.language,
                                                 submitted_date=s.submitted_at) for s in submissions[:5]],
    }


def result_view(status, total):
    passed = status == "Accepted"
    return {"passed": passed, "error": None if passed else status, "total_tests": total,
            "passed_tests": total if passed else 0, "results": []}


def chat_context(user):
    history, pending = [], None
    for m in sorted(AiChatMessage.query.filter_by(user_id=user.id).all(), key=lambda m: m.id):
        if m.is_user:
            pending = m.message
        elif pending is not None:
            history.append(SimpleNamespace(message=pending, response=m.message))
            pending = None
    skills = (user.profile.skills if user.profile else "") or ""
    return {"chat_history": history, "user_skills_list": [s.strip() for s in skills.split(",") if s.strip()]}


def dashboard_context(user):
    from analytics import student_analytics
    from recommend import student_cards
    skills = (user.profile.skills if user.profile else "") or ""
    mine = canonical_skills(skills)
    recommendations = []
    for c in courses_context(user)["courses"]:
        shared = sorted(mine & {s.replace("_", " ").lower() for s in c.get("skills", [])})
        if shared and not c["status"]:
            recommendations.append(SimpleNamespace(
                id=c["id"], title=c["title"], reason="Matches your skills: " + ", ".join(shared),
                score=len(shared) / len(c["skills"])))
    recommendations.sort(key=lambda r: r.score, reverse=True)
    careers = career_context(user)["career_paths"]
    analytics = student_analytics(user)
    return {
        "cards": student_cards(user, careers, analytics),
        "recommendations": recommendations[:3],
        "degree_reco": degree_context(user, careers),
        "skills": parse_skills(skills), "analytics": analytics,
    }



def roadmaps_context(user):
    """Learning roadmaps built from each career path's skills."""
    extra = by_title("career_paths")
    owned = canonical_skills(user.profile.skills if user.profile else "")
    roadmaps = []
    for row in CareerPath.query.all():
        info = extra.get(row.name, {})
        skills = [s.replace("_", " ") for s in info.get("skills", (row.required_skills or "").split(","))]
        have = [s for s in skills if s.lower() in owned]
        stages = [
            ("Foundations", "Learn the basics", skills[:2]),
            ("Core skills", "Go deeper and practice daily", skills[2:]),
            ("Projects", "Build 2-3 projects that use these skills", []),
            ("Job ready", info.get("experience", "Prepare for interviews"), []),
        ]
        roadmaps.append({
            "id": row.id, "title": row.name, "description": row.description,
            "domain": label(info.get("domain", "other")), "skills": skills, "have": have,
            "progress": round(100 * len(have) / len(skills)) if skills else 0,
            "education": info.get("education", ""), "industry": info.get("industry", ""),
            "stages": [{"name": n, "text": t, "skills": [{"name": k, "done": k in have} for k in ks]}
                       for n, t, ks in stages],
        })
    return {"roadmaps": roadmaps, "domains": sorted({r["domain"] for r in roadmaps})}


def course_skills(course):
    """Skill names a course teaches (from data/courses.json)."""
    info = by_title("courses").get(course.title, {})
    return [s.replace("_", " ") for s in info.get("skills", [])]


def degree_context(user, careers):
    """Careers and courses that fit the student's degree and branch."""
    key, branch = user_degree(user)
    domains = degree_domains(key, branch)
    degree = DEGREE_LABEL.get(key, "")
    area = ", ".join(domain_title(d) for d in domains)
    if not degree and not branch:
        return {"state": "missing"}
    if not domains:
        return {"state": "unknown", "degree": degree, "branch": branch}
    fitting = sorted([c for c in careers if c["degree_fit"]], key=lambda c: (-c["degree_fit"], -c["match"]))[:3]
    for c in fitting:
        c["reason"] = (f"Fits your {degree} in {area}" if degree else f"Fits your {area} background") if c["degree_fit"] == 2 else f"Related to {area}"
    courses = []
    for c in courses_context(user)["courses"]:
        level = fit_level(c, domains)
        if level and not c["status"]:
            courses.append((level, c))
    courses = [c for _, c in sorted(courses, key=lambda x: -x[0])][:4]
    return {"state": "ok", "degree": degree, "branch": branch or area, "domains": domains,
            "careers": fitting, "courses": courses, "first_domain": domains[0]}
