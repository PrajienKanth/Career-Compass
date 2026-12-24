"""Skill tags: cleaning what the student picked and the drop-down suggestions."""
from data_loader import read

POPULAR = [
    "Python", "Java", "C", "C++", "JavaScript", "TypeScript", "HTML", "CSS", "React", "Node.js",
    "Flask", "Django", "SQL", "MySQL", "PostgreSQL", "MongoDB", "Git", "Linux", "Docker", "AWS",
    "Figma", "AutoCAD", "SolidWorks", "Arduino", "MATLAB", "Excel", "Public Speaking", "Teamwork",
]
MAX_SKILLS = 30
MAX_LENGTH = 40


def parse_skills(text):
    """"a, b, A" -> ["a", "b"]: trimmed, no duplicates (ignoring case), limited."""
    result, seen = [], set()
    for raw in (text or "").split(","):
        name = " ".join(raw.replace("_", " ").split())[:MAX_LENGTH].strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            result.append(name)
    return result[:MAX_SKILLS]


def skill_suggestions():
    names = {}
    for name in POPULAR:
        names[name.lower()] = name
    for source in ("career_paths", "courses"):
        for item in read(source):
            for skill in item.get("skills", []):
                text = skill.replace("_", " ")
                names.setdefault(text.lower(), "CAD" if text == "cad" else text.title())
    return sorted(names.values(), key=str.lower)
