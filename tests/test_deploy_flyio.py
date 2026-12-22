"""Fly.io deploy config: fly.toml, deploy/flyio/deploy.sh and the GitHub Actions deploy workflow."""

import tomllib

import pytest
import yaml


FLY = {"deployment_targets": ["flyio"], "background_tasks": "celery"}


def _workflow(project):
    return yaml.safe_load((project / ".github/workflows/deploy-flyio.yml").read_text())


def _has_token(env):
    return "FLY_API_TOKEN" in (env or {})


def test_flyio_deploy_token_stays_out_of_pull_request_code(generate):
    """Only deploy jobs and the preview's flyctl steps get the token; the test job runs PR code."""
    workflow = _workflow(generate(**FLY))
    jobs = workflow["jobs"]
    assert not _has_token(workflow.get("env"))
    assert not _has_token(jobs["test"].get("env"))
    assert not any(_has_token(step.get("env")) for step in jobs["test"]["steps"])
    assert not _has_token(jobs["preview"].get("env"))
    for step in jobs["preview"]["steps"]:
        if _has_token(step.get("env")):
            assert "flyctl" in step["run"], step["name"]


def test_flyio_closing_a_pull_request_cleans_up_its_preview(generate):
    """Cleanup needs the closed event, and Fly Postgres clusters are apps to destroy."""
    workflow = _workflow(generate(**FLY))
    jobs = workflow["jobs"]
    pull_request = workflow[True]["pull_request"]  # PyYAML reads the "on" key as YAML 1.1 true
    assert "closed" in pull_request["types"]
    for name in ("test", "preview"):
        assert "github.event.action != 'closed'" in jobs[name]["if"]
    cleanup = "\n".join(step.get("run", "") for step in jobs["cleanup-preview"]["steps"])
    assert "flyctl apps destroy $APP_NAME-db" in cleanup


def test_flyio_preview_secrets_match_settings(generate):
    """Settings read DJANGO_ALLOWED_HOSTS, and the secret key must not be derivable from the PR."""
    steps = _workflow(generate(**FLY))["jobs"]["preview"]["steps"]
    setup = next(s for s in steps if s.get("name") == "Create or update preview app")
    assert "DJANGO_ALLOWED_HOSTS=" in setup["run"]
    assert " ALLOWED_HOSTS=" not in setup["run"]
    secret_line = next(line for line in setup["run"].splitlines() if "DJANGO_SECRET_KEY=" in line)
    assert "github." not in secret_line


def test_flyio_deploy_script_deploys_the_app_it_was_given(generate):
    """Without --app, fly deploy uses fly.toml's app, so --app x-staging deployed to production."""
    script = (generate(**FLY) / "deploy/flyio/deploy.sh").read_text()
    deploys = [line for line in script.splitlines() if line.strip().startswith("fly deploy")]
    assert deploys
    assert all('--app "$APP_NAME"' in line for line in deploys)


def test_flyio_celery_worker_runs_with_a_broker(generate):
    """fly.toml runs a worker process group, and deploy.sh gives it CELERY_BROKER_URL."""
    project = generate(**FLY)
    fly_toml = tomllib.loads((project / "fly.toml").read_text())
    processes = fly_toml["processes"]
    assert processes["app"] == ""  # the image's CMD, the web server
    assert processes["worker"].startswith("celery -A config worker")
    assert fly_toml["http_service"]["processes"] == ["app"]
    assert 'CELERY_BROKER_URL="$REDIS_URL"' in (project / "deploy/flyio/deploy.sh").read_text()


def _fly_files(project):
    flyio = project / "deploy/flyio"
    return {
        "deploy.sh": (flyio / "deploy.sh").read_text(),
        "setup_env.sh": (flyio / "setup_env.sh").read_text(),
        "README.md": (flyio / "README.md").read_text(),
        "deploy-flyio.yml": (project / ".github/workflows/deploy-flyio.yml").read_text(),
    }


def test_flyio_scripts_find_an_existing_app_by_exact_name(generate):
    """`apps list` rows start with a space, and `^app` also matches `app-staging`."""
    files = _fly_files(generate(**FLY))
    for name in ("deploy.sh", "setup_env.sh"):
        assert "apps list" not in files[name], name
        assert 'fly status --app "$APP_NAME" > /dev/null 2>&1' in files[name], name


def test_flyio_commands_exist_in_current_flyctl(generate):
    """flyctl has no `autoscale`, and `scale count` needs --yes without a terminal."""
    files = _fly_files(generate(**FLY))
    for name, text in files.items():
        assert "autoscale" not in text, name
        if name == "README.md":
            continue  # its examples are run by hand, in a terminal
        for line in text.splitlines():
            if line.lstrip().startswith(("fly scale count", "flyctl scale count")):
                assert "--yes" in line, f"{name}: {line}"


def test_flyio_production_job_rolls_back_to_the_previous_release(generate):
    """Backups need `postgres backup enable` first; `--image-label` names a new build."""
    steps = _workflow(generate(**FLY))["jobs"]["deploy-production"]["steps"]
    runs = "\n".join(step.get("run", "") for step in steps)
    assert "postgres backup" not in runs
    assert "--image-label" not in runs
    previous = next(s for s in steps if "flyctl releases" in s.get("run", ""))
    rollback = next(s for s in steps if s.get("name") == "Rollback on failure")
    deploy = next(s for s in steps if s.get("name") == "Deploy to Production")
    assert steps.index(previous) < steps.index(deploy)
    assert f"steps.{previous['id']}.outputs.image" in rollback["if"]
    assert "--image" in rollback["run"]


@pytest.mark.parametrize(
    ("options", "redis", "broker"),
    [
        ({"background_tasks": "celery"}, True, True),
        ({"cache": "redis", "background_tasks": "none"}, True, False),
        ({"cache": "none", "background_tasks": "none"}, False, False),
    ],
)
def test_flyio_preview_gets_redis_when_the_app_uses_it(generate, options, redis, broker):
    """With Redis or Celery a preview needs REDIS_URL, and closing the PR destroys that Redis."""
    jobs = _workflow(generate(deployment_targets=["flyio"], **options))["jobs"]
    preview = jobs["preview"]["steps"]
    setup = next(s for s in preview if s.get("name") == "Create or update preview app")
    cleanup = "\n".join(step.get("run", "") for step in jobs["cleanup-preview"]["steps"])
    assert ("flyctl redis create" in setup["run"]) is redis
    assert ('REDIS_URL="$REDIS_URL"' in setup["run"]) is redis
    assert ('CELERY_BROKER_URL="$REDIS_URL"' in setup["run"]) is broker
    assert ('flyctl redis destroy "$APP_NAME-redis" --yes' in cleanup) is redis


@pytest.mark.parametrize(
    "answers,expected",
    [
        # allauth reads the header, so it never needs the count
        (
            {"auth_backend": "allauth", "api_style": "graphql-strawberry"},
            {"TRUSTED_CLIENT_IP_HEADER": "Fly-Client-IP"},
        ),
        ({"auth_backend": "jwt", "api_style": "drf"}, {"TRUSTED_PROXY_COUNT": "2"}),
    ],
)
def test_flyio_rate_limits_see_the_client_address(generate, answers, expected):
    """Fly-Client-IP is the client; the last X-Forwarded-For entry is an IP assigned to the app."""
    env = tomllib.loads((generate(**FLY, **answers) / "fly.toml").read_text())["env"]
    assert {k: v for k, v in env.items() if k.startswith("TRUSTED_")} == expected
