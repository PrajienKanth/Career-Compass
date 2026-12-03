import copy
import os
import json
import logging

logger = logging.getLogger(__name__)

# Data files are resolved relative to this file, not the working
# directory, so the app behaves the same under gunicorn/systemd/Docker.
DATA_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "data",
)


_json_cache = {}


def _read_json(filename):
    """
    Read a JSON file from the data directory.

    Parsed data is cached until the file's modification time changes,
    and a deep copy is returned so callers can mutate results (some
    routes add per-user fields) without affecting other requests.
    """

    path = os.path.join(DATA_DIR, filename)

    mtime = os.path.getmtime(path)

    cached = _json_cache.get(path)

    if cached is None or cached[0] != mtime:

        with open(path, "r", encoding="utf-8") as f:

            cached = (mtime, json.load(f))

        _json_cache[path] = cached

    return copy.deepcopy(cached[1])


def load_career_paths():
    """Load career paths from data/career_paths.json."""

    try:

        data = _read_json("career_paths.json")

        if not isinstance(data, list):

            logger.warning(
                "career_paths.json does not contain a list."
            )

            return []

        return [
            item for item in data
            if isinstance(item, dict)
        ]

    except (FileNotFoundError, json.JSONDecodeError):

        logger.warning(
            "career_paths.json missing or invalid."
        )

        return []


def load_course_data():
    """Load courses from data/courses.json."""

    try:

        data = _read_json("courses.json")

        if not isinstance(data, list):

            logger.warning(
                "courses.json does not contain a list."
            )

            return []

        return [
            course
            for course in data
            if isinstance(course, dict)
        ]

    except FileNotFoundError:

        logger.warning("courses.json not found in %s", DATA_DIR)

    except json.JSONDecodeError as error:

        logger.warning("Invalid courses.json: %s", error)

    except OSError as error:

        logger.warning("Could not load courses: %s", error)

    return []


def load_coding_problems():
    """Load coding problems from JSON file."""
    try:
        return _read_json('coding_problems.json')
    except (FileNotFoundError, json.JSONDecodeError):
        # Return default problems if file not found or invalid
        return [
            {
                "id": "p1",
                "title": "Two Sum",
                "difficulty": "Easy",
                "description": "Given an array of integers nums and an integer target, return indices of the two numbers such that they add up to target.",
                "example": "Input: nums = [2,7,11,15], target = 9\nOutput: [0,1]\nExplanation: Because nums[0] + nums[1] == 9, we return [0, 1].",
                "test_cases": [
                    {"input": {"nums": [2, 7, 11, 15], "target": 9}, "expected": [0, 1]},
                    {"input": {"nums": [3, 2, 4], "target": 6}, "expected": [1, 2]}
                ]
            },
            {
                "id": "p2",
                "title": "Reverse String",
                "difficulty": "Easy",
                "description": "Write a function that reverses a string. The input string is given as an array of characters s.",
                "example": "Input: s = ['h','e','l','l','o']\nOutput: ['o','l','l','e','h']",
                "test_cases": [
                    {"input": {"s": ["h", "e", "l", "l", "o"]}, "expected": ["o", "l", "l", "e", "h"]},
                    {"input": {"s": ["H", "a", "n", "n", "a", "h"]}, "expected": ["h", "a", "n", "n", "a", "H"]}
                ]
            },
            {
                "id": "p3",
                "title": "FizzBuzz",
                "difficulty": "Easy",
                "description": "Write a program that outputs the string representation of numbers from 1 to n. But for multiples of three it should output 'Fizz' instead of the number and for the multiples of five output 'Buzz'. For numbers which are multiples of both three and five output 'FizzBuzz'.",
                "example": "Input: n = 15\nOutput: ['1', '2', 'Fizz', '4', 'Buzz', 'Fizz', '7', '8', 'Fizz', 'Buzz', '11', 'Fizz', '13', '14', 'FizzBuzz']",
                "test_cases": [
                    {"input": {"n": 15}, "expected": ["1", "2", "Fizz", "4", "Buzz", "Fizz", "7", "8", "Fizz", "Buzz", "11", "Fizz", "13", "14", "FizzBuzz"]}
                ]
            },
            {
                "id": "p4",
                "title": "Palindrome Number",
                "difficulty": "Easy",
                "description": "Given an integer x, return true if x is palindrome integer. An integer is a palindrome when it reads the same backward as forward.",
                "example": "Input: x = 121\nOutput: true\nInput: x = -121\nOutput: false\nExplanation: From left to right, it reads -121. From right to left, it becomes 121-. Therefore it is not a palindrome.",
                "test_cases": [
                    {"input": {"x": 121}, "expected": True},
                    {"input": {"x": -121}, "expected": False},
                    {"input": {"x": 10}, "expected": False}
                ]
            },
            {
                "id": "p5",
                "title": "Valid Parentheses",
                "difficulty": "Medium",
                "description": "Given a string s containing just the characters '(', ')', '{', '}', '[' and ']', determine if the input string is valid. An input string is valid if: Open brackets must be closed by the same type of brackets. Open brackets must be closed in the correct order.",
                "example": "Input: s = '()'\nOutput: true\nInput: s = '()[]{}'\nOutput: true\nInput: s = '(]'\nOutput: false",
                "test_cases": [
                    {"input": {"s": "()"}, "expected": True},
                    {"input": {"s": "()[]{}"}, "expected": True},
                    {"input": {"s": "(]"}, "expected": False}
                ]
            }
        ]

def load_aptitude_questions():
    """Load aptitude questions from JSON file."""
    try:
        return _read_json('aptitude_questions.json')
    except (FileNotFoundError, json.JSONDecodeError):
        # Return default questions if file not found or invalid
        return {
            "logical": [
                {
                    "id": 1,
                    "question": "If all Zips are Zaps, and some Zaps are Zops, then:",
                    "options": [
                        "All Zips are definitely Zops",
                        "Some Zips are definitely Zops",
                        "No Zips are definitely Zops",
                        "None of the above"
                    ],
                    "correct_answer": "1"
                },
                {
                    "id": 2,
                    "question": "Find the next number in the sequence: 2, 3, 5, 8, 13, ___",
                    "options": [
                        "15",
                        "18",
                        "21",
                        "24"
                    ],
                    "correct_answer": "2"
                },
                {
                    "id": 3,
                    "question": "If it takes 5 machines 5 minutes to make 5 widgets, how long would it take 100 machines to make 100 widgets?",
                    "options": [
                        "5 minutes",
                        "100 minutes",
                        "20 minutes",
                        "500 minutes"
                    ],
                    "correct_answer": "0"
                }
            ],
            "verbal": [
                {
                    "id": 1,
                    "question": "Choose the word most similar to 'Diligent':",
                    "options": [
                        "Lazy",
                        "Industrious",
                        "Intelligent",
                        "Negligent"
                    ],
                    "correct_answer": "1"
                },
                {
                    "id": 2,
                    "question": "Complete the analogy: Book is to Reading as Fork is to:",
                    "options": [
                        "Drawing",
                        "Writing",
                        "Eating",
                        "Cooking"
                    ],
                    "correct_answer": "2"
                },
                {
                    "id": 3,
                    "question": "Choose the sentence with the correct grammar:",
                    "options": [
                        "Neither of the students have completed their assignments.",
                        "Neither of the students has completed their assignments.",
                        "Neither of the students has completed his assignments.",
                        "Neither of the students have completed his assignments."
                    ],
                    "correct_answer": "2"
                }
            ],
            "quantitative": [
                {
                    "id": 1,
                    "question": "If a train travels at 60 km/h, how many minutes will it take to travel 30 km?",
                    "options": [
                        "15 minutes",
                        "30 minutes",
                        "45 minutes",
                        "60 minutes"
                    ],
                    "correct_answer": "1"
                },
                {
                    "id": 2,
                    "question": "What is 15% of 80?",
                    "options": [
                        "8",
                        "12",
                        "15",
                        "18"
                    ],
                    "correct_answer": "1"
                },
                {
                    "id": 3,
                    "question": "A shopkeeper bought a watch for Rs. 400 and sold it for Rs. 500. What is the profit percentage?",
                    "options": [
                        "20%",
                        "25%",
                        "100%",
                        "125%"
                    ],
                    "correct_answer": "1"
                }
            ],
            "technical": [
                {
                    "id": 1,
                    "question": "Which of the following is not a programming language?",
                    "options": [
                        "Java",
                        "Python",
                        "HTML",
                        "Oracle"
                    ],
                    "correct_answer": "3"
                },
                {
                    "id": 2,
                    "question": "What does CPU stand for?",
                    "options": [
                        "Central Processing Unit",
                        "Computer Processing Unit",
                        "Central Program Unit",
                        "Central Processor Unit"
                    ],
                    "correct_answer": "0"
                },
                {
                    "id": 3,
                    "question": "Which data structure operates on the LIFO principle?",
                    "options": [
                        "Queue",
                        "Stack",
                        "Linked List",
                        "Tree"
                    ],
                    "correct_answer": "1"
                }
            ]
        }
