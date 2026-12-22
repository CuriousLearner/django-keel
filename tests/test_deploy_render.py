"""Render deploys the repository as committed: render.yaml and the scripts it runs must work as
generated."""

import os
import re

import pytest
import yaml


RENDER = {"deployment_targets": ["render"]}
# Every option that adds env vars, services or build steps to the Blueprint.
RENDER_ALL = {
    **RENDER,
    "use_channels": True,
    "background_tasks": "celery",
    "frontend": "htmx-tailwind",
    "frontend_bundling": "vite",
    "media_storage": "aws-s3",
    "use_stripe": True,
    "stripe_mode": "advanced",
    "use_sentry": True,
}


def _services(project):
    return yaml.safe_load((project / "render.yaml").read_text())["services"]


def _web(project):
    return next(service for service in _services(project) if service["type"] == "web")


def _env_vars(service):
    return {var["key"]: var for var in service["envVars"]}


def test_render_scripts_are_executable(generate):
    """Render runs the build and pre-deploy commands as ./script, which needs the executable bit."""
    project = generate(**RENDER)
    for script in ("deploy/render/build.sh", "release.sh"):
        assert os.access(project / script, os.X_OK), script


def test_render_env_values_are_valid(generate):
    """Render rejects YAML booleans as values, and PYTHON_VERSION without a patch version."""
    project = generate(**RENDER_ALL)
    for service in _services(project):
        for var in service.get("envVars", []):
            assert not isinstance(var.get("value"), bool), var["key"]
            if var["key"] == "PYTHON_VERSION":
                assert re.fullmatch(r"\d+\.\d+\.\d+", str(var["value"])), var


def test_render_python_version_file_pins_the_project_python(generate):
    """Render reads .python-version, which accepts a minor version."""
    project = generate(python_version="3.13", **RENDER)
    assert (project / ".python-version").read_text().strip() == "3.13"


def test_render_key_value_services_set_ip_allow_list(generate):
    """Render requires ipAllowList on Key Value (Redis) instances."""
    project = generate(background_tasks="celery", **RENDER)
    key_value = [s for s in _services(project) if s["type"] in ("redis", "keyvalue")]
    assert key_value
    for service in key_value:
        assert "ipAllowList" in service


def test_render_build_installs_from_files_the_project_ships(generate):
    """The Poetry build installs from the lockfile, not a requirements.txt the project lacks."""
    project = generate(dependency_manager="poetry", **RENDER)
    build = (project / "deploy/render/build.sh").read_text()
    assert "requirements.txt" not in build or (project / "requirements.txt").exists()


def test_render_migrations_run_once_per_deploy(generate):
    """Migrations run in the web service's pre-deploy command, not in every service's build."""
    project = generate(background_tasks="celery", **RENDER)
    assert "migrate" not in (project / "deploy/render/build.sh").read_text()
    assert _web(project)["preDeployCommand"] == "./release.sh"
    assert "manage.py migrate" in (project / "release.sh").read_text()


def test_render_collects_static_files_only_in_the_build(generate):
    """Render discards the pre-deploy command's file changes, so the build's collectstatic output
    is what the service serves and a second run there only adds time."""
    project = generate(**RENDER)
    assert "collectstatic" in (project / "deploy/render/build.sh").read_text()
    assert "collectstatic" not in (project / "release.sh").read_text()


@pytest.mark.parametrize("use_channels", [True, False])
def test_render_web_serves_the_configured_application(generate, use_channels):
    """Channels projects need an ASGI server; gunicorn would serve only the WSGI app."""
    project = generate(use_channels=use_channels, **RENDER)
    start = _web(project)["startCommand"]
    if use_channels:
        assert start.startswith("daphne ") and "config.asgi:application" in start
    else:
        assert start.startswith("gunicorn config.wsgi:application")


def test_render_build_bundles_vite_assets_before_collectstatic(generate):
    """static/dist is gitignored, so pages using vite_asset fail unless the build creates it."""
    project = generate(frontend="htmx-tailwind", frontend_bundling="vite", **RENDER)
    build = (project / "deploy/render/build.sh").read_text()
    assert build.index("npm run build") < build.index("collectstatic")


def test_render_database_is_not_on_the_free_plan(generate):
    """Render deletes free Postgres databases, with their data, 30 days after creation plus a
    grace period, and never backs them up."""
    project = generate(**RENDER)
    databases = yaml.safe_load((project / "render.yaml").read_text())["databases"]
    assert [db["plan"] for db in databases] == ["0.1c-256mb"]


@pytest.mark.parametrize(
    "stripe_mode,secret", [("basic", "STRIPE_WEBHOOK_SECRET"), ("advanced", None)]
)
def test_render_asks_only_for_the_webhook_secret_settings_read(generate, stripe_mode, secret):
    """Basic mode reads STRIPE_WEBHOOK_SECRET; dj-stripe keeps each endpoint's secret in the
    database, so advanced mode reads none."""
    project = generate(use_stripe=True, stripe_mode=stripe_mode, **RENDER)
    env = _env_vars(_web(project))
    readme = (project / "deploy/render/README.md").read_text()
    assert "DJSTRIPE_WEBHOOK_SECRET" not in env
    assert "DJSTRIPE_WEBHOOK_SECRET" not in readme
    if secret:
        assert secret in env
        assert f"{secret}=" in readme


def test_render_workers_share_web_configuration(generate):
    """Workers sign with the web's secret key and get every setting except web-only ones."""
    project = generate(**RENDER_ALL)
    web = _web(project)
    workers = [s for s in _services(project) if s["type"] == "worker"]
    assert workers
    for worker in workers:
        env = _env_vars(worker)
        assert env["DJANGO_SECRET_KEY"]["fromService"] == {
            "name": web["name"],
            "type": "web",
            "envVarKey": "DJANGO_SECRET_KEY",
        }
        assert set(_env_vars(web)) - {"DEBUG", "DJANGO_ALLOWED_HOSTS"} <= set(env), worker["name"]
