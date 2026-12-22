"""Fly.io deploy config: fly.toml, deploy/flyio/deploy.sh and the GitHub Actions deploy workflow."""

import gzip
import json
import os
import re
import shlex
import subprocess
import tomllib
from pathlib import Path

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
    assert '"$APP_NAME-db"' in cleanup
    assert "|| true" not in cleanup  # a failed delete must not be reported as removed
    for name in ("preview", "cleanup-preview"):  # neither can read FLY_API_TOKEN
        assert "head.repo.full_name == github.repository" in jobs[name]["if"]
        # not github.actor, which is whoever merged the pull request
        assert "pull_request.user.login != 'dependabot[bot]'" in jobs[name]["if"]
        # one at a time, or a cleanup would miss what a running preview job creates after it
        assert jobs[name]["concurrency"]["group"] == "flyio-preview-${{ github.event.number }}"


def test_flyio_deploys_to_one_app_do_not_overlap(generate):
    jobs = _workflow(generate(**FLY))["jobs"]
    for environment in ("staging", "production"):
        assert jobs[f"deploy-{environment}"]["concurrency"] == {
            "group": f"deploy-flyio-{environment}",
            "cancel-in-progress": False,
        }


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


# A stand-in for flyctl: the app, its databases and its secrets come from the environment.
FAKE_FLY = """#!/bin/sh
printf '%s\\n' "$*" >> "$FLY_LOG"
case "$1 $2" in
  "status --app") [ "$FAKE_STATUS" = ok ] || [ -f "$FLY_LOG.created" ] ;;
  "apps create") [ "$FAKE_STATUS" = missing ] && touch "$FLY_LOG.created" ;;
  "secrets list") echo "NAME DIGEST"; for s in $FAKE_SECRETS; do echo "$s abc"; done ;;
  "apps list"|"postgres list"|"redis list")
    [ "$FAKE_LIST" != error ] || exit 1
    echo " NAME"; for d in $FAKE_DATABASES; do echo " $d  org"; done ;;
  "redis status") echo "Private URL | redis://default:pw@fly-test-project-redis.upstash.io:6379" ;;
  "certs show") [ -n "$FAKE_CERT" ] || [ -f "$FLY_LOG.cert" ] ;;
  "certs add") [ -z "$FAKE_CERT" ] && touch "$FLY_LOG.cert" ;;
  "ssh console") case "$*" in
    *printenv*) echo "postgres://user:pw@db.internal:5432/app" ;;
    *dumpdata*) echo "No machine specified, using 1234 in region iad"; echo '[{"pk": 1}]' ;;
  esac ;;
esac
"""


def _run_fly_deploy(project, tmp_path, status, secrets="", databases="", args=(), **extra_env):
    """Run deploy.sh against FAKE_FLY and return the fly commands it ran, and its exit code."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "fly").write_text(FAKE_FLY)
    (bin_dir / "fly").chmod(0o755)
    log = tmp_path / "fly.log"
    log.write_text("")
    Path(f"{log}.created").unlink(missing_ok=True)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "FLY_LOG": str(log),
        "FAKE_STATUS": status,
        "FAKE_SECRETS": secrets,
        "FAKE_DATABASES": databases,
        **extra_env,
    }
    result = subprocess.run(
        ["bash", "deploy/flyio/deploy.sh", *(args or ("--env", "staging"))],
        cwd=project,
        capture_output=True,
        text=True,
        env=env,
    )
    return log.read_text().splitlines(), result.returncode


SET_UP = (
    "DATABASE_URL REDIS_URL CELERY_BROKER_URL DJANGO_SECRET_KEY",
    "test-project-db test-project-redis",
)


def test_flyio_deploy_script_can_be_run_again(generate, tmp_path):
    """A run that dies after `apps create` is repaired by the next one, a finished app keeps
    its secrets, and a failing `fly status` stops the run instead of rotating the secret key."""
    project = generate(**FLY, use_sentry=True, use_stripe=True, stripe_mode="basic")
    # other projects' databases, listed from every org the user belongs to
    look_alikes = "coffee-test-project-db coffee-test-project-redis test-project-db-old"

    calls, code = _run_fly_deploy(
        project,
        tmp_path,
        "missing",
        "",
        look_alikes,
        SENTRY_DSN="https://dsn",
        STRIPE_LIVE_PUBLIC_KEY="pk",
        STRIPE_LIVE_SECRET_KEY="sk",
        STRIPE_WEBHOOK_SECRET="wh",
    )
    assert code == 0
    assert any(c.startswith("apps create test-project") for c in calls)
    # all in one call: a later separate call that failed would never be retried
    secret_calls = [c for c in calls if "DJANGO_SECRET_KEY=" in c]
    assert len(secret_calls) == 1
    for name in ("SENTRY_DSN=", "STRIPE_LIVE_SECRET_KEY=", "STRIPE_WEBHOOK_SECRET="):
        assert name in secret_calls[0], name
    assert not [
        c
        for c in calls
        if c.startswith("secrets set") and c not in secret_calls and "REDIS_URL=" not in c
    ]

    # the app exists, nothing else does: fly status succeeds for an app with no Machines
    calls, code = _run_fly_deploy(project, tmp_path, "ok", "", look_alikes)
    assert code == 0
    assert not any(c.startswith("apps create") for c in calls)
    for step in ("postgres create", "postgres attach", "redis create", "secrets set REDIS_URL="):
        assert any(c.startswith(step) for c in calls), step
    assert any(c.startswith("secrets set DJANGO_SECRET_KEY=") for c in calls)

    calls, code = _run_fly_deploy(project, tmp_path, "ok", *SET_UP)
    assert code == 0
    created = ("apps create", "postgres create", "postgres attach", "redis create")
    assert not [c for c in calls if c.startswith(created)]
    assert not [c for c in calls if c.startswith("secrets set")]
    assert any(c.startswith("deploy --app test-project") for c in calls)

    # fly status fails on a network error, and apps create then fails on the taken name
    calls, code = _run_fly_deploy(project, tmp_path, "error", *SET_UP)
    assert code != 0
    assert not [c for c in calls if c.startswith(("secrets set", "deploy"))]


def test_flyio_scripts_make_the_secret_key_without_django(generate):
    """The python on PATH in a uv project usually can't import Django."""
    files = _fly_files(generate(**FLY))
    files["docs"] = (Path(__file__).parent.parent / "docs/deployment/flyio.md").read_text()
    for name in ("deploy.sh", "setup_env.sh", "README.md", "docs"):
        assert "django.core" not in files[name], name
        assert "import secrets; print(secrets.token_urlsafe(50))" in files[name], name


def test_flyio_preview_setup_can_be_retried(generate):
    """Each part of a preview is created only if missing, and the secret key is set once."""
    steps = _workflow(generate(**FLY))["jobs"]["preview"]["steps"]
    run = next(s for s in steps if s.get("name") == "Create or update preview app")["run"]
    assert "else" not in run  # no single exists/missing branch that skips the rest
    assert 'SECRETS=$(flyctl secrets list --app "$APP_NAME")' in run
    for secret in ("DATABASE_URL", "REDIS_URL", "DJANGO_SECRET_KEY"):
        assert f'if ! grep -qw {secret} <<<"$SECRETS"; then' in run, secret
    # an exact name match, since grep -w also finds coffee-shop-pr-5-db for shop-pr-5-db
    assert 'grep -qw "$APP_NAME' not in run
    for kind in ("db", "redis"):
        assert f'awk -v name="$APP_NAME-{kind}" \'$1 == name' in run, kind
    # create prints the superuser password and the Redis URL, and Actions logs can be public
    assert "--volume-size 1 > /dev/null" in run  # the end of postgres create
    assert "--no-replicas > /dev/null" in run  # the end of redis create


def test_flyio_backups_use_commands_that_work_on_the_cluster(generate):
    """`fly postgres backup` needs `backup enable` and a 512MB primary; `fly redis attach`
    doesn't exist."""
    manage_db = (generate(**FLY) / "deploy/flyio/manage_db.sh").read_text()
    commands = [line for line in manage_db.splitlines() if not line.lstrip().startswith("#")]
    assert not [line for line in commands if "postgres backup" in line]
    assert "pg_dump" in manage_db
    docs = (Path(__file__).parent.parent / "docs/deployment/flyio.md").read_text()
    assert "redis attach" not in docs
    assert "Plan: Free" not in docs
    # neither exists in current flyctl: `postgres status` prints help and exits 1
    assert not [line for line in commands if "postgres status" in line or "--command" in line]


def test_flyio_only_a_failed_deploy_or_health_check_rolls_back(generate):
    """The SSH checks run after the rollback step, so a dropped connection can't undo a healthy
    release, and the rollback replaces Machines one by one with health checks."""
    steps = _workflow(generate(**FLY))["jobs"]["deploy-production"]["steps"]
    names = [s.get("name") for s in steps]
    rollback = steps[names.index("Rollback on failure")]
    before = "\n".join(s.get("run", "") for s in steps[: steps.index(rollback)])
    assert "curl -f" in before
    assert "ssh console" not in before
    assert "--strategy immediate" not in rollback["run"]
    ssh = steps[names.index("Check the release over SSH")]
    assert steps.index(ssh) > steps.index(rollback)
    assert "if" not in ssh  # skipped after a failure, so it never checks a rolled-back release
    assert '-C "python manage.py migrate --check"' in ssh["run"]
    assert "::warning::" in next(s for s in steps if s.get("id") == "previous")["run"]


def test_flyio_ssh_commands_need_no_shell(generate):
    """`ssh console -C` splits its argument and starts no shell, so `migrate | grep` passed `|`
    to Django, which exited non-zero and rolled back every good production deploy."""
    files = _fly_files(project := generate(**FLY))
    files["manage_db.sh"] = (project / "deploy/flyio/manage_db.sh").read_text()
    files["docs"] = (Path(__file__).parent.parent / "docs/deployment/flyio.md").read_text()
    payloads = [
        (name, match[1])
        for name, text in files.items()
        for match in re.finditer(
            r"""ssh console\b.*?(?:-C|--command)[ =]*("(?:\\.|[^"\\])*"|'[^']*'|\S+)""",
            text.replace("\\\n", " "),
        )
    ]
    assert {"manage_db.sh", "deploy-flyio.yml"} <= {name for name, _ in payloads}
    for name, quoted in payloads:
        payload = shlex.split(quoted)[0]
        if shlex.split(payload)[:2] != ["sh", "-c"]:
            assert not re.search(r"[|<>;]|&&|\$\(", payload), f"{name}: {payload}"


def test_flyio_deploys_keep_the_machine_count(generate, tmp_path):
    """`scale count 2` sets an exact number, so it shrank an app scaled to five on each deploy."""
    project = generate(**FLY)
    assert "scale count" not in (project / ".github/workflows/deploy-flyio.yml").read_text()
    calls, code = _run_fly_deploy(project, tmp_path, "ok", *SET_UP, args=("--env", "production"))
    assert code == 0
    assert not [c for c in calls if c.startswith("scale")]


def test_flyio_deploy_script_uses_a_database_hosted_elsewhere(generate, tmp_path):
    """With DATABASE_URL and REDIS_URL set, no second, billed cluster is created."""
    calls, code = _run_fly_deploy(generate(**FLY), tmp_path, "ok", SET_UP[0], "")
    assert code == 0
    assert not [c for c in calls if c.startswith(("postgres", "redis"))]


@pytest.mark.parametrize("cert", ["", "yes"])
def test_flyio_custom_domain_can_be_deployed_again(generate, tmp_path, cert):
    """`certs add` fails when the certificate exists, so it runs only when it doesn't."""
    args = ("--env", "staging", "--custom-domain", "example.com")
    calls, code = _run_fly_deploy(
        generate(**FLY), tmp_path, "ok", *SET_UP, args=args, FAKE_CERT=cert
    )
    assert code == 0
    assert ("certs add example.com --app test-project" in calls) is not bool(cert)


def _run_fly_script(project, tmp_path, command, stdin="", fake=None, **stubs):
    """Run a deploy/flyio script with FAKE_FLY and other stub commands first on PATH."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for name, body in {"fly": FAKE_FLY, "sleep": "#!/bin/sh\n", **stubs}.items():
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)
    log = tmp_path / "fly.log"
    log.write_text("")
    path = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
    env = {**os.environ, "PATH": path, "FLY_LOG": str(log), "FAKE_STATUS": "ok"}
    env.update(fake or {})
    return subprocess.run(
        ["bash", *command], cwd=project, input=stdin, capture_output=True, text=True, env=env
    )


def test_flyio_scripts_are_executable(generate):
    """The guide runs them as ./deploy/flyio/<script>."""
    project = generate(**FLY)
    for script in ("deploy.sh", "manage_db.sh", "setup_env.sh"):
        assert os.access(project / "deploy/flyio" / script, os.X_OK), script


def _move_to_lhr(project):
    fly_toml = project / "fly.toml"
    # flyctl writes this file with single quotes
    fly_toml.write_text(fly_toml.read_text().replace('"iad"', "'lhr'"))


def _regions(calls):
    """The region that each fly command which places something was given."""
    return {
        call.split(" --")[0]: re.findall(r"region (\S+)", call)
        for call in calls
        if call.startswith(("postgres create", "redis create", "deploy"))
    }


@pytest.mark.parametrize(
    ("environment", "edited", "args", "region"),
    [
        ("staging", False, (), "iad"),
        ("production", True, (), "lhr"),
        ("production", True, ("--region", "syd"), "syd"),
    ],
)
def test_flyio_deploy_script_keeps_everything_in_one_region(
    generate, tmp_path, environment, edited, args, region
):
    """The app runs in fly.toml's primary_region, but its database and Redis went to iad or to
    the region given to the script."""
    project = generate(**FLY)
    if edited:
        _move_to_lhr(project)
    args = ("--env", environment, *args)
    calls, code = _run_fly_deploy(project, tmp_path, "missing", args=args)
    assert code == 0
    assert _regions(calls) == {
        "postgres create": [region],
        "redis create": [region],
        "deploy": [region],
    }


@pytest.mark.parametrize(
    ("command", "typed", "region"),
    [
        # app, environment, region, new key, no domain
        ("setup", "\n\n\ny\n", "lhr"),
        ("setup", "\n\nsyd\ny\n", "syd"),
        ("template", "", "lhr"),
    ],
)
def test_flyio_env_file_sets_the_region_of_everything(generate, tmp_path, command, typed, region):
    """An empty region means the one in fly.toml. Both kinds of env file said iad."""
    project = generate(**FLY)
    _move_to_lhr(project)
    _run_fly_script(project, tmp_path, ["deploy/flyio/setup_env.sh", command], typed)
    deploy = "source .env.fly && bash deploy/flyio/deploy.sh"
    assert _run_fly_script(project, tmp_path, ["-c", deploy]).returncode == 0
    regions = _regions((tmp_path / "fly.log").read_text().splitlines())
    assert regions == {"postgres create": [region], "redis create": [region], "deploy": [region]}


def test_flyio_preview_databases_are_in_the_region_of_the_app(generate, tmp_path):
    project = generate(**FLY)
    _move_to_lhr(project)
    steps = _workflow(project)["jobs"]["preview"]["steps"]
    run = next(s for s in steps if s.get("name") == "Create or update preview app")["run"]
    fake = {"APP_NAME": "test-project-pr-5"}
    result = _run_fly_script(project, tmp_path, ["-e", "-c", run], fake=fake, flyctl=FAKE_FLY)
    assert result.returncode == 0, result.stderr
    regions = _regions((tmp_path / "fly.log").read_text().splitlines())
    assert regions == {"postgres create": ["lhr"], "redis create": ["lhr"]}


DUMP_END = "--\n-- PostgreSQL database dump complete\n--\n"


def test_flyio_database_script_reports_failed_restores_and_backups(generate, tmp_path):
    """psql exits 0 after SQL errors unless ON_ERROR_STOP is set, and a failed pg_dump left an
    empty file that looked like a backup."""
    project = generate(**FLY)
    script = "deploy/flyio/manage_db.sh"
    (project / "bad.sql").write_text(f"not sql;\n{DUMP_END}")
    # like psql: SQL errors only change the exit code with ON_ERROR_STOP
    psql = """#!/bin/sh
cat > /dev/null
case "$*" in *"ON_ERROR_STOP=1 --single-transaction"*) exit 3 ;; esac
"""
    result = _run_fly_script(project, tmp_path, [script, "restore"], "yes\nbad.sql\n", psql=psql)
    assert result.returncode != 0
    assert "restored successfully" not in result.stdout

    pg_dump = "#!/bin/sh\nexit 1\n"
    result = _run_fly_script(project, tmp_path, [script, "backup"], pg_dump=pg_dump)
    assert result.returncode != 0
    assert not list((project / "backups").iterdir())


@pytest.mark.parametrize("compress", [False, True])
def test_flyio_restore_checks_the_backup_first(generate, tmp_path, compress):
    """A file cut at a line end is valid SQL and restored some of the rows with exit 0, and
    servers before 17 reject the transaction_timeout that pg_dump 17+ writes."""
    project = generate(**FLY)
    received = tmp_path / "received.sql"
    psql = f"#!/bin/sh\ncat > '{received}'\n"
    # enough rows to overflow a pipe, one of them not valid UTF-8
    rows = b"INSERT INTO t VALUES ('caf\xe9');\n" * 20_000
    dump = b"SET lock_timeout = 0;\nSET transaction_timeout = 0;\n" + rows

    def restore(content):
        (project / "b.sql").write_bytes(gzip.compress(content) if compress else content)
        command = ["deploy/flyio/manage_db.sh", "restore"]
        return _run_fly_script(project, tmp_path, command, "yes\nb.sql\n", psql=psql)

    result = restore(dump)
    assert result.returncode != 0
    assert "restored successfully" not in result.stdout
    assert not received.exists()

    assert restore(dump + DUMP_END.encode()).returncode == 0
    assert received.read_bytes() == b"SET lock_timeout = 0;\n" + rows + DUMP_END.encode()


@pytest.mark.parametrize(
    ("tasks", "secrets", "warned"),
    [
        ("celery", "REDIS_URL", True),
        ("celery", "REDIS_URL CELERY_BROKER_URL", False),
        ("none", "REDIS_URL", False),
    ],
)
def test_flyio_deploy_script_warns_about_a_missing_broker(
    generate, tmp_path, tasks, secrets, warned
):
    """With REDIS_URL already set, nothing sets CELERY_BROKER_URL and Celery uses localhost."""
    project = generate(deployment_targets=["flyio"], cache="redis", background_tasks=tasks)
    fake = {"FAKE_SECRETS": f"DATABASE_URL DJANGO_SECRET_KEY {secrets}"}
    result = _run_fly_script(project, tmp_path, ["deploy/flyio/deploy.sh"], fake=fake)
    assert result.returncode == 0
    assert ("CELERY_BROKER_URL is not set" in result.stdout) is warned


def test_flyio_export_is_valid_json_with_several_machines(generate, tmp_path):
    """fly writes "No machine specified, using ..." to stdout, ahead of the fixture."""
    project = generate(**FLY)
    _run_fly_script(project, tmp_path, ["deploy/flyio/manage_db.sh"], "11\n")
    (export,) = (project / "backups").glob("*_data_*.json")
    assert json.loads(export.read_text()) == [{"pk": 1}]


def test_flyio_apply_leaves_out_empty_values(generate, tmp_path):
    """The template file starts with empty values, and applying them blanked the live secrets."""
    project = generate(**FLY, use_sentry=True, use_stripe=True, stripe_mode="basic")
    script = "deploy/flyio/setup_env.sh"
    _run_fly_script(project, tmp_path, [script, "template"])
    env_file = project / ".env.fly"
    env_file.write_text(env_file.read_text().replace("SENTRY_DSN=''", 'SENTRY_DSN="https://it\'s"'))
    assert _run_fly_script(project, tmp_path, [script, "apply"]).returncode == 0
    (applied,) = [
        c for c in (tmp_path / "fly.log").read_text().splitlines() if c.startswith("secrets set")
    ]
    assert applied == (
        "secrets set DJANGO_SETTINGS_MODULE=config.settings.prod DEBUG=False "
        "SENTRY_ENVIRONMENT=production SENTRY_DSN=https://it's --app test-project"
    )


def test_flyio_setup_keeps_typed_values_as_they_are(generate, tmp_path):
    """apply runs .env.fly as shell code, so an unquoted `$` changed the value or ran a command."""
    project = generate(**FLY, use_sentry=True, media_storage="local-whitenoise")
    script = "deploy/flyio/setup_env.sh"
    key = r"""k3$-a$$b$#c $(touch pwned) `touch pwned` "it's" b\\s\n! & {a,b} *"""
    # defaults for app, environment and region, own key, no domain, Sentry DSN
    typed = f"\n\n\nn{key}\n\n~/dsn:~/x\n"
    result = _run_fly_script(project, tmp_path, [script, "setup"], typed)
    assert result.returncode == 0, result.stderr
    assert _run_fly_script(project, tmp_path, [script, "apply"]).returncode == 0
    applied = (tmp_path / "fly.log").read_text()
    assert f" DJANGO_SECRET_KEY={key} DJANGO_ALLOWED_HOSTS=" in applied
    assert " SENTRY_DSN=~/dsn:~/x --app" in applied
    assert not (project / "pwned").exists()


@pytest.mark.parametrize(
    ("live", "domain", "applied"),
    [
        ("DJANGO_SECRET_KEY DJANGO_ALLOWED_HOSTS", "", []),
        (
            "DJANGO_SECRET_KEY DJANGO_ALLOWED_HOSTS",
            "example.com",
            ["DJANGO_ALLOWED_HOSTS=test-project.fly.dev,example.com,www.example.com"],
        ),
        ("DJANGO_SECRET_KEY", "", ["DJANGO_ALLOWED_HOSTS=test-project.fly.dev"]),
        ("", "", ["DJANGO_SECRET_KEY=typed", "DJANGO_ALLOWED_HOSTS=test-project.fly.dev"]),
    ],
)
def test_flyio_apply_keeps_the_key_and_hosts_of_a_live_app(
    generate, tmp_path, live, domain, applied
):
    """A new key signs everyone out, and the default host takes a custom domain offline."""
    project = generate(**FLY)
    script = "deploy/flyio/setup_env.sh"
    _run_fly_script(project, tmp_path, [script, "setup"], f"\n\n\nntyped\n{domain}\n")
    result = _run_fly_script(project, tmp_path, [script, "apply"], fake={"FAKE_SECRETS": live})
    assert result.returncode == 0, result.stderr
    calls = (tmp_path / "fly.log").read_text().splitlines()
    assert [c for c in calls if c.startswith("secrets set")] == [
        " ".join(
            [
                "secrets set DJANGO_SETTINGS_MODULE=config.settings.prod DEBUG=False",
                *applied,
                "--app test-project",
            ]
        )
    ]
    assert ("fly secrets set DJANGO_SECRET_KEY=" in result.stdout) is bool(live)


def test_flyio_apply_changes_nothing_when_it_cannot_read_the_secrets(generate, tmp_path):
    project = generate(**FLY)
    script = "deploy/flyio/setup_env.sh"
    _run_fly_script(project, tmp_path, [script, "setup"], "\n\n\ny\n")
    fly = '#!/bin/sh\necho "$*" >> "$FLY_LOG"\n[ "$1 $2" != "secrets list" ]\n'
    assert _run_fly_script(project, tmp_path, [script, "apply"], fly=fly).returncode != 0
    assert "secrets set" not in (tmp_path / "fly.log").read_text()


def test_flyio_template_does_not_replace_an_env_file(generate, tmp_path):
    """.env.fly can hold the only copy of typed secrets."""
    project = generate(**FLY)
    env_file = project / ".env.fly"
    command = ["deploy/flyio/setup_env.sh", "template"]
    assert _run_fly_script(project, tmp_path, command).returncode == 0
    assert env_file.stat().st_mode & 0o777 == 0o600
    assert "$(" not in env_file.read_text()  # the heredoc is quoted, so nothing expands
    env_file.write_text("mine")
    assert _run_fly_script(project, tmp_path, command).returncode != 0
    assert env_file.read_text() == "mine"


def test_flyio_setup_keeps_the_previous_answers(generate, tmp_path):
    """Running setup for a second app replaces .env.fly."""
    project = generate(**FLY)
    (project / ".env.fly").write_text("mine")
    command = ["deploy/flyio/setup_env.sh", "setup"]
    assert _run_fly_script(project, tmp_path, command, "\n\n\ny\n").returncode == 0
    assert (project / ".env.fly.bak").read_text() == "mine"
    assert "APP_NAME='test-project'" in (project / ".env.fly").read_text()


@pytest.mark.parametrize(
    ("listed", "status", "deleted"),
    [
        ("", "", []),
        ("coffee-test-project-pr-5 test-project-pr-55-db", "", []),
        ("test-project-pr-5-db", "", ["apps destroy test-project-pr-5-db --yes"]),
        (
            "test-project-pr-5 test-project-pr-5-db test-project-pr-5-redis",
            "",
            [
                "apps destroy test-project-pr-5 --yes",
                "apps destroy test-project-pr-5-db --yes",
                "redis destroy test-project-pr-5-redis --yes",
            ],
        ),
        ("test-project-pr-5", "error", []),
    ],
)
def test_flyio_cleanup_deletes_what_is_left_of_a_preview(
    generate, tmp_path, listed, status, deleted
):
    """Deleting something that doesn't exist fails, so a preview that is already gone turned the
    job red on every run. A list that fails says nothing about what is left, so it stays red."""
    project = generate(**FLY)
    steps = _workflow(project)["jobs"]["cleanup-preview"]["steps"]
    run = next(s for s in steps if s.get("name") == "Delete preview app")["run"]
    run = run.replace("${{ github.event.number }}", "5")
    destroy = (
        """  *" destroy") case " $FAKE_DATABASES " in *" $3 "*) ;; *) exit 1 ;; esac ;;\nesac\n"""
    )
    flyctl = FAKE_FLY.removesuffix("esac\n") + destroy
    fake = {"FAKE_DATABASES": listed, "FAKE_LIST": status}
    result = _run_fly_script(project, tmp_path, ["-e", "-c", run], fake=fake, flyctl=flyctl)
    assert (result.returncode != 0) is bool(status)
    calls = (tmp_path / "fly.log").read_text().splitlines()
    assert [c for c in calls if "destroy" in c] == deleted


@pytest.mark.parametrize("use_sentry", [True, False])
def test_flyio_sentry_release_is_optional(generate, use_sentry):
    """Sentry is on by default, so a deploy must not fail because no auth token is configured.
    The release step needs full history once a token is set."""
    project = generate(**FLY, use_sentry=use_sentry)
    job = _workflow(project)["jobs"]["deploy-production"]
    release = [s for s in job["steps"] if s.get("name") == "Create Sentry release"]
    assert len(release) == use_sentry
    assert ("SENTRY_AUTH_TOKEN" in job["env"]) is use_sentry
    assert (job["steps"][0]["with"].get("fetch-depth") == 0) is use_sentry
    if use_sentry:
        assert release[0]["if"] == "success() && env.SENTRY_AUTH_TOKEN != ''"
        assert release[0]["with"]["release"] == "${{ github.sha }}"

    # errors belong to that release only if the image carries the same name, and the
    # Dockerfile reads no other build argument
    build_args = re.findall(
        r"--build-arg (.+?) \\\n",
        (project / ".github/workflows/deploy-flyio.yml").read_text(),
    )
    assert build_args == ["SENTRY_RELEASE=${{ github.sha }}"] * (2 * use_sentry)


def test_flyio_staging_errors_are_not_reported_as_production(generate, tmp_path):
    """Production settings call the Sentry environment "production" unless told otherwise."""
    calls, code = _run_fly_deploy(
        generate(**FLY, use_sentry=True), tmp_path, "missing", SENTRY_DSN="https://key@o1.test/1"
    )
    assert code == 0
    (secrets,) = [c for c in calls if c.startswith("secrets set DJANGO_SECRET_KEY")]
    assert "SENTRY_ENVIRONMENT=staging" in secrets


def test_flyio_exports_in_one_session_get_their_own_file(generate, tmp_path):
    """The file name was made once at startup, so a second export replaced the first."""
    project = generate(**FLY)
    # the stub clock moves on with every call
    date = f"#!/bin/sh\necho >> '{tmp_path}/n'\nwc -l < '{tmp_path}/n' | tr -d ' '\n"
    _run_fly_script(project, tmp_path, ["deploy/flyio/manage_db.sh"], "11\n\n11\n", date=date)
    assert len(list((project / "backups").glob("*_data_*.json"))) == 2
