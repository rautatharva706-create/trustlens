"""DevSecOps security engine (IBM Course 13).

Detects and neutralises XSS, SQL-injection style payloads, and suspicious URLs,
validates request input and applies secure response headers. User SQL is never executed.
"""
import html
import re

FLAGS = re.IGNORECASE | re.DOTALL
XSS_PATTERNS = {
    "script_tag": re.compile(r"<\s*/?\s*script", FLAGS),
    "event_handler": re.compile(
        r"\bon(error|load|click|mouseover|focus|blur|submit|change|mouseenter|"
        r"keydown|keyup|toggle|animationstart)\s*=", FLAGS),
    "javascript_uri": re.compile(r"(javascript|vbscript)\s*:|data\s*:\s*text/html", FLAGS),
    "html_injection": re.compile(
        r"<\s*(iframe|object|embed|img|svg|link|meta|style|form|body)\b", FLAGS),
}
SQLI_PATTERNS = {
    "sql_union_select": re.compile(r"\bunion\b.{0,20}\bselect\b", FLAGS),
    "sql_tautology": re.compile(
        r"(?:'\s*or\s*'?\w+'?\s*=\s*'?\w+|\bor\b\s+\d+\s*=\s*\d+)", FLAGS),
    "sql_destructive": re.compile(
        r"(;|\b)\s*(drop|truncate|alter)\s+(table|database)\b|;\s*(delete|insert|update)\b",
        FLAGS),
    "sql_comment_tail": re.compile(r"'\s*;?\s*--"),
}
MALICIOUS_URL_PATTERNS = {
    "suspicious_url": re.compile(
        r"https?://(?:\d{1,3}(?:\.\d{1,3}){3}|[^\s/]*@[^\s/]+|"
        r"[^\s/]*(?:phish|malware|exploit|steal|evil)[^\s/]*)\S*",
        FLAGS),
}
SCRIPT_BLOCK = re.compile(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", FLAGS)
ANY_TAG = re.compile(r"<[^>]*>")
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
CATEGORIES = {"general", "performance", "payments", "login", "ui", "support", "other"}

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")


def inspect_input(text):
    """Scan text and return a security report with neutralised variants."""
    findings = []
    for name, pattern in XSS_PATTERNS.items():
        if pattern.search(text):
            findings.append({"type": "XSS", "rule": name})
    for name, pattern in SQLI_PATTERNS.items():
        if pattern.search(text):
            findings.append({"type": "SQLi", "rule": name})
    for name, pattern in MALICIOUS_URL_PATTERNS.items():
        if pattern.search(text):
            findings.append({"type": "URL", "rule": name})
    cleaned = SCRIPT_BLOCK.sub(" ", text)
    cleaned = ANY_TAG.sub(" ", cleaned)
    cleaned = XSS_PATTERNS["javascript_uri"].sub(" ", cleaned)
    cleaned = " ".join(cleaned.split())
    types = sorted({f["type"] for f in findings})
    return {
        "threat_detected": bool(findings),
        "xss": "XSS" in types,
        "sqli": "SQLi" in types,
        "suspicious_url": "URL" in types,
        "findings": findings,
        "threat_types": types,
        "sanitized": html.escape(text, quote=True),
        "cleaned_text": cleaned,
        "neutralized": bool(findings),
        "status": ("THREAT NEUTRALIZED" if findings else "CLEAN"),
    }


def merge_reports(*reports):
    """Combine several field reports; the first report supplies text fields."""
    base = dict(reports[0])
    findings = [f for r in reports for f in r["findings"]]
    base["findings"] = findings
    base["threat_detected"] = bool(findings)
    base["xss"] = any(r["xss"] for r in reports)
    base["sqli"] = any(r["sqli"] for r in reports)
    base["suspicious_url"] = any(r.get("suspicious_url") for r in reports)
    base["threat_types"] = sorted({f["type"] for f in findings})
    base["neutralized"] = bool(findings)
    base["status"] = "THREAT NEUTRALIZED" if findings else "CLEAN"
    return base


def validate_review_payload(data, max_chars=1000):
    """Validate the /api/analyze body. Returns (clean_dict, errors)."""
    errors = []
    if not isinstance(data, dict):
        return None, ["Body must be a JSON object."]
    values = {}
    for key, low, high, required in (("product_name", 1, 100, True),
                                     ("review", 3, max_chars, True),
                                     ("category", 0, 50, False)):
        value = data.get(key, "")
        if value is None:
            value = ""
        if not isinstance(value, str):
            errors.append(f"'{key}' must be a string.")
            continue
        value = CONTROL_CHARS.sub("", value).strip()
        if required and not value:
            errors.append(f"'{key}' is required.")
        elif value and not low <= len(value) <= high:
            errors.append(f"'{key}' must be {low}-{high} characters.")
        values[key] = value
    if errors:
        return None, errors
    values["category"] = values["category"].lower() or "general"
    if values["category"] not in CATEGORIES:
        values["category"] = "other"
    return values, []


def apply_security_headers(response, no_store=False):
    """Attach OWASP-recommended response headers."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = CSP
    response.headers["Referrer-Policy"] = "no-referrer"
    if no_store:
        response.headers["Cache-Control"] = "no-store"
    return response
