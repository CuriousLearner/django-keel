"""ECS Fargate: the Terraform in deploy/ecs, deploy.sh and the GitHub Actions deploy workflow."""

import os
import re
import subprocess

import pytest
import yaml


ECS = {"deployment_targets": ["aws-ecs-fargate"]}


def _workflow(project):
    return yaml.safe_load((project / ".github/workflows/deploy-ecs.yml").read_text())


def _step(job, name):
    return next(step for step in job["steps"] if step.get("name") == name)


def test_ecs_alb_names_fit_32_characters_for_long_slugs(generate):
    """ALB names allow 32 characters, so production failed for slugs over 17 characters. The
    workflow looks the ALB up by the name Terraform gives it."""
    slug = "customer_portal_backend_service"
    project = generate(project_slug=slug, **ECS)
    alb_tf = (project / "deploy/ecs/terraform/alb.tf").read_text()
    jobs = _workflow(project)["jobs"]
    looked_up = {
        "staging": _step(jobs["deploy-staging"], "Run smoke tests")["run"],
        "production": _step(jobs["deploy-production"], "Verify deployment")["run"],
    }

    expression = (
        '"${substr(var.project_name, 0, 27 - length(var.environment))}-${var.environment}-alb"'
    )
    assert f"name               = {expression}" in alb_tf
    names = {}
    for environment, script in looked_up.items():
        # what Terraform's substr gives for the rendered project_name
        name = f"{slug.replace('_', '-')[: 27 - len(environment)]}-{environment}-alb"
        assert len(name) <= 32
        assert f'--names "{name}"' in script
        names[environment] = name
    assert names["staging"] != names["production"]
    # The target group uses a 6-character name_prefix, so it stays within 32 characters too.
    assert 'name_prefix = substr("${var.project_name}-", 0, 6)' in alb_tf


def test_ecs_production_backup_matches_the_database_terraform_creates(generate):
    """deploy.sh puts production on Aurora, where an RDS instance snapshot fails."""
    project = generate(**ECS)
    jobs = _workflow(project)["jobs"]
    backup = _step(jobs["deploy-production"], "Create database backup")["run"]
    cleanup = _step(jobs["cleanup"], "Clean up old DB snapshots")["run"]
    database_tf = (project / "deploy/ecs/terraform/database.tf").read_text()

    assert 'cluster_identifier = "${local.name_prefix}-aurora"' in database_tf
    assert 'identifier     = "${local.name_prefix}-postgres"' in database_tf
    assert '"Name=db-cluster-id,Values=$NAME_PREFIX-aurora"' in backup
    assert (
        'aws rds create-db-cluster-snapshot \\\n    --db-cluster-identifier "$NAME_PREFIX-aurora"'
        in backup
    )
    assert (
        'aws rds create-db-snapshot \\\n    --db-instance-identifier "$NAME_PREFIX-postgres"'
        in backup
    )
    assert "aws rds delete-db-cluster-snapshot" in cleanup
    assert "aws rds delete-db-snapshot" in cleanup


def test_ecs_deploy_script_looks_up_subnets_of_its_environment(generate):
    """Staging and production in one account share the Project tag."""
    project = generate(**ECS)
    script = (project / "deploy/ecs/deploy.sh").read_text()
    lookup = script[script.index("aws ec2 describe-subnets") :].split("--query")[0]

    assert '"Name=tag:Environment,Values=${ENVIRONMENT}"' in lookup
    assert '"Name=tag:Project,Values=${PROJECT_NAME}"' in lookup


def test_ecs_dashboard_metrics_have_dimensions(generate):
    """CloudWatch keeps metrics under their dimensions, so graphs without them stayed empty."""
    project = generate(**ECS)
    monitoring = (project / "deploy/ecs/terraform/monitoring.tf").read_text()
    dashboard = monitoring[monitoring.index('resource "aws_cloudwatch_dashboard"') :]

    # A metric name followed directly by its options object is a metric without dimensions
    assert not re.findall(r'"\w+", \{ stat', dashboard)
    assert (
        '"ClusterName", aws_ecs_cluster.main.name, "ServiceName", aws_ecs_service.app.name'
        in dashboard
    )
    assert '"LoadBalancer", aws_lb.main.arn_suffix' in dashboard
    assert '["DBClusterIdentifier", aws_rds_cluster.aurora[0].cluster_identifier]' in monitoring
    assert '["DBInstanceIdentifier", aws_db_instance.postgres[0].identifier]' in monitoring


@pytest.mark.parametrize("stripe_mode", ["basic", "advanced"])
def test_ecs_mounts_the_stripe_webhook_secret_in_basic_mode(generate, stripe_mode):
    """Basic mode verifies webhooks with STRIPE_WEBHOOK_SECRET; advanced mode keeps the secret
    on the dj-stripe endpoint."""
    project = generate(use_stripe=True, stripe_mode=stripe_mode, **ECS)
    terraform = project / "deploy/ecs/terraform"
    ecs_tf = (terraform / "ecs.tf").read_text()
    settings = (project / "config/settings/base.py").read_text()
    basic = stripe_mode == "basic"

    assert ('env("STRIPE_WEBHOOK_SECRET"' in settings) == basic
    assert ('name      = "STRIPE_WEBHOOK_SECRET"' in ecs_tf) == basic
    assert ("aws_secretsmanager_secret.stripe_webhook_secret" in ecs_tf) == basic
    assert ('variable "stripe_webhook_secret"' in (terraform / "variables.tf").read_text()) == basic
    security = (terraform / "security.tf").read_text()
    assert ('resource "aws_secretsmanager_secret" "stripe_webhook_secret"' in security) == basic


def test_ecs_names_with_tight_limits_fit_for_long_slugs(generate):
    """IAM role names allow 64 characters, ElastiCache cluster ids 50 and S3 bucket names 63,
    so production failed for slugs over 33 characters."""
    slug = "customer_portal_backend_service_platform"
    terraform = generate(project_slug=slug, cache="redis", **ECS) / "deploy/ecs/terraform"
    ecs_tf = (terraform / "ecs.tf").read_text()
    storage_tf = (terraform / "storage.tf").read_text()

    expression = (
        '"${trimsuffix(substr(var.project_name, 0, 43 - length(var.environment)), "-")}'
        '-${var.environment}"'
    )
    assert f"short_name_prefix = {expression}" in (terraform / "main.tf").read_text()
    assert 'name = "${local.short_name_prefix}-task-execution-role"' in ecs_tf
    assert 'name = "${local.short_name_prefix}-task-role"' in ecs_tf
    assert 'cluster_id           = "${local.short_name_prefix}-redis"' in storage_tf
    assert '"${local.short_name_prefix}-media-${random_id.suffix.hex}"' in storage_tf
    assert (
        '"${local.short_name_prefix}-alb-logs-${random_id.suffix.hex}"'
        in (terraform / "alb.tf").read_text()
    )

    def short_name_prefix(project_name, environment):
        # what Terraform's substr and trimsuffix give
        return f"{project_name[: 43 - len(environment)].removesuffix('-')}-{environment}"

    for environment in ("staging", "production"):
        prefix = short_name_prefix(slug.replace("_", "-"), environment)
        assert len(f"{prefix}-task-execution-role") <= 64
        assert len(f"{prefix}-redis") <= 50
        assert len(f"{prefix}-alb-logs-0123abcd") <= 63
        # a name that already fits stays as it was
        assert short_name_prefix("x" * 33, environment) == f"{'x' * 33}-{environment}"


def test_ecs_terraform_leaves_deployed_task_definitions_alone(generate, tmp_path):
    """Deploys move the services to new task definition revisions. Terraform put them back
    on its own revision at the next apply, so it ignores the attribute and deploy.sh moves
    each service to Terraform's revision itself."""
    project = generate(background_tasks="celery", **ECS)
    terraform_dir = project / "deploy/ecs/terraform"
    ecs_tf = (terraform_dir / "ecs.tf").read_text()
    services = ecs_tf.split('resource "aws_ecs_service"')[1:]

    assert len(services) == 3
    for service in services:
        ignored = re.search(r"ignore_changes = \[(.*)\]", service.split("\n}\n")[0])
        assert ignored and "task_definition" in ignored.group(1)
    assert 'output "ecs_task_definitions"' in (terraform_dir / "outputs.tf").read_text()

    log = tmp_path / "aws.log"
    (tmp_path / "aws").write_text(f'#!/bin/sh\necho "$*" >> "{log}"\n')
    (tmp_path / "terraform").write_text(
        '#!/bin/sh\necho \'{"shop-app": "arn:app:3", "shop-celery-beat": "arn:beat:2"}\'\n'
    )
    for stub in ("aws", "terraform"):
        (tmp_path / stub).chmod(0o755)
    subprocess.run(
        ["bash", "deploy/ecs/deploy.sh"],
        cwd=project,
        input="4\nx10\n",
        text=True,
        capture_output=True,
        env={**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"},
    )

    updates = [call for call in log.read_text().splitlines() if "update-service" in call]
    assert len(updates) == 2
    assert "--service shop-app --task-definition arn:app:3 --force-new-deployment" in updates[0]
    assert "--service shop-celery-beat --task-definition arn:beat:2 " in updates[1]


def test_ecs_readme_does_not_promise_an_aurora_pause(generate):
    """Aurora Serverless v2 only pauses at a minimum capacity of 0; Terraform sets 0.5."""
    project = generate(**ECS)

    assert "min_capacity = 0.5" in (project / "deploy/ecs/terraform/database.tf").read_text()
    assert "pause" not in (project / "deploy/ecs/README.md").read_text().lower().replace(
        "does not pause", ""
    )
