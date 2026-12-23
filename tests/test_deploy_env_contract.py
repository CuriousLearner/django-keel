"""Deploy targets must pass Django its config using the env var names that
``config/settings`` actually reads.

Regression guard for the ECS mismatch where the Terraform injected ``SECRET_KEY``
and ``ALLOWED_HOSTS`` while Django reads ``DJANGO_SECRET_KEY`` /
``DJANGO_ALLOWED_HOSTS``. The injected values were silently ignored, so a prod
deploy came up with an empty ``ALLOWED_HOSTS`` (400 DisallowedHost on every
request, including the load balancer health probe) and the insecure fallback
secret key. Every other target already used the ``DJANGO_``-prefixed names.
"""

import pytest
import yaml


# Names config/settings reads from the environment for core prod config.
REQUIRED_ENV_NAMES = ["DJANGO_SECRET_KEY", "DJANGO_ALLOWED_HOSTS", "DATABASE_URL"]


def _deploy_text(project, target_dir, extra_files):
    """Concatenate the artifacts a target uses to hand env vars to Django."""
    parts = []
    directory = project / target_dir
    if directory.exists():
        parts += [p.read_text() for p in sorted(directory.rglob("*")) if p.is_file()]
    for name in extra_files:
        path = project / name
        if path.exists():
            parts.append(path.read_text())
    return "\n".join(parts)


@pytest.mark.parametrize(
    "target,target_dir,extra_files",
    [
        ("aws-ecs-fargate", "deploy/ecs", []),
        ("render", "deploy/render", ["render.yaml"]),
        ("flyio", "deploy/flyio", ["fly.toml"]),
    ],
)
def test_deploy_target_uses_settings_env_names(generate, target, target_dir, extra_files):
    """Each target that injects app env vars must use the names settings read."""
    project = generate(deployment_targets=[target])
    text = _deploy_text(project, target_dir, extra_files)
    assert text, f"no deploy artifacts found for {target}"
    for name in REQUIRED_ENV_NAMES:
        assert name in text, f"{target} never references {name}, which config/settings reads"


def test_render_services_get_prod_required_env(generate):
    """Every Render service on prod settings, including the worker, gets the vars they require."""
    project = generate(deployment_targets=["render"], background_tasks="celery")
    services = yaml.safe_load((project / "render.yaml").read_text())["services"]
    for service in services:
        keys = {var["key"] for var in service.get("envVars", [])}
        if "DJANGO_SETTINGS_MODULE" in keys:
            assert {"DJANGO_SECRET_KEY", "DATABASE_URL"} <= keys, service["name"]


def test_ecs_env_names_match_settings(generate):
    """ECS Terraform must not inject the bare names Django never reads."""
    project = generate(deployment_targets=["aws-ecs-fargate"], media_storage="aws-s3")
    ecs_tf = (project / "deploy/ecs/terraform/ecs.tf").read_text()

    # Correct, settings-read names are injected.
    assert '"DJANGO_SECRET_KEY"' in ecs_tf
    assert '"DJANGO_ALLOWED_HOSTS"' in ecs_tf
    # Django uses one storage bucket; the two-bucket names are never read.
    assert '"AWS_STORAGE_BUCKET_NAME"' in ecs_tf
    assert "AWS_STORAGE_BUCKET_NAME_STATIC" not in ecs_tf
    assert "AWS_STORAGE_BUCKET_NAME_MEDIA" not in ecs_tf
    # The bare names Django does not read must not be injected as env vars.
    assert '"SECRET_KEY"' not in ecs_tf
    assert '"ALLOWED_HOSTS"' not in ecs_tf


def _ecs_task_definitions(ecs_tf):
    """Return the body of each ``aws_ecs_task_definition`` resource in ecs.tf."""
    return [
        block.split("\n}\n")[0] for block in ecs_tf.split('resource "aws_ecs_task_definition"')[1:]
    ]


@pytest.mark.parametrize("cache", ["redis", "none"])
def test_ecs_tasks_get_redis_and_celery_broker(generate, cache):
    """Every ECS task gets REDIS_URL and CELERY_BROKER_URL; Celery brings Redis as its broker."""
    project = generate(
        deployment_targets=["aws-ecs-fargate"], cache=cache, background_tasks="celery"
    )
    terraform = project / "deploy/ecs/terraform"
    ecs_tf = (terraform / "ecs.tf").read_text()

    assert 'resource "aws_elasticache_cluster" "redis"' in (terraform / "storage.tf").read_text()
    assert '"REDIS_URL"' in ecs_tf
    assert '"CELERY_BROKER_URL"' in ecs_tf
    task_definitions = _ecs_task_definitions(ecs_tf)
    assert len(task_definitions) == 4  # app, celery worker, celery beat, migrate
    for task_definition in task_definitions:
        assert "local.redis_environment" in task_definition


def test_ecs_tasks_get_stripe_and_sentry_settings(generate):
    """The Stripe and Sentry secrets reach every task under the names settings read."""
    project = generate(
        deployment_targets=["aws-ecs-fargate"],
        use_stripe=True,
        stripe_mode="advanced",
        use_sentry=True,
    )
    ecs_tf = (project / "deploy/ecs/terraform/ecs.tf").read_text()
    settings = (project / "config/settings/base.py").read_text()
    settings += (project / "config/settings/prod.py").read_text()

    for name in [
        "STRIPE_LIVE_MODE",
        "STRIPE_LIVE_SECRET_KEY",
        "STRIPE_TEST_SECRET_KEY",
        "STRIPE_LIVE_PUBLIC_KEY",
        "STRIPE_TEST_PUBLIC_KEY",
        "SENTRY_DSN",
        "SENTRY_ENVIRONMENT",
    ]:
        assert f'"{name}"' in settings, f"config/settings no longer reads {name}"
        assert f'"{name}"' in ecs_tf, f"ECS never sets {name}"
    # The secrets are mounted, not only created in Secrets Manager.
    assert "aws_secretsmanager_secret.stripe_secret_key" in ecs_tf
    assert "aws_secretsmanager_secret.sentry_dsn" in ecs_tf
    for task_definition in _ecs_task_definitions(ecs_tf):
        assert "secrets = local.common_secrets" in task_definition


def test_ecs_rds_alarms_use_db_identifier(generate):
    """CloudWatch's DBInstanceIdentifier is the DB identifier, not provider 5.x's resource `id`."""
    project = generate(deployment_targets=["aws-ecs-fargate"])
    monitoring = (project / "deploy/ecs/terraform/monitoring.tf").read_text()

    assert "aws_db_instance.postgres[0].id\n" not in monitoring
    assert monitoring.count("DBInstanceIdentifier = aws_db_instance.postgres[0].identifier") == 3
