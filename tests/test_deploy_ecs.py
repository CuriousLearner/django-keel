"""ECS Fargate: the Terraform in deploy/ecs, deploy.sh and the GitHub Actions deploy workflow."""

import re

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


def test_ecs_production_backup_can_be_taken_again_for_the_same_commit(generate):
    """A snapshot named after the commit already exists when its deploy is re-run, and the
    40-character SHA overran the 63 characters of a cluster snapshot identifier."""
    project = generate(**ECS)
    backup = _step(_workflow(project)["jobs"]["deploy-production"], "Create database backup")["run"]

    assert 'SNAPSHOT="$NAME_PREFIX-backup-${{ github.run_id }}-${{ github.run_attempt }}"' in backup
    assert re.findall(r'snapshot-identifier "(.+)"', backup) == ["$SNAPSHOT"] * 4


def test_ecs_production_backup_completes_before_migrations(generate):
    """Creating a snapshot returns while it is still being taken."""
    project = generate(**ECS)
    steps = _workflow(project)["jobs"]["deploy-production"]["steps"]
    names = [step.get("name") for step in steps]
    backup = _step({"steps": steps}, "Create database backup")["run"]

    assert names.index("Create database backup") < names.index("Run database migrations")
    aurora, rds = backup.split("else\n")
    assert aurora.index("create-db-cluster-snapshot") < aurora.index(
        "aws rds wait db-cluster-snapshot-available"
    )
    assert rds.index("create-db-snapshot") < rds.index("aws rds wait db-snapshot-available")


def test_ecs_deploys_to_one_environment_do_not_overlap(generate):
    project = generate(**ECS)
    jobs = _workflow(project)["jobs"]

    assert jobs["deploy-staging"]["concurrency"] == {
        "group": "deploy-ecs-staging",
        "cancel-in-progress": False,
    }
    assert jobs["deploy-production"]["concurrency"] == {
        "group": "deploy-ecs-production",
        "cancel-in-progress": False,
    }


def test_ecs_image_build_passes_no_unused_build_args(generate):
    """The Dockerfile declares no ARG, so it reads no build argument."""
    project = generate(**ECS)
    build = _step(_workflow(project)["jobs"]["build-and-push"], "Build and push Docker image")

    assert "ARG " not in (project / "Dockerfile").read_text()
    assert "build-args" not in build["with"]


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
