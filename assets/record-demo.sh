#!/usr/bin/env bash
# Regenerate the README demo: assets/demo.cast (source) -> assets/demo.gif (rendered).
#
# The demo is a scripted terminal session. The .cast is generated deterministically
# from the prompt list below so that, when copier.yml prompts change, you only edit
# the ANSWERS / SHORT_COMMAND data in this file and re-run:
#
#   bash assets/record-demo.sh
#
# Requirements: python3 (or python) and agg (https://github.com/asciinema/agg).
# Install agg with `cargo install --git https://github.com/asciinema/agg`, or
# download a binary from https://github.com/asciinema/agg/releases and put it on PATH.
#
# To preview unreleased prompt changes instead of the latest release, record a real
# session against your checkout instead, e.g.:
#   asciinema rec demo.cast -c "copier copy --vcs-ref=HEAD . my-awesome-project"
# then render it with: agg demo.cast demo.gif
set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON_BIN="$(command -v python3 || command -v python || true)"
if [ -z "$PYTHON_BIN" ]; then
  echo "error: python3 (or python) is required to generate assets/demo.cast" >&2
  exit 1
fi

"$PYTHON_BIN" - <<'PY'
"""Generate assets/demo.cast, a scripted asciinema recording of project generation.

Shows the long way (answering every copier prompt) followed by the short way
(the same project from a single --data/--defaults command). Keep PROMPTS in
sync with copier.yml; see CONTRIBUTING.md, "Regenerating the README demo".
"""

import json
from pathlib import Path

WIDTH = 100
HEIGHT = 28

BOLD_CYAN = "\x1b[1;36m"
BOLD_GREEN = "\x1b[1;32m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
RESET = "\x1b[0m"

# (prompt help text from copier.yml, answer shown in the demo)
PROMPTS = [
    ("Project name", "My Awesome Project"),
    ("Python package name (slug)", "my_awesome_project"),
    ("Project description", "A SaaS app built with Django Keel"),
    ("Author name", "Your Name"),
    ("Author email", "you@example.com"),
    ("Git repository URL (leave empty if not created yet)", ""),
    ("Project type", "SaaS (Multi-tenant with billing)"),
    ("Python version", "3.14"),
    ("Django version", "6.0"),
    ("Package manager", "uv"),
    ("Database", "PostgreSQL"),
    ("Cache backend", "Redis"),
    ("API framework", "Django REST Framework"),
    ("Frontend approach", "Next.js"),
    ("Background task processing", "Celery"),
    ("Include Django Channels for WebSockets?", "No"),
    ("Authentication backend", "django-allauth"),
    ("Include 2FA (TOTP)?", "No"),
    ("Observability level", "Standard (Minimal + request logging & enriched fields)"),
    ("Include Sentry error tracking?", "Yes"),
    ("Deployment targets", "Kubernetes (Helm + Kustomize)"),
    ("Media file storage", "AWS S3"),
    ("Security level", "Standard"),
    ("Use SOPS for encrypted secrets?", "No"),
    ("Include Teams/Organizations (multi-tenancy)?", "Yes"),
    ("Include Stripe payment integration?", "Yes"),
    ("Stripe integration mode", "Advanced (dj-stripe)"),
    ("Search backend", "None"),
    ("Enable internationalization?", "No"),
    ("CI/CD provider", "GitHub Actions"),
    ("Project license", "MIT"),
]

SHORT_COMMAND = [
    "copier copy gh:CuriousLearner/django-keel my-awesome-project \\",
    '  --data project_name="My Awesome Project" \\',
    '  --data project_description="A SaaS app built with Django Keel" \\',
    '  --data author_name="Your Name" \\',
    '  --data author_email="you@example.com" \\',
    "  --data project_type=saas \\",
    "  --defaults --trust",
]

GENERATED = [
    "Creating project in my-awesome-project ...",
    "Copying files ... done",
    "Running post-generation tasks (ruff format, locking dependencies) ... done",
]

TREE = [
    "my-awesome-project/",
    "|-- apps/            # core, users, api, teams, billing",
    "|-- config/          # settings (dev/test/prod), urls, wsgi/asgi",
    "|-- deploy/          # Kubernetes, Docker, and more",
    "|-- tests/",
    "|-- Dockerfile",
    "|-- docker-compose.yml",
    "`-- pyproject.toml",
]

events = []
clock = 0.0


def emit(text, delay=0.45):
    """Append one output event after `delay` seconds."""
    global clock
    clock += delay
    events.append([round(clock, 2), "o", text])


def line(text="", delay=0.45):
    """Emit one terminal line."""
    emit(text + "\r\n", delay)


# Chapter 1: the long way, answering each prompt one by one.
line(f"{BOLD}# The long way: answer each prompt{RESET}", delay=0.8)
line(f"$ {BOLD}copier copy gh:CuriousLearner/django-keel my-awesome-project{RESET}", delay=0.9)
for prompt, answer in PROMPTS:
    suffix = f" {answer}" if answer else ""
    line(f"{BOLD_CYAN}?{RESET} {prompt}:{BOLD}{suffix}{RESET}", delay=0.38)
for text in GENERATED:
    line(f"{DIM}{text}{RESET}", delay=0.35)
line(f"{BOLD_GREEN}Project created successfully!{RESET}", delay=0.6)
line(delay=0.8)

# Chapter 2: the short way, the same project from a single command.
line(f"{BOLD}# The short way: same project, single command{RESET}", delay=0.8)
for index, text in enumerate(SHORT_COMMAND):
    prefix = "$ " if index == 0 else ""
    line(f"{prefix}{BOLD}{text}{RESET}", delay=0.3 if index else 0.9)
for text in GENERATED:
    line(f"{DIM}{text}{RESET}", delay=0.35)
line(f"{BOLD_GREEN}Project created successfully!{RESET}", delay=0.6)
for text in TREE:
    line(text, delay=0.18)
line(delay=0.4)
line("$ cd my-awesome-project && just dev", delay=0.7)

header = {
    "version": 2,
    "width": WIDTH,
    "height": HEIGHT,
    "timestamp": 0,
    "env": {"SHELL": "/bin/bash", "TERM": "xterm-256color"},
    "title": "Django Keel: generate a project (long way and short way)",
}

cast_path = Path("assets/demo.cast")
with cast_path.open("w", encoding="utf-8", newline="\n") as cast_file:
    cast_file.write(json.dumps(header) + "\n")
    for event in events:
        cast_file.write(json.dumps(event, ensure_ascii=False) + "\n")

print(f"Wrote {cast_path} ({len(events)} events, {clock:.1f}s)")
PY

if ! command -v agg >/dev/null 2>&1; then
  echo "error: agg is required to render assets/demo.gif from assets/demo.cast" >&2
  echo "Install it with: cargo install --git https://github.com/asciinema/agg" >&2
  echo "Or download a binary from https://github.com/asciinema/agg/releases" >&2
  echo "assets/demo.cast was generated; re-run this script once agg is on PATH." >&2
  exit 1
fi

agg --font-size 14 --line-height 1.2 --last-frame-duration 3 \
  assets/demo.cast assets/demo.gif

echo "Wrote assets/demo.gif"
