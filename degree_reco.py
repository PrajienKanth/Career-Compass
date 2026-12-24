"""Degree and branch based recommendations (content-based, uses data/*.json)."""
import re

DEGREES = [
    ("btech", "B.E / B.Tech"), ("bsc", "B.Sc"), ("bca", "BCA"), ("diploma", "Diploma"),
    ("bba", "BBA"), ("bcom", "B.Com"), ("mtech", "M.E / M.Tech"), ("msc", "M.Sc"),
    ("mca", "MCA"), ("mba", "MBA"), ("other", "Other"),
]
DEGREE_LABEL = dict(DEGREES)

# Used when the branch is empty or not recognised
DEGREE_DEFAULT_DOMAINS = {
    "bca": ["computer_science"], "mca": ["computer_science"],
    "bba": ["other"], "bcom": ["other"], "mba": ["other"],
}

BRANCH_OPTIONS = [
    "Computer Science", "Information Technology", "Electronics and Communication",
    "Electrical and Electronics", "Mechanical", "Civil", "Chemical",
    "Biotechnology", "Aeronautical", "Management / Commerce",
]

# domain key -> words a student may type for their branch
BRANCH_KEYWORDS = {
    "computer_science": ["computer", "cse", "cs", "it", "information", "software", "data science",
                         "ai", "artificial", "machine learning", "cyber", "bca", "mca"],
    "electronics": ["electronics", "ece", "communication", "vlsi", "embedded", "instrumentation"],
    "electrical": ["electrical", "eee", "power"],
    "mechanical": ["mechanical", "mech", "automobile", "production", "industrial", "manufacturing"],
    "civil": ["civil", "structural", "construction", "architecture"],
    "chemical": ["chemical", "chemistry", "petroleum", "process"],
    "biotech": ["biotech", "biotechnology", "biology", "bioinformatics", "life science", "pharma", "microbiology"],
    "aeronautical": ["aeronautical", "aerospace", "aviation", "aeronautics"],
    "other": ["management", "commerce", "business", "finance", "marketing", "hr", "arts"],
}


DOMAIN_TITLES = {"other": "Management and Professional Skills", "biotech": "Biotechnology",
                 "aeronautical": "Aeronautical Engineering", "computer_science": "Computer Science"}


def domain_title(key):
    return DOMAIN_TITLES.get(key) or key.replace("_", " ").title()


def degree_domains(degree, branch):
    """Domains that fit the student's branch text, or the degree's default."""
    text = (branch or "").lower()
    found = [d for d, words in BRANCH_KEYWORDS.items()
             if any(re.search(r"\b" + re.escape(w) + r"\b", text) for w in words)]
    return found or DEGREE_DEFAULT_DOMAINS.get(degree, [])


def fit_level(item, domains):
    """2 = same domain, 1 = related domain, 0 = no fit."""
    if not domains:
        return 0
    if item.get("domain") in domains:
        return 2
    return 1 if set(item.get("related_domains") or []) & set(domains) else 0


def user_degree(user):
    """(degree key or '', branch text) saved by the student."""
    from models import ProfileDegree
    row = ProfileDegree.query.filter_by(user_id=user.id).first()
    key = row.degree if row and row.degree in DEGREE_LABEL else ""
    return key, (user.major or "").strip()
