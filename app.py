"""TrustLens - Real-Time AI Product Review and DevSecOps Triage (Flask backend)."""
import html
import time
import uuid
from datetime import datetime, timezone

from flask import Flask, g, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

import nlp_engine
import project_info
import security
import selfcheck
from concept_registry import STATUS_LEGEND, ConceptRegistry, get_implementation_preview
from config import load_settings
from observability import Observability, now_iso
from storage import ReviewStore

UNTRACKED = {"/api/metrics", "/api/logs", "/api/concepts", "/api/preview", "/api/git", "/health"}
ACTIVE_WINDOW_SECONDS = 15


def create_app(overrides=None):
    settings = load_settings(overrides)
    app = Flask(__name__)
    app.config.update(settings)
    obs = Observability(settings["LOG_DIR"])
    registry = ConceptRegistry()
    store = ReviewStore(settings["DB_PATH"])

    def ok(data, status=200):
        return jsonify({"status": "ok", "request_id": g.request_id, "data": data}), status

    def fail(code, message, status, details=None):
        body = {
            "status": "error",
            "request_id": getattr(g, "request_id", None),
            "error": {"code": code, "message": message},
        }
        if details:
            body["error"]["details"] = details
        return jsonify(body), status

    def _course_status_overrides():
        git = project_info.git_info()
        ci = project_info.ci_status()
        overrides_map = {}
        if not git["repository"]:
            overrides_map[5] = {
                "status": "CONFIGURED",
                "limitation": "No .git repository detected here; run git init and commit to activate.",
            }
        if not ci["workflow_present"]:
            overrides_map[12] = {"status": "NOT IMPLEMENTED"}
        if not all(s["present"] for s in project_info.scripts_status()):
            overrides_map[6] = {"status": "NOT IMPLEMENTED"}
        return overrides_map

    @app.before_request
    def _start():
        g.start = time.perf_counter()
        g.request_id = uuid.uuid4().hex[:12]
        g.logged = False
        g.tracked = request.path not in UNTRACKED and not request.path.startswith("/static")
        if g.tracked:
            obs.begin()

    @app.after_request
    def _finish(response):
        security.apply_security_headers(response, no_store=request.path.startswith("/api/"))
        response.headers["X-Request-ID"] = getattr(g, "request_id", "-")
        if getattr(g, "tracked", False):
            latency = (time.perf_counter() - g.start) * 1000
            obs.end(response.status_code, latency)
            if not g.logged:
                level = "ERROR" if response.status_code >= 500 else (
                    "WARN" if response.status_code >= 400 else "INFO")
                obs.log(level, request.path, g.request_id,
                        f"{request.method} {request.path} -> {response.status_code}",
                        round(latency, 2), concepts=[8, 14])
        return response

    @app.errorhandler(HTTPException)
    def _http_error(exc):
        return fail(exc.name.upper().replace(" ", "_"), exc.description, exc.code)

    @app.errorhandler(Exception)
    def _unhandled(exc):
        obs.log("ERROR", request.path, getattr(g, "request_id", "-"),
                f"Unhandled {type(exc).__name__}", concepts=[8, 14])
        return fail("INTERNAL_ERROR", "An internal error occurred.", 500)

    @app.get("/")
    def index():
        return render_template("index.html", poll_ms=settings["POLL_INTERVAL_MS"])

    @app.get("/health")
    def health():
        return jsonify({
            "status": "UP",
            "uptime_seconds": obs.snapshot()["uptime_seconds"],
            "environment": settings["APP_ENV"],
            "ai_provider": "SambaNova Cloud" if settings.get("AI_ENABLED") else "Local Hybrid NLP",
            "ai_model": settings.get("SAMBANOVA_MODEL"),
        })

    @app.post("/api/preview")
    def preview():
        started = time.perf_counter()
        if not request.is_json:
            return fail("UNSUPPORTED_MEDIA_TYPE", "Content-Type must be application/json.", 415)
        payload = request.get_json(silent=True)
        stages = []
        t = time.perf_counter()
        clean, errors = security.validate_review_payload(payload, settings["MAX_REVIEW_CHARS"])
        stages.append({"stage": "Validate", "module": "security.py",
                       "ms": round((time.perf_counter() - t) * 1000, 3)})
        if errors:
            return fail("VALIDATION_ERROR", "Invalid preview payload.", 400, {"errors": errors})

        t = time.perf_counter()
        report = security.merge_reports(
            security.inspect_input(clean["review"]),
            security.inspect_input(clean["product_name"]),
        )
        stages.append({"stage": "Security scan", "module": "security.py",
                       "ms": round((time.perf_counter() - t) * 1000, 3)})

        t = time.perf_counter()
        analysis = nlp_engine.analyze_review(
            clean["product_name"], clean["category"], report["cleaned_text"],
            security_report=report, settings=settings, allow_cooldown=True,
        )
        ai_mod = "ai_client.py" if analysis["ai_status"]["status"] == "LIVE" else "nlp_engine.py"
        stages.append({"stage": "NLP analysis", "module": ai_mod,
                       "ms": round((time.perf_counter() - t) * 1000, 3)})
        stages.append({"stage": "Priority routing", "module": "nlp_engine.py", "ms": 0.01})
        latency_ms = round((time.perf_counter() - started) * 1000, 3)

        return ok({
            "preview": True,
            "request_id": g.request_id,
            "product_name": clean["product_name"],
            "sanitized_product_name": html.escape(clean["product_name"], quote=True),
            "category": clean["category"],
            "original_review": clean["review"],
            "sanitized_review": report["sanitized"],
            "latency_ms": latency_ms,
            "stages": stages,
            "security": {
                k: report[k]
                for k in ("threat_detected", "xss", "sqli", "suspicious_url",
                          "findings", "neutralized", "status")
            },
            **analysis,
        })

    @app.post("/api/analyze")
    def analyze():
        started = time.perf_counter()
        if not request.is_json:
            return fail("UNSUPPORTED_MEDIA_TYPE", "Content-Type must be application/json.", 415)
        payload = request.get_json(silent=True)
        stages = []

        t = time.perf_counter()
        clean, errors = security.validate_review_payload(payload, settings["MAX_REVIEW_CHARS"])
        stages.append({"stage": "Validate", "module": "security.py",
                       "ms": round((time.perf_counter() - t) * 1000, 3)})
        if errors:
            concepts = [
                registry.activate(8, "Rejected a malformed request with HTTP 400.", g.request_id),
                registry.activate(13, "Input validation refused an invalid payload.", g.request_id),
            ]
            g.logged = True
            obs.log("WARN", "/api/analyze", g.request_id, "Validation failed",
                    round((time.perf_counter() - started) * 1000, 2), [8, 13])
            return fail("VALIDATION_ERROR", "Invalid request payload.", 400,
                        {"errors": errors, "concepts_activated": concepts})

        t = time.perf_counter()
        report = security.merge_reports(
            security.inspect_input(clean["review"]),
            security.inspect_input(clean["product_name"]),
        )
        stages.append({"stage": "Security scan", "module": "security.py",
                       "ms": round((time.perf_counter() - t) * 1000, 3)})

        t = time.perf_counter()
        analysis = nlp_engine.analyze_review(
            clean["product_name"], clean["category"], report["cleaned_text"],
            security_report=report, settings=settings,
        )
        ai_mod = "ai_client.py" if analysis["ai_status"]["status"] == "LIVE" else "nlp_engine.py"
        stages.append({"stage": "NLP analysis", "module": ai_mod,
                       "ms": round((time.perf_counter() - t) * 1000, 3)})

        stages.append({"stage": "Priority routing", "module": "nlp_engine.py", "ms": 0.01})
        latency_ms = round((time.perf_counter() - started) * 1000, 3)

        result = {
            "request_id": g.request_id,
            "created_at": now_iso(),
            "product_name": clean["product_name"],
            "sanitized_product_name": html.escape(clean["product_name"], quote=True),
            "category": clean["category"],
            "original_review": clean["review"],
            "sanitized_review": report["sanitized"],
            "latency_ms": latency_ms,
            "security": {
                k: report[k]
                for k in ("threat_detected", "xss", "sqli", "suspicious_url",
                          "findings", "neutralized", "status")
            },
            **analysis,
        }
        t = time.perf_counter()
        result["id"] = store.add(result)
        stages.append({"stage": "Store", "module": "storage.py",
                       "ms": round((time.perf_counter() - t) * 1000, 3)})

        obs.record_review(result)
        stages.append({"stage": "Observe", "module": "observability.py", "ms": 0.01})
        result["stages"] = stages

        rid = g.request_id
        sec_reason = (
            f"Detected {', '.join(report['threat_types'])} and neutralized it with HTML escaping."
            if report["threat_detected"] else "Scanned input: no malicious pattern found."
        )
        kw = sum(len(v) for v in analysis["matched_keywords"].values())
        nlp_mode = "SambaNova LLM" if analysis["ai_status"]["status"] == "LIVE" else "Hybrid Local NLP"
        concepts = [
            registry.activate(8, "Received POST /api/analyze and returned a JSON response.", rid),
            registry.activate(13, sec_reason, rid),
            registry.activate(7, f"{nlp_mode} identified {kw} cue(s) -> {analysis['sentiment']}.", rid),
            registry.activate(1, "Review moved through the 6-stage DevOps pipeline.", rid),
            registry.activate(2, "Stateless request handled with environment-based AI/app config.", rid),
            registry.activate(10, "Request crossed security, AI/NLP, storage and observability boundaries.", rid),
            registry.activate(14, f"Recorded latency {latency_ms} ms, counters and a JSON log.", rid),
            registry.activate(15, "Integrated all capstone modules end-to-end for live triage.", rid),
        ]
        result["concepts_activated"] = concepts
        g.logged = True
        obs.log("WARN" if report["threat_detected"] or analysis["priority"] == "P1" else "INFO",
                "/api/analyze", rid,
                f"{analysis['sentiment']} ({nlp_mode}) routed as {analysis['priority']}", latency_ms,
                [c["course_id"] for c in concepts], report["findings"])
        return ok(result, 201)

    @app.get("/api/reviews")
    def reviews():
        try:
            limit = max(1, min(100, int(request.args.get("limit", 20))))
        except ValueError:
            return fail("VALIDATION_ERROR", "'limit' must be an integer.", 400)
        registry.activate(8, "Served stored reviews via GET /api/reviews.", g.request_id)
        return ok({"reviews": store.latest(limit), "total": store.count()})

    @app.get("/api/metrics")
    def metrics():
        return ok(obs.snapshot())

    @app.get("/api/logs")
    def logs():
        try:
            limit = max(1, min(200, int(request.args.get("limit", 30))))
        except ValueError:
            return fail("VALIDATION_ERROR", "'limit' must be an integer.", 400)
        return ok({"logs": obs.recent_logs(limit)})

    @app.get("/api/concepts")
    def concepts():
        items = registry.snapshot(_course_status_overrides())
        now = datetime.now(timezone.utc)
        for item in items:
            item["display_status"] = item["status"]
            if item["last_activated"] and item["status"] == "IMPLEMENTED":
                age = (now - datetime.fromisoformat(item["last_activated"])).total_seconds()
                if age < ACTIVE_WINDOW_SECONDS:
                    item["display_status"] = "ACTIVE"
        return ok({
            "courses": items,
            "timeline": registry.timeline(),
            "legend": STATUS_LEGEND,
            "server_time": now.isoformat(),
        })

    @app.get("/api/implementation/<int:course_id>")
    def implementation(course_id):
        preview = get_implementation_preview(course_id)
        if not preview:
            return fail("NOT_FOUND", "Course implementation not found.", 404)
        items = registry.snapshot(_course_status_overrides())
        course = next(c for c in items if c["course_id"] == course_id)
        registry.activate(15, f"Inspected implementation evidence for Course {course_id}.", g.request_id)
        return ok({"course": course, "preview": preview})

    @app.get("/api/git")
    def git_status_live():
        force = request.args.get("refresh") == "1"
        allow_net = not settings.get("TESTING", False)
        info_data = project_info.git_info(force_refresh=force, allow_network=allow_net)
        info_data["ci"] = project_info.ci_status(info_data.get("github"))
        if request.args.get("active") == "1":
            registry.activate(
                5,
                f"Read real-time Git & GitHub state ({info_data['branch']} @ {info_data['commit']}, "
                f"{info_data['sync_status']}).",
                g.request_id,
            )
            registry.activate(8, "Served live Git & GitHub sync via GET /api/git.", g.request_id)
        return ok(info_data)

    @app.get("/api/project-info")
    def info():
        rid = g.request_id
        allow_net = not settings.get("TESTING", False)
        git_data = project_info.git_info(allow_network=allow_net)
        ci_data = project_info.ci_status(git_data.get("github"))
        registry.activate(3, "Served the sprint board from project_info.py.", rid)
        registry.activate(4, "Served the SDLC and module architecture mapping.", rid)
        registry.activate(5, "Read the branch, commit and GitHub remote status.", rid)
        registry.activate(6, "Checked that run.sh and run.bat exist.", rid)
        registry.activate(12, "Checked local CI workflow and live GitHub Actions state.", rid)
        return ok({
            "git": git_data,
            "environment": project_info.env_info(settings),
            "scripts": project_info.scripts_status(),
            "ci": ci_data,
            "containers": project_info.containerization(),
            "sprint_board": project_info.sprint_board(),
            "architecture": project_info.architecture(),
            "sdlc": project_info.sdlc(),
            "calms": project_info.calms(),
            "pipeline": project_info.PIPELINE,
        })

    @app.post("/api/run-self-check")
    def run_self_check():
        report = selfcheck.run_self_check()
        if report is None:
            return fail("BUSY", "A self-check is already running.", 409)
        rid = g.request_id
        bdd_total = report.get("bdd", {}).get("total", 0)
        activated = [
            registry.activate(11, f"Executed {report['total']} pytest + {bdd_total} behave checks.", rid),
            registry.activate(8, "Served POST /api/run-self-check.", rid),
            registry.activate(14, "Logged self-check execution time.", rid),
            registry.activate(15, "Verified integrated capstone test suites.", rid),
        ]
        if any(r["group"] == "Security" for r in report["results"]):
            activated.append(registry.activate(13, "Security tests (XSS/SQLi/headers) were executed.", rid))
        report["concepts_activated"] = activated
        g.logged = True
        obs.log("INFO" if not report["failed"] and not report["error"] else "ERROR",
                "/api/run-self-check", rid,
                f"Self-check: {report['passed']} passed, {report['failed']} failed",
                report["duration_ms"], [c["course_id"] for c in activated])
        return ok(report)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=app.config["HOST"], port=app.config["PORT"], debug=False)
