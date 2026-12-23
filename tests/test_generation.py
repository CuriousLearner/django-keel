"""Functional tests for template project generation."""

import json
import py_compile
import re
import shutil
import subprocess
import tomllib

import pytest
import yaml


# Basic Project Generation Tests


def test_basic_project_generates(generate):
    """Test that a basic project can be generated."""
    project = generate()
    assert project.exists()
    assert (project / "manage.py").exists()
    assert (project / "config").exists()
    assert (project / "apps").exists()


def test_project_has_valid_python_syntax(generate):
    """Test that all generated Python files have valid syntax."""
    project = generate()

    python_files = list(project.rglob("*.py"))
    assert len(python_files) > 0, "No Python files found"

    for py_file in python_files:
        try:
            py_compile.compile(str(py_file), doraise=True)
        except py_compile.PyCompileError as e:
            pytest.fail(f"Syntax error in {py_file}: {e}")


def test_project_has_valid_yaml_files(generate):
    """Test that all generated YAML files are valid."""
    project = generate()

    yaml_files = [
        project / ".pre-commit-config.yaml",
        project / ".github" / "workflows" / "ci.yml",
        project / ".github" / "dependabot.yml",
    ]

    for yaml_file in yaml_files:
        if yaml_file.exists():
            with open(yaml_file) as f:
                try:
                    yaml.safe_load(f)
                except yaml.YAMLError as e:
                    # Show file content for debugging
                    content = yaml_file.read_text()
                    pytest.fail(
                        f"Invalid YAML in {yaml_file}:\n"
                        f"Error: {e}\n"
                        f"Content preview:\n{content[:500]}"
                    )


def test_project_structure_is_correct(generate):
    """Test that the generated project has the expected structure."""
    project = generate()

    expected_dirs = [
        "config",
        "config/settings",
        "apps",
        "apps/core",
        "apps/users",
        "static",
        "media",
        "templates",
    ]

    for dir_path in expected_dirs:
        assert (project / dir_path).exists(), f"Missing directory: {dir_path}"

    expected_files = [
        "manage.py",
        "config/__init__.py",
        "config/settings/__init__.py",
        "config/settings/base.py",
        "config/settings/dev.py",
        "config/settings/prod.py",
        "config/settings/test.py",
        "config/urls.py",
        "config/wsgi.py",
        "apps/core/views.py",
        "apps/users/models.py",
        ".gitignore",
        "README.md",
        "pyproject.toml",
    ]

    for file_path in expected_files:
        assert (project / file_path).exists(), f"Missing file: {file_path}"


def test_project_name_has_validator(template_dir):
    """Test that project_name field has a non-empty validator."""
    copier_yml = template_dir / "copier.yml"

    with open(copier_yml) as f:
        config = yaml.safe_load(f)

    assert "project_name" in config
    assert "validator" in config["project_name"]
    validator = config["project_name"]["validator"]
    assert "project_name" in validator
    assert "empty" in validator.lower() or "not project_name" in validator


def test_project_description_has_validator(template_dir):
    """Test that project_description field has a non-empty validator."""
    copier_yml = template_dir / "copier.yml"

    with open(copier_yml) as f:
        config = yaml.safe_load(f)

    assert "project_description" in config
    assert "validator" in config["project_description"]
    validator = config["project_description"]["validator"]
    assert "project_description" in validator
    assert "empty" in validator.lower() or "not project_description" in validator


def test_punctuation_in_answers_keeps_files_valid(generate):
    """Colons, `#` and apostrophes in free-text answers must not break YAML, TOML or Python."""
    name = "Acme: Tasks"
    description = "Acme: tracking for teams #1, it's great"
    author = "Conan O'Brien"
    project = generate(
        project_name=name,
        project_description=description,
        author_name=author,
        deployment_targets=["kubernetes", "aws-ec2-ansible"],
        background_tasks="temporal",
    )

    class MkdocsLoader(yaml.SafeLoader):
        pass

    # mkdocs.yml references Python callables through `!!python/name` tags.
    MkdocsLoader.add_multi_constructor("tag:yaml.org,2002:python/", lambda *_: None)
    mkdocs = yaml.load((project / "mkdocs.yml").read_text(), Loader=MkdocsLoader)
    assert (mkdocs["site_name"], mkdocs["site_description"], mkdocs["site_author"]) == (
        name,
        description,
        author,
    )
    chart = yaml.safe_load((project / "deploy/k8s/helm/test_project/Chart.yaml").read_text())
    assert chart["description"] == description
    playbook = yaml.safe_load((project / "deploy/ansible/playbooks/deploy.yml").read_text())
    assert playbook[0]["name"] == f"Deploy {name} to EC2"
    pyproject = tomllib.loads((project / "pyproject.toml").read_text())
    assert pyproject["project"]["description"] == description
    assert pyproject["project"]["authors"][0]["name"] == author
    for py_file in project.rglob("*.py"):
        py_compile.compile(str(py_file), doraise=True)


@pytest.mark.parametrize(
    ("question", "value"),
    [
        *[
            ("project_name", f"Acme {c} Tasks")
            for c in ['"', "\\", "{", "}", "$", "`", "<", ">", "\n", "\r"]
        ],
        *[
            ("project_description", f"Acme {c} tracking")
            for c in ['"', "\\", "{", "}", "$", "`", "\n", "\r"]
        ],
        *[("author_name", f"Conan {c} O'Brien") for c in ['"', "\\", "{", "}", "\n", "\r"]],
    ],
)
def test_answers_reject_characters_that_break_generated_files(generate, question, value):
    """Characters no quoting can make safe in every generated file are refused up front."""
    with pytest.raises(ValueError, match="cannot contain"):
        generate(**{question: value})


def _copy(template_dir, dest, answers, **options):
    """Run copier without the `generate` fixture's fixed slug, and return the saved answers."""
    from copier import run_copy

    run_copy(
        str(template_dir),
        str(dest),
        data=answers,
        defaults=True,
        unsafe=True,
        vcs_ref="HEAD",
        skip_tasks=True,
        **options,
    )
    return yaml.safe_load((dest / ".copier-answers.yml").read_text())


@pytest.mark.parametrize(
    "slug", ["café_shop", "проект", "my__shop", "_3d_shop", "_", "_internal", "shop_", "a" * 44]
)
def test_new_projects_reject_slugs_that_give_invalid_infrastructure_names(generate, slug):
    """All are Python identifiers. Image names and hostnames must be ASCII, and RDS identifiers
    must start with a letter and hold no two hyphens in a row. uv refuses a project name that
    starts or ends with an underscore. RDS refuses an instance name over 63 characters, and our
    longest adds "-production-postgres"."""
    with pytest.raises(ValueError, match="Use up to 43 ASCII letters"):
        generate(project_slug=slug)


def test_documented_copier_commands_trust_the_template(template_dir):
    """Copier stops without --trust, because the template runs tasks. For new users, that is the
    first command they try."""
    guides = [*template_dir.glob("*.md"), *(template_dir / "docs").rglob("*.md")]
    # A command can go on over several lines that end in a backslash.
    command_re = re.compile(
        r"^ *(?:time )?copier (?:copy|update|recopy)\b(?:.*\\\n)*.*", re.MULTILINE
    )
    commands = [
        f"{guide.name}: {command}"
        for guide in guides
        for command in command_re.findall(guide.read_text())
    ]
    assert commands
    assert [command for command in commands if "--trust" not in command] == []


def test_default_slug_has_single_underscores(template_dir, temp_dir, copier_answers):
    """The default must pass the validator, since copier stops on one that does not."""
    answers = {**copier_answers, "project_name": "Acme - Tasks"}
    del answers["project_slug"]
    assert _copy(template_dir, temp_dir / "out", answers)["project_slug"] == "acme_tasks"


@pytest.mark.parametrize("name", ["Café Shop", "3D Shop", "Shop" * 11])
def test_slug_has_no_default_when_the_project_name_gives_no_valid_one(
    template_dir, temp_dir, copier_answers, name
):
    """Copier stops on a default the validator refuses, before anyone can type a slug."""
    answers = {**copier_answers, "project_name": name}
    del answers["project_slug"]
    with pytest.raises(ValueError, match='Question "project_slug" is required'):
        _copy(template_dir, temp_dir / "out", answers)


@pytest.mark.parametrize(
    ("slug", "deployment"),
    [
        ("boutique_é", "boutique-é-web"),
        ("acme___tasks", "acme---tasks-web"),
        ("_My_Shop_", "my-shop-web"),
        ("a" * 44, "a" * 44 + "-web"),
    ],
)
def test_existing_projects_keep_a_slug_new_projects_cannot_have(
    template_dir, temp_dir, copier_answers, slug, deployment
):
    """Copier swaps a stored answer the validator refuses for the default, which would rename the
    project and its deployed resources. Updates run with overwrite on, and a recopy does not."""
    from copier import run_recopy

    out = temp_dir / "out"
    answers = {**copier_answers, "project_slug": slug}
    assert _copy(template_dir, out, answers, overwrite=True)["project_slug"] == slug
    run_recopy(str(out), defaults=True, unsafe=True, skip_tasks=True, vcs_ref="HEAD")
    assert yaml.safe_load((out / ".copier-answers.yml").read_text())["project_slug"] == slug
    manifest = temp_dir / "out/deploy/k8s/kustomize/base/deployment.yaml"
    assert yaml.safe_load(manifest.read_text())["metadata"]["name"] == deployment


# Dependency Manager Tests


def test_uv_pyproject_generated(generate):
    """Test that UV pyproject.toml is generated correctly."""
    project = generate(dependency_manager="uv")
    pyproject = project / "pyproject.toml"

    assert pyproject.exists()
    content = pyproject.read_text()
    assert "[project]" in content
    assert "dependencies" in content
    assert '"django~=' in content


def test_poetry_pyproject_generated(generate):
    """Test that Poetry pyproject.toml is generated correctly."""
    project = generate(dependency_manager="poetry")
    pyproject = project / "pyproject.toml"

    assert pyproject.exists()
    content = pyproject.read_text()
    assert "[tool.poetry]" in content
    assert "[tool.poetry.dependencies]" in content
    assert "django" in content


@pytest.mark.parametrize(
    ("dependency_manager", "django_pin"),
    [("uv", '"django~=5.2.0",'), ("poetry", 'django = "~=5.2.0"')],
)
def test_django_pinned_to_chosen_series(generate, dependency_manager, django_pin):
    """Choosing 5.2 must install 5.2.x; a bare `>=5.2` resolves to the newest Django."""
    project = generate(dependency_manager=dependency_manager, django_version="5.2")
    assert django_pin in (project / "pyproject.toml").read_text()


@pytest.mark.parametrize("django_version", ["5.2", "6.0"])
def test_python_315_rejects_unsupported_django(generate, django_version):
    """Django 5.2 and 6.0 do not support Python 3.15, so copier refuses the combination."""
    with pytest.raises(ValueError, match=f"Django {django_version} does not support Python 3.15"):
        generate(python_version="3.15", django_version=django_version)


@pytest.mark.parametrize("background_tasks", ["celery", "both"])
def test_django_61_rejects_celery(generate, background_tasks):
    """django-celery-beat 2.9.0 requires Django<6.1, so the combination can't install."""
    with pytest.raises(ValueError, match=r"django-celery-beat does not support Django 6\.1"):
        generate(django_version="6.1", background_tasks=background_tasks)


def test_python_315_defaults_pick_django_61_without_celery(template_dir, temp_dir):
    """Python 3.15 implies Django 6.1, so the background_tasks default must skip Celery.

    Driven with defaults=True so the copier.yml default expressions actually run.
    """
    from copier import run_copy

    dest = temp_dir / "py315"
    run_copy(
        str(template_dir),
        str(dest),
        data={
            "project_name": "T",
            "project_slug": "t_app",
            "project_description": "t",
            "author_name": "A",
            "author_email": "a@b.com",
            "python_version": "3.15",
        },
        defaults=True,
        unsafe=True,
        vcs_ref="HEAD",
    )

    pyproject = (dest / "pyproject.toml").read_text()
    assert '"django~=6.1.0",' in pyproject
    assert "celery" not in pyproject


def test_poetry_whitenoise_unconditional(generate):
    """whitenoise is required by base settings regardless of media storage."""
    project = generate(dependency_manager="poetry", media_storage="aws-s3")
    content = (project / "pyproject.toml").read_text()
    assert "whitenoise" in content
    assert "package-mode = false" in content


def test_poetry_justfile_uses_poetry_run(generate):
    """Justfile recipes must run tools through the poetry venv."""
    project = generate(dependency_manager="poetry")
    content = (project / "Justfile").read_text()
    assert "poetry run pytest" in content
    assert "poetry run python manage.py migrate" in content


def test_uv_ci_installs_dev_extras(generate):
    """CI needs --all-extras so ruff/ty/pytest from the dev extra are installed."""
    project = generate(dependency_manager="uv", ci_provider="github-actions")
    content = (project / ".github/workflows/ci.yml").read_text()
    assert "uv sync --all-extras" in content


@pytest.mark.parametrize(
    ("dependency_manager", "entry"),
    [("uv", "uv run --extra dev ty check"), ("poetry", "poetry run ty check")],
)
def test_precommit_runs_ty_in_project_env(generate, dependency_manager, entry):
    """ty resolves Django and the stubs from the project environment, not an isolated hook env."""
    project = generate(dependency_manager=dependency_manager)
    config = yaml.safe_load((project / ".pre-commit-config.yaml").read_text())
    hooks = {hook["id"]: hook for repo in config["repos"] for hook in repo["hooks"]}
    assert hooks["ty"]["entry"] == entry


def test_uv_project_applies_release_cooldown(generate):
    """uv must only resolve releases older than the 7-day supply-chain cooldown."""
    project = generate(dependency_manager="uv")
    pyproject = tomllib.loads((project / "pyproject.toml").read_text())
    assert pyproject["tool"]["uv"]["exclude-newer"] == "7 days"


@pytest.mark.parametrize("dep_manager", ["uv", "poetry"])
def test_coverage_targets_apps_and_config(generate, dep_manager):
    """Coverage must measure apps/config (where code lives), from one config location."""
    project = generate(dependency_manager=dep_manager)
    pyproject = (project / "pyproject.toml").read_text()
    assert 'source = ["apps", "config"]' in pyproject
    # pytest.ini is the single canonical pytest config
    assert "[tool.pytest.ini_options]" not in pyproject
    assert (project / "pytest.ini").exists()


@pytest.mark.parametrize("dep_manager", ["uv", "poetry"])
def test_django_stubs_ext_is_a_runtime_dependency(generate, dep_manager):
    """Settings call django_stubs_ext.monkeypatch(); prod installs skip dev deps."""
    project = generate(dependency_manager=dep_manager)
    data = tomllib.loads((project / "pyproject.toml").read_text())
    runtime = (
        data["project"]["dependencies"]
        if dep_manager == "uv"
        else data["tool"]["poetry"]["dependencies"]
    )
    assert any(dep.startswith("django-stubs-ext") for dep in runtime)

    settings = (project / "config/settings/base.py").read_text()
    assert "django_stubs_ext.monkeypatch()" in settings


# API Style Tests


def test_drf_api_generated(generate):
    """Test that DRF API configuration is correct."""
    project = generate(api_style="drf")

    # Check settings
    settings = project / "config/settings/base.py"
    content = settings.read_text()
    assert "rest_framework" in content
    assert "drf_spectacular" in content
    assert "django_filters" in content
    assert "corsheaders" in content

    # Check API app exists
    assert (project / "apps/api").exists()
    assert (project / "apps/api/urls.py").exists()
    assert (project / "apps/api/views.py").exists()


def test_graphql_api_generated(generate):
    """Test that GraphQL API configuration is correct."""
    project = generate(api_style="graphql-strawberry")

    settings = project / "config/settings/base.py"
    content = settings.read_text()
    assert "strawberry" in content

    # config/urls.py includes apps.api.urls, so it must exist for graphql-only
    assert (project / "apps/api/urls.py").exists()

    # Schema must use the modern strawberry-graphql-django API (issue #73)
    schema = (project / "apps/api/schema.py").read_text()
    assert "from strawberry.django import auto" not in schema
    assert "import strawberry_django" in schema


def test_both_apis_generated(generate):
    """Test that both DRF and GraphQL can coexist."""
    project = generate(api_style="both")

    settings = project / "config/settings/base.py"
    content = settings.read_text()
    assert "rest_framework" in content
    assert "strawberry" in content


def test_no_api_excludes_frameworks(generate):
    """Test that no API style excludes API frameworks."""
    project = generate(api_style="none")

    settings = project / "config/settings/base.py"
    content = settings.read_text()
    assert "rest_framework" not in content
    assert "strawberry" not in content


# Frontend Option Tests


def test_htmx_frontend_templates_generated(generate):
    """Test that HTMX frontend generates templates with Vite (default)."""
    project = generate(frontend="htmx-tailwind")

    templates_dir = project / "templates"
    assert (templates_dir / "base.html").exists()

    base_html = (templates_dir / "base.html").read_text()
    assert "{% block" in base_html
    # Vite is the default, so check for vite tags
    assert "django_vite" in base_html
    assert "vite_asset" in base_html

    # Vite frontend files should exist
    frontend_dir = project / "frontend"
    assert (frontend_dir / "package.json").exists()
    assert (frontend_dir / "vite.config.js").exists()
    assert (frontend_dir / "src/styles.css").exists()
    assert "ignore-scripts=true" in (frontend_dir / ".npmrc").read_text()

    # Check Django settings include django_vite
    settings = project / "config" / "settings" / "base.py"
    settings_content = settings.read_text()
    assert "django_vite" in settings_content
    assert "DJANGO_VITE" in settings_content


def test_htmx_frontend_cdn_mode(generate):
    """Test that HTMX frontend with CDN mode uses CDN links."""
    project = generate(frontend="htmx-tailwind", frontend_bundling="cdn")

    templates_dir = project / "templates"
    base_html = (templates_dir / "base.html").read_text()
    assert "{% block" in base_html
    assert "tailwindcss" in base_html
    assert "htmx" in base_html
    # Should not have vite tags
    assert "django_vite" not in base_html

    # CDN mode should NOT create frontend build files
    frontend_dir = project / "frontend"
    assert not (frontend_dir / "package.json").exists()
    assert not (frontend_dir / "vite.config.js").exists()
    assert not (frontend_dir / "src/styles.css").exists()
    assert not (frontend_dir / ".npmrc").exists()


def test_nextjs_frontend_generated(generate):
    """Test that Next.js frontend generates a runnable minimal App Router app."""
    project = generate(frontend="nextjs")

    frontend_dir = project / "frontend"
    assert frontend_dir.exists()
    assert (frontend_dir / "README.md").exists()

    # A runnable app, not a bare README stub: package.json + app/ entrypoints.
    package_json = frontend_dir / "package.json"
    assert package_json.exists()
    pkg = json.loads(package_json.read_text())
    assert pkg["scripts"]["dev"] == "next dev"
    for dep in ("next", "react", "react-dom"):
        assert dep in pkg["dependencies"]
    assert (frontend_dir / "app/layout.js").exists()
    assert (frontend_dir / "app/page.js").exists()
    assert "ignore-scripts=true" in (frontend_dir / ".npmrc").read_text()


def test_nextjs_wired_into_compose(generate):
    """The nextjs frontend must run as a compose service; htmx must not add it."""
    nextjs = yaml.safe_load(
        (generate(project_slug="nx_next", frontend="nextjs") / "docker-compose.yml").read_text()
    )
    assert "nextjs" in nextjs["services"]
    assert "127.0.0.1:3000:3000" in nextjs["services"]["nextjs"]["ports"]

    htmx = yaml.safe_load(
        (
            generate(project_slug="nx_htmx", frontend="htmx-tailwind") / "docker-compose.yml"
        ).read_text()
    )
    assert "nextjs" not in htmx["services"]


def test_no_frontend_has_minimal_templates(generate):
    """Test that no frontend option has minimal templates."""
    project = generate(frontend="none")

    templates_dir = project / "templates"
    # Should have directory but minimal content
    assert templates_dir.exists()
    # base.html is always shipped (teams/billing templates extend it),
    # but without frontend-specific assets
    assert (templates_dir / "base.html").exists()
    assert "tailwindcss" not in (templates_dir / "base.html").read_text()
    # Frontend-specific pages should not exist
    assert not (templates_dir / "core/index.html").exists()


# Auth Backend Tests


def test_allauth_configuration(generate):
    """Test that allauth is configured correctly."""
    project = generate(auth_backend="allauth")

    settings = project / "config/settings/base.py"
    content = settings.read_text()

    # Check allauth packages
    assert "allauth" in content
    assert "allauth.account" in content
    assert "allauth.socialaccount" in content

    # Check middleware
    assert "allauth.account.middleware.AccountMiddleware" in content

    # Check sites framework
    assert "django.contrib.sites" in content

    # Check new settings format
    assert "ACCOUNT_LOGIN_METHODS" in content


def test_jwt_configuration(generate):
    """Test that JWT is configured correctly."""
    project = generate(auth_backend="jwt")

    settings = project / "config/settings/base.py"
    content = settings.read_text()
    assert "simplejwt" in content or "SIMPLE_JWT" in content


@pytest.mark.parametrize(
    "needs_login",
    [
        {"use_teams": True},
        {"use_stripe": True},
        {"api_style": "graphql-strawberry"},
        {"api_style": "both"},
    ],
)
def test_jwt_alone_refused_for_new_projects_that_need_a_login(generate, temp_dir, needs_login):
    """Team and billing pages need a login page, and GraphQL does not accept JWTs."""
    with pytest.raises(ValueError, match="JWT alone has no login page"):
        generate(auth_backend="jwt", **needs_login)
    assert not (temp_dir / "test_project").exists()


def test_existing_projects_keep_jwt_alone_and_are_warned(
    template_dir, tmp_path, copier_answers, capsys
):
    """Copier swaps a refused stored answer for the default, so refusing it for an existing
    project would silently move it to allauth."""
    from copier import run_copy, run_recopy, run_update

    def commit_all(repo):
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
        for args in (["init"], ["add", "-A"], ["-c", "commit.gpgsign=false", "commit", "-m", "x"]):
            subprocess.run([*git, *args], cwd=repo, check=True, capture_output=True)

    # The real questions, with only the answers file to render
    template = tmp_path / "template"
    (template / "template").mkdir(parents=True)
    shutil.copy(template_dir / "copier.yml", template)
    shutil.copy(template_dir / "template/.copier-answers.yml.jinja", template / "template")
    commit_all(template)

    project = tmp_path / "project"
    # overwrite skips the refusal, which stands in for a project generated before it existed
    answers = {**copier_answers, "auth_backend": "jwt", "use_teams": True}
    run_copy(
        str(template),
        str(project),
        data=answers,
        vcs_ref="HEAD",
        defaults=True,
        unsafe=True,
        overwrite=True,
        skip_tasks=True,
    )
    commit_all(project)
    capsys.readouterr()

    run_update(
        str(project), vcs_ref="HEAD", defaults=True, unsafe=True, overwrite=True, skip_tasks=True
    )

    saved = yaml.safe_load((project / ".copier-answers.yml").read_text())
    assert (saved["auth_backend"], saved["use_teams"]) == ("jwt", True)
    assert "WARNING: this project uses auth_backend=jwt" in capsys.readouterr().err

    # Unlike an update, a recopy runs without overwrite
    run_recopy(str(project), vcs_ref="HEAD", defaults=True, unsafe=True, skip_tasks=True)

    saved = yaml.safe_load((project / ".copier-answers.yml").read_text())
    assert (saved["auth_backend"], saved["use_teams"]) == ("jwt", True)
    assert "WARNING: this project uses auth_backend=jwt" in capsys.readouterr().err


def test_both_auth_backends(generate):
    """Test that both auth backends can coexist."""
    project = generate(auth_backend="both")

    settings = project / "config/settings/base.py"
    content = settings.read_text()
    assert "allauth" in content
    assert "simplejwt" in content or "SIMPLE_JWT" in content


# Devcontainer Tests


def test_devcontainer_files_exist(generate):
    """Test that devcontainer files are always generated."""
    project = generate()
    assert (project / ".devcontainer/devcontainer.json").exists()
    assert (project / ".devcontainer/docker-compose.devcontainer.yml").exists()


def test_devcontainer_json_is_valid_minimal(generate):
    """Test that devcontainer.json is valid JSON with minimal options."""
    project = generate(
        cache="none",
        frontend="none",
        background_tasks="none",
        observability_level="minimal",
    )
    content = (project / ".devcontainer/devcontainer.json").read_text()
    config = json.loads(content)
    assert config["service"] == "web"
    assert 8000 in config["forwardPorts"]
    assert "redis:6379" not in config["forwardPorts"]


@pytest.mark.parametrize(
    "frontend,dev_server", [("htmx-tailwind", "vite:5173"), ("nextjs", "nextjs:3000")]
)
def test_devcontainer_json_is_valid_all_options(generate, frontend, dev_server):
    """Ports served outside the web container forward from the compose service that
    serves them ("service:port"), and every forwarded port has a label."""
    project = generate(
        cache="redis",
        frontend=frontend,
        background_tasks="temporal",
        observability_level="full",
    )
    content = (project / ".devcontainer/devcontainer.json").read_text()
    config = json.loads(content)
    services = yaml.safe_load((project / "docker-compose.yml").read_text())["services"]

    forwards = config["forwardPorts"]
    assert {"redis:6379", dev_server, "temporal:7233", "jaeger:16686"} <= set(forwards)
    for forward in forwards:
        if forward != 8000:
            name, port = forward.split(":")
            assert any(p.endswith(f":{port}") for p in services[name]["ports"]), forward
    assert set(config["portsAttributes"]) == {str(p) for p in forwards}


def test_devcontainer_compose_override_is_valid_yaml(generate):
    """Test that the devcontainer compose override is valid YAML."""
    project = generate()
    content = (project / ".devcontainer/docker-compose.devcontainer.yml").read_text()
    config = yaml.safe_load(content)
    assert config["services"]["web"]["command"] == "sleep infinity"


def test_answers_file_records_every_answer(generate, copier_answers, template_dir):
    """copier update re-asks with the recorded answers as defaults, so an answer missing
    from .copier-answers.yml silently resets to the template default, and it finds the
    template through _src_path, which must be the source the project came from."""
    project = generate(frontend="htmx-tailwind", frontend_bundling="cdn", django_version="5.2")
    answers = yaml.safe_load((project / ".copier-answers.yml").read_text())
    assert answers["_src_path"] == str(template_dir)
    assert answers["frontend_bundling"] == "cdn"
    assert str(answers["django_version"]) == "5.2"
    assert set(copier_answers) <= set(answers)


def test_generation_writes_uv_lockfile(template_dir, temp_dir, capfd):
    """The Docker build installs from uv.lock, so generation must create it."""
    from copier import run_copy

    dest = temp_dir / "locked"
    run_copy(
        str(template_dir),
        str(dest),
        data={
            "project_name": "T",
            "project_slug": "t_app",
            "project_description": "t",
            "author_name": "A",
            "author_email": "a@b.com",
            "project_type": "api",
        },
        defaults=True,
        unsafe=True,
        vcs_ref="HEAD",
    )

    assert (dest / "uv.lock").is_file()
    assert "COPY pyproject.toml uv.lock ./" in (dest / "Dockerfile").read_text()
    assert "does not have an extra" not in capfd.readouterr().err


def test_compose_env_file_is_optional(generate):
    """A fresh project ships only .env.example, so the compose services must
    mark env_file: .env as required: false; otherwise the devcontainer (and a
    plain `docker compose up`) fails before anything can create .env."""
    project = generate(background_tasks="celery")
    compose = yaml.safe_load((project / "docker-compose.yml").read_text())
    web_env_file = compose["services"]["web"]["env_file"]
    assert web_env_file == [{"path": ".env", "required": False}]


def test_compose_db_volume_uses_postgres_18_layout(generate):
    """postgres:18+ images keep PGDATA under /var/lib/postgresql/<major>/docker
    and refuse to start while /var/lib/postgresql/data is a mount, so the data
    volume must be mounted at /var/lib/postgresql."""
    project = generate()
    compose = yaml.safe_load((project / "docker-compose.yml").read_text())
    assert compose["services"]["db"]["volumes"] == ["postgres_data:/var/lib/postgresql"]


@pytest.mark.parametrize("frontend,dev_server", [("htmx-tailwind", "vite"), ("nextjs", "nextjs")])
def test_compose_services_publish_on_localhost(generate, frontend, dev_server):
    """Docker publishes ports on every interface by default, past host firewalls, so every
    service, such as Postgres (committed password), Redis (no password), Mailpit
    (password-reset links) and the DEBUG app, must publish on 127.0.0.1 only."""
    project = generate(frontend=frontend, background_tasks="both", observability_level="full")
    services = yaml.safe_load((project / "docker-compose.yml").read_text())["services"]
    published = {name: svc["ports"] for name, svc in services.items() if "ports" in svc}

    assert {"web", "db", "redis", "mailpit", dev_server, "temporal", "jaeger"} <= set(published)
    for name, ports in published.items():
        for port in ports:
            assert port.startswith("127.0.0.1:"), f"{name} publishes {port} on all interfaces"


def test_devcontainer_installs_dev_extras(generate):
    """The uv post-create step must install the dev extra (ruff, pytest, ty),
    matching the repo's `uv sync --all-extras` convention; plain `uv sync` skips
    optional-dependencies and leaves the devcontainer without dev tooling."""
    project = generate(dependency_manager="uv")
    config = json.loads((project / ".devcontainer/devcontainer.json").read_text())
    assert "uv sync --all-extras" in config["postCreateCommand"]


@pytest.mark.parametrize("dependency_manager", ["uv", "poetry"])
def test_devcontainer_interpreter_path(generate, dependency_manager):
    """Both dependency managers resolve to the in-project venv interpreter."""
    project = generate(dependency_manager=dependency_manager)
    config = json.loads((project / ".devcontainer/devcontainer.json").read_text())
    interpreter = config["customizations"]["vscode"]["settings"]
    assert interpreter["python.defaultInterpreterPath"] == "/app/.venv/bin/python"


def test_devcontainer_project_name_with_special_chars(generate):
    """Test that project_name with quotes/special chars produces valid JSON."""
    project = generate(project_name="Acme: O'Brien's Project")
    content = (project / ".devcontainer/devcontainer.json").read_text()
    config = json.loads(content)
    assert config["name"] == "Acme: O'Brien's Project"


# License Tests


@pytest.mark.parametrize(
    "license_choice,expected_phrase",
    [
        ("MIT", "MIT License"),
        ("Apache-2.0", "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION"),
        ("GPL-3.0", "GNU GENERAL PUBLIC LICENSE"),
        ("BSD-3-Clause", "Redistribution and use in source and binary forms"),
        ("Proprietary", "Proprietary"),
    ],
)
def test_license_content(generate, license_choice, expected_phrase):
    """Test that each license choice generates the correct license text."""
    project = generate(license=license_choice)

    content = (project / "LICENSE").read_text()
    assert expected_phrase in content
    assert "would go here" not in content  # no placeholder bodies


# Ansible Deployment Tests


def test_ansible_playbook_preserves_runtime_variables(generate):
    """Test that ansible runtime variables are not consumed by copier."""
    project = generate(deployment_targets=["aws-ec2-ansible"])

    playbook = project / "deploy/ansible/playbooks/deploy.yml"
    content = playbook.read_text()
    assert yaml.safe_load(content)  # valid YAML after rendering
    assert '"{{ app_user }}"' in content
    assert "{{ app_dir }}" in content
    assert "{{ git_repo }}" in content
    assert "test_project" in content  # copier vars still rendered


# Option-coverage tests (previously untested option values)


def test_ci_provider_both_generates_both_pipelines(generate):
    """ci_provider=both must generate GitHub Actions and GitLab CI files."""
    project = generate(ci_provider="both")

    assert (project / ".github/workflows/ci.yml").exists()
    assert (project / ".gitlab-ci.yml").exists()


def test_background_tasks_both_generates_celery_and_temporal(generate):
    """background_tasks=both must wire both Celery and Temporal."""
    project = generate(background_tasks="both")

    assert (project / "config/celery.py").exists()
    assert (project / "temporal_app").exists()


def test_use_sops_generates_config_scaffold(generate):
    """use_sops=true must generate the .sops.yaml config scaffold."""
    project = generate(use_sops=True)

    assert (project / ".sops.yaml").exists()


def test_git_repository_url_is_rendered(generate):
    """A non-empty git_repository_url must reach the generated README."""
    url = "https://github.com/acme/widget"
    project = generate(git_repository_url=url)

    assert url in (project / "README.md").read_text()
    assert f"({url}/issues)" in (project / "CONTRIBUTING.md").read_text()
    assert f"[0.1.0]: {url}/releases/tag/v0.1.0" in (project / "CHANGELOG.md").read_text()


@pytest.mark.parametrize("url", ["", "git@github.com:acme/widget.git"])
def test_repository_links_omitted_without_web_url(generate, url):
    """Links need an http(s) repository URL; author_name is not an account."""
    project = generate(git_repository_url=url)

    contributing = (project / "CONTRIBUTING.md").read_text()
    assert "/issues)" not in contributing
    assert "github.com/Test Author" not in contributing
    assert "[0.1.0]:" not in (project / "CHANGELOG.md").read_text()


@pytest.mark.parametrize(
    ("project_type", "api_app_installed", "frontend_marker"),
    [
        ("api", True, None),
        ("web-app", False, "templates/core/index.html"),
        ("saas", True, "frontend/README.md"),
    ],
)
def test_project_type_drives_smart_defaults(
    template_dir, temp_dir, project_type, api_app_installed, frontend_marker
):
    """project_type must drive the api_style/frontend smart defaults.

    Driven with defaults=True (not the pinned test answers) so the copier.yml
    default expressions actually run.
    """
    from copier import run_copy

    dest = temp_dir / project_type
    run_copy(
        str(template_dir),
        str(dest),
        data={
            "project_name": "T",
            "project_slug": "t_app",
            "project_description": "t",
            "author_name": "A",
            "author_email": "a@b.com",
            "project_type": project_type,
        },
        defaults=True,
        unsafe=True,
        vcs_ref="HEAD",
        skip_tasks=True,
    )

    base_settings = (dest / "config/settings/base.py").read_text()
    assert ('"apps.api"' in base_settings) is api_app_installed
    if frontend_marker:
        assert (dest / frontend_marker).exists()


# Migration Tests
#
# Guards two boot/CI-fatal regressions: teams/billing shipping no migrations
# (makemigrations --check fails, migrate creates no tables), and the users
# initial migration recording a stale manager (makemigrations wants a 0002).


def test_teams_migrations_shipped(generate):
    """Teams app ships an initial migration so `migrate` creates its tables."""
    project = generate(use_teams=True)

    migrations = project / "apps/teams/migrations"
    assert (migrations / "__init__.py").exists()
    assert (migrations / "0001_initial.py").exists()
    content = (migrations / "0001_initial.py").read_text()
    for model in ("Team", "TeamMember", "TeamInvitation"):
        assert f'name="{model}"' in content


@pytest.mark.parametrize(
    ("stripe_mode", "expected_models"),
    [
        ("advanced", ("PlanConfiguration", "UsageRecord", "SubscriptionMetadata")),
        ("basic", ("StripeCustomer", "Subscription")),
    ],
)
def test_billing_migrations_shipped(generate, stripe_mode, expected_models):
    """Billing ships the initial migration matching the selected stripe mode."""
    project = generate(use_teams=True, use_stripe=True, stripe_mode=stripe_mode)

    migrations = project / "apps/billing/migrations"
    assert (migrations / "__init__.py").exists()
    content = (migrations / "0001_initial.py").read_text()
    for model in expected_models:
        assert f'name="{model}"' in content


def test_teams_migration_gates_stripe_fields(generate):
    """Teams migration must gate the stripe fields on use_stripe, like the model.

    Team.stripe_customer_id / stripe_subscription_id / subscription_status are
    gated on use_stripe in the model; the migration must match or
    makemigrations --check wants a RemoveField.
    """
    with_stripe = generate(project_slug="teamstripe", use_teams=True, use_stripe=True)
    without_stripe = generate(project_slug="teamnostripe", use_teams=True, use_stripe=False)

    with_content = (with_stripe / "apps/teams/migrations/0001_initial.py").read_text()
    without_content = (without_stripe / "apps/teams/migrations/0001_initial.py").read_text()

    assert "stripe_customer_id" in with_content
    assert "stripe_customer_id" not in without_content


def test_advanced_billing_migration_gates_teams(generate):
    """Advanced billing migration must not reference teams when teams is off.

    The SubscriptionMetadata.team FK is gated on use_teams in the model, so the
    migration (dependency + field) must be gated too, or migrate hits
    NodeNotFoundError and makemigrations --check wants a RemoveField.
    """
    with_teams = generate(
        project_slug="withteams",
        use_stripe=True,
        stripe_mode="advanced",
        use_teams=True,
    )
    without_teams = generate(
        project_slug="noteams",
        use_stripe=True,
        stripe_mode="advanced",
        use_teams=False,
    )

    with_content = (with_teams / "apps/billing/migrations/0001_initial.py").read_text()
    without_content = (without_teams / "apps/billing/migrations/0001_initial.py").read_text()

    assert '("teams", "0001_initial")' in with_content
    assert 'to="teams.team"' in with_content
    assert "teams" not in without_content


def test_disabled_feature_apps_are_absent(generate):
    """Teams/billing/api apps are gated at the directory level.

    With the feature off the whole app dir (and its migrations) must be absent,
    not shipped as dead files or an empty ``migrations/`` dir.
    """
    project = generate(use_teams=False, use_stripe=False, api_style="none")

    assert not (project / "apps/teams").exists()
    assert not (project / "apps/billing").exists()
    assert not (project / "apps/api").exists()
    # apps that always ship are unaffected
    assert (project / "apps/users").exists()
    assert (project / "apps/core").exists()


def test_users_initial_migration_has_no_stale_manager(generate):
    """Users 0001 must not record a manager, or makemigrations wants a 0002."""
    project = generate()

    content = (project / "apps/users/migrations/0001_initial.py").read_text()
    assert "managers=" not in content
    assert "django.contrib.auth.models" not in content
