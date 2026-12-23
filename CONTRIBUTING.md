# Contributing to Django Keel

Thank you for your interest in contributing to Django Keel!

## Development Setup

### Prerequisites

- Python 3.12+
- [Copier](https://copier.readthedocs.io/)
- Git

### Setup

```bash
# Clone the repository
git clone https://github.com/CuriousLearner/django-keel.git
cd django-keel

# Install development dependencies
pip install -e ".[dev]"

# Install the Git hooks (prek is included in the dev dependencies)
prek install
```

## Code Quality Standards

We maintain high code quality with automated tools:

### Linting and Formatting

```bash
# Check code with ruff
ruff check .

# Auto-fix linting issues
ruff check . --fix

# Format code
ruff format .
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov

# Run specific test
pytest tests/test_generation.py::test_basic_project_generates
```

All tests must pass before merging. Use `pytest --collect-only -q` to see the current test count.

## Making Changes

### Workflow

1. **Create a feature branch:**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes** in the `template/` directory

3. **Test your changes:**
   ```bash
   # Run the test suite
   pytest

   # Generate a test project manually
   copier copy --trust --vcs-ref=HEAD . /tmp/test-project
   cd /tmp/test-project
   cat .env.example > .env
   docker compose up -d
   just test
   ```

4. **Lint and format:**
   ```bash
   ruff check . --fix
   ruff format .
   ```

5. **Commit using conventional commits:**
   ```bash
   git commit -m "feat: add awesome feature"
   ```

6. **Push and create a pull request**

### Commit Message Format

We use [Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` - New features
- `fix:` - Bug fixes
- `docs:` - Documentation changes
- `test:` - Test additions or changes
- `refactor:` - Code refactoring
- `chore:` - Maintenance tasks

Examples:
```bash
git commit -m "feat: add GitLab CI support"
git commit -m "fix: resolve YAML indentation in docker-compose"
git commit -m "docs: update installation guide"
```

### Releases

Releases are automated with [release-please](https://github.com/googleapis/release-please). Pull requests are squash-merged, so the PR title becomes the commit message that decides the next version: `feat:` bumps the minor version, a breaking change (`feat!:`) also the minor version until 1.0, and every other type the patch version. Most changes here alter generated projects, so every type except `test:` and `style:` goes into the next release. On every push to `main`, release-please updates an open release PR with the next version and the CHANGELOG entries. Merging that PR tags the release (`vX.Y.Z`), which `copier copy` and `copier update` check out by default, and publishes a GitHub release with a generated demo project attached.

Because copier checks out the latest release tag by default, pass `--vcs-ref=HEAD` when generating from a local checkout to test your working copy, as the commands in this guide and CI do.

### README Demo

To update the demo, run `asciinema rec --overwrite assets/demo.cast`, run both `copier copy --trust gh:CuriousLearner/django-keel` commands (prompted, then `--data ... --defaults`) against the latest release, and `ls` the generated project before you exit.
Then render it with `agg assets/demo.cast assets/demo.gif`.

### Dependencies and GitHub Actions

- Pin every `uses:` in `.github/workflows/` and `template/.github/workflows/` to a full commit SHA with a `# vX.Y.Z` comment naming the release (`gh api repos/<owner>/<repo>/git/ref/tags/<tag>`; dereference annotated tags with `git/tags/<sha>`). Dependabot keeps this repository's pins current; update the template's pins by hand.
- Dependabot waits 7 days (`cooldown`) before proposing a new release.
- Generated projects enforce the same 7-day window (`exclude-newer` for uv, `min-release-age` in `frontend/.npmrc`), so raise a version floor in `template/` or `copier.yml` (`ruff_version`) only to a release at least 7 days old. A newer floor makes freshly generated projects, and CI, fail to resolve dependencies.

## Project Structure

```
django-keel/
├── tests/              # Test suite
│   ├── test_django_integration.py
│   ├── test_features.py
│   └── test_generation.py
├── template/           # Copier template files
├── CHANGELOG.md        # Version history
├── pyproject.toml      # Dependencies, tool config (ruff, pytest)
└── copier.yml         # Template configuration
```

## Testing Guidelines

### Writing Tests

- All tests must be function-based (not class-based)
- Use descriptive test names: `test_<what>_<condition>`
- Add docstrings to explain what the test verifies
- Use fixtures from `conftest.py`

Example:
```python
def test_postgresql_database_configured(generate):
    """Test PostgreSQL database configuration."""
    project = generate(database="postgresql")

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "DATABASES" in content
    assert 'env.db("DATABASE_URL")' in content
```

### Testing Generated Projects

To test generated projects manually:

```bash
# Basic project
copier copy --trust --vcs-ref=HEAD . /tmp/test-basic

# With specific features
copier copy --trust --vcs-ref=HEAD . /tmp/test-full \
  --data api_style=both \
  --data background_tasks=celery \
  --data deployment_targets='["kubernetes"]'

# Test the generated project
cd /tmp/test-full
cat .env.example > .env
docker compose up -d
# Verify files, run tests, etc.
```

## Pull Request Process

### Before Submitting

- ✅ All tests pass (`pytest`)
- ✅ Code is linted (`ruff check .`)
- ✅ Code is formatted (`ruff format .`)
- ✅ Documentation is updated if needed
- ✅ Commit messages follow conventional commits

### PR Description

Include:
- What changes were made
- Why the changes were needed
- How to test the changes
- Any breaking changes

### Review Process

1. Maintainers review your PR
2. Address feedback if any
3. Once approved, maintainer merges
4. Your contribution is included in next release!

## Code Style Guidelines

- **Line length:** 100 characters
- **Imports:** Sorted with isort (handled by ruff)
- **Type hints:** Use where appropriate
- **Docstrings:** Required for all functions
- **Django conventions:** Follow Django coding style

## Questions or Need Help?

- 📝 Open an issue for bugs or feature requests
- 💬 Start a discussion for questions
- 📚 Check existing issues and discussions first

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
