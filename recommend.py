"""Notification-style suggestions: what to study and what to improve."""
LOW_SCORE = 60
MAX_CARDS = 6


def card(tag, icon, title, text, action, url):
    # key identifies the message, so a dismissed card returns when its content changes
    return {"key": f"{tag}:{title}", "tag": tag, "icon": icon,
            "title": title, "text": text, "action": action, "url": url}


def build_cards(data, url_for):
    """data: plain values about one student. Most useful cards come first."""
    cards = []

    for name, percent in sorted(data["test_scores"].items(), key=lambda x: x[1]):
        if percent < LOW_SCORE:
            cards.append(card("Improve", "fa-brain", f"Improve {name}",
                              f"Your latest score is {percent}%. Practise and try again to reach {LOW_SCORE}%.",
                              "Retake test", url_for("aptitude_tests")))
    cards = cards[:2]

    if not data["has_skills"]:
        cards.insert(0, card("Start", "fa-pen", "Add your skills",
                             "We can suggest what to study once we know what you already know.",
                             "Add skills", url_for("edit_profile") + "#skills"))
    elif data["career"]:
        name, match, missing = data["career"]
        for skill in missing[:2]:
            cards.append(card("Study", "fa-book-open", f"Learn {skill.title()}",
                              f"Needed for {name}, where you match {match}% now.",
                              "Find courses", url_for("courses", skill=skill)))

    if data["failed_problem"]:
        problem_id, title = data["failed_problem"]
        cards.append(card("Improve", "fa-code", f"Try {title} again",
                          "Your submissions for this problem have not been accepted yet.",
                          "Open problem", url_for("view_problem", problem_id=problem_id)))
    elif data["unsolved"]:
        cards.append(card("Practise", "fa-code", "Solve a coding problem",
                          f"{data['unsolved']} problem{'s are' if data['unsolved'] > 1 else ' is'} still waiting for you.",
                          "Start coding", url_for("coding_practice")))

    if data["open_course"]:
        cards.append(card("Continue", "fa-circle-play", f"Finish {data['open_course']}",
                          "You enrolled in this course. Complete it to add its skills to your profile.",
                          "Continue", url_for("courses")))

    if data["untested"]:
        cards.append(card("Check", "fa-clipboard-check", f"Take the {data['untested']} test",
                          "You have not tried this one yet. It shows where you stand.",
                          "Take test", url_for("aptitude_tests")))

    if data["this_week"] == 0:
        cards.insert(0, card("Reminder", "fa-bell", "No activity this week",
                             "Spend 20 minutes on one problem or module today.",
                             "Start now", url_for("coding_practice")))

    if not data["has_goal"]:
        cards.append(card("Plan", "fa-flag", "Set a career goal",
                          "Pick one role and track your progress toward it.",
                          "Choose goal", url_for("new_career_goal")))

    return cards[:MAX_CARDS]


def student_cards(user, careers, analytics):
    from flask import url_for

    from models import (AptitudeTest, AptitudeTestResult, CareerGoal, CodingProblem,
                        CodingSolution, Course, Enrollment)

    latest = {}
    for r in sorted(AptitudeTestResult.query.filter_by(user_id=user.id).all(), key=lambda r: r.id):
        latest[r.test.category] = round(r.score_percentage or 0)

    submissions = sorted(CodingSolution.query.filter_by(user_id=user.id).all(),
                         key=lambda s: s.id, reverse=True)
    solved = {s.problem_id for s in submissions if s.status == "Accepted"}
    # "Not Judged" means code running is switched off, so it is not a failure
    failed = next((s for s in submissions
                   if s.problem_id not in solved and s.status != "Not Judged" and s.problem), None)

    open_course = next((Course.query.get(e.course_id) for e in
                        Enrollment.query.filter_by(user_id=user.id).all() if e.status != "Completed"), None)
    career = next((c for c in careers if c["missing"]), None)

    return build_cards({
        "test_scores": latest,
        "untested": next((t.category for t in AptitudeTest.query.all() if t.category not in latest), None),
        "has_skills": bool((user.profile.skills or "").strip()) if user.profile else False,
        "career": (career["title"], career["match"], career["missing"]) if career else None,
        "failed_problem": (failed.problem_id, failed.problem.title) if failed else None,
        "unsolved": len(CodingProblem.query.all()) - len(solved),
        "open_course": open_course.title if open_course else None,
        "this_week": analytics["this_week"],
        "has_goal": CareerGoal.query.filter_by(user_id=user.id).first() is not None,
    }, url_for)
