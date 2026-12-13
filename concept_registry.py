"""Single authoritative registry of the IBM 15-course concept mapping.

The frontend, documentation and presentation mapping all read from here
(GET /api/concepts and GET /api/implementation/<course_id>). Activations are
recorded by real backend processing.
Status vocabulary: IMPLEMENTED, ACTIVE (just executed), CONFIGURED,
DEMONSTRATED (controlled illustration), NOT IMPLEMENTED.
"""
import os
import threading
from collections import deque
from datetime import datetime, timezone

from config import BASE_DIR

STATUS_LEGEND = {
    "IMPLEMENTED": "Functionality genuinely exists and works.",
    "ACTIVE": "Executed within the last few seconds.",
    "CONFIGURED": "Automation is configured but has not necessarily run here.",
    "DEMONSTRATED": "Explained through a controlled illustration, not deployed.",
    "NOT IMPLEMENTED": "Not available.",
}

# Strictly whitelisted source files for read-only implementation inspection.
_SOURCE_FILES = {
    "app.py": os.path.join(BASE_DIR, "app.py"),
    "config.py": os.path.join(BASE_DIR, "config.py"),
    "project_info.py": os.path.join(BASE_DIR, "project_info.py"),
    "ai_client.py": os.path.join(BASE_DIR, "ai_client.py"),
    "nlp_engine.py": os.path.join(BASE_DIR, "nlp_engine.py"),
    "security.py": os.path.join(BASE_DIR, "security.py"),
    "observability.py": os.path.join(BASE_DIR, "observability.py"),
    "selfcheck.py": os.path.join(BASE_DIR, "selfcheck.py"),
    "storage.py": os.path.join(BASE_DIR, "storage.py"),
    "concept_registry.py": os.path.join(BASE_DIR, "concept_registry.py"),
    "run.bat": os.path.join(BASE_DIR, "run.bat"),
    ".github/workflows/ci.yml": os.path.join(BASE_DIR, ".github", "workflows", "ci.yml"),
    "tests/test_security.py": os.path.join(BASE_DIR, "tests", "test_security.py"),
}


def _c(cid, name, official_title, concept, module, status, ui, target, action,
       desc, how, demo, tech, source_file, anchor, symbols, limit=""):
    return {
        "course_id": cid,
        "course_name": name,
        "official_title": official_title,
        "concept": concept,
        "module": module,
        "status": status,
        "ui_component": ui,
        "ui_target": target,
        "user_action": action,
        "description": desc,
        "how_trustlens_uses_it": how,
        "live_example": demo,
        "technical_explanation": tech,
        "source_file": source_file,
        "anchor": anchor,
        "symbols": symbols,
        "limitation": limit,
    }


COURSES = [
    _c(1, "Introduction to DevOps", "Introduction to DevOps",
       "DevOps culture and CALMS", "app.py + static/js/dashboard.js",
       "IMPLEMENTED", "DevOps Pipeline", "sec-pipeline", "Submit a review",
       "DevOps joins development, testing, security and operations through automation and measurement.",
       "Every review flows through an automated pipeline: validate, secure, analyze, route, store, observe.",
       "Analyze a review and watch each pipeline stage light up sequentially with its measured time.",
       "Stages are timed with time.perf_counter() and returned in the /api/analyze response.",
       "app.py", "stages = []", ["analyze()", "calms()", "PIPELINE"]),
    _c(2, "Introduction to Cloud Computing", "Introduction to Cloud Computing",
       "Stateless 12-Factor design", "config.py + .env.example",
       "IMPLEMENTED", "12-Factor Stateless badge", "sec-engineering", "Inspect environment & /health",
       "Cloud-ready apps keep config in the environment and hold no per-user state in the process.",
       "Settings and secrets come from environment variables; requests are stateless; /health exists.",
       "The header shows Stateless mode; the Engineering panel shows the environment (never secrets).",
       "config.load_settings() reads env vars via python-dotenv; secret is generated if missing.",
       "config.py", "def load_settings", ["load_settings()", "health()", "env_info()"],
       "Runs locally. It is not deployed to any cloud."),
    _c(3, "Introduction to Agile Development and Scrum", "Introduction to Agile Development and Scrum",
       "Sprints and product backlog", "project_info.py (sprint_board)",
       "DEMONSTRATED", "Sprint Board", "sec-engineering", "Open Sprint Board",
       "Scrum delivers software in short sprints driven by a prioritised backlog.",
       "The project's own features are organised into sprints with done/pending items and sprint badges.",
       "The Sprint Board shows Sprint 1-3 badges, Backlog items and per-sprint completion progress.",
       "Static demonstration data served by GET /api/project-info.",
       "project_info.py", "def sprint_board", ["sprint_board()"],
       "Illustrative board; not integrated with Jira or any external Scrum tool."),
    _c(4, "Introduction to Software Engineering", "Introduction to Software Engineering",
       "SDLC and modular design", "Whole project layout",
       "IMPLEMENTED", "SDLC and Module Architecture", "sec-engineering", "Open Engineering panel",
       "The software lifecycle covers requirements, design, implementation, testing and maintenance.",
       "Backend, NLP, security, storage, observability and UI live in separate single-responsibility modules.",
       "The Engineering panel maps each SDLC phase to concrete project files.",
       "Module list and SDLC mapping served by GET /api/project-info.",
       "project_info.py", "def architecture", ["architecture()", "sdlc()"]),
    _c(5, "Introduction to Software Engineering Tools and Practices",
       "Getting Started with Git and GitHub", "Git and GitHub", ".git, .gitignore",
       "IMPLEMENTED", "Git & Version Control tab + header pills", "sec-git",
       "Open Tab 6 (Git & Version Control) or commit changes",
       "Version control tracks every change with branches, commits and ignore rules.",
       "Reads live branch, commit hash, recent commit history and working tree via git.",
       "Open Tab 6 or make a commit: branch, commit hash and file status update in real time.",
       "project_info.git_info() runs only whitelisted read-only git commands via GET /api/git.",
       "project_info.py", "def git_info", ["git_info()", "_git()"],
       "Shows UNAVAILABLE when the folder is not a Git repository."),
    _c(6, "Introduction to Linux Commands and Shell Scripting",
       "Hands-on Introduction to Linux Commands and Shell Scripting", "Bash & Windows automation", "run.sh, run.bat",
       "IMPLEMENTED", "Automation scripts status", "sec-engineering", "Run run.sh or run.bat",
       "Shell scripts automate repeatable setup, test, lint, security scan and start-up tasks.",
       "run.sh (Linux) and run.bat (Windows) create a venv, install deps, test, lint, scan and start Flask.",
       "The Engineering panel confirms each script file exists in the project.",
       "Presence of the scripts is verified on the server; they are executed from the terminal.",
       "run.bat", "python -m pytest", ["run.bat", "run.sh", "scripts_status()"]),
    _c(7, "Python for Data Science, AI and Development",
       "Python for Data Science, AI & Development", "Real-Time AI & Hybrid Python NLP",
       "ai_client.py + nlp_engine.py",
       "IMPLEMENTED", "AI Mode & NLP tags", "sec-analyzer", "Analyze any custom review",
       "Python functions, HTTP AI clients and statistical classification analyze arbitrary text.",
       "Uses SambaNova real-time LLM when funded, with generalizing Naive Bayes + rule-based fallback.",
       "Submit any real-world review (not just presets): AI/NLP classifies sentiment, urgency and cues.",
       "Persistent requests.Session to SambaNova + offline stemming, phrase cues and Naive Bayes.",
       "nlp_engine.py", "def analyze_review",
       ["analyze_review()", "analyze()", "_NaiveBayesTriage", "analyze_with_sambanova()"],
       "Live SambaNova LLM requires active account credits; otherwise uses local Hybrid NLP."),
    _c(8, "Developing AI Applications with Python and Flask",
       "Developing AI Applications with Python and Flask", "Flask REST API", "app.py",
       "IMPLEMENTED", "API Inspector", "sec-api", "Any button that calls the API",
       "Flask exposes Python logic as HTTP endpoints returning JSON.",
       "POST /api/analyze, GET /api/reviews, /api/metrics, /api/logs, /api/concepts, /api/implementation.",
       "Click Analyze Review or any Inspect button in the API Inspector to view real HTTP JSON.",
       "Consistent JSON envelope, validated input, error handlers and proper HTTP status codes.",
       "app.py", "def analyze", ["create_app()", "analyze()", "ok()", "fail()"]),
    _c(9, "Introduction to Containers with Docker, Kubernetes and OpenShift",
       "Introduction to Containers w/ Docker, Kubernetes & OpenShift",
       "Containerization and orchestration", "(architecture explanation only)",
       "DEMONSTRATED", "Deployment Architecture card", "sec-engineering", "Open Engineering panel",
       "Containers package an app; Kubernetes/OpenShift orchestrate many containers.",
       "TrustLens explains how it could be packaged and orchestrated. Nothing is containerized here.",
       "The Engineering panel reports runtime status NOT DEPLOYED for Docker, Kubernetes and OpenShift.",
       "The status is computed (checks for a Dockerfile) and stays NOT DEPLOYED.",
       "project_info.py", "def containerization", ["containerization()"],
       "Docker, Kubernetes and OpenShift are NOT DEPLOYED. The app runs locally without them."),
    _c(10, "Application Development using Microservices and Serverless",
       "Application Development using Microservices and Serverless", "Service boundaries",
       "nlp_engine.py, security.py, observability.py, storage.py",
       "DEMONSTRATED", "Component Architecture", "sec-engineering", "Submit a review",
       "Microservices split a system into independent components that talk through APIs.",
       "Security, NLP, storage and observability are separate modules with clear interfaces.",
       "Each analysis crosses four module boundaries; the pipeline shows which module did what.",
       "A modular monolith: one deployable Flask process with microservice-style boundaries.",
       "storage.py", "class ReviewStore", ["ReviewStore", "security.py", "nlp_engine.py"],
       "Not independently deployed microservices and no serverless functions."),
    _c(11, "Introduction to Software Testing",
       "Introduction to Test and Behavior Driven Development", "TDD, BDD, unit and API tests",
       "tests/, features/, selfcheck.py",
       "IMPLEMENTED", "Live TDD Self-Test", "sec-tests", "Click Run Live TDD and Security Self-Test",
       "Automated tests verify behavior; TDD and BDD drive design from tests and scenarios.",
       "Real pytest (unit, security, API, BDD-style) and behave feature runs are launched from the UI.",
       "Click the self-test button: every result shown comes from real pytest and behave execution.",
       "selfcheck.py runs fixed pytest and behave commands (no user input) and parses real output.",
       "selfcheck.py", "def run_self_check", ["run_self_check()", "_run_behave()", "trustlens.feature"]),
    _c(12, "Continuous Integration and Continuous Delivery",
       "Continuous Integration and Continuous Delivery (CI/CD)", "CI with GitHub Actions",
       ".github/workflows/ci.yml",
       "CONFIGURED", "CI/CD badge", "sec-engineering", "Push to GitHub",
       "CI/CD automatically lints, security-scans and tests every change.",
       "The workflow runs flake8, bandit, pytest and behave on every push and pull request.",
       "Push the repository to GitHub and open its Actions tab.",
       "Workflow file presence is verified locally via project_info.ci_status().",
       ".github/workflows/ci.yml", "name: TrustLens CI", ["ci.yml", "ci_status()"],
       "Remote pipeline status is NOT queried, so no live pass/fail is claimed."),
    _c(13, "Application Security and DevSecOps",
       "Application Security for Developers and DevOps Professionals", "XSS and injection protection",
       "security.py",
       "IMPLEMENTED", "XSS Shield", "sec-analyzer", "Click the XSS attack preset",
       "Security-first development validates input, encodes output and scans for weaknesses.",
       "Each review is scanned for XSS/SQLi/malicious URL patterns, neutralized and reported before NLP.",
       "Submit the XSS preset: the XSS Shield alerts, displays sanitized text and updates security KPIs.",
       "html.escape output encoding, regex detection, OWASP headers (CSP, nosniff, DENY), bandit.",
       "security.py", "def inspect_input",
       ["inspect_input()", "validate_review_payload()", "apply_security_headers()"]),
    _c(14, "Introduction to Site Reliability Engineering",
       "Monitoring and Observability for Development and DevOps", "Observability and golden signals",
       "observability.py",
       "IMPLEMENTED", "Golden Signals and JSON logs", "sec-signals", "Submit any review",
       "SRE measures reliability with latency, traffic, errors and saturation.",
       "Counters, latency, error rate and structured JSON logs update on every tracked request.",
       "Watch Traffic and Latency change after each analysis; inspect the JSON log stream.",
       "Thread-safe counters plus a rolling JSON log buffer and logs/trustlens.jsonl.",
       "observability.py", "class Observability", ["Observability", "snapshot()", "record_review()", "log()"],
       "Saturation tracks in-flight requests only; host CPU/memory is not measured."),
    _c(15, "Software Engineering Capstone", "DevOps Capstone Project",
       "End-to-end integration", "All modules + docs",
       "IMPLEMENTED", "Concept Inspector", "sec-concepts", "Analyze a review or inspect any course",
       "The capstone integrates design, build, test, secure, observe and document in one working system.",
       "All 15 course concepts are mapped to modules, UI elements, live code previews and activations.",
       "Submit a review or run self-test to see end-to-end integration activate Course 15.",
       "This registry drives the inspector, badges, code modal and documentation from one source.",
       "concept_registry.py", "class ConceptRegistry", ["ConceptRegistry", "COURSES", "get_implementation_preview()"]),
]


def get_implementation_preview(course_id):
    """Return a real read-only code excerpt from the whitelisted file for course_id."""
    course = next((c for c in COURSES if c["course_id"] == course_id), None)
    if not course:
        return None
    filename = course["source_file"]
    path = _SOURCE_FILES.get(filename)
    if not path or not os.path.isfile(path):
        return {"file": filename, "start_line": 1, "snippet": "# Source file unavailable."}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.readlines()
    except OSError:
        return {"file": filename, "start_line": 1, "snippet": "# Unable to read source file."}

    anchor = course["anchor"]
    start_idx = 0
    for idx, text in enumerate(lines):
        if anchor in text:
            start_idx = max(0, idx - 2)
            break
    end_idx = min(len(lines), start_idx + 28)
    numbered = [f"{i + 1:3d}: {lines[i].rstrip()}" for i in range(start_idx, end_idx)]
    return {
        "file": filename,
        "start_line": start_idx + 1,
        "end_line": end_idx,
        "symbols": course["symbols"],
        "snippet": "\n".join(numbered),
    }


class ConceptRegistry:
    def __init__(self):
        self._lock = threading.Lock()
        self._state = {
            c["course_id"]: {"last_activated": None, "last_reason": None, "activation_count": 0}
            for c in COURSES
        }
        self._timeline = deque(maxlen=60)
        self._by_id = {c["course_id"]: c for c in COURSES}

    def activate(self, course_id, reason, request_id=None):
        """Record a real activation; returns the activation record."""
        stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        course = self._by_id[course_id]
        with self._lock:
            state = self._state[course_id]
            state["last_activated"] = stamp
            state["last_reason"] = reason
            state["activation_count"] += 1
            self._timeline.append({
                "timestamp": stamp,
                "course_id": course_id,
                "course_name": course["course_name"],
                "reason": reason,
                "request_id": request_id,
            })
        return {
            "course_id": course_id,
            "course_name": course["course_name"],
            "module": course["module"],
            "reason": reason,
        }

    def snapshot(self, status_overrides=None):
        overrides = status_overrides or {}
        with self._lock:
            state = {k: dict(v) for k, v in self._state.items()}
        items = []
        for course in COURSES:
            item = dict(course)
            item.update(state[course["course_id"]])
            if course["course_id"] in overrides:
                item.update(overrides[course["course_id"]])
            items.append(item)
        return items

    def timeline(self, limit=20):
        with self._lock:
            return list(self._timeline)[-limit:][::-1]
