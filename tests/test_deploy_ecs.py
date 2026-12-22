"""ECS Fargate: the Terraform in deploy/ecs, deploy.sh and the GitHub Actions deploy workflow."""

import os
import re
import subprocess
import sys

import pytest
import yaml


ECS = {"deployment_targets": ["aws-ecs-fargate"]}


def _workflow(project):
    return yaml.safe_load((project / ".github/workflows/deploy-ecs.yml").read_text())


def _step(job, name):
    return next(step for step in job["steps"] if step.get("name") == name)


@pytest.mark.parametrize(
    ("slug", "staging", "production"),
    [
        ("test_project", "test-project-staging-alb", "test-project-production-alb"),
        (
            "customer_portal_backend_service",
            "customer-portal-back-staging-alb",
            "customer-portal-b-production-alb",
        ),
        ("internals", "internals-staging-alb", "internals-production-alb"),
        ("internal", "alb-internal-staging", "alb-internal-production"),
        ("internal_tool", "alb-internal-tool-staging", "alb-internal-tool-production"),
        (
            "internal_billing_reports_service",
            "alb-internal-billing-rep-staging",
            # the hyphen at the cut stays, or this would clash with a project named internal_billing
            "alb-internal-billing--production",
        ),
    ],
)
def test_ecs_alb_names_are_ones_aws_accepts(generate, slug, staging, production):
    """ALB names allow 32 characters and must not begin with "internal-". The workflow looks the
    ALB up by the name Terraform gives it."""
    project = generate(project_slug=slug, **ECS)
    alb_tf = (project / "deploy/ecs/terraform/alb.tf").read_text()
    jobs = _workflow(project)["jobs"]
    looked_up = {
        "staging": _step(jobs["deploy-staging"], "Run smoke tests")["run"],
        "production": _step(jobs["deploy-production"], "Verify deployment")["run"],
    }

    assert "alb_project = substr(var.project_name, 0, 27 - length(var.environment))" in alb_tf
    assert 'substr("${local.alb_project}-", 0, 9) == "internal-"' in alb_tf
    assert '? "alb-${local.alb_project}-${var.environment}"' in alb_tf
    assert ': "${local.alb_project}-${var.environment}-alb"' in alb_tf
    assert "name               = local.alb_name" in alb_tf
    for environment, expected in (("staging", staging), ("production", production)):
        # what those Terraform expressions give for the rendered project_name
        cut = slug.replace("_", "-")[: 27 - len(environment)]
        internal = f"{cut}-"[:9] == "internal-"
        name = f"alb-{cut}-{environment}" if internal else f"{cut}-{environment}-alb"
        assert name == expected
        assert len(name) <= 32
        assert f'--names "{name}"' in looked_up[environment]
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
    # Another project's backups can share the name prefix, so cleanup lists by database
    cleanup_env = _step(jobs["cleanup"], "Clean up old DB snapshots")["env"]
    assert cleanup_env["NAME_PREFIX"] == jobs["deploy-production"]["env"]["NAME_PREFIX"]
    assert (
        'aws rds describe-db-snapshots \\\n    --db-instance-identifier "$NAME_PREFIX-postgres"'
        in cleanup
    )
    assert (
        "aws rds describe-db-cluster-snapshots \\\n"
        '    --db-cluster-identifier "$NAME_PREFIX-aurora"' in cleanup
    )


def test_ecs_production_backup_can_be_taken_again_for_the_same_commit(generate):
    """A snapshot named after the commit already exists when its deploy is re-run, and the
    40-character SHA overran the 63 characters of a cluster snapshot identifier."""
    project = generate(**ECS)
    backup = _step(_workflow(project)["jobs"]["deploy-production"], "Create database backup")["run"]

    assert (
        'SNAPSHOT="test-project-production-backup-${{ github.run_id }}-${{ github.run_attempt }}"'
        in backup
    )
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


def test_ecs_sentry_release_is_optional_and_sees_the_full_history(generate):
    """The action fails without a token, and from the second release on it looks for the previous
    release's commit in the git history, which a manual run from another branch may not have.
    Each of these turned a good deploy red."""
    project = generate(use_sentry=True, **ECS)
    job = _workflow(project)["jobs"]["deploy-production"]
    release = _step(job, "Create Sentry release")

    assert job["env"]["SENTRY_RELEASES"] == "${{ secrets.SENTRY_AUTH_TOKEN != '' }}"
    assert release["if"] == "env.SENTRY_RELEASES == 'true'"
    assert release["with"]["ignore_missing"] is True
    # errors belong to that release only if the SDK in the image reads the same name
    build = _step(_workflow(project)["jobs"]["build-and-push"], "Build and push Docker image")
    assert build["with"]["build-args"] == f"SENTRY_RELEASE={release['with']['release']}"
    assert (
        "ARG SENTRY_RELEASE\nENV SENTRY_RELEASE=$SENTRY_RELEASE\n"
        in (project / "Dockerfile").read_text()
    )
    assert job["steps"][0]["with"] == {"persist-credentials": False, "fetch-depth": 0}
    # the action finds the project by this slug, and nothing else tells the user to match it
    slug = release["env"]["SENTRY_PROJECT"]
    assert (
        f"Sentry project whose slug is `{slug}`" in (project / "deploy/ecs/README.md").read_text()
    )


def test_ecs_workflow_without_sentry_has_no_release_step_or_deep_clone(generate):
    project = generate(use_sentry=False, **ECS)
    workflow = (project / ".github/workflows/deploy-ecs.yml").read_text()

    assert "sentry" not in workflow.lower()
    assert "fetch-depth" not in workflow
    assert "Sentry project" not in (project / "deploy/ecs/README.md").read_text()


def test_ecs_service_waits_for_the_listener_that_forwards_to_it(generate):
    """With a domain, that is the HTTPS listener, which waits for the certificate. Terraform retries
    the service for 4 minutes and then fails, while the certificate can take over an hour."""
    terraform = generate(**ECS) / "deploy/ecs/terraform"
    listeners = (terraform / "alb.tf").read_text().split('resource "aws_lb_listener" ')
    http = next(block for block in listeners if block.startswith('"http"'))
    service = (terraform / "ecs.tf").read_text().split('resource "aws_ecs_service" "app"')[1]

    assert "depends_on = [aws_lb_listener.https]" in http
    assert "aws_lb_listener.http," in service.split("depends_on = [")[1].split("]")[0]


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
    """Without Sentry the Dockerfile declares no ARG, so it reads no build argument."""
    project = generate(use_sentry=False, **ECS)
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


def _run_deploy_script(project, tmp_path, args, stdin, stubs):
    """Run deploy.sh with stub commands first on PATH; each stub's calls land in calls.log."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    log = tmp_path / "calls.log"
    log.write_text("")
    for name in ("aws", "terraform", "docker", "python3"):
        stub = bin_dir / name
        stub.write_text(
            f'#!/bin/sh\necho "{name} ${{TF_WORKSPACE-}} $*" >> "{log}"\n{stubs.get(name, "")}\n'
        )
        stub.chmod(0o755)
    subprocess.run(
        ["bash", "deploy/ecs/deploy.sh", *args],
        cwd=project,
        input=stdin,
        text=True,
        capture_output=True,
        env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
    )
    return log.read_text().splitlines()


def test_ecs_deploy_script_keeps_state_and_variables_per_environment(generate, tmp_path):
    """Staging and production shared one state and one terraform.tfvars, so deploying
    one planned over the other."""
    project = generate(**ECS)
    terraform = project / "deploy/ecs/terraform"
    stubs = {"terraform": 'if [ "$1" = plan ]; then touch tfplan; fi'}

    # --auto applies the plan without asking, so the script reads no input
    calls = _run_deploy_script(project, tmp_path, ["-e", "staging", "-y"], "", stubs)
    staging_tfvars = (terraform / "staging.tfvars").read_text()
    calls += _run_deploy_script(project, tmp_path, ["-e", "production", "-y"], "", stubs)

    assert 'environment      = "staging"' in staging_tfvars
    assert (terraform / "staging.tfvars").read_text() == staging_tfvars
    assert 'environment      = "production"' in (terraform / "production.tfvars").read_text()
    assert not (terraform / "terraform.tfvars").exists()
    for environment in ("staging", "production"):
        # init runs in the default workspace: it fails on a workspace the backend lacks
        assert "terraform default init" in calls
        assert f"terraform {environment} plan -var-file={environment}.tfvars -out=tfplan" in calls
        assert f"terraform {environment} apply tfplan" in calls


def test_ecs_deploy_script_makes_a_secret_key_without_django(generate, tmp_path):
    """The machine that deploys has python3, but not always the project's dependencies."""
    project = generate(**ECS)
    stubs = {"python3": f'exec "{sys.executable}" -S "$@"'}  # -S leaves out site-packages

    _run_deploy_script(project, tmp_path, ["-e", "staging", "-y"], "", stubs)

    tfvars = (project / "deploy/ecs/terraform/staging.tfvars").read_text()
    assert re.search(r'^django_secret_key = "[\w-]{50,}"$', tfvars, re.MULTILINE)


def test_ecs_deploy_script_runs_every_aws_call_in_the_chosen_region(generate, tmp_path):
    """Only some aws calls pass --region, and the script never exported the region."""
    project = generate(**ECS)
    aws = f'echo "region $AWS_REGION $AWS_DEFAULT_REGION" >> "{tmp_path}/calls.log"'

    calls = _run_deploy_script(project, tmp_path, ["-r", "eu-west-1"], "2\nx9\n", {"aws": aws})

    regions = [call for call in calls if call.startswith("region ")]
    assert regions
    assert set(regions) == {"region eu-west-1 eu-west-1"}


def test_ecs_deploy_script_is_executable(generate):
    """The guide runs it as ./deploy/ecs/deploy.sh."""
    assert os.access(generate(**ECS) / "deploy/ecs/deploy.sh", os.X_OK)


def test_ecs_deploy_script_offers_no_rollback(generate):
    """The task definitions deploy.sh deploys run the mutable :latest tag, so moving a service
    to an earlier revision restarted the build it was meant to undo."""
    project = generate(**ECS)
    script = (project / "deploy/ecs/deploy.sh").read_text()
    ecs_tf = (project / "deploy/ecs/terraform/ecs.tf").read_text()
    readme = (project / "deploy/ecs/README.md").read_text()

    assert ': "${aws_ecr_repository.app.repository_url}:latest"' in ecs_tf
    assert "rollback" not in script.lower()
    assert "**Rollback** - " not in readme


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
    slug = "customer_portal_backend_service_platform_v2"  # 43 characters, the longest copier takes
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
        assert len(f"{slug}-{environment}-postgres") <= 63  # RDS, which gets the full slug
        # a name that already fits stays as it was
        assert short_name_prefix("x" * 33, environment) == f"{'x' * 33}-{environment}"


@pytest.mark.parametrize(
    ("slug", "bucket"),
    [
        ("x" * 34, "x" * 34 + "-terraform-state-123456789012"),
        ("x" * 35, "x" * 35 + "-state-123456789012"),
    ],
)
def test_ecs_state_bucket_name_fits_63_characters(generate, tmp_path, slug, bucket):
    """S3 refuses a longer name. One that fits must not change, since the bucket holds the state."""
    project = generate(project_slug=slug, **ECS)
    main_tf = project / "deploy/ecs/terraform/main.tf"
    main_tf.write_text(main_tf.read_text().replace('# backend "s3"', 'backend "s3"'))

    calls = _run_deploy_script(project, tmp_path, [], "3\nx9\n", {"aws": "echo 123456789012"})

    assert len(bucket) <= 63
    assert any(f"init -backend-config=bucket={bucket} " in call for call in calls)


def test_ecs_production_backup_name_fits_63_characters_for_long_slugs(generate):
    """An Aurora cluster snapshot identifier allows 63 characters, and the full slug pushed the
    backup name over it, so production deploys stopped at the backup."""
    slug = "customer_portal_backend_service_platform"
    jobs = _workflow(generate(project_slug=slug, **ECS))["jobs"]
    backup = _step(jobs["deploy-production"], "Create database backup")["run"]
    cleanup = _step(jobs["cleanup"], "Clean up old DB snapshots")["run"]

    (snapshot,) = re.findall(r'SNAPSHOT="(.+)"', backup)
    # run ids are 11 digits today; leave room for them and the attempt number to grow
    name = (
        snapshot.replace("$NAME_PREFIX", jobs["deploy-production"]["env"]["NAME_PREFIX"])
        .replace("${{ github.run_id }}", "9" * 13)
        .replace("${{ github.run_attempt }}", "999")
    )
    assert len(name) <= 63
    assert "--" not in name
    prefixes = re.findall(r'"\$snapshot" == "(.+)"\*', cleanup)
    assert prefixes == ["customer-portal-backend-ser-production-backup-"] * 2
    assert name.startswith(prefixes[0])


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
        input="4\nx9\n",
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
