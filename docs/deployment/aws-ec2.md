# AWS EC2 Deployment

Deploy Django Keel projects to AWS EC2 with Ansible.

## What's Generated

```
deploy/ansible/
├── playbooks/
│   └── deploy.yml                     # Server setup + app deployment
├── templates/
│   ├── Caddyfile.j2                   # Caddy reverse proxy config
│   ├── <project_slug>.service.j2      # systemd unit for the app
│   ├── <project_slug>-celery-worker.service.j2  # Celery worker (with Celery)
│   └── <project_slug>-celery-beat.service.j2    # Celery beat (with Celery)
└── README.md
```

## Prerequisites

- AWS account with EC2 access
- An Ubuntu EC2 instance reachable over SSH as a user with sudo. The playbook installs `python<version>` (and Node.js for the Vite frontend) from apt, so use a release that packages them: Ubuntu 26.04 LTS has Python 3.14 and Node.js 22.
- A PostgreSQL database, and Redis if the project uses it (for example RDS and ElastiCache)
- Ansible installed locally
- SSH key pair configured

## Setup

### 1. Create an Inventory

Point Ansible at your instance with a `webservers` group (the playbook targets `hosts: webservers`):

```ini
# inventory/hosts
[webservers]
your-ec2-host.example.com ansible_user=ubuntu
```

### 2. Deploy

The single `deploy.yml` playbook provisions and deploys in one run: it installs system packages (Python, PostgreSQL client, Caddy, git), creates the app user, clones your repository, installs dependencies from the lockfile (stopping if it is out of date), builds the Vite bundle when the project has one, writes the app's settings to `/etc/<project_slug>.env` for systemd, runs migrations and `collectstatic`, and configures Caddy and the systemd services: the app, plus a Celery worker and beat (on the `django_celery_beat` database scheduler) when the project uses Celery.

Keep the deploy variables in a file outside git, since they hold secrets:

```yaml
# deploy-vars.yml
git_repo: https://github.com/you/your-project.git
domain_name: app.example.com
django_secret_key: "<long random string>"
database_url: postgres://user:password@db-host:5432/your_project
redis_url: redis://redis-host:6379/0          # projects with the Redis cache
celery_broker_url: redis://redis-host:6379/1  # projects with Celery
```

```bash
ansible-playbook -i inventory/hosts playbooks/deploy.yml --extra-vars @deploy-vars.yml
```

Use `--extra-vars "git_branch=..."` to deploy a branch other than `main`. The app user clones `git_repo` itself, so use an HTTPS URL or give that user a deploy key.

## Features

- **Caddy** with automatic HTTPS
- **systemd** for service management (restart on deploy via handlers)
- Repository-based deploys - re-run the playbook to update

## Updating

```bash
# Deploy the latest code from your branch
ansible-playbook -i inventory/hosts playbooks/deploy.yml \
  --extra-vars @deploy-vars.yml --extra-vars git_branch=main
```

## Rollback

There is no automated rollback playbook. To roll back, re-run `deploy.yml` with `git_branch` (or a tag) pointing at the last known-good revision.
