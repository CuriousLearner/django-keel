# Django Keel Usage Guide

Complete guide to using the django-keel template.

## Table of Contents

- [Quick Start](#quick-start)
- [Template Options](#template-options)
- [Development Workflow](#development-workflow)
- [Testing](#testing)
- [Deployment](#deployment)
- [Updating from Template](#updating-from-template)
- [Common Tasks](#common-tasks)

## Quick Start

### 1. Install Copier

```bash
pipx install copier
```

### 2. Generate Your Project

```bash
copier copy --trust gh:CuriousLearner/django-keel my-awesome-project
```

You'll be asked a series of questions. Here's an example session:

```
🎤 Project name? My Awesome Project
🎤 Python package name (slug)? my_awesome_project
🎤 Project description? An awesome Django application
🎤 Author name? John Doe
🎤 Author email? john@example.com
🎤 Git repository URL (leave empty if not created yet)?
🎤 Project type? custom
🎤 Python version? 3.14
🎤 Django version? 6.0
🎤 Package manager? uv
🎤 Database? postgresql
🎤 Cache backend? redis
🎤 API framework? drf
🎤 Frontend approach? htmx-tailwind
🎤 Frontend asset bundling? vite
🎤 Background task processing? celery
🎤 Include Django Channels for WebSockets? No
🎤 Observability level? standard
🎤 Include Sentry error tracking? Yes
🎤 Deployment targets? kubernetes
🎤 Media file storage? aws-s3
🎤 Security level? standard
🎤 Use SOPS for encrypted secrets? No
🎤 Include Teams/Organizations (multi-tenancy)? No
🎤 Include Stripe payment integration? No
🎤 Authentication backend? allauth
🎤 Include 2FA (TOTP)? No
🎤 Search backend? none
🎤 Enable internationalization? No
🎤 CI/CD provider? github-actions
🎤 Project license? MIT
```

Notes:

- `Frontend asset bundling` only appears when the frontend is `htmx-tailwind` (choices: `vite`, `cdn`).
- `Background task processing` choices: `celery`, `temporal`, `both`, `none`.
- `Stripe integration mode` (`basic` / `advanced`) is asked when Stripe is enabled.
- `Deployment targets` is a multi-select; leave it empty for no deployment configs.

### 3. Start Development

```bash
cd my-awesome-project

# Install dependencies
uv sync --all-extras

# Start services
docker compose up -d

# Run migrations
just migrate

# Create superuser
just createsuperuser

# Start dev server
just dev
```

## Template Options

### API Styles

- **`drf`**: Django REST Framework with OpenAPI docs
- **`graphql-strawberry`**: Strawberry GraphQL (type-safe, modern)
- **`both`**: DRF + GraphQL
- **`none`**: No API (traditional Django views)

### Frontend Options

- **`none`**: API-only backend
- **`htmx-tailwind`**: HTMX + Tailwind CSS + Alpine.js (recommended for Django developers)
- **`nextjs`**: Full Next.js frontend (separate project)

### Observability Levels

- **`minimal`**: Structured JSON logging and health endpoints
- **`standard`**: Adds production request logging with enriched fields
- **`full`**: Adds Prometheus metrics and OpenTelemetry tracing (plus a Grafana dashboard with the Kubernetes target)

Sentry error tracking is a separate option (`use_sentry`), independent of the level.

### Deployment Targets

- **`render`**: Zero-config PaaS deployment with render.yaml
- **`flyio`**: Global edge deployment with fly.toml
- **`aws-ecs-fargate`**: Serverless containers with Terraform
- **`docker`**: Universal containerization
- **`aws-ec2-ansible`**: EC2 deployment via Ansible
- **`kubernetes`**: Full K8s setup with Helm + Kustomize

The question is a multi-select - pick as many targets as you need, or none.

See [Deployment Overview](../deployment/overview.md) for detailed comparison and guides.

### CI/CD Provider

The `ci_provider` option selects which pipeline files are generated:

- **`github-actions`**: `.github/workflows/` (CI, and deploy workflows for selected targets) and `.github/dependabot.yml` (weekly updates with a 7-day cooldown)
- **`gitlab-ci`**: `.gitlab-ci.yml` (lint, type-check, test, and build stages)
- **`both`**: generates both, if you mirror between GitHub and GitLab

Each runs the same lint (`ruff`), type-check (`ty`), and `pytest` steps against your generated project.

## Development Workflow

### Using Just (Task Runner)

All common tasks are available via `just`:

```bash
just --list                # Show all commands
just dev                   # Start dev server
just test                  # Run tests
just test-cov              # Run tests with coverage
just lint                  # Lint code
just format                # Format code
just typecheck             # Type check with ty
just shell                 # Django shell
just makemigrations        # Create migrations
just migrate               # Run migrations
just createsuperuser       # Create admin user
```

### Docker Compose Services

```bash
just up                    # Start all services
just down                  # Stop all services
just logs                  # View logs
```

Services include:
- **PostgreSQL** (port 5432)
- **Redis** (port 6379, if enabled)
- **Mailpit** (SMTP: 1025, Web UI: 8025)

### Celery Tasks

If you enabled Celery:

```bash
just celery-worker         # Start worker
just celery-beat           # Start beat (periodic tasks)
just celery-flower         # Start Flower (monitoring)
```

## Testing

### Run Tests

```bash
# All tests
just test

# With coverage
just test-cov

# Specific test file
uv run pytest tests/test_users.py

# Specific test
uv run pytest tests/test_users.py::TestUserModel::test_create_user

# With verbose output
uv run pytest -v

# Stop on first failure
uv run pytest -x
```

### Code Quality

```bash
# Lint
just lint                  # or: uv run ruff check .

# Format
just format                # or: uv run ruff format .

# Type check
just typecheck             # or: uv run ty check

# Run all checks
just check                 # lint + typecheck + test
```

### Git Hooks

Install the Git hooks with prek to run checks automatically on every commit:

```bash
uv run prek install

# Run manually
uv run prek run --all-files
```

## Deployment

### Kubernetes

1. **Build and push image**:

```bash
docker build -t your-registry/my-project:v1.0.0 .
docker push your-registry/my-project:v1.0.0
```

2. **Deploy with Helm**:

```bash
cd deploy/k8s/helm/my_project

# Install, after creating the Secret and ConfigMap as shown in deploy/k8s/README.md
helm install my-project . -f values.yaml

# Upgrade
helm upgrade my-project . -f values.yaml
```

3. **Deploy with Kustomize**:

```bash
# Development
kubectl apply -k deploy/k8s/kustomize/overlays/dev

# Production
kubectl apply -k deploy/k8s/kustomize/overlays/prod
```

See `deploy/k8s/README.md` for detailed instructions.

### AWS EC2 (Ansible)

1. **Create an inventory** pointing at your EC2 instance (the playbook targets the `webservers` group):

```ini
# inventory/hosts
[webservers]
your-ec2-host.example.com ansible_user=ubuntu
```

2. **Deploy** (setup and deployment are one playbook):

```bash
ansible-playbook -i inventory/hosts playbooks/deploy.yml \
  --extra-vars "git_repo=git@github.com:you/your-project.git"
```

See the [AWS EC2 guide](../deployment/aws-ec2.md) for details.

## Updating from Template

When the django-keel template is updated, you can merge changes:

```bash
# Check for a newer release (Copier 9.13 or later)
copier check-update

# Apply updates
copier update --trust

# Update to specific version
copier update --trust --vcs-ref=v1.2.0
```

Commit your work first, because Copier refuses to update a project with uncommitted changes. It asks the questions again with your current answers filled in, then merges the template's changes into your files. See [Update an existing project](../getting-started/installation.md#update-an-existing-project) for what to do before you commit an update, how to undo one, and how to update a project generated before 0.2.0.

### Handling Conflicts

If there are conflicts:
1. Copier will mark them with conflict markers
2. Resolve manually
3. Test thoroughly
4. Commit

## Common Tasks

### Add a New Django App

```bash
uv run python manage.py startapp my_app apps/my_app

# Register in config/settings/base.py
# Add to INSTALLED_APPS
```

### Add Dependencies

```bash
# Using uv
uv add django-package-name

# Dev dependency
uv add --dev pytest-package-name

# Using Poetry
poetry add django-package-name
poetry add --group dev pytest-package-name
```

### Database Operations

```bash
# Create migration
just makemigrations

# Apply migrations
just migrate

# Show migrations
uv run python manage.py showmigrations

# Rollback migration
uv run python manage.py migrate app_name 0001

# Reset database (CAUTION!)
docker compose down -v  # Destroys data!
docker compose up -d
just migrate
```

### Create API Endpoint (DRF)

1. Create serializer in `apps/api/serializers.py`
2. Create viewset in `apps/api/views.py`
3. Register in router in `apps/api/urls.py`
4. View auto-generated docs at `/api/docs/`

### Background Task (Celery)

```python
# apps/my_app/tasks.py
from celery import shared_task


@shared_task
def my_background_task(arg1, arg2):
    # Do work
    return result


# Call it
from apps.my_app.tasks import my_background_task

my_background_task.delay(arg1, arg2)
```

### Environment Variables

Always add new variables to:
1. `.env.example` (with placeholder)
2. `config/settings/base.py` (read with `env()`)
3. Deployment configs (K8s ConfigMap/Secret, Ansible vars)

### Static Files

```bash
# Collect static
uv run python manage.py collectstatic --noinput
```

### Documentation

```bash
# Serve locally
just docs-serve

# Build
just docs-build
```

## Troubleshooting

### Database Connection Issues

```bash
# Check if PostgreSQL is running
docker compose ps

# View logs
docker compose logs db

# Restart
docker compose restart db
```

### Redis Connection Issues

```bash
# Check Redis
docker compose ps redis
docker compose logs redis

# Test connection
docker compose exec redis redis-cli ping
# Should return: PONG
```

### Import Errors

```bash
# Reinstall dependencies
rm -rf .venv
uv sync --all-extras
```

### Migration Conflicts

```bash
# Show current state
uv run python manage.py showmigrations

# If needed, fake a migration
uv run python manage.py migrate --fake app_name migration_name
```

## Best Practices

1. **Always use `just` commands** for common tasks
2. **Run tests before committing**: `just check`
3. **Keep `.env.example` updated** when adding new variables
4. **Write tests** for new features
5. **Document in `docs/`** for complex features
6. **Tag releases** when deploying
7. **Monitor** your application in production

## Next Steps

- Explore the [API Options](api-options.md) in detail
- Learn about [Background Tasks](background-tasks.md)
- Review [Deployment Options](../deployment/overview.md)
- Check out [Authentication](authentication.md) setup

---

**Questions?** Open an issue or check the [Discussions](https://github.com/CuriousLearner/django-keel/discussions)
