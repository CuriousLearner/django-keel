"""Behavioral tests for optional features."""

import ast
import json
import os
import re
import subprocess
import sys
import tomllib
from urllib.parse import urlsplit

import pytest
import yaml


# Celery Feature Tests


def test_celery_files_generated_when_enabled(generate):
    """Test that Celery configuration is generated when enabled."""
    project = generate(background_tasks="celery")

    # Celery file should exist
    celery_file = project / "config/celery.py"
    assert celery_file.exists()

    content = celery_file.read_text()
    assert "from celery import Celery" in content
    assert "app = Celery" in content

    # Check settings
    settings = project / "config/settings/base.py"
    settings_content = settings.read_text()
    assert "django_celery_beat" in settings_content
    assert "django_celery_results" in settings_content
    assert "CELERY_BROKER_URL" in settings_content

    # Tasks module should exist
    assert (project / "apps/core/tasks.py").exists()

    # celery_app must be imported so @shared_task works
    assert "celery_app" in (project / "config/__init__.py").read_text()

    # Justfile should have celery recipes
    assert "celery-worker" in (project / "Justfile").read_text()


@pytest.mark.parametrize(
    ("exported", "expected"),
    [({}, "config.settings.dev"), ({"DJANGO_SETTINGS_MODULE": "custom"}, "custom")],
)
def test_justfile_celery_recipes_default_to_dev_settings(generate, tmp_path, exported, expected):
    """config/celery.py defaults to production settings, so the local recipes pass the
    development settings unless DJANGO_SETTINGS_MODULE is set. just runs lines with `sh -cu`."""
    project = generate(background_tasks="celery")
    justfile = (project / "Justfile").read_text()
    commands = [line.strip() for line in justfile.splitlines() if "celery -A config" in line]
    uv = tmp_path / "uv"  # stands in for `uv run`, printing the settings module it would get
    uv.write_text('#!/bin/sh\necho "$DJANGO_SETTINGS_MODULE"\n')
    uv.chmod(0o755)
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin", **exported}

    settings_modules = {
        subprocess.run(
            ["sh", "-cu", command], env=env, capture_output=True, text=True, check=True
        ).stdout.strip()
        for command in commands
    }

    assert len(commands) == 3
    assert settings_modules == {expected}


def test_justfile_celery_beat_uses_the_database_scheduler(generate):
    """Like compose, the Procfile and Kubernetes, `just celery-beat` reads the periodic tasks
    django-celery-beat stores in the database instead of a local celerybeat-schedule file."""
    project = generate(background_tasks="celery")
    justfile = (project / "Justfile").read_text()

    assert "beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler\n" in justfile


@pytest.mark.parametrize(("content", "returncode"), [("key: value\n", 0), ("key: [oops\n", 1)])
def test_justfile_validate_yaml_fails_on_broken_yaml(generate, tmp_path, content, returncode):
    """`just validate-yaml` runs the check-yaml Git hook on the tracked files: the generated
    YAML passes and a broken file fails. just runs the recipe line with `sh -cu`."""
    project = generate()
    [command] = re.findall(r"^validate-yaml:\n +@?(.+)", (project / "Justfile").read_text(), re.M)
    uv = tmp_path / "uv"  # stands in for `uv run`, running prek from this environment
    uv.write_text('#!/bin/sh\nshift\nexec "$@"\n')
    uv.chmod(0o755)
    (project / "extra.yaml").write_text(content)
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    path = os.pathsep.join([str(tmp_path), os.path.dirname(sys.executable), os.environ["PATH"]])

    result = subprocess.run(
        ["sh", "-cu", command],
        cwd=project,
        env={**os.environ, "PATH": path},
        capture_output=True,
        text=True,
    )

    assert result.returncode == returncode, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("recipe", "tool"),
    [
        ("lint-docker", "hadolint"),
        ("validate-compose", "docker"),
        ("validate-k8s", "kubectl"),
        ("validate-ansible", "ansible-playbook"),
    ],
)
def test_justfile_infra_recipes_fail_when_their_tool_fails(generate, tmp_path, recipe, tool):
    """An infrastructure recipe exits with its tool's status, so `just validate-infra` fails on
    a problem, and skips with status 0 when the tool isn't installed. just runs the recipe line
    with `sh -cu`."""
    project = generate(deployment_targets=["kubernetes", "aws-ec2-ansible"])
    justfile = (project / "Justfile").read_text()
    [command] = re.findall(rf"^{recipe}:\n +@echo .+\n +@(.+)", justfile, re.M)

    def run():
        return subprocess.run(
            ["/bin/sh", "-cu", command],
            cwd=project,
            env={"PATH": str(tmp_path)},
            capture_output=True,
            text=True,
        )

    missing = run()
    assert (missing.returncode, missing.stdout) == (0, f"{tool} not installed, skipping\n")
    for status in (0, 1):
        stand_in = tmp_path / tool  # stands in for the tool, exiting with `status`
        stand_in.write_text(f"#!/bin/sh\nexit {status}\n")
        stand_in.chmod(0o755)
        assert run().returncode == status


def test_celery_not_generated_when_disabled(generate):
    """Test that Celery is excluded when disabled."""
    project = generate(background_tasks="none")

    # Celery file should not exist
    celery_file = project / "config/celery.py"
    assert not celery_file.exists()

    # Settings should not have celery config
    settings = project / "config/settings/base.py"
    content = settings.read_text()
    assert "django_celery_beat" not in content


# Channels Feature Tests


def test_channels_asgi_when_enabled(generate):
    """Test that ASGI configuration uses Channels when enabled."""
    project = generate(use_channels=True)

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "channels" in content
    assert "ASGI_APPLICATION" in content
    # Channels replaces WSGI entirely
    assert "WSGI_APPLICATION" not in content

    # Channel layers must be configured (Redis-backed with the default redis cache)
    assert "CHANNEL_LAYERS" in content
    assert "channels_redis.core.RedisChannelLayer" in content

    # Tests must force the in-memory layer
    test_settings = (project / "config/settings/test.py").read_text()
    assert "InMemoryChannelLayer" in test_settings

    # Production keeps base's CONN_MAX_AGE of 0: persistent connections pile up under ASGI
    assert 'env.int("CONN_MAX_AGE", default=0)' in content
    assert "CONN_MAX_AGE" not in (project / "config/settings/prod.py").read_text()


def test_wsgi_when_channels_disabled(generate):
    """Test that WSGI is used when Channels is disabled."""
    project = generate(use_channels=False)

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "WSGI_APPLICATION" in content
    assert "channels" not in content


# Stripe Feature Tests


def test_billing_app_generated_when_stripe_enabled(generate):
    """Test that billing app is generated with Stripe (basic mode)."""
    project = generate(use_stripe=True, stripe_mode="basic")

    # Billing app should exist
    billing_app = project / "apps/billing"
    assert billing_app.exists()
    assert (billing_app / "models.py").exists()

    # Check for Stripe models (basic mode)
    models = (billing_app / "models.py").read_text()
    assert "StripeCustomer" in models
    assert "stripe_customer_id" in models


def test_billing_app_generated_when_stripe_advanced(generate):
    """Test that billing app is generated with Stripe (advanced mode with dj-stripe)."""
    project = generate(use_stripe=True, stripe_mode="advanced")

    # Billing app should exist
    billing_app = project / "apps/billing"
    assert billing_app.exists()
    assert (billing_app / "models.py").exists()

    # Check for dj-stripe advanced models
    models = (billing_app / "models.py").read_text()
    assert "SubscriptionMetadata" in models
    assert "PlanConfiguration" in models
    assert "UsageRecord" in models
    assert "djstripe" in models

    # .env.example keys must match what settings read
    env_example = (project / ".env.example").read_text()
    assert "STRIPE_TEST_SECRET_KEY" in env_example
    assert "DJSTRIPE_WEBHOOK_SECRET" not in env_example  # dj-stripe keeps it per endpoint


def test_billing_app_not_generated_when_stripe_disabled(generate):
    """Test that billing app is excluded without Stripe."""
    project = generate(use_stripe=False)

    billing_app = project / "apps/billing"
    # Billing directory might exist but should be empty or minimal
    if billing_app.exists():
        # Should not have models.py
        assert not (billing_app / "models.py").exists()


def test_billing_templates_generated_when_stripe_enabled(generate):
    """Test that billing templates referenced by views are shipped."""
    project = generate(use_stripe=True, stripe_mode="basic")

    assert (project / "templates/billing/pricing.html").exists()
    assert (project / "templates/billing/checkout_success.html").exists()
    assert (project / "templates/billing/subscription.html").exists()


def test_billing_templates_not_generated_when_stripe_disabled(generate):
    """Test that billing templates are excluded without Stripe."""
    project = generate(use_stripe=False)

    assert not (project / "templates/billing").exists()


# Teams Feature Tests


def test_teams_templates_generated_when_enabled(generate):
    """Test that all view-referenced teams templates are shipped."""
    project = generate(use_teams=True)

    for name in [
        "team_list.html",
        "team_form.html",
        "team_detail.html",
        "team_confirm_delete.html",
        "invitation_form.html",
        "member_form.html",
        "emails/invitation.txt",
        "emails/invitation.html",
    ]:
        assert (project / "templates/teams" / name).exists(), name


def test_teams_templates_not_generated_when_disabled(generate):
    """Test that teams templates are excluded without teams."""
    project = generate(use_teams=False)

    assert not (project / "templates/teams").exists()


# Base Template Tests


def test_base_template_generated_for_all_frontends(generate):
    """Test that base.html exists even without an HTML frontend."""
    project = generate(frontend="none")

    base_html = project / "templates/base.html"
    assert base_html.exists()

    content = base_html.read_text()
    assert "{% block content %}" in content
    # Frontend-specific assets should not be included
    assert "django_vite" not in content
    assert "tailwindcss" not in content


# 2FA Feature Tests


def test_2fa_packages_when_enabled(generate):
    """2FA is allauth's MFA, and the admin login goes through allauth so it can't skip it."""
    project = generate(use_2fa=True)

    assert '"allauth.mfa"' in (project / "config/settings/base.py").read_text()
    assert "django-allauth[socialaccount,mfa]" in (project / "pyproject.toml").read_text()
    urls = (project / "config/urls.py").read_text()
    assert "admin.site.login = secure_admin_login(admin.site.login)" in urls


def test_2fa_excluded_when_disabled(generate):
    """Test that 2FA is excluded when disabled."""
    project = generate(use_2fa=False)

    assert "allauth.mfa" not in (project / "config/settings/base.py").read_text()
    assert "secure_admin_login" not in (project / "config/urls.py").read_text()


def test_2fa_requires_allauth(generate):
    """2FA is allauth's MFA, so copier refuses it for a JWT-only project."""
    with pytest.raises(ValueError, match="2FA requires django-allauth"):
        generate(auth_backend="jwt", use_2fa=True)


# i18n Feature Tests


def test_i18n_configuration_when_enabled(generate):
    """Test that i18n is properly configured when enabled."""
    project = generate(use_i18n=True)

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "parler" in content
    assert "USE_I18N = True" in content
    assert "LANGUAGES" in content
    assert "LOCALE_PATHS" in content


def test_i18n_disabled_when_not_needed(generate):
    """Test that i18n is disabled when not needed."""
    project = generate(use_i18n=False)

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "USE_I18N = False" in content
    assert "parler" not in content


# Security Profile Tests


def test_strict_security_profile_enables_csp(generate):
    """Test that the strict profile wires up django-csp."""
    project = generate(security_profile="strict")

    settings = (project / "config/settings/base.py").read_text()
    assert "csp.middleware.CSPMiddleware" in settings

    prod_settings = (project / "config/settings/prod.py").read_text()
    assert "CONTENT_SECURITY_POLICY" in prod_settings

    pyproject = (project / "pyproject.toml").read_text()
    assert "django-csp" in pyproject


@pytest.mark.parametrize("bundling", ["vite", "cdn"])
def test_strict_csp_matches_frontend_scripts(generate, bundling):
    """The strict CSP allows exactly the scripts the htmx-tailwind templates load.

    External scripts are listed by full URL: a host-wide source would also allow any other
    file that host serves.
    """
    project = generate(
        frontend="htmx-tailwind", frontend_bundling=bundling, security_profile="strict"
    )

    prod = ast.parse((project / "config/settings/prod.py").read_text())
    (csp,) = (
        ast.literal_eval(node.value)
        for node in prod.body
        if isinstance(node, ast.Assign)
        and getattr(node.targets[0], "id", None) == "CONTENT_SECURITY_POLICY"
    )
    script_src = csp["DIRECTIVES"]["script-src"]

    # 'self' covers django-vite's production bundle, served from STATIC_URL
    origins = {"'self'"}
    templates = "".join(p.read_text() for p in (project / "templates").rglob("*.html"))
    for tag in re.findall(r"<script\b[^>]*>", templates):
        src = re.search(r'\ssrc="([^"]+)"', tag)
        assert src, f"inline script is blocked without a CSP nonce: {tag}"
        url = urlsplit(src.group(1))
        origins.add(src.group(1) if url.netloc else "'self'")
        assert "/alpinejs" not in url.path, f"standard Alpine build needs 'unsafe-eval': {tag}"
    assert set(script_src) == origins

    if bundling == "vite":
        assert "{% vite_asset" in templates
        deps = json.loads((project / "frontend/package.json").read_text())["dependencies"]
        assert "alpinejs" not in deps
        assert 'from "@alpinejs/csp"' in (project / "frontend/src/main.js").read_text()
    else:
        assert "/@alpinejs/csp@" in templates


# Search Backend Tests


def test_opensearch_connection_configured(generate):
    """Test that OpenSearch gets connection settings."""
    project = generate(use_search="opensearch")

    settings = (project / "config/settings/base.py").read_text()
    assert "django_opensearch_dsl" in settings
    assert "OPENSEARCH_DSL" in settings
    assert "OPENSEARCH_HOST" in settings


def test_release_keeps_existing_search_documents(generate):
    """release.sh runs on every deploy, so it creates missing indices and adds new document
    fields to existing ones, but never deletes or recreates them, which would drop documents."""
    project = generate(use_search="opensearch")

    release = (project / "release.sh").read_text()
    assert "if not index.exists():" in release
    assert release.index("index.create()") < release.index("opensearch index update --force")
    assert not re.search(r"opensearch index (rebuild|delete)|index\.delete\(", release)


# Cache Option Tests


def test_redis_cache_configured(generate):
    """Test that Redis cache is configured correctly."""
    project = generate(cache="redis")

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "django_redis" in content
    assert "RedisCache" in content
    assert "CACHES" in content


def test_no_cache_configured(generate):
    """Test that cache is excluded when set to none."""
    project = generate(cache="none")

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "django_redis" not in content


# Deployment Target Tests

# Mapping of deployment target to its deploy directory
DEPLOY_DIRECTORIES = [
    ("kubernetes", "k8s"),
    ("render", "render"),
    ("flyio", "flyio"),
    ("aws-ecs-fargate", "ecs"),
    ("aws-ec2-ansible", "ansible"),
]


@pytest.mark.parametrize("target,deploy_dir", DEPLOY_DIRECTORIES)
def test_deploy_directory_created_when_target_selected(generate, target, deploy_dir):
    """Test that deploy directory is created when its target is selected."""
    project = generate(deployment_targets=[target])
    assert (project / f"deploy/{deploy_dir}").exists()


@pytest.mark.parametrize("target,deploy_dir", DEPLOY_DIRECTORIES)
def test_deploy_directory_not_created_when_target_not_selected(generate, target, deploy_dir):
    """Test that deploy directory is NOT created when its target is not selected."""
    # Use docker as a neutral target that doesn't create a deploy subdirectory
    project = generate(deployment_targets=["docker"])
    assert not (project / f"deploy/{deploy_dir}").exists()


def test_ecs_deploy_workflow_ships_the_new_image(generate):
    """The ECS workflow pushes to Terraform's per-environment ECR repository, then
    registers, migrates and deploys one task definition revision with the new image."""
    project = generate(project_slug="my_shop", deployment_targets=["aws-ecs-fargate"])
    text = (project / ".github/workflows/deploy-ecs.yml").read_text()
    workflow = yaml.safe_load(text)
    new_revision = '"${{ steps.task-def.outputs.app }}"'

    assert workflow["env"]["ECR_REPOSITORY"].startswith("my-shop-${{")
    # The AWS CLI waiters accept neither flag, so the deploy step failed on them.
    assert "--max-attempts" not in text
    assert "--timeout" not in text
    for job in ("deploy-staging", "deploy-production"):
        steps = {step["name"]: step for step in workflow["jobs"][job]["steps"] if "name" in step}
        register = steps["Register task definitions with the new image"]["run"]
        for read_only in ("taskDefinitionArn", "revision", "status", "requiresAttributes"):
            assert f".{read_only}" in register  # register-task-definition rejects these
        assert f"--task-definition {new_revision}" in steps["Run database migrations"]["run"]
        deploy = next(step for name, step in steps.items() if name.startswith("Deploy to ECS"))
        assert f"--task-definition {new_revision}" in deploy["run"]

    production = workflow["jobs"]["deploy-production"]["steps"]
    verify = next(step for step in production if step.get("id") == "verify")
    assert "continue-on-error" not in verify
    assert "services[0].taskDefinition" in verify["run"]
    assert "https://$ALB_URL" not in verify["run"]
    rollback = next(step for step in production if step.get("name") == "Rollback on failure")
    assert "steps.task-def.outputs.prev-task-def" in rollback["run"]
    # Snapshot cleanup deletes only the backups the workflow made.
    assert '== "my-shop-production-backup-"*' in text
    # Post-deploy checks hit the readiness URL over the ALB's HTTP listener.
    curls = [line for line in text.splitlines() if "curl " in line]
    assert curls
    assert all('"http://$ALB_URL/health/health/"' in line for line in curls)


def test_ecs_deploy_script_migrates_first_and_detects_the_s3_backend(generate):
    """deploy.sh migrates before rolling the service, and only switches to the S3
    backend once its block in main.tf is uncommented."""
    project = generate(deployment_targets=["aws-ecs-fargate"])
    script = (project / "deploy/ecs/deploy.sh").read_text()
    terraform = project / "deploy/ecs/terraform"

    full_deployment = script[script.index("full_deployment() {") :]
    assert full_deployment.index("run_migrations") < full_deployment.index("update_ecs_service")

    check = next(line for line in script.splitlines() if "grep" in line and "backend" in line)
    condition = check.strip().removeprefix("if ").removesuffix("; then")
    assert subprocess.run(["bash", "-c", condition], cwd=terraform).returncode == 1
    main_tf = terraform / "main.tf"
    main_tf.write_text(main_tf.read_text().replace('# backend "s3"', 'backend "s3"'))
    assert subprocess.run(["bash", "-c", condition], cwd=terraform).returncode == 0


def test_ecs_serves_the_alb_host_without_a_domain(generate):
    """Django accepts the ALB's DNS name and redirects to HTTPS only when a custom
    domain gives the ALB an HTTPS listener."""
    project = generate(deployment_targets=["aws-ecs-fargate"])
    ecs_tf = (project / "deploy/ecs/terraform/ecs.tf").read_text()

    assert "compact([var.allowed_hosts, aws_lb.main.dns_name])" in ecs_tf
    assert '"SECURE_SSL_REDIRECT"' in ecs_tf
    assert 'tostring(var.domain_name != "")' in ecs_tf
    assert "elb.amazonaws.com" not in (project / "deploy/ecs/deploy.sh").read_text()


def _github_expression(text, event_name, ref, environment):
    """Evaluate each ${{ }} in text; Python's and/or return operands like GitHub's &&/||."""

    def evaluate(expression):
        for name, value in [
            ("github.event.inputs.environment", environment),  # null unless workflow_dispatch
            ("github.event_name", event_name),
            ("github.ref", ref),
        ]:
            expression = expression.replace(name, repr(value))
        expression = expression.replace("&&", " and ").replace("||", " or ")
        return eval(expression, {"__builtins__": {}})

    if "${{" not in text:
        return evaluate(text)  # a job's `if` is an expression without the braces
    return re.sub(r"\$\{\{(.*?)\}\}", lambda match: str(evaluate(match.group(1))), text)


def test_ecs_deploy_workflow_deploys_one_environment_per_run(generate):
    """A run deploys one environment, and pushes to and cleans up only that environment."""
    project = generate(deployment_targets=["aws-ecs-fargate"])
    workflow = yaml.safe_load((project / ".github/workflows/deploy-ecs.yml").read_text())
    jobs = workflow["jobs"]
    cleanup = next(
        s for s in jobs["cleanup"]["steps"] if s["name"] == "Clean up old task definitions"
    )

    runs = {
        ("push", "refs/heads/main", None): "staging",
        ("push", "refs/heads/production", None): "production",
        ("workflow_dispatch", "refs/heads/main", "production"): "production",
        ("workflow_dispatch", "refs/heads/main", "staging"): "staging",
        ("workflow_dispatch", "refs/heads/production", "staging"): "staging",
        ("pull_request", "refs/pull/1/merge", None): None,
    }

    for run, target in runs.items():
        deployed = [
            job.removeprefix("deploy-")
            for job in ("deploy-staging", "deploy-production")
            if _github_expression(jobs[job]["if"], *run)
        ]
        assert deployed == ([target] if target else []), run
        if target:
            name = f"test-project-{target}"
            assert _github_expression(workflow["env"]["ECR_REPOSITORY"], *run) == name, run
    for run, target in runs.items():
        if target:
            name = f"test-project-{target}"
            assert _github_expression(cleanup["env"]["NAME_PREFIX"], *run) == name, run


@pytest.mark.parametrize("background_tasks", ["celery", "none"])
def test_ecs_deploys_roll_celery_onto_the_new_image(generate, background_tasks):
    """The Celery services get the new image once the web service passes its checks, and a
    beat deployment stops the old scheduler before starting the new one."""
    project = generate(deployment_targets=["aws-ecs-fargate"], background_tasks=background_tasks)
    workflow = yaml.safe_load((project / ".github/workflows/deploy-ecs.yml").read_text())
    script = (project / "deploy/ecs/deploy.sh").read_text()
    update_services = script[script.index("update_ecs_service() {") :].split("\n}\n")[0]
    celery = background_tasks == "celery"
    families = "app celery-worker celery-beat" if celery else "app"

    for job, gate in [
        ("deploy-staging", "Run smoke tests"),
        ("deploy-production", "Verify deployment"),
    ]:
        steps = {step.get("name"): step.get("run", "") for step in workflow["jobs"][job]["steps"]}
        register = next(
            s["run"] for s in workflow["jobs"][job]["steps"] if s.get("id") == "task-def"
        )
        assert f"for family in {families}; do" in register
        assert ("Deploy Celery" in steps) == celery
        if celery:
            assert list(steps).index(gate) < list(steps).index("Deploy Celery")
            deploy = steps["Deploy Celery"]
            for service in ("celery-worker", "celery-beat"):
                assert f'--service "$NAME_PREFIX-{service}"' in deploy
                assert "${{ steps.task-def.outputs." + service + " }}" in deploy
            assert '--services "$NAME_PREFIX-celery-worker" "$NAME_PREFIX-celery-beat"' in deploy
    # deploy.sh rolls the services Terraform lists in its ecs_task_definitions output
    outputs = (project / "deploy/ecs/terraform/outputs.tf").read_text()
    assert "terraform output -json ecs_task_definitions" in update_services
    assert ("aws_ecs_task_definition.celery_worker," in outputs) == celery
    assert ("aws_ecs_task_definition.celery_beat," in outputs) == celery
    assert '--services "${services[@]}"' in update_services

    if celery:
        ecs_tf = (project / "deploy/ecs/terraform/ecs.tf").read_text()
        beat = ecs_tf.split('resource "aws_ecs_service" "celery_beat"')[1].split("\n}\n")[0]
        assert re.search(r"deployment_minimum_healthy_percent\s*=\s*0\n", beat)
        assert re.search(r"deployment_maximum_percent\s*=\s*100\n", beat)


def test_ecs_task_definition_cleanup_keeps_revisions_still_needed(generate, tmp_path):
    """Each family keeps its newest 10 of 15 revisions, an older one a service still runs, and
    the first, which Terraform registered and `deploy.sh` moves the services to."""
    project = generate(deployment_targets=["aws-ecs-fargate"], background_tasks="celery")
    workflow = yaml.safe_load((project / ".github/workflows/deploy-ecs.yml").read_text())
    cleanup = next(
        step["run"]
        for step in workflow["jobs"]["cleanup"]["steps"]
        if step.get("name") == "Clean up old task definitions"
    )
    arn = "arn:aws:ecs:us-east-1:123456789012:task-definition/test-project-production-{}:{}"
    running = {"app": [arn.format("app", 2)], "celery-beat": [arn.format("celery-beat", 15)]}
    aws = tmp_path / "aws"  # answers the step's queries as the AWS CLI would, and logs deregisters
    aws.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "args = sys.argv[1:]\n"
        "value = lambda flag: args[args.index(flag) + 1]\n"
        "family = lambda flag: value(flag).removeprefix('test-project-production-')\n"
        f"arn, running = {arn!r}, {running!r}\n"
        "if args[:2] == ['ecs', 'describe-services']:\n"
        "    print(json.dumps(running.get(family('--services'), [])))\n"
        "elif args[:2] == ['ecs', 'list-task-definitions']:\n"
        "    assert value('--sort') == 'DESC' and value('--query') == 'taskDefinitionArns[10:]'\n"
        "    revisions = [arn.format(family('--family-prefix'), n) for n in range(15, 0, -1)]\n"
        "    print(json.dumps(revisions[10:]))\n"
        "elif args[:2] == ['ecs', 'describe-task-definition']:\n"
        "    assert value('--query') == 'taskDefinition.containerDefinitions[0].image'\n"
        "    revision = int(value('--task-definition').rsplit(':', 1)[1])\n"
        "    print('repo:latest' if revision == 1 else f'repo:{revision:040x}')\n"
        "elif args[:2] == ['ecs', 'deregister-task-definition']:\n"
        "    with open(sys.argv[0] + '.log', 'a') as log:\n"
        "        log.write(value('--task-definition') + '\\n')\n"
        "else:\n"
        "    sys.exit(f'unexpected call: {args}')\n"
    )
    aws.chmod(0o755)
    path = f"{tmp_path}:{os.environ['PATH']}"

    subprocess.run(
        ["bash", "-eo", "pipefail", "-c", cleanup],  # GitHub's bash flags
        env={**os.environ, "PATH": path, "NAME_PREFIX": "test-project-production"},
        check=True,
    )

    deregistered = set((tmp_path / "aws.log").read_text().split())
    expected = {arn.format("app", n) for n in (3, 4, 5)}
    expected |= {
        arn.format(family, n) for family in ("celery-worker", "celery-beat") for n in range(2, 6)
    }
    assert deregistered == expected


def test_sentry_releases_use_the_lowercase_project_slug(generate):
    """Sentry project slugs are lowercase, so a release for the raw slug never finds the project."""
    project = generate(
        project_slug="My_Shop", use_sentry=True, deployment_targets=["aws-ecs-fargate", "flyio"]
    )
    for name in ("deploy-ecs.yml", "deploy-flyio.yml"):
        workflow = yaml.safe_load((project / ".github/workflows" / name).read_text())
        releases = [
            step["env"]["SENTRY_PROJECT"]
            for job in workflow["jobs"].values()
            for step in job["steps"]
            if step.get("uses", "").startswith("getsentry/action-release@")
        ]
        assert releases == ["my_shop"], name


def test_docker_deployment_generated(generate):
    """Test that Docker deployment files are generated."""
    project = generate(deployment_targets=["docker"])

    dockerfile = project / "Dockerfile"
    assert dockerfile.exists()

    content = dockerfile.read_text()
    assert "FROM python:" in content
    assert "WORKDIR" in content

    assert (project / "docker-compose.yml").exists()


def _dockerignored(path, patterns):
    """Docker's .dockerignore matching: a pattern excludes a path when it matches the path
    or one of its parent directories; `*` stays inside one directory and a leading `**/`
    spans any number of them, including none."""
    # shortcut: skips "!" re-include patterns; add them if the template ever uses one
    escaped = (re.escape(p.rstrip("/")) for p in patterns if p and not p.startswith("#"))
    regexes = [re.compile(e.replace(r"\*\*/", "(.*/)?").replace(r"\*", "[^/]*")) for e in escaped]
    parts = path.split("/")
    return any(r.fullmatch("/".join(parts[: i + 1])) for r in regexes for i in range(len(parts)))


def test_dockerignore_keeps_secrets_out_of_images(generate):
    """`COPY . .` bakes the build context into the image, so env files, database dumps,
    deploy/ (Terraform state and tfvars) and bytecode caches must stay out at any depth."""
    project = generate()
    patterns = (project / ".dockerignore").read_text().splitlines()
    excluded = [
        ".env.fly",
        "frontend/.env.local",
        "backups/app_data_20260101_000000.json",
        "deploy/ecs/terraform/terraform.tfstate",
        "apps/users/__pycache__/models.cpython-314.pyc",
    ]
    kept = ["manage.py", "apps/users/models.py", "frontend/.npmrc"]

    assert [p for p in excluded + kept if _dockerignored(p, patterns)] == excluded


def test_gitignore_keeps_secrets_out_of_git(generate):
    """Terraform state, tfvars and plans, env files and database dumps hold secrets;
    the Terraform lock file and the example files stay tracked."""
    project = generate()
    tf = "deploy/ecs/terraform"
    secrets = [
        ".env.fly",
        "backups/app_data_20260101_000000.json",
        "deploy/flyio/backups/app_data_20260101_000000.json",
        f"{tf}/.terraform/terraform.tfstate",
        f"{tf}/terraform.tfstate",
        f"{tf}/terraform.tfstate.backup",
        f"{tf}/terraform.tfvars",
        f"{tf}/tfplan",
    ]
    tracked = [".env.example", f"{tf}/.terraform.lock.hcl", f"{tf}/terraform.tfvars.example"]

    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    # Empty core.excludesFile keeps the developer's global ignores out of the check
    ignored = subprocess.run(
        ["git", "-c", "core.excludesFile=", "check-ignore", *secrets, *tracked],
        cwd=project,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert ignored == secrets


def test_compose_has_celery_services_when_celery_enabled(generate):
    """Test that docker-compose includes celery worker and beat with celery."""
    project = generate(background_tasks="celery", deployment_targets=["docker"])

    compose = yaml.safe_load((project / "docker-compose.yml").read_text())
    assert "celery-worker" in compose["services"]
    assert "celery-beat" in compose["services"]
    assert "celery -A config worker" in compose["services"]["celery-worker"]["command"]


def test_compose_has_redis_when_celery_without_redis_cache(generate):
    """Test that celery pulls in the redis broker even when cache is none."""
    project = generate(cache="none", background_tasks="celery", deployment_targets=["docker"])

    compose = yaml.safe_load((project / "docker-compose.yml").read_text())
    assert "redis" in compose["services"]
    assert "redis_data" in compose["volumes"]


def test_helm_migrates_in_pre_install_and_pre_upgrade_hook(generate):
    """The chart runs migrate once per install or upgrade, before the pods roll out."""
    project = generate(deployment_targets=["kubernetes"])

    job = (project / "deploy/k8s/helm/test_project/templates/migrate-job.yaml").read_text()
    assert "kind: Job" in job
    assert '"helm.sh/hook": pre-install,pre-upgrade' in job
    assert 'command: ["python", "manage.py", "migrate", "--noinput"]' in job


def test_kustomize_excludes_celery_when_disabled(generate):
    """Test that kustomize base has no celery resources without celery."""
    project = generate(background_tasks="none", deployment_targets=["kubernetes"])

    base = project / "deploy/k8s/kustomize/base"
    kustomization = yaml.safe_load((base / "kustomization.yaml").read_text())
    assert "celery-worker.yaml" not in kustomization["resources"]
    assert not (base / "celery-worker.yaml").exists()


def _kustomize_base_resources(project):
    """Load every resource the kustomize base lists."""
    base = project / "deploy/k8s/kustomize/base"
    kustomization = yaml.safe_load((base / "kustomization.yaml").read_text())
    return [
        doc
        for name in kustomization["resources"]
        for doc in yaml.safe_load_all((base / name).read_text())
    ]


def test_kustomize_base_ships_no_placeholder_secrets(generate):
    """Secrets come from Secrets created outside the manifests, never from placeholders."""
    project = generate(deployment_targets=["kubernetes"])
    resources = _kustomize_base_resources(project)

    assert [r for r in resources if r["kind"] == "Secret"] == []
    assert "changeme" not in yaml.safe_dump(resources)
    config = next(r for r in resources if r["kind"] == "ConfigMap")
    assert "*" not in config["data"]["DJANGO_ALLOWED_HOSTS"].split(",")
    # CloudNativePG only generates the app Secret when initdb names none.
    operators = yaml.safe_load(
        (project / "deploy/k8s/operators/postgresql-cluster.yaml").read_text()
    )
    for cluster in [next(r for r in resources if r["kind"] == "Cluster"), operators]:
        assert cluster["metadata"]["name"] == "test-project-pg"
        assert "secret" not in cluster["spec"]["bootstrap"]["initdb"]


def test_kustomize_workloads_use_generated_database_url_and_migrate_once(generate):
    """App containers read DATABASE_URL from the CloudNativePG app Secret; one Job migrates."""
    project = generate(background_tasks="celery", deployment_targets=["kubernetes"])
    workloads = [
        r for r in _kustomize_base_resources(project) if r["kind"] in ("Deployment", "Job")
    ]
    pods = [w["spec"]["template"]["spec"] for w in workloads]
    containers = [
        c for pod in pods for c in pod["containers"] if c["image"] == "test-project:latest"
    ]

    assert [c["name"] for c in containers] == ["web", "migrate", "celery-worker", "celery-beat"]
    assert not any("initContainers" in pod for pod in pods)
    database_url = {
        "name": "DATABASE_URL",
        "valueFrom": {"secretKeyRef": {"name": "test-project-pg-app", "key": "uri"}},
    }
    for container in containers:
        assert container["imagePullPolicy"] == "IfNotPresent"
        assert database_url in container["env"]
    [job] = [w["spec"]["template"]["spec"] for w in workloads if w["kind"] == "Job"]
    assert job["containers"][0]["command"][2:] == ["migrate", "--noinput"]


def test_helm_chart_structure(generate):
    """Test that a real Helm chart directory is generated."""
    project = generate(deployment_targets=["kubernetes"])

    chart = project / "deploy/k8s/helm/test_project"
    assert (chart / "Chart.yaml").exists()
    assert (chart / "values.yaml").exists()
    assert (chart / "templates/deployment.yaml").exists()

    chart_meta = yaml.safe_load((chart / "Chart.yaml").read_text())
    assert chart_meta["name"] == "test-project"


@pytest.mark.parametrize(
    ("cache", "background_tasks"), [("redis", "both"), ("none", "celery"), ("none", "none")]
)
def test_helm_guide_creates_every_config_object_the_pods_read(generate, cache, background_tasks):
    """The chart creates no ConfigMap or Secret, so the README must, before `helm install`."""
    project = generate(
        deployment_targets=["kubernetes"], cache=cache, background_tasks=background_tasks
    )
    k8s = project / "deploy/k8s"
    templates = "".join(p.read_text() for p in (k8s / "helm/test_project/templates").iterdir())
    refs = re.findall(r"(configMapRef|secretRef):\s+name: (.+)", templates)
    assert {name for _, name in refs} == {
        "{{ .Values.envFrom.configMapName }}",
        "{{ .Values.envFrom.secretName }}",
    }
    assert not re.search(r"kind: (ConfigMap|Secret)", templates)

    values = yaml.safe_load((k8s / "helm/test_project/values.yaml").read_text())
    env_from = values["envFrom"]
    readme = (k8s / "README.md").read_text()
    install = readme.index("helm install test-project ./helm/test_project\n")
    helm_section = readme[readme.index("### Using Helm") : install]
    create_secret = f"kubectl create secret generic {env_from['secretName']} "
    create_cm = f"kubectl create configmap {env_from['configMapName']} "
    assert -1 < helm_section.find(create_secret) < helm_section.find(create_cm)
    secret = helm_section[helm_section.index(create_secret) : helm_section.index(create_cm)]
    assert "--from-literal=DJANGO_SECRET_KEY=" in secret
    assert "--from-literal=DATABASE_URL=" in secret

    # Same keys as the Kustomize ConfigMap, minus the Redis URLs these settings never read
    command = readme[readme.index(create_cm) : install]
    literals = dict(re.findall(r"--from-literal=(\w+)=(\S+)", command))
    kustomize = next(r for r in _kustomize_base_resources(project) if r["kind"] == "ConfigMap")
    settings = (project / "config/settings/base.py").read_text()
    expected = {k for k in kustomize["data"] if not k.endswith("_URL") or f'env("{k}"' in settings}
    assert set(literals) == expected
    assert literals["DJANGO_SETTINGS_MODULE"] == "config.settings.prod"
    assert literals["DEBUG"] == "False"
    # The Service name app.fullname gives the release `helm install` creates, and the ingress host
    chart = yaml.safe_load((k8s / "helm/test_project/Chart.yaml").read_text())["name"]
    service = "test-project" if chart in "test-project" else f"test-project-{chart}"
    hosts = literals["DJANGO_ALLOWED_HOSTS"].split(",")
    assert {service, values["ingress"]["hosts"][0]["host"]} <= set(hosts)


def test_helm_web_probes_allow_as_slow_a_start_as_kustomize(generate):
    """On a busy node a cold start takes tens of seconds; an eager liveness probe restarts it."""
    k8s = generate(deployment_targets=["kubernetes"]) / "deploy/k8s"

    def probes(path):
        # The Helm template is not valid YAML, but its probes hold no template actions
        text = path.read_text()
        return yaml.safe_load(
            text[text.index("          livenessProbe:") : text.index("          resources:")]
        )

    helm = probes(k8s / "helm/test_project/templates/deployment.yaml")
    assert helm == probes(k8s / "kustomize/base/deployment.yaml")
    assert helm["livenessProbe"]["initialDelaySeconds"] >= 60


@pytest.mark.parametrize(
    ("dependency_manager", "compile_dependencies"),
    [("uv", r"^ENV .*(\\\n.*)*UV_COMPILE_BYTECODE=1"), ("poetry", r"poetry install .*--compile\b")],
)
def test_production_image_precompiles_bytecode(generate, dependency_manager, compile_dependencies):
    """The image can't write bytecode at run time, so without this every start compiles it all."""
    project = generate(dependency_manager=dependency_manager, background_tasks="temporal")
    dockerfile = (project / "Dockerfile").read_text()

    assert re.search(r"^RUN python -m compileall -q /usr/local/lib/python3\.\d+$", dockerfile, re.M)
    assert re.search(compile_dependencies, dockerfile, re.M)
    project_code = dockerfile.index("RUN python -m compileall -q apps config temporal_app\n")
    assert dockerfile.index("COPY . .\n") < project_code < dockerfile.index("USER appuser")
    # gunicorn keeps its control socket under $HOME
    assert re.search(r"useradd .*-m\b", dockerfile)
    # a recursive chown stores /app twice and lets the web process rewrite its own code
    assert "RUN chown appuser:appuser /app\n" in dockerfile


def test_kubernetes_names_use_dns_safe_slug(generate):
    """Kubernetes rejects underscores in release, host, Secret and image names the docs use."""
    project = generate(deployment_targets=["kubernetes"])
    k8s = project / "deploy/k8s"

    values = yaml.safe_load((k8s / "helm/test_project/values.yaml").read_text())
    assert values["image"]["repository"] == "test-project"
    assert values["ingress"]["hosts"][0]["host"] == "test-project.example.com"
    assert values["ingress"]["tls"] == [
        {"secretName": "test-project-tls", "hosts": ["test-project.example.com"]}
    ]
    readme = (k8s / "README.md").read_text()
    assert "helm install test-project ./helm/test_project\n" in readme
    assert "docker build -t test-project:latest ." in readme
    assert "svc/test-project-web 8000:80\n" in readme
    assert "test_project-" not in readme


def test_infrastructure_names_lowercase_and_hyphenate_the_slug(generate):
    """The slug is a Python identifier, so it can hold uppercase letters and underscores, which
    Kubernetes, AWS and Fly.io names and hostnames reject."""
    project = generate(
        project_slug="My_Shop",
        deployment_targets=["kubernetes", "aws-ecs-fargate", "flyio", "render"],
        media_storage="aws-s3",
    )

    for resource in _kustomize_base_resources(project):
        assert resource["metadata"]["name"].startswith("my-shop-"), resource["kind"]
    chart = project / "deploy/k8s/helm/My_Shop"
    assert yaml.safe_load((chart / "Chart.yaml").read_text())["name"] == "my-shop"
    assert yaml.safe_load((chart / "values.yaml").read_text())["image"]["repository"] == "my-shop"

    ecs = yaml.safe_load((project / ".github/workflows/deploy-ecs.yml").read_text())
    assert ecs["env"]["ECR_REPOSITORY"].startswith("my-shop-${{")
    assert 'default     = "my-shop"' in (project / "deploy/ecs/terraform/variables.tf").read_text()

    assert tomllib.loads((project / "fly.toml").read_text())["app"] == "my-shop"
    assert 'APP_NAME="my-shop"' in (project / "deploy/flyio/deploy.sh").read_text()
    fly = (project / ".github/workflows/deploy-flyio.yml").read_text()
    assert "--app my-shop-staging" in fly
    assert "https://my-shop.fly.dev" in fly

    services = yaml.safe_load((project / "render.yaml").read_text())["services"]
    web = next(service for service in services if service["type"] == "web")
    assert {"key": "AWS_STORAGE_BUCKET_NAME", "value": "my-shop-media"} in web["envVars"]
    render_readme = (project / "deploy/render/README.md").read_text()
    assert "DJANGO_ALLOWED_HOSTS=my-shop.onrender.com\n" in render_readme


def test_render_yaml_is_valid_yaml_with_redis(generate):
    """Test that render.yaml parses as YAML with redis and celery enabled."""
    project = generate(cache="redis", background_tasks="celery", deployment_targets=["render"])

    blueprint = yaml.safe_load((project / "render.yaml").read_text())
    service_types = [s["type"] for s in blueprint["services"]]
    assert service_types == ["web", "redis", "worker"]
    assert "databases" in blueprint


def test_servicemonitor_scrapes_web_service_with_token(generate):
    """The ServiceMonitor selects the web Service's labels and port and sends the token."""
    project = generate(observability_level="full", deployment_targets=["kubernetes"])
    k8s = project / "deploy/k8s"

    monitor = yaml.safe_load((k8s / "monitoring/prometheus-servicemonitor.yaml").read_text())
    service = yaml.safe_load((k8s / "kustomize/base/service.yaml").read_text())
    assert monitor["metadata"]["name"] == "test-project"
    assert (
        monitor["spec"]["selector"]["matchLabels"].items() <= service["metadata"]["labels"].items()
    )
    [endpoint] = monitor["spec"]["endpoints"]
    assert endpoint["port"] in [port["name"] for port in service["spec"]["ports"]]
    assert endpoint["authorization"]["credentials"] == {
        "name": "test-project-secrets",
        "key": "METRICS_TOKEN",
    }


def test_render_root_files_generated(generate):
    """Test that Render creates render.yaml in project root."""
    project = generate(deployment_targets=["render"])

    render_yaml = project / "render.yaml"
    assert render_yaml.exists()

    content = render_yaml.read_text()
    assert "services:" in content


def test_flyio_root_files_generated(generate):
    """Test that Fly.io creates fly.toml in project root."""
    project = generate(deployment_targets=["flyio"])

    fly_toml = project / "fly.toml"
    assert fly_toml.exists()

    content = fly_toml.read_text()
    assert "app =" in content or "[app]" in content


def test_multiple_deployment_targets(generate):
    """Test that multiple deployment targets can be specified."""
    project = generate(deployment_targets=["kubernetes", "render", "flyio", "docker"])

    assert (project / "deploy/k8s").exists()
    assert (project / "deploy/render").exists()
    assert (project / "deploy/flyio").exists()
    assert (project / "render.yaml").exists()
    assert (project / "fly.toml").exists()
    assert (project / "Dockerfile").exists()


def test_no_deployment_targets_excludes_all_deploy_dirs(generate):
    """Test that no deploy directories are created when deployment_targets is empty."""
    project = generate(deployment_targets=[])

    assert not (project / "render.yaml").exists()
    assert not (project / "fly.toml").exists()

    deploy_dir = project / "deploy"
    if deploy_dir.exists():
        for _, dir_name in DEPLOY_DIRECTORIES:
            assert not (deploy_dir / dir_name).exists()


# Media Storage Tests


def test_local_whitenoise_storage(generate):
    """Test local storage with Whitenoise."""
    project = generate(media_storage="local-whitenoise")

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "whitenoise" in content
    assert "STATICFILES_STORAGE" in content or "WhiteNoiseMiddleware" in content


def test_aws_s3_storage_configuration(generate):
    """Test AWS S3 storage configuration."""
    project = generate(media_storage="aws-s3")

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    assert "AWS_" in content
    assert "S3" in content or "s3" in content


# All Features Combination Test


def test_all_features_enabled_generates_successfully(generate):
    """Test that enabling all features generates a valid project."""
    project = generate(
        dependency_manager="uv",
        api_style="both",
        frontend="htmx-tailwind",
        frontend_bundling="vite",  # Explicitly test Vite (the default)
        background_tasks="celery",
        use_channels=True,
        auth_backend="both",
        use_2fa=True,
        use_stripe=True,
        stripe_mode="advanced",
        use_teams=True,
        use_i18n=True,
        cache="redis",
        deployment_targets=["kubernetes"],
        media_storage="aws-s3",
        observability_level="full",
        use_sentry=True,
        use_search="postgres-fts",
    )

    # Project should exist
    assert project.exists()

    # All apps should exist
    assert (project / "apps/api").exists()
    assert (project / "apps/billing").exists()
    assert (project / "apps/core").exists()
    assert (project / "apps/users").exists()

    # All config files should exist
    assert (project / "config/celery.py").exists()
    assert (project / "config/asgi.py").exists()

    # Check settings has all features
    settings = project / "config/settings/base.py"
    content = settings.read_text()

    # API frameworks
    assert "rest_framework" in content
    assert "strawberry" in content

    # Auth
    assert "allauth" in content
    assert "simplejwt" in content or "SIMPLE_JWT" in content

    # Optional features
    assert "django_celery" in content
    assert "channels" in content
    assert "allauth.mfa" in content
    assert "parler" in content

    # Ensure Python syntax is valid
    import py_compile

    for py_file in project.rglob("*.py"):
        py_compile.compile(str(py_file), doraise=True)


# Audit leftover regression tests


def test_billing_decorators_only_in_advanced_mode(generate):
    """Feature-gating decorators depend on advanced-mode models."""
    project = generate(use_stripe=True, stripe_mode="advanced")

    assert (project / "apps/billing/decorators.py").exists()
    assert (project / "tests/billing/test_decorators.py").exists()


def test_billing_decorators_absent_in_basic_mode(generate):
    """Basic mode lacks the models the decorators import."""
    project = generate(use_stripe=True, stripe_mode="basic")

    assert not (project / "apps/billing/decorators.py").exists()
    assert not (project / "tests/billing/test_decorators.py").exists()


def test_gitlab_ci_skips_github_deploy_workflows(generate):
    """GitHub deploy workflows and Dependabot should not generate for GitLab-only CI, and the
    deploy guides should not describe them."""
    project = generate(
        ci_provider="gitlab-ci", deployment_targets=["flyio", "aws-ecs-fargate", "render"]
    )

    assert (project / ".gitlab-ci.yml").exists()
    assert not (project / ".github/workflows/deploy-flyio.yml").exists()
    assert not (project / ".github/workflows/deploy-ecs.yml").exists()
    assert not (project / ".github/dependabot.yml").exists()
    guides = list((project / "deploy").glob("*/README.md"))
    assert len(guides) == 3
    for guide in guides:
        assert "GitHub Actions" not in guide.read_text(), guide


def test_ecs_aws_names_use_hyphenated_slug(generate):
    """ALB, RDS, ElastiCache and S3 names reject underscores, so ECS names
    resources after the slug with hyphens."""
    project = generate(project_slug="my_shop", deployment_targets=["aws-ecs-fargate"])
    ecs = project / "deploy/ecs"

    assert 'default     = "my-shop"' in (ecs / "terraform/variables.tf").read_text()
    assert 'project_name = "my-shop"' in (ecs / "terraform/terraform.tfvars.example").read_text()
    assert 'PROJECT_NAME="my-shop"' in (ecs / "deploy.sh").read_text()
    for path in [ecs / "deploy.sh", *(ecs / "terraform").iterdir()]:
        assert "my_shop" not in path.read_text(), f"{path.name} uses the raw slug"


@pytest.mark.parametrize(
    ("answers", "python_ecosystem", "has_npm"),
    [
        ({"dependency_manager": "uv", "frontend": "nextjs"}, "uv", True),
        ({"dependency_manager": "poetry", "frontend": "htmx-tailwind"}, "pip", True),
        (
            {"dependency_manager": "uv", "frontend": "htmx-tailwind", "frontend_bundling": "cdn"},
            "uv",
            False,
        ),
    ],
)
def test_dependabot_covers_project_ecosystems(generate, answers, python_ecosystem, has_npm):
    """Dependabot watches every manifest the project ships, each with a 7-day cooldown."""
    project = generate(**answers)
    updates = yaml.safe_load((project / ".github/dependabot.yml").read_text())["updates"]

    directories = {u["package-ecosystem"]: u["directory"] for u in updates}
    expected = {python_ecosystem: "/", "docker": "/", "github-actions": "/"}
    if has_npm:
        expected["npm"] = "/frontend"
    assert directories == expected
    assert all(u["cooldown"] == {"default-days": 7} for u in updates)


def test_workflow_actions_pinned_to_commit_sha(template_dir):
    """Every action in this repo's and the template's workflows is pinned to a commit SHA.

    Reads the workflow templates directly so every option branch (Poetry, Sentry) is covered.
    """
    workflows = [
        *(template_dir / ".github/workflows").glob("*.yml"),
        *(template_dir / "template/.github/workflows").glob("*.jinja"),
    ]
    assert len(workflows) > 4

    for workflow in workflows:
        for line in workflow.read_text().splitlines():
            if line.strip().removeprefix("- ").startswith("uses:"):
                assert re.search(r"@[0-9a-f]{40} # v?\d", line), f"{workflow}: {line.strip()}"


def test_jwt_without_api_skips_simplejwt(generate):
    """JWT deps and settings are dead weight without an API."""
    project = generate(auth_backend="jwt", api_style="none")

    assert "simplejwt" not in (project / "pyproject.toml").read_text()
    assert "SIMPLE_JWT" not in (project / "config/settings/base.py").read_text()


def test_gcs_media_storage_configured(generate):
    """GCS backend and settings are wired for gcp-gcs, without a public upload ACL."""
    project = generate(media_storage="gcp-gcs")

    content = (project / "config/settings/base.py").read_text()
    assert "storages.backends.gcloud.GoogleCloudStorage" in content
    assert "GS_BUCKET_NAME" in content
    assert "GS_DEFAULT_ACL" not in content
    assert "google" in (project / "pyproject.toml").read_text()


def test_azure_media_storage_configured(generate):
    """Azure backend and settings are wired for azure-storage, with signed URLs."""
    project = generate(media_storage="azure-storage")

    content = (project / "config/settings/base.py").read_text()
    assert "storages.backends.azure_storage.AzureStorage" in content
    assert "AZURE_ACCOUNT_NAME" in content
    assert "AZURE_URL_EXPIRATION_SECS" in content
    assert "azure" in (project / "pyproject.toml").read_text()


def test_generated_pytest_collects_test_classes(generate):
    """python_classes must not be blanked out or class-based tests never run."""
    project = generate(use_teams=True)

    assert "python_classes" not in (project / "pytest.ini").read_text()


def test_base_template_displays_messages(generate):
    """Views set django.contrib.messages; base.html must render them."""
    project = generate(frontend="none")

    assert "{% for message in messages %}" in (project / "templates/base.html").read_text()


def test_ci_image_scan_reads_a_loaded_image(generate):
    """The SBOM and Trivy steps scan the image the build step loads into the local daemon,
    and the job may upload the SARIF results."""
    project = generate(ci_provider="github-actions")
    ci = yaml.safe_load((project / ".github/workflows/ci.yml").read_text())
    build = ci["jobs"]["build"]
    step = next(s for s in build["steps"] if s.get("name") == "Build Docker image")

    assert step["with"]["load"] is True
    assert build["permissions"]["security-events"] == "write"


def test_workflows_restrict_the_token(generate, template_dir):
    """This repo's and every generated workflow set their token permissions, and no checkout
    leaves the token in .git/config."""
    all_options = yaml.safe_load((template_dir / ".github/all-options.yml").read_text())
    project = generate(all_options)
    generated = sorted((project / ".github/workflows").glob("*.yml"))
    sources = list((template_dir / "template/.github/workflows").glob("*.jinja"))

    assert len(generated) == len(sources)
    for path in [*generated, *(template_dir / ".github/workflows").glob("*.yml")]:
        workflow = yaml.safe_load(path.read_text())
        assert "permissions" in workflow, path.name
        for job in workflow["jobs"].values():
            for step in job.get("steps", []):
                if step.get("uses", "").startswith("actions/checkout@"):
                    assert step.get("with", {}).get("persist-credentials") is False, path.name


def test_ecs_deploy_workflow_docs_match_its_aws_credentials(generate, template_dir):
    """The workflow signs in with stored access keys, so it needs no OIDC token and the docs
    must not promise keyless sign-in."""
    project = generate(deployment_targets=["aws-ecs-fargate"])
    workflow = yaml.safe_load((project / ".github/workflows/deploy-ecs.yml").read_text())
    sign_ins = [
        step["with"]
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if step.get("uses", "").startswith("aws-actions/configure-aws-credentials@")
    ]

    assert sign_ins
    assert all(
        "aws-access-key-id" in sign_in and "role-to-assume" not in sign_in for sign_in in sign_ins
    )
    assert "id-token" not in workflow["permissions"]
    for doc in ("README.md", "USAGE.md"):
        assert "OIDC" not in (template_dir / doc).read_text(), doc
