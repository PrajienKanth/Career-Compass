"""
Tiny .env loader (standard library only).

Python does not read a .env file by itself, so values written there
(SMTP_HOST, SESSION_SECRET, ...) were silently ignored unless they were
also exported in the shell. This loads KEY=VALUE lines from ``.env``
next to the app (and from the current directory) into os.environ.

Rules:
- A variable that is already set in the real environment always wins.
- Empty values are skipped (``DATABASE_URL=`` must not become an empty
  database URL).
- Lines starting with # and blank lines are ignored; ``export KEY=VALUE``
  and quoted values ("..." or '...') are understood.
- Only ``.env`` is read, never ``.env.example``.
"""

import os


def parse_env_line(line):
    """Return (key, value) for a KEY=VALUE line, or None."""

    line = line.strip()

    if not line or line.startswith("#") or "=" not in line:

        return None

    if line.startswith("export "):

        line = line[len("export "):].lstrip()

    key, _, value = line.partition("=")

    key = key.strip()

    if not key or not key.replace("_", "").isalnum() or key[0].isdigit():

        return None

    value = value.strip()

    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":

        value = value[1:-1]

    else:

        # unquoted value: drop a trailing " # comment"
        for marker in (" #", "\t#"):

            if marker in value:

                value = value.split(marker, 1)[0].rstrip()

    return key, value


def load_env_file(paths=None):
    """Load .env files. Returns the list of variable names that were set."""

    if paths is None:

        here = os.path.dirname(os.path.abspath(__file__))

        paths = [
            os.path.join(here, ".env"),
            os.path.join(os.getcwd(), ".env"),
        ]

    loaded = []

    seen = set()

    for path in paths:

        real = os.path.realpath(path)

        if real in seen or not os.path.isfile(real):

            continue

        seen.add(real)

        try:

            with open(real, encoding="utf-8-sig") as handle:

                lines = handle.read().splitlines()

        except OSError:

            continue

        for line in lines:

            parsed = parse_env_line(line)

            if parsed is None:

                continue

            key, value = parsed

            if value == "" or key in os.environ:

                continue

            os.environ[key] = value

            loaded.append(key)

    return loaded
