"""The EC2 Ansible playbook has to work on a fresh host: checks for the playbook and the systemd
units it installs."""

import jinja2
import pytest
import yaml
from jinja2.nativetypes import NativeEnvironment


ANSIBLE = {"deployment_targets": ["aws-ec2-ansible"]}


def _play(project):
    return yaml.safe_load((project / "deploy/ansible/playbooks/deploy.yml").read_text())[0]


def _tasks(play):
    return {task["name"]: task for task in play["tasks"]}


def _render(source, play, **extra):
    """Render like Ansible does with the play's vars; an undefined variable raises."""
    env = jinja2.Environment(undefined=jinja2.StrictUndefined)
    return env.from_string(source).render(play["vars"], **extra)


def _loop(task, play):
    """The rendered items of a task's loop, which may be a list or an expression giving one."""
    items = task["loop"]
    if isinstance(items, str):
        env = NativeEnvironment(undefined=jinja2.StrictUndefined)
        items = env.from_string(items).render(play["vars"])
    return [_render(item, play) for item in items]


def _unit(project, play, name=None):
    unit = project / f"deploy/ansible/templates/{name or play['vars']['app_name']}.service.j2"
    return _render(unit.read_text(), play)


def test_ansible_can_become_the_app_user(generate):
    """Becoming an unprivileged user from a non-root login needs setfacl; cloud images lack it."""
    tasks = _tasks(_play(generate(**ANSIBLE)))
    assert "acl" in tasks["Install system dependencies"]["apt"]["name"]


def test_ansible_clone_target_is_not_the_app_users_home(generate):
    """useradd copies /etc/skel into a new home, and git won't clone into a non-empty directory."""
    play = _play(generate(**ANSIBLE))
    home = _tasks(play)["Create application user"]["user"].get("home")
    assert home is None or _render(home, play) != play["vars"]["app_dir"]


@pytest.mark.parametrize("dependency_manager", ["uv", "poetry"])
def test_ansible_service_runs_the_server_from_the_project_virtualenv(generate, dependency_manager):
    """The dependency install creates app_dir/.venv; the unit and manage.py tasks run from it."""
    project = generate(dependency_manager=dependency_manager, **ANSIBLE)
    play = _play(project)
    tasks = _tasks(play)
    install = tasks["Install Python dependencies"]
    assert "uv sync" in install["shell"] or (
        install["environment"]["POETRY_VIRTUALENVS_IN_PROJECT"] == "true"
    )
    unit = _unit(project, play).splitlines()
    exec_start = next(line for line in unit if line.startswith("ExecStart="))
    assert exec_start.startswith(f"ExecStart={play['vars']['app_dir']}/.venv/bin/")
    for name in ("Run database migrations", "Collect static files"):
        assert tasks[name]["command"].startswith("{{ app_dir }}/.venv/bin/python ")


@pytest.mark.parametrize("use_channels", [True, False])
def test_ansible_service_type_matches_the_server(generate, use_channels):
    """Only gunicorn reports readiness, so Type=notify would restart daphne in a loop."""
    project = generate(use_channels=use_channels, **ANSIBLE)
    assert ("Type=notify" in _unit(project, _play(project))) == (not use_channels)


def test_ansible_app_gets_its_settings(generate):
    """systemd and the manage.py tasks get the hosts, database URL and secret key from app_env."""
    project = generate(**ANSIBLE)
    play = _play(project)
    tasks = _tasks(play)
    required = {"DJANGO_SECRET_KEY", "DJANGO_ALLOWED_HOSTS", "DATABASE_URL"}
    assert required <= set(play["vars"]["app_env"])
    env_file = _render(tasks["Write app environment file"]["copy"]["dest"], play)
    assert f"EnvironmentFile={env_file}" in _unit(project, play).splitlines()
    for name in ("Run database migrations", "Collect static files"):
        assert tasks[name]["environment"] == "{{ app_env }}"


def test_ansible_vite_bundle_is_built_before_collectstatic(generate):
    """static/dist is gitignored, so pages using vite_asset fail unless the playbook builds it."""
    project = generate(frontend="htmx-tailwind", frontend_bundling="vite", **ANSIBLE)
    names = list(_tasks(_play(project)))
    assert names.index("Build frontend assets") < names.index("Collect static files")


def test_ansible_installs_the_locked_dependencies(generate):
    """A plain uv sync rewrites a stale uv.lock in the checkout, and the next git update fails on
    that local change; --locked stops the deploy instead."""
    tasks = _tasks(_play(generate(dependency_manager="uv", **ANSIBLE)))
    assert "--locked" in tasks["Install Python dependencies"]["shell"].split()


def test_ansible_template_sources_exist(generate):
    """Ansible looks up a template's src in the playbook's directory and its templates/ folder."""
    project = generate(background_tasks="celery", **ANSIBLE)
    play = _play(project)
    playbook_dir = project / "deploy/ansible/playbooks"
    for task in play["tasks"]:
        if "template" not in task:
            continue
        for item in _loop(task, play) if "loop" in task else [None]:
            src = _render(task["template"]["src"], play, item=item)
            assert (playbook_dir / src).is_file() or (playbook_dir / "templates" / src).is_file()


@pytest.mark.parametrize("background_tasks", ["celery", "both", "none"])
def test_ansible_runs_celery_worker_and_beat(generate, background_tasks):
    """Queued tasks need a worker and periodic ones beat, on the database scheduler the other
    targets use. Both run like the app: from the virtualenv, with its settings."""
    project = generate(background_tasks=background_tasks, **ANSIBLE)
    play = _play(project)
    tasks = _tasks(play)
    env_file = _render(tasks["Write app environment file"]["copy"]["dest"], play)
    celery = f"ExecStart={play['vars']['app_dir']}/.venv/bin/celery -A config "
    units = {}
    for name in _loop(tasks["Configure systemd service"], play):
        unit = _unit(project, play, name).splitlines()
        assert f"EnvironmentFile={env_file}" in unit
        exec_start = next(line for line in unit if line.startswith("ExecStart="))
        if exec_start.startswith(celery):
            units[exec_start.removeprefix(celery).split()[0]] = unit
    if background_tasks == "none":
        assert not units
        return
    assert set(units) == {"worker", "beat"}
    beat = next(line for line in units["beat"] if line.startswith("ExecStart="))
    assert "--scheduler django_celery_beat.schedulers:DatabaseScheduler" in beat
    # The pool processes die on SIGTERM mid-task; the main process waits for running tasks
    assert "KillMode=mixed" in units["worker"]


def test_ansible_deploy_restarts_every_service(generate):
    """Each deploy's code and settings reach only the services the restart handler restarts."""
    play = _play(generate(background_tasks="celery", **ANSIBLE))
    tasks = _tasks(play)
    services = _loop(tasks["Configure systemd service"], play)
    restart = next(h for h in play["handlers"] if h["name"] == "restart application")
    assert set(services) <= set(_loop(tasks["Start and enable services"], play))
    assert _loop(restart, play) == services
