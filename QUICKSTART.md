# Quick Start - Test Django Keel Template

This guide shows how to quickly test the django-keel template.

## Prerequisites

```bash
# Install Copier
pipx install copier

# Or with pip
pip install copier
```

## Test the Template Locally

### 1. Generate a Test Project

From the django-keel directory:

```bash
# Generate a project with default options
# (some questions have no default, so pass them via --data; this is the same
# form the template's CI uses in .github/workflows/ci.yml)
# --vcs-ref=HEAD renders your working copy; without it copier uses the latest release tag
copier copy --vcs-ref=HEAD . ../test-project \
  --data project_name="Test Project" \
  --data project_description="A test project" \
  --data author_name="Your Name" \
  --data author_email="you@example.com" \
  --defaults \
  --trust

# Or with specific options
copier copy --vcs-ref=HEAD . ../my-api-project \
  --data project_name="My API Project" \
  --data project_description="An API-only project" \
  --data author_name="Your Name" \
  --data author_email="you@example.com" \
  --data api_style=drf \
  --data frontend=none \
  --data background_tasks=none \
  --data deployment_targets='["kubernetes"]' \
  --defaults \
  --trust
```

### 2. Quick Test (Minimal Config)

```bash
# Go to generated project
cd ../test-project

# Install uv if not already installed
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv sync --all-extras

# Start services
docker compose up -d

# Wait for services to be ready (about 10 seconds)
sleep 10

# Create and run migrations
uv run python manage.py makemigrations
uv run python manage.py migrate

# Create superuser (non-interactive for testing; the password must be
# provided via DJANGO_SUPERUSER_PASSWORD for a usable login)
DJANGO_SUPERUSER_PASSWORD=admin123 uv run python manage.py createsuperuser \
  --email admin@example.com \
  --noinput || true

# Run tests
uv run pytest

# Check code quality
uv run ruff check .
uv run ty check

# Start development server
uv run python manage.py runserver
```

Visit:
- http://localhost:8000 - Application
- http://localhost:8000/admin/ - Admin (login: admin@example.com / admin123)
- http://localhost:8000/api/docs/ - API Docs
- http://localhost:8025 - Mailpit (email testing)

### 3. Test with Justfile

```bash
# List all available commands
just --list

# Run common tasks
just test
just lint
just format
just typecheck

# Or run full check
just check
```

### 4. Test Docker Build

```bash
# Build production image
docker build -t test-project:latest .

# Run it
docker run -p 8000:8000 \
  -e DATABASE_URL=sqlite:///db.sqlite3 \
  -e DJANGO_SECRET_KEY=test-secret-key-change-in-production \
  -e DEBUG=False \
  test-project:latest
```

### 5. Test Template Update

```bash
# From the django-keel directory: generate a project from the latest release
copier copy --trust "$PWD" ../update-test
cd ../update-test
git init && git add -A && git commit -m "Initial commit"

# Update it to your working copy
copier update --trust --vcs-ref=HEAD
```

## Test Different Configurations

### API-Only Project

```bash
copier copy --trust --vcs-ref=HEAD ../django-keel ../api-only \
  --data api_style=drf \
  --data frontend=none \
  --data background_tasks=none

cd ../api-only
uv sync --all-extras
just test
```

### Full-Stack with HTMX

```bash
copier copy --trust --vcs-ref=HEAD ../django-keel ../fullstack-htmx \
  --data api_style=both \
  --data frontend=htmx-tailwind \
  --data background_tasks=celery \
  --data observability_level=full

cd ../fullstack-htmx
uv sync --all-extras
docker compose up -d
just makemigrations
just migrate
just dev
```

### SaaS with All Features

```bash
copier copy --trust --vcs-ref=HEAD ../django-keel ../saas-project \
  --data api_style=both \
  --data frontend=nextjs \
  --data background_tasks=celery \
  --data use_stripe=true \
  --data use_search=postgres-fts \
  --data observability_level=full \
  --data security_profile=strict \
  --data deployment_targets='["kubernetes","aws-ec2-ansible"]'

cd ../saas-project
uv sync --all-extras
docker compose up -d
just makemigrations
just migrate
just test
```

## Verify Template Quality

### 1. Check Generated Files

```bash
cd ../test-project

# Count Python files
find . -name "*.py" | wc -l

# Check structure
tree -L 3 -I '__pycache__|*.pyc|.venv'

# Verify no Jinja syntax errors
grep -r "{{" . --include="*.py" --include="*.md"  # Should be empty
```

### 2. Run All Quality Checks

```bash
# Linting
uv run ruff check .

# Formatting check
uv run ruff format --check .

# Type checking
uv run ty check

# Tests
uv run pytest -v

# Coverage
uv run pytest --cov --cov-report=term
```

### 3. Test CI/CD

```bash
# Simulate CI pipeline
docker compose up -d
uv run ruff check .
uv run ty check
uv run pytest --cov
docker build -t test:latest .

# If you have act (GitHub Actions locally)
act -j test
```

### 4. Test Deployment Configs

```bash
# Kubernetes (if you have kubectl and kind)
# Validate manifests
kubectl apply --dry-run=client -f deploy/k8s/kustomize/base/

# Lint the Helm chart
helm lint deploy/k8s/helm/test_project/

# Ansible (syntax check)
ansible-playbook deploy/ansible/playbooks/deploy.yml --syntax-check
```

## Common Issues

### Database Connection

If migrations fail:

```bash
# Check if PostgreSQL is running
docker compose ps

# View logs
docker compose logs db

# Restart
docker compose down && docker compose up -d
sleep 10
just migrate
```

### Import Errors

If you get import errors:

```bash
# Reinstall
rm -rf .venv
uv sync --all-extras
```

### Port Already in Use

If port 8000 is taken:

```bash
# Run on different port
uv run python manage.py runserver 8001
```

## Benchmark Template Generation

```bash
# Time template generation
time copier copy --vcs-ref=HEAD . ../benchmark-test \
  --data project_name="Benchmark Test" \
  --data project_description="A benchmark project" \
  --data author_name="Your Name" \
  --data author_email="you@example.com" \
  --defaults \
  --trust

# Typical times:
# - Template generation: 2-5 seconds
# - uv sync: 10-30 seconds
# - docker compose up: 10-20 seconds
# - Migrations: 1-2 seconds
# - Tests: 5-10 seconds

# Total: ~1-2 minutes from zero to working project
```

## Cleanup

```bash
# Remove test projects
cd ..
rm -rf test-project update-test api-only fullstack-htmx saas-project benchmark-test
```

## Next Steps

After testing locally:

1. **Publish to GitHub**:
```bash
cd django-keel
git init
git add .
git commit -m "Initial commit"
gh repo create CuriousLearner/django-keel --public
git push origin main
```

2. **Release**: merge the release PR that release-please keeps open on `main`. Merging it tags the version (`vX.Y.Z`) that `copier copy` checks out by default.

3. **Use from GitHub**:
```bash
copier copy --trust gh:CuriousLearner/django-keel my-new-project
```

4. **Share with Community**:
- Post on Django forum
- Share on Twitter/X
- Submit to awesome-django lists
- Write blog post

---

## Testing Checklist

- [ ] Template generates without errors
- [ ] All tests pass
- [ ] Linting passes
- [ ] Type checking passes
- [ ] Docker Compose works
- [ ] Docker build succeeds
- [ ] Development server starts
- [ ] Admin panel accessible
- [ ] API docs load
- [ ] Database migrations work
- [ ] Celery tasks work (if enabled)
- [ ] GraphQL endpoint works (if enabled)
- [ ] HTMX pages render (if enabled)
- [ ] Template update works
- [ ] Documentation builds
- [ ] CI/CD validates (if pushed to GitHub)

---

**Ready to use django-keel!** 🚢
