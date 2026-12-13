"""Observability and SRE telemetry (IBM Course 14): golden signals + JSON logs."""
import json
import os
import threading
import time
from collections import deque
from datetime import datetime, timezone


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Observability:
    def __init__(self, log_dir=None, max_logs=200):
        self._lock = threading.Lock()
        self._start = time.time()
        self._logs = deque(maxlen=max_logs)
        self._log_file = os.path.join(log_dir, "trustlens.jsonl") if log_dir else None
        self.in_flight = 0
        self.counters = {
            "requests": 0,
            "errors": 0,
            "latency_total_ms": 0.0,
            "p1": 0,
            "positive": 0,
            "negative": 0,
            "neutral": 0,
            "spam": 0,
            "xss": 0,
            "sqli": 0,
            "suspicious_url": 0,
            "security_detected": 0,
            "security_neutralized": 0,
            "threats_blocked": 0,
            "reviews": 0,
        }

    def begin(self):
        with self._lock:
            self.in_flight += 1

    def end(self, status_code, latency_ms):
        with self._lock:
            self.in_flight = max(0, self.in_flight - 1)
            self.counters["requests"] += 1
            self.counters["latency_total_ms"] += latency_ms
            if status_code >= 400:
                self.counters["errors"] += 1

    def record_review(self, result):
        c = self.counters
        with self._lock:
            c["reviews"] += 1
            sentiment = result["sentiment"]
            if sentiment == "POSITIVE":
                c["positive"] += 1
            elif sentiment == "NEGATIVE":
                c["negative"] += 1
            elif sentiment == "NEUTRAL":
                c["neutral"] += 1
            if result["spam"]:
                c["spam"] += 1
            if result["priority"] == "P1":
                c["p1"] += 1
            sec = result["security"]
            if sec.get("xss"):
                c["xss"] += 1
            if sec.get("sqli"):
                c["sqli"] += 1
            if sec.get("suspicious_url"):
                c["suspicious_url"] += 1
            if sec.get("threat_detected"):
                c["security_detected"] += 1
            if sec.get("neutralized"):
                c["security_neutralized"] += 1
            if result["priority"] == "P2":
                c["threats_blocked"] += 1

    def log(self, level, endpoint, request_id, message, latency_ms=None,
            concepts=None, security_events=None):
        entry = {
            "timestamp": now_iso(),
            "level": level,
            "endpoint": endpoint,
            "request_id": request_id,
            "latency_ms": latency_ms,
            "message": message,
            "concepts_used": concepts or [],
            "security_events": security_events or [],
        }
        with self._lock:
            self._logs.append(entry)
        if self._log_file:
            try:
                with open(self._log_file, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps(entry) + "\n")
            except OSError:
                pass  # logging must never break request handling
        return entry

    def recent_logs(self, limit=50):
        with self._lock:
            return list(self._logs)[-limit:][::-1]

    def snapshot(self):
        with self._lock:
            c = dict(self.counters)
            in_flight = self.in_flight
        total = c["requests"]
        avg = round(c["latency_total_ms"] / total, 2) if total else 0.0
        err_rate = round(100.0 * c["errors"] / total, 2) if total else 0.0
        return {
            "status": "UP",
            "uptime_seconds": int(time.time() - self._start),
            "kpis": {
                "total_requests": total,
                "avg_latency_ms": avg,
                "p1_incidents": c["p1"],
                "threats_blocked": c["threats_blocked"],
                "positive": c["positive"],
                "negative": c["negative"],
                "neutral": c["neutral"],
                "spam_blocked": c["spam"],
                "xss_sanitized": c["xss"],
                "sqli_detected": c["sqli"],
                "suspicious_urls": c["suspicious_url"],
                "security_detected": c["security_detected"],
                "security_neutralized": c["security_neutralized"],
                "reviews_analyzed": c["reviews"],
                "error_rate_pct": err_rate,
            },
            "golden_signals": {
                "latency": {
                    "value": avg,
                    "unit": "ms",
                    "meaning": "Average time to serve tracked requests.",
                },
                "traffic": {
                    "value": total,
                    "unit": "requests",
                    "meaning": "Tracked API requests (dashboard polling excluded).",
                },
                "errors": {
                    "value": err_rate,
                    "unit": "%",
                    "meaning": "Share of tracked requests answered with HTTP 4xx/5xx.",
                },
                "saturation": {
                    "value": in_flight,
                    "unit": "in-flight requests",
                    "meaning": "App-level load only. Host CPU/memory is NOT measured.",
                },
            },
        }
