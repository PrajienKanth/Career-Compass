import json
import os
import re
import logging
import secrets
import smtplib
import subprocess
import sys
from email.message import EmailMessage
from urllib.parse import urlparse

# Words students often type, mapped to the skill names used in the data.
SKILL_ALIASES = {
    "python": ["programming"], "java": ["programming"], "c": ["programming"], "c++": ["programming"],
    "coding": ["programming"], "javascript": ["programming", "web development"],
    "js": ["programming", "web development"], "typescript": ["programming", "web development"],
    "html": ["web development"], "css": ["web development"], "react": ["web development"],
    "node": ["web development"], "nodejs": ["web development"], "node.js": ["web development"], "frontend": ["web development"],
    "backend": ["web development"], "web": ["web development"],
    "dsa": ["data structures", "algorithms"], "data structure": ["data structures"],
    "algorithm": ["algorithms"], "sql": ["database"], "mysql": ["database"],
    "postgres": ["database"], "postgresql": ["database"], "mongodb": ["database"],
    "databases": ["database"], "dbms": ["database"],
    "ml": ["machine learning"], "ai": ["machine learning"], "deep learning": ["machine learning"],
    "math": ["mathematics"], "maths": ["mathematics"], "calculus": ["mathematics"],
    "statistics": ["mathematics"], "teamwork": ["communication"], "presentation": ["communication"],
    "public speaking": ["communication"], "autocad": ["cad"], "solidworks": ["cad"],
    "ui": ["design"], "ux": ["design"], "figma": ["design"],
    "agile": ["project management"], "scrum": ["project management"],
    "embedded": ["embedded systems"], "arduino": ["embedded systems"],
    "microcontroller": ["embedded systems"], "microcontrollers": ["embedded systems"],
    "dsp": ["signal processing"], "thermo": ["thermodynamics"],
    "interview": ["interview skills"], "interviews": ["interview skills"],
}


def canonical_skills(text):
    """Turn "Python, JS, SQL" into {"programming", "web development", "database"}."""
    result = set()
    for raw in (text or "").split(","):
        skill = raw.strip().lower().replace("_", " ")
        if skill:
            result.update(SKILL_ALIASES.get(skill, [skill]))
    return result


def get_career_match_score(user_skills, career_path_skills):
    """How well a user's skills match a career path's required skills (0-100)."""
    required = canonical_skills(career_path_skills)
    if not required:
        return 0
    return len(canonical_skills(user_skills) & required) / len(required) * 100

def parse_json_string(json_string):
    """Parse JSON string safely."""
    if not json_string:
        return {}
    try:
        return json.loads(json_string)
    except:
        return {}

def safe_next_url(target):
    """Allow only paths on this site, to prevent open redirects."""
    if not target or not target.startswith('/') or target.startswith('//') or '\\' in target:
        return None
    if any(ord(ch) < 32 for ch in target):
        return None
    parts = urlparse(target)
    return None if parts.scheme or parts.netloc else target

def send_reset_email(to_address, reset_url):
    """Email the reset link. Configure MAIL_SERVER, MAIL_PORT, MAIL_USERNAME,
    MAIL_PASSWORD and MAIL_FROM. APP_BASE_URL fixes the link's host."""
    base = os.environ.get('APP_BASE_URL')
    if base:
        reset_url = base.rstrip('/') + urlparse(reset_url).path
    server = os.environ.get('MAIL_SERVER')
    if not server:
        if os.environ.get('FLASK_DEBUG') == '1':
            logging.warning('DEV ONLY password reset link: %s', reset_url)
        else:
            logging.error('MAIL_SERVER is not set; reset email was not sent.')
        return
    message = EmailMessage()
    message['Subject'] = 'Career Compass password reset'
    message['From'] = os.environ.get('MAIL_FROM', os.environ.get('MAIL_USERNAME', ''))
    message['To'] = to_address
    message.set_content(f'Reset your password (valid for 1 hour):\n{reset_url}')
    try:
        with smtplib.SMTP(server, int(os.environ.get('MAIL_PORT', 587)), timeout=10) as smtp:
            smtp.starttls()
            if os.environ.get('MAIL_USERNAME'):
                smtp.login(os.environ['MAIL_USERNAME'], os.environ.get('MAIL_PASSWORD', ''))
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logging.exception('Could not send reset email')

def function_name(problem):
    return re.sub(r'\W+', '_', problem.title.lower()).strip('_')

def starter_code(problem):
    cases = parse_json_string(problem.test_cases)
    args = ', '.join(cases[0]['input']) if cases else ''
    return f'def {function_name(problem)}({args}):\n    # Write your solution here\n    pass\n'

RUNNER = """
import io, json, sys
data = json.load(sys.stdin)
real = sys.stdout
sys.stdout = io.StringIO()
ns = {}
status = 'Accepted'
try:
    exec(data['code'], ns)
    for case in data['cases']:
        args = case['input']
        first = next(iter(args.values()))
        result = ns[data['name']](**args)
        if result is None and data['name'].startswith('reverse'):
            result = first
        if isinstance(result, tuple):
            result = list(result)
        if result != case['output']:
            status = 'Wrong Answer'
            break
except BaseException:
    status = 'Runtime Error'
real.write(data['marker'] + status)
"""

def evaluate_code_solution(problem, code, language):
    """Judge Python against the test cases.

    Running user code is only safe inside a real sandbox, so it is OFF unless
    ENABLE_CODE_EXECUTION=1 (use that on your own machine only).
    """
    def result(status):
        return {"status": status, "runtime": 0, "memory_used": 0}

    cases = parse_json_string(problem.test_cases)
    if not cases:
        return result("No test cases")
    if language != 'python':
        return result("Not Judged")
    try:
        compile(code, '<string>', 'exec')
    except (SyntaxError, ValueError):
        return result("Syntax Error")
    if os.environ.get('ENABLE_CODE_EXECUTION') != '1':
        return result("Not Judged")
    marker = secrets.token_hex(8)
    payload = json.dumps({'code': code, 'cases': cases, 'marker': marker,
                          'name': function_name(problem)})
    try:
        done = subprocess.run([sys.executable, '-I', '-c', RUNNER], input=payload,
                              capture_output=True, text=True, timeout=3, env={})
    except subprocess.TimeoutExpired:
        return result("Time Limit")
    status = done.stdout.partition(marker)[2]
    return result(status or "Runtime Error")

def get_ai_advisor_response(user_message, user_profile=None):
    """Generate a response from the AI Advisor."""
    # In a production environment, this would call the Gemini API
    # This is a simplified mock implementation
    
    user_message_lower = user_message.lower()
    
    # Check for course recommendations
    if "recommend" in user_message_lower and ("course" in user_message_lower or "courses" in user_message_lower):
        return "Based on your profile and interests, I recommend considering these courses: 'Advanced Web Development', 'Data Structures and Algorithms', and 'Machine Learning Fundamentals'. These align well with your career goals and will help build relevant skills."
    
    # Check for career advice
    if "career" in user_message_lower or "job" in user_message_lower:
        return "Looking at the current tech landscape, roles in AI Engineering, Data Science, and Cloud Architecture are showing strong growth. Given your background, focusing on building a portfolio of projects demonstrating your skills would be a great next step. Consider contributing to open-source projects to showcase your abilities to potential employers."
    
    # Check for skill development
    if "skill" in user_message_lower or "learn" in user_message_lower:
        return "For technical skill development, I suggest focusing on: 1) Python programming for data analysis and automation, 2) Cloud services (AWS/Azure/GCP), and 3) Version control with Git. For soft skills, work on communication, problem-solving, and time management through collaborative projects."
    
    # Default response
    return "I'm your AI Career Advisor, here to help with course recommendations, career path exploration, and skill development guidance. Feel free to ask me about career trends, course suggestions, or how to prepare for specific roles in the tech industry."



def user_by_email(email):
    """Find a user by email, ignoring case."""
    from app import db
    from models import User
    return User.query.filter(db.func.lower(User.email) == (email or '').strip().lower()).first()
