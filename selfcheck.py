"""Live self-check: runs real pytest and behave suites with fixed commands (IBM Course 11)."""
import os
import re
# Justification: fixed pytest and behave commands only, no user-supplied input.
import subprocess  # nosec B404
import sys
import threading
import time

from config import BASE_DIR

LINE_RE = re.compile(r"^(tests[/\\][^\s:]+)::(\S+)\s+(PASSED|FAILED|ERROR|SKIPPED)")
BEHAVE_SCENARIO_RE = re.compile(r"^\s*Scenario(?: Outline)?:\s*(.+?)\s*(?:#.*)?$")
BEHAVE_SUMMARY_RE = re.compile(r"(\d+)\s+scenarios?\s+passed,\s*(\d+)\s+failed,\s*(\d+)\s+skipped")
GROUPS = {
    "test_unit_tdd.py": "TDD unit",
    "test_security.py": "Security",
    "test_api.py": "API integration",
    "test_bdd_scenarios.py": "BDD scenario",
}
_run_lock = threading.Lock()


def _count(results, outcome):
    return sum(1 for item in results if item["outcome"] == outcome)


def _run_behave(env):
    """Execute the real behave BDD suite and parse scenario results."""
    cmd = [sys.executable, "-m", "behave", "--no-color", "--format", "plain"]
    try:
        proc = subprocess.run(cmd, cwd=BASE_DIR, env=env, capture_output=True,  # nosec B603
                              text=True, timeout=60, check=False)
    except (subprocess.TimeoutExpired, OSError):
        return {"scenarios": [], "passed": 0, "failed": 0, "skipped": 0,
                "error": "Could not execute behave."}

    scenarios = []
    for line in proc.stdout.splitlines():
        match = BEHAVE_SCENARIO_RE.match(line)
        if match:
            scenarios.append(match.group(1).strip())
    summary = BEHAVE_SUMMARY_RE.search(proc.stdout)
    if summary:
        passed, failed, skipped = (int(x) for x in summary.groups())
    else:
        passed, failed, skipped = (0, 1 if proc.returncode else 0, 0)
    return {
        "scenarios": scenarios,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "total": len(scenarios),
        "error": None if summary else "Could not parse behave output.",
    }


def run_self_check(timeout=180):
    """Return real pytest and behave results, or None if a run is already in progress."""
    if not _run_lock.acquire(blocking=False):
        return None
    try:
        env = dict(os.environ, TRUSTLENS_SELFCHECK="1")
        cmd = [sys.executable, "-m", "pytest", "tests", "-v", "--tb=no", "--no-header",
               "-p", "no:cacheprovider", "-o", "addopts="]
        started = time.perf_counter()
        try:
            proc = subprocess.run(cmd, cwd=BASE_DIR, env=env, capture_output=True,  # nosec B603
                                  text=True, timeout=timeout, check=False)
            output, error = proc.stdout, None
        except subprocess.TimeoutExpired:
            output, error = "", "Self-check timed out."
        except OSError:
            output, error = "", "Could not start pytest."

        results = []
        for line in output.splitlines():
            match = LINE_RE.match(line.strip())
            if match:
                path, name, outcome = match.groups()
                filename = os.path.basename(path.replace("\\", "/"))
                results.append({
                    "name": name,
                    "file": filename,
                    "group": GROUPS.get(filename, "Other"),
                    "outcome": outcome,
                })

        bdd = _run_behave(env)
        duration = round((time.perf_counter() - started) * 1000)
        return {
            "results": results,
            "passed": _count(results, "PASSED"),
            "failed": _count(results, "FAILED") + _count(results, "ERROR"),
            "skipped": _count(results, "SKIPPED"),
            "total": len(results),
            "bdd": bdd,
            "duration_ms": duration,
            "error": error or (None if results else "No test results parsed (is pytest installed?)."),
        }
    finally:
        _run_lock.release()
