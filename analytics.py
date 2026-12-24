"""Student activity analytics, built only from what the student actually did."""
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from models import (AiChatMessage, AptitudeTestResult, CareerGoal, CodingSolution,
                    Course, Enrollment)

HEATMAP_WEEKS = 26
CHART_WEEKS = 8
KINDS = {
    "coding": ("Coding practice", "fa-code"),
    "test": ("Aptitude tests", "fa-brain"),
    "course": ("Courses", "fa-book-open"),
    "advisor": ("AI advisor", "fa-wand-magic-sparkles"),
    "goal": ("Career goals", "fa-flag"),
}


def local_zone():
    try:
        return ZoneInfo(os.environ.get("APP_TIMEZONE", "Asia/Kolkata"))
    except (ZoneInfoNotFoundError, ValueError):
        return timezone.utc


def to_local(value, zone):
    """Database timestamps are naive UTC."""
    return value.replace(tzinfo=timezone.utc).astimezone(zone)


def collect_events(user, zone):
    """[(date, sort time, kind, title)] for one student."""
    events = []

    def add(stamp, kind, title):
        if stamp:
            when = to_local(stamp, zone)
            events.append((when.date(), when.replace(tzinfo=None), kind, title))

    courses = {c.id: c.title for c in Course.query.all()}
    for e in Enrollment.query.filter_by(user_id=user.id).all():
        title = courses.get(e.course_id, "a course")
        add(e.created_at, "course", f"Enrolled in {title}")
        if e.completed_date:  # already a local calendar date
            events.append((e.completed_date, datetime.combine(e.completed_date, datetime.max.time()),
                           "course", f"Completed {title}"))
    for s in CodingSolution.query.filter_by(user_id=user.id).all():
        name = s.problem.title if s.problem else "a problem"
        add(s.submitted_at, "coding", f"Submitted {name} ({s.status})")
    for r in AptitudeTestResult.query.filter_by(user_id=user.id).all():
        add(r.completed_at, "test", f"{r.test.category} test: {round(r.score_percentage or 0)}%")
    for m in AiChatMessage.query.filter_by(user_id=user.id, is_user=True).all():
        add(m.created_at, "advisor", "Asked the AI advisor")
    for g in CareerGoal.query.filter_by(user_id=user.id).all():
        name = g.custom_title or (g.career_path.name if g.career_path else "a new goal")
        add(g.created_at, "goal", f"Set goal: {name}")
    return events


def streaks(days, today):
    """(current, longest) run of consecutive active days. Today may still be empty."""
    longest = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest, previous = max(longest, run), day
    cursor = today if today in days else today - timedelta(days=1)
    current = 0
    while cursor in days:
        current, cursor = current + 1, cursor - timedelta(days=1)
    return current, longest


def activity_status(active_in_14):
    if active_in_14 >= 8:
        return {"label": "Very active", "tone": "good", "icon": "fa-fire"}
    if active_in_14 >= 4:
        return {"label": "Active", "tone": "good", "icon": "fa-circle-check"}
    if active_in_14 >= 1:
        return {"label": "Getting started", "tone": "warn", "icon": "fa-seedling"}
    return {"label": "Inactive", "tone": "idle", "icon": "fa-moon"}


def heat_level(count):
    return 0 if count == 0 else 1 if count == 1 else 2 if count <= 3 else 3 if count <= 5 else 4


def summarise(events, today):
    """Turn raw events into the numbers the dashboard shows."""
    per_day = Counter(day for day, _, _, _ in events if day <= today)
    last = lambda n: [today - timedelta(days=i) for i in range(n)]
    active_14 = sum(1 for d in last(14) if d in per_day)
    current, longest = streaks(set(per_day), today)

    monday = today - timedelta(days=today.weekday())
    start = monday - timedelta(weeks=HEATMAP_WEEKS - 1)
    heatmap = []
    for w in range(HEATMAP_WEEKS):
        week = []
        for d in range(7):
            day = start + timedelta(weeks=w, days=d)
            count = per_day.get(day, 0)
            week.append(None if day > today else {
                "count": count, "level": heat_level(count),
                "label": f"{day:%a, %d %b}: {count} activit{'y' if count == 1 else 'ies'}"})
        first = start + timedelta(weeks=w)
        previous = first - timedelta(weeks=1)
        heatmap.append({"days": week, "month": f"{first:%b}" if w and first.month != previous.month else ""})

    weeks = []
    for i in range(CHART_WEEKS - 1, -1, -1):
        begin = monday - timedelta(weeks=i)
        total = sum(per_day.get(begin + timedelta(days=d), 0) for d in range(7))
        weeks.append({"label": f"{begin.day} {begin:%b}", "total": total, "current": i == 0})
    peak = max([w["total"] for w in weeks] + [1])
    for w in weeks:
        w["height"] = round(100 * w["total"] / peak)

    since = today - timedelta(days=29)
    by_kind = Counter(kind for day, _, kind, _ in events if since <= day <= today)
    top = max(by_kind.values(), default=1)
    breakdown = [{"label": label, "icon": icon, "count": by_kind.get(key, 0),
                  "width": round(100 * by_kind.get(key, 0) / top)}
                 for key, (label, icon) in KINDS.items()]

    recent = [{"title": title, "icon": KINDS[kind][1],
               "when": "Today" if day == today else
                       "Yesterday" if day == today - timedelta(days=1) else f"{day.day} {day:%b}"}
              for day, _, kind, title in sorted(events, key=lambda e: e[1], reverse=True)[:7]]

    return {
        "status": activity_status(active_14), "active_14": active_14,
        "active_30": sum(1 for d in last(30) if d in per_day),
        "streak": current, "longest_streak": longest,
        "this_week": weeks[-1]["total"], "last_week": weeks[-2]["total"],
        "total_30": sum(by_kind.values()),
        "heatmap": heatmap, "weeks": weeks, "breakdown": breakdown, "recent": recent,
    }


def overview_details(today, per_day, courses, problems, tests):
    """The short lists shown when a career overview card is opened.

    courses: [(title, done)], problems: [(title, solved)], tests: [(category, percent)]
    """
    week = [today - timedelta(days=i) for i in range(6, -1, -1)]

    def rows(items):
        return {"items": [{"name": n, "value": v, "good": g} for n, v, g in items[:4]],
                "more": max(0, len(items) - 4)}

    return {
        "week": [{"day": f"{d:%a}"[0], "name": f"{d:%A}", "active": d in per_day} for d in week],
        "problems": rows([(t, "Solved" if ok else "Try again", ok) for t, ok in problems]),
        "tests": rows([(c, f"{p}%", p >= 60) for c, p in tests]),
        "courses": rows([(t, "Completed" if done else "In progress", done) for t, done in courses]),
    }


def student_analytics(user):
    zone = local_zone()
    today = datetime.now(zone).date()
    events = collect_events(user, zone)
    data = summarise(events, today)

    titles = {c.id: c.title for c in Course.query.all()}
    enrollments = Enrollment.query.filter_by(user_id=user.id).all()
    courses = [(titles.get(e.course_id, "Course"), e.status == "Completed") for e in enrollments]

    submissions = CodingSolution.query.filter_by(user_id=user.id).all()
    problems = {}
    for s in sorted(submissions, key=lambda s: s.id, reverse=True):
        # "Not Judged" (code running switched off) is neither solved nor failed
        if s.problem and s.status != "Not Judged":
            solved = s.status == "Accepted" or problems.get(s.problem_id, ("", False))[1]
            problems[s.problem_id] = (s.problem.title, solved)

    results = AptitudeTestResult.query.filter_by(user_id=user.id).all()
    latest = {r.test.category: round(r.score_percentage or 0) for r in sorted(results, key=lambda r: r.id)}
    goals = CareerGoal.query.filter_by(user_id=user.id).all()

    data.update(
        courses_done=sum(1 for _, done in courses if done),
        courses_total=len(courses),
        solved=sum(1 for _, ok in problems.values() if ok),
        test_count=len(results),
        test_average=round(sum(r.score_percentage or 0 for r in results) / len(results)) if results else None,
        goals=[{"title": g.custom_title or (g.career_path.name if g.career_path else "Goal"),
                "progress": g.progress or 0} for g in goals[:3]],
        details=overview_details(today, {e[0] for e in events}, courses,
                                 list(problems.values()), list(latest.items())),
    )
    return data
