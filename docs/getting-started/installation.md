# Installation

Django Keel is a [Copier](https://copier.readthedocs.io/) template. You install
the tooling once, then generate projects from it.

## Prerequisites

- [Python 3.12+](https://www.python.org/downloads/)
- [Copier](https://copier.readthedocs.io/) — `pipx install copier` (or `uv tool install copier`)
- [Docker & Docker Compose](https://docs.docker.com/get-docker/) — to run the generated stack

Optional, depending on the options you pick:

- [uv](https://docs.astral.sh/uv/) or [Poetry](https://python-poetry.org/) for the generated project's dependencies
- Node.js 20 LTS + npm/pnpm/yarn if you choose the Next.js frontend

## Generate a project

```bash
copier copy --trust gh:CuriousLearner/django-keel your-project-name
```

Answer the prompts and Copier writes your project. See
[Creating Your First Project](first-project.md) for a walk-through of the
prompts and what gets generated.

Copier refuses a template that runs commands unless you pass `--trust`. After
writing the project, [this one](https://github.com/CuriousLearner/django-keel/blob/main/copier.yml)
formats it with ruff and writes the lockfiles that the Docker build installs
from. To run those commands yourself, replace `--trust` with `--skip-tasks`, then
in your project:

```bash
uvx ruff check --fix --exit-zero .
uvx ruff format .
uv lock  # or: poetry lock
npm install --package-lock-only --prefix frontend  # only with the Vite frontend
```

## Update an existing project

Regenerate against a newer template version from inside your project:

```bash
copier update --trust
```
