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
