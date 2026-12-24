import json
from pathlib import Path

from app import db
from models import AptitudeQuestion, AptitudeTest, CareerPath, CodingProblem, Course

DATA = Path(__file__).parent / "data"

def read(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))

def label(value):
    return value.replace("_", " ").title()

def missing(model, field, value):
    return model.query.filter_by(**{field: value}).first() is None

def load_data():
    """Add rows from data/*.json that are not in the database yet."""
    for c in read("courses"):
        if missing(Course, "title", c["title"]):
            db.session.add(Course(
                code=c["id"].upper(), title=c["title"], level=c["level"],
                department=label(c["domain"]),
                description=f'{c["description"]} ({c["institution"]}, {c["duration"]})'))
    for p in read("career_paths"):
        if missing(CareerPath, "name", p["title"]):
            db.session.add(CareerPath(
                name=p["title"], description=p["description"],
                required_skills=",".join(s.replace("_", " ") for s in p["skills"]),
                job_outlook=f'{p["industry"]} | {p["experience"]} | {p["education"]}'))
    for p in read("coding_problems"):
        if missing(CodingProblem, "title", p["title"]):
            lines = p["example"].splitlines()
            db.session.add(CodingProblem(
                title=p["title"], description=p["description"],
                difficulty=p["difficulty"], topic=p["topic"],
                example_input=lines[0].removeprefix("Input: "),
                example_output=lines[1].removeprefix("Output: ") if len(lines) > 1 else "",
                test_cases=json.dumps([{"input": t["input"], "output": t["expected"]}
                                       for t in p["test_cases"]])))
    for key, questions in read("aptitude_questions").items():
        category = label(key)
        if missing(AptitudeTest, "category", category):
            test = AptitudeTest(
                category=category, description=f"{category} aptitude questions.",
                total_questions=len(questions), passing_score=(len(questions) * 6) // 10)
            db.session.add(test)
            db.session.flush()
            for q in questions:
                db.session.add(AptitudeQuestion(
                    test_id=test.id, question_text=q["question"],
                    options=json.dumps(q["options"]),
                    correct_option=int(q["correct_answer"])))
    db.session.commit()
