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
from. These commands need uv, plus Poetry or npm if your project uses them. If
one is missing, Copier carries on without that lockfile.

To run the commands yourself, replace `--trust` with `--skip-tasks`, then in your
project:

```bash
uvx ruff check --fix --exit-zero .
uvx ruff format .

# With Poetry: poetry lock
uv lock

# Only with the Vite frontend
npm install --package-lock-only --prefix frontend
```

## Update an existing project

Commit your work first, because Copier refuses to update a project with
uncommitted changes. Then, inside your project:

```bash
copier update --trust
```

Copier asks the questions again with your current answers filled in, then merges
the template's changes into your files. Where both changed the same lines, it
leaves Git conflict markers for you to resolve. An update needs `--trust` even if
you generated the project with `--skip-tasks`, and it runs the ruff commands
above on all your code.

Copier doesn't refresh the lockfiles, and the Docker build stops if they no
longer match. Run the lock commands above again before you commit the update.

To undo an update that you haven't committed, run this. It drops every
uncommitted change, including new files:

```bash
git reset --hard && git clean -fd
```

### Projects generated before 0.2.0

These projects saved a temporary folder as the template's address, so an update
stops with `Updating is only supported in git-tracked templates.` Set these two
lines in `.copier-answers.yml`, and commit the change:

```yaml
_src_path: gh:CuriousLearner/django-keel
git_repository_url: "" # or your repository's address
```

Then update as above, and check every answer that Copier offers, because these
projects didn't save all of them.
