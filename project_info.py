"""Facts about the project itself (Git, scripts, CI, sprint board, architecture)."""
import os
import shutil
# Justification: only fixed, read-only git commands are executed.
import subprocess  # nosec B404

from config import BASE_DIR

_GIT_ALLOWED = {
    ("rev-parse", "--abbrev-ref", "HEAD"),
    ("rev-parse", "--short", "HEAD"),
    ("log", "-n", "10", "--format=%h%x1f%an%x1f%ar%x1f%s"),
    ("status", "--porcelain"),
    ("branch", "--format=%(refname:short)"),
    ("remote", "get-url", "origin"),
    ("check-ignore", ".env"),
}


def _git(args, allow_empty=False):
    git = shutil.which("git")
    key = tuple(args)
    if not git or key not in _GIT_ALLOWED or not os.path.isdir(os.path.join(BASE_DIR, ".git")):
        return None
    try:
        out = subprocess.run([git, *args], cwd=BASE_DIR, capture_output=True,  # nosec B603
                             text=True, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    val = out.stdout.rstrip("\r\n")
    return val if (val or allow_empty) else None


def git_info():
    available = os.path.isdir(os.path.join(BASE_DIR, ".git"))
    branch = _git(["rev-parse", "--abbrev-ref", "HEAD"])
    commit = _git(["rev-parse", "--short", "HEAD"])
    raw_log = _git(["log", "-n", "10", "--format=%h%x1f%an%x1f%ar%x1f%s"])
    commits = []
    if raw_log:
        for line in raw_log.splitlines():
            parts = line.split("\x1f")
            if len(parts) == 4:
                commits.append({
                    "hash": parts[0],
                    "author": parts[1],
                    "when": parts[2],
                    "message": parts[3],
                })
    raw_branches = _git(["branch", "--format=%(refname:short)"])
    branches = [b.strip() for b in raw_branches.splitlines() if b.strip()] if raw_branches else []

    raw_status = _git(["status", "--porcelain"], allow_empty=True)
    changes = []
    if raw_status:
        for line in raw_status.splitlines():
            if len(line) >= 4:
                changes.append({"status": line[:2].strip() or "M", "path": line[3:]})

    env_ignored = _git(["check-ignore", ".env"], allow_empty=True) is not None
    remote_url = _git(["remote", "get-url", "origin"])
    return {
        "repository": available,
        "branch": branch or "UNAVAILABLE",
        "commit": commit or "UNAVAILABLE",
        "branches": branches,
        "commits": commits,
        "latest_commit": commits[0] if commits else None,
        "changes": changes,
        "working_tree_clean": available and bool(commit) and not changes,
        "env_ignored": env_ignored,
        "remote_url": remote_url or "NOT CONFIGURED",
    }


def _exists(*parts):
    return os.path.exists(os.path.join(BASE_DIR, *parts))


def scripts_status():
    return [{"name": n, "present": _exists(n)} for n in ("run.sh", "run.bat")]


def ci_status():
    return {
        "workflow_present": _exists(".github", "workflows", "ci.yml"),
        "status": "CONFIGURED" if _exists(".github", "workflows", "ci.yml") else "NOT IMPLEMENTED",
        "steps": ["flake8 .", "bandit -r . -ll -x ./venv,./tests", "python -m pytest -v", "behave"],
        "triggers": ["push", "pull_request"],
        "remote_status": "NOT QUERIED (no live GitHub result is claimed)",
    }


def containerization():
    return {
        "dockerfile_present": _exists("Dockerfile"),
        "docker": "NOT DEPLOYED",
        "kubernetes": "NOT DEPLOYED",
        "openshift": "NOT DEPLOYED",
        "note": "Architecture explanation only. The app runs as a local Flask process.",
    }


def env_info(settings):
    return {
        "environment": settings["APP_ENV"],
        "secret_configured": True,
        "secret_source": settings["SECRET_SOURCE"],
        "max_request_bytes": settings["MAX_CONTENT_LENGTH"],
        "storage": "in-memory SQLite" if settings["DB_PATH"] == ":memory:" else "SQLite file",
        "stateless": True,
        "cloud_deployed": False,
        "ai_provider": "SambaNova Cloud" if settings.get("AI_ENABLED") else "Offline Hybrid NLP",
        "ai_model": settings.get("SAMBANOVA_MODEL", "gemma-4-31B-it"),
        "ai_key_configured": bool(settings.get("SAMBANOVA_API_KEY")),
    }


def sprint_board():
    def item(title, done=True):
        return {"title": title, "done": done}

    return [
        {"name": "Sprint 1 - Foundations", "status": "DONE",
         "goal": "Flask skeleton, NLP engine, storage",
         "items": [item("Flask app factory"), item("Rule-based NLP engine"), item("SQLite storage")]},
        {"name": "Sprint 2 - Security and SRE", "status": "DONE",
         "goal": "Protect input and measure reliability",
         "items": [item("XSS/SQLi shield"), item("Golden signals"), item("JSON audit logs")]},
        {"name": "Sprint 3 - Quality and Automation", "status": "DONE",
         "goal": "Test and automate",
         "items": [item("pytest + behave BDD"), item("GitHub Actions workflow"),
                   item("run.sh / run.bat")]},
        {"name": "Backlog", "status": "PLANNED",
         "goal": "Future enhancements",
         "items": [item("Dockerfile and container image", False),
                   item("Trained ML sentiment model", False),
                   item("Real Scrum tool integration", False)]},
    ]


def architecture():
    return [
        {"module": "app.py", "role": "Flask routes, request pipeline, JSON envelope"},
        {"module": "security.py", "role": "Validation, XSS/SQLi/URL shield, OWASP headers"},
        {"module": "ai_client.py", "role": "Persistent-session SambaNova real-time LLM client"},
        {"module": "nlp_engine.py", "role": "Hybrid AI + generalizing offline Naive Bayes & rules"},
        {"module": "storage.py", "role": "Thread-safe parameterised SQLite"},
        {"module": "observability.py", "role": "Golden signals, counters, JSON audit logs"},
        {"module": "concept_registry.py", "role": "Authoritative IBM 15-course mapping and activations"},
        {"module": "selfcheck.py", "role": "Real pytest and behave BDD self-check runner"},
        {"module": "project_info.py", "role": "Git, CI, scripts, sprint board, architecture metadata"},
    ]


def sdlc():
    return [
        {"phase": "Requirements", "evidence": "Master prompt, 15-course transparency objectives"},
        {"phase": "Design", "evidence": "Modular monolith boundaries, REST API schema"},
        {"phase": "Implementation", "evidence": "Python modules, clean white tabbed dashboard"},
        {"phase": "Testing", "evidence": "tests/, features/, live pytest + behave self-test"},
        {"phase": "Maintenance", "evidence": "CI workflow, structured logs, README & technical docs"},
    ]


def calms():
    return [
        {"letter": "C", "name": "Culture", "text": "Dev, security and ops concerns share one codebase."},
        {"letter": "A", "name": "Automation", "text": "Scripts, tests, scanning and CI run without manual steps."},
        {"letter": "L", "name": "Lean", "text": "Small focused modules, zero external runtime dependencies."},
        {"letter": "M", "name": "Measurement", "text": "Golden signals and JSON logs quantify every request."},
        {"letter": "S", "name": "Sharing", "text": "README, technical docs and live Concept Inspector."},
    ]


PIPELINE = ["Validate", "Security scan", "NLP analysis", "Priority routing", "Store", "Observe"]
