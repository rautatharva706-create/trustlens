"""Facts about the project itself (Git, live GitHub sync, CI, sprint board, architecture)."""
import os
import re
import shutil
# Justification: only fixed, read-only git commands are executed.
import subprocess  # nosec B404
import threading
import time

import requests
from requests.adapters import HTTPAdapter

from config import BASE_DIR

_GIT_ALLOWED = {
    ("rev-parse", "--abbrev-ref", "HEAD"),
    ("rev-parse", "--short", "HEAD"),
    ("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"),
    ("rev-list", "--left-right", "--count", "HEAD...@{upstream}"),
    ("log", "-n", "10", "--format=%h%x1f%an%x1f%ar%x1f%s"),
    ("status", "--porcelain"),
    ("branch", "--format=%(refname:short)"),
    ("branch", "-r", "--format=%(refname:short)"),
    ("remote", "get-url", "origin"),
    ("check-ignore", ".env"),
}

_GH_REMOTE_RE = re.compile(
    r"(?:https?://github\.com/|git@github\.com:)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)
_GH_SESSION = requests.Session()
_GH_ADAPTER = HTTPAdapter(pool_connections=4, pool_maxsize=4)
_GH_SESSION.mount("https://", _GH_ADAPTER)
_GH_CACHE_LOCK = threading.Lock()
_GH_CACHE = {"slug": None, "expires": 0.0, "data": None}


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


def parse_github_slug(remote_url):
    """Extract 'owner/repo' from a GitHub remote URL, or return None."""
    if not remote_url:
        return None
    match = _GH_REMOTE_RE.match(remote_url.strip())
    return match.group(1) if match else None


def github_remote_status(slug, force_refresh=False, allow_network=True, ttl_seconds=45.0):
    """Query public GitHub API for real repo branches and Actions status (cached)."""
    if not slug:
        return {"configured": False, "reachable": False, "error": "No GitHub origin remote."}
    web_url = f"https://github.com/{slug}"
    base_result = {
        "configured": True,
        "reachable": False,
        "full_name": slug,
        "web_url": web_url,
        "actions_url": f"{web_url}/actions",
        "default_branch": None,
        "pushed_at": None,
        "remote_branches": [],
        "latest_run": None,
        "workflow_state": None,
        "error": None,
    }
    if not allow_network:
        base_result["error"] = "Offline / test mode (remote API disabled)."
        return base_result

    now = time.monotonic()
    with _GH_CACHE_LOCK:
        if not force_refresh and _GH_CACHE["slug"] == slug and now < _GH_CACHE["expires"]:
            return dict(_GH_CACHE["data"])

    headers = {"Accept": "application/vnd.github+json", "User-Agent": "TrustLens-Capstone"}
    api_base = f"https://api.github.com/repos/{slug}"
    try:
        repo_res = _GH_SESSION.get(api_base, headers=headers, timeout=4.0)
        if repo_res.status_code != 200:
            base_result["error"] = f"GitHub API HTTP {repo_res.status_code}"
            return base_result
        repo_json = repo_res.json()
        base_result["reachable"] = True
        base_result["default_branch"] = repo_json.get("default_branch")
        base_result["pushed_at"] = repo_json.get("pushed_at")

        br_res = _GH_SESSION.get(f"{api_base}/branches", headers=headers, timeout=4.0)
        if br_res.status_code == 200 and isinstance(br_res.json(), list):
            base_result["remote_branches"] = [
                {"name": b.get("name"), "sha": (b.get("commit") or {}).get("sha", "")[:7]}
                for b in br_res.json()
            ]

        wf_res = _GH_SESSION.get(f"{api_base}/actions/workflows", headers=headers, timeout=4.0)
        if wf_res.status_code == 200:
            wfs = wf_res.json().get("workflows", [])
            if wfs:
                base_result["workflow_state"] = wfs[0].get("state")

        runs_res = _GH_SESSION.get(f"{api_base}/actions/runs?per_page=3", headers=headers, timeout=4.0)
        if runs_res.status_code == 200:
            runs = runs_res.json().get("workflow_runs", [])
            if runs:
                top = runs[0]
                base_result["latest_run"] = {
                    "id": top.get("id"),
                    "run_number": top.get("run_number"),
                    "name": top.get("name") or "TrustLens CI",
                    "branch": top.get("head_branch"),
                    "sha": (top.get("head_sha") or "")[:7],
                    "status": top.get("status"),
                    "conclusion": top.get("conclusion"),
                    "html_url": top.get("html_url"),
                    "updated_at": top.get("updated_at"),
                }
    except (requests.RequestException, ValueError):
        base_result["error"] = "GitHub unreachable right now."

    with _GH_CACHE_LOCK:
        _GH_CACHE["slug"] = slug
        _GH_CACHE["expires"] = time.monotonic() + ttl_seconds
        _GH_CACHE["data"] = dict(base_result)
    return base_result


def git_info(force_refresh=False, allow_network=False):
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

    raw_remote_branches = _git(["branch", "-r", "--format=%(refname:short)"])
    remote_branches = (
        [b.strip() for b in raw_remote_branches.splitlines() if b.strip()]
        if raw_remote_branches else []
    )

    upstream = _git(["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"])
    ahead, behind = 0, 0
    sync_status = "LOCAL ONLY"
    counts = _git(["rev-list", "--left-right", "--count", "HEAD...@{upstream}"])
    if counts:
        parts = counts.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            ahead, behind = int(parts[0]), int(parts[1])
            if ahead == 0 and behind == 0:
                sync_status = "SYNCED"
            elif ahead > 0 and behind == 0:
                sync_status = f"{ahead} AHEAD"
            elif behind > 0 and ahead == 0:
                sync_status = f"{behind} BEHIND"
            else:
                sync_status = f"{ahead} AHEAD / {behind} BEHIND"
    elif upstream:
        sync_status = "TRACKED"

    raw_status = _git(["status", "--porcelain"], allow_empty=True)
    changes = []
    if raw_status:
        for line in raw_status.splitlines():
            if len(line) >= 4:
                changes.append({"status": line[:2].strip() or "M", "path": line[3:]})

    env_ignored = _git(["check-ignore", ".env"], allow_empty=True) is not None
    remote_url = _git(["remote", "get-url", "origin"])
    slug = parse_github_slug(remote_url)
    github_live = github_remote_status(slug, force_refresh=force_refresh, allow_network=allow_network)

    return {
        "repository": available,
        "branch": branch or "UNAVAILABLE",
        "commit": commit or "UNAVAILABLE",
        "branches": branches,
        "remote_branches": remote_branches,
        "upstream": upstream or "NOT SET",
        "ahead": ahead,
        "behind": behind,
        "sync_status": sync_status,
        "commits": commits,
        "latest_commit": commits[0] if commits else None,
        "changes": changes,
        "working_tree_clean": available and bool(commit) and not changes,
        "env_ignored": env_ignored,
        "remote_url": remote_url or "NOT CONFIGURED",
        "github": github_live,
    }


def _exists(*parts):
    return os.path.exists(os.path.join(BASE_DIR, *parts))


def scripts_status():
    return [{"name": n, "present": _exists(n)} for n in ("run.sh", "run.bat")]


def ci_status(github_data=None):
    present = _exists(".github", "workflows", "ci.yml")
    status = "CONFIGURED" if present else "NOT IMPLEMENTED"
    remote_status = "NOT QUERIED (no live GitHub result is claimed)"
    run = (github_data or {}).get("latest_run")
    if not present:
        remote_status = "Workflow file missing"
    elif run:
        outcome = (run.get("conclusion") or run.get("status") or "unknown").upper()
        remote_status = f"Run #{run.get('run_number')}: {outcome} ({run.get('branch')} @ {run.get('sha')})"
        if run.get("conclusion") == "success":
            status = "PASSING"
        elif run.get("status") in ("queued", "in_progress"):
            status = "RUNNING"
        elif run.get("conclusion") == "failure":
            status = "FAILING"
    elif (github_data or {}).get("reachable") and (github_data or {}).get("workflow_state") == "active":
        remote_status = "Workflow active on GitHub (no completed run yet)"

    return {
        "workflow_present": present,
        "status": status,
        "steps": ["flake8 .", "bandit -r . -ll -x ./venv,./tests", "python -m pytest -v", "behave"],
        "triggers": ["push", "pull_request"],
        "remote_status": remote_status,
        "latest_run": run,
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
        {"module": "project_info.py", "role": "Git, live GitHub sync, CI, scripts, architecture metadata"},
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
