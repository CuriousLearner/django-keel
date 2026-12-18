# Changelog

All notable changes to django-keel are documented in this file, and the project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). Entries after
0.1.0 are written by [release-please](https://github.com/googleapis/release-please)
from the Conventional Commit titles of merged pull requests.

## [0.2.0](https://github.com/CuriousLearner/django-keel/compare/v0.1.0...v0.2.0) (2026-12-18)


### Features

* **template:** add Django 6.1 and Python 3.15 choices ([#156](https://github.com/CuriousLearner/django-keel/issues/156)) ([4471b7e](https://github.com/CuriousLearner/django-keel/commit/4471b7ea04226e33fce6849b1cbc9cca465032cb))
* **template:** make Django classes subscriptable at runtime ([#153](https://github.com/CuriousLearner/django-keel/issues/153)) ([3fef98f](https://github.com/CuriousLearner/django-keel/commit/3fef98f7f5e2a6835e9ae1749b3057a37470cf87))
* **template:** move generated projects to PostgreSQL 18 ([#154](https://github.com/CuriousLearner/django-keel/issues/154)) ([c609cc6](https://github.com/CuriousLearner/django-keel/commit/c609cc6db11f9a1ad6a02f897ee5016e75bce1de))


### Bug Fixes

* **template:** make the generated 2FA test suite pass ([#160](https://github.com/CuriousLearner/django-keel/issues/160)) ([6dcd8d8](https://github.com/CuriousLearner/django-keel/commit/6dcd8d846674050e6cb473a07b2e4d82fdb09d63))
* **template:** record the template source and every answer for copier update ([#161](https://github.com/CuriousLearner/django-keel/issues/161)) ([4b61f4f](https://github.com/CuriousLearner/django-keel/commit/4b61f4f8bd085bd824c64bb2b01f1c2551041064))
* **template:** run the htmx-tailwind frontend under the strict CSP ([#157](https://github.com/CuriousLearner/django-keel/issues/157)) ([ff3d277](https://github.com/CuriousLearner/django-keel/commit/ff3d2774085d186fc1c090eac787232b2135bcaf))
* **template:** soft-delete teams submitted through the delete form ([#159](https://github.com/CuriousLearner/django-keel/issues/159)) ([8114e5f](https://github.com/CuriousLearner/django-keel/commit/8114e5f65257f57deea337cecb0b7ed67e02255a))


### Documentation

* **template:** fix the generated local setup steps ([#162](https://github.com/CuriousLearner/django-keel/issues/162)) ([19f61da](https://github.com/CuriousLearner/django-keel/commit/19f61da6b5bc28a561c53826cdc5c1c57dc629fd))


### Build System

* replace mypy with ty for type checking ([#155](https://github.com/CuriousLearner/django-keel/issues/155)) ([bdebf5d](https://github.com/CuriousLearner/django-keel/commit/bdebf5dde7487f11abd9da5309e2e4e9df7dd868))
* replace pre-commit with prek ([#152](https://github.com/CuriousLearner/django-keel/issues/152)) ([5fce679](https://github.com/CuriousLearner/django-keel/commit/5fce6792e4bb3c52c40ba66284ef0ee307d1df04))


### Continuous Integration

* build and boot the generated production image ([#164](https://github.com/CuriousLearner/django-keel/issues/164)) ([3a7f9b1](https://github.com/CuriousLearner/django-keel/commit/3a7f9b1a4abf4524c9ed779f2a2065eef6148b8d))
* pin actions to commit SHAs and add a 7-day dependency cooldown ([#158](https://github.com/CuriousLearner/django-keel/issues/158)) ([036b581](https://github.com/CuriousLearner/django-keel/commit/036b58180301605ffdb672e932988f040f10c63f))
* tag releases from conventional commits with release-please ([#163](https://github.com/CuriousLearner/django-keel/issues/163)) ([a42bb8b](https://github.com/CuriousLearner/django-keel/commit/a42bb8b58a5772d4ee1880c082ba04ede5868c84))

## [0.1.0]

### Added

#### Core Features
- Copier-based Django project template with flexible configuration options
- Django 5.2/6.0 with Python 3.12/3.13/3.14 support
- Multiple package managers: uv, Poetry
- Split settings structure: base, dev, test, prod
- 12-Factor App compliance with environment-based configuration

#### API & Frontend Options
- API frameworks: Django REST Framework, Strawberry GraphQL, both, or none
- Frontend: HTMX + Tailwind CSS, Next.js, or headless
- Frontend bundling for HTMX+Tailwind: Vite (production-ready) or CDN (prototyping only)
- Authentication: django-allauth, JWT, or both

#### Background Task Processing
- **Celery**: Traditional async tasks with Redis broker and Celery Beat
- **Temporal**: Durable workflow orchestration for complex multi-step processes
- **Both**: Use Celery and Temporal together for different use cases
- **None**: Skip background task setup entirely

#### Deployment Platforms
- **Kubernetes**: Enterprise-scale with Helm charts and Kustomize overlays
- **AWS ECS Fargate**: Serverless containers with Terraform
- **Fly.io**: Global edge deployment with automatic SSL
- **Render**: One-click PaaS deployment from GitHub
- **AWS EC2**: Full control VMs with Ansible provisioning
- **Docker**: Universal container deployment with docker-compose

#### Optional Features
- Django Channels for WebSockets
- Stripe payment integration with billing app
- Two-factor authentication with django-otp
- Internationalization with django-parler
- Search: PostgreSQL Full-Text or OpenSearch
- Storage: Local (Whitenoise), AWS S3, GCS, or Azure

#### Observability
- Three levels: minimal, standard, full
- Structured JSON logging
- Sentry error tracking
- OpenTelemetry instrumentation
- Prometheus metrics
- Health check endpoints with django-alive

#### Security
- SOPS config scaffold for encrypted secrets management
- Security profiles: standard or strict
- Content Security Policy with django-csp (security_profile=strict)

#### Development Tools
- Ruff for linting and formatting
- mypy for type checking
- pre-commit hooks
- pytest test suite
- Justfile with common developer and infrastructure tasks
- Infrastructure validation commands

#### CI/CD
- GitHub Actions workflow template
- GitLab CI workflow template
- Python + Django version matrix testing to verify all supported combinations

#### Version Support
- Django 5.2 and 6.0 support
- Python 3.12, 3.13, and 3.14 support

#### Documentation
- ReadTheDocs integration with MkDocs Material theme
- Getting started guides
- Feature comparison tables
- Deployment guides for all platforms
- Background tasks decision guide
- Contributing guidelines

### Changed
- Background tasks configuration: `background_tasks` parameter with options: "celery", "temporal", "both", or "none"
- `copier.yml` UX enhancements:
  - Choice fields now display user-friendly labels instead of raw values
  - `project_name` and `project_description` use placeholders with non-empty validators
  - `deployment_targets` converted to multiselect field

### Fixed
- Docker development on Linux: Use host user's UID/GID in docker-compose to prevent permission errors with volume mounts
- Clarified development workflow documentation to distinguish Docker vs local development approaches
