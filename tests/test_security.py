import security


def test_script_tag_detected_and_escaped():
    report = security.inspect_input("<script>alert('hacked')</script> Terrible bug in login!")
    assert report["xss"] and report["neutralized"]
    assert "<script" not in report["sanitized"]
    assert "&lt;script&gt;" in report["sanitized"]
    assert "script" not in report["cleaned_text"].lower()


def test_event_handler_and_js_uri_detected():
    assert security.inspect_input('<img src=x onerror=alert(1)>')["xss"]
    assert security.inspect_input("click javascript:alert(1)")["xss"]
    assert security.inspect_input("open vbscript:msgbox(1)")["xss"]


def test_sql_injection_and_malicious_url_detected():
    assert security.inspect_input("x' OR '1'='1")["sqli"]
    assert security.inspect_input("1; DROP TABLE reviews")["sqli"]
    assert security.inspect_input("visit http://evil-phish.test/steal")["suspicious_url"]


def test_clean_text_not_flagged():
    assert not security.inspect_input("Lovely product, works well.")["threat_detected"]


def test_validation_rules():
    clean, errors = security.validate_review_payload({"product_name": "Phone", "review": "Nice one"})
    assert not errors and clean["category"] == "general"
    clean_cat, errors_cat = security.validate_review_payload(
        {"product_name": "Phone", "review": "Nice one", "category": "payments"})
    assert not errors_cat and clean_cat["category"] == "payments"
    _, errors = security.validate_review_payload({"product_name": "", "review": "x"})
    assert errors
    _, errors = security.validate_review_payload(["not", "a", "dict"])
    assert errors


def test_security_headers_present(client):
    response = client.get("/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["Referrer-Policy"] == "no-referrer"
    api_res = client.get("/api/metrics")
    assert api_res.headers.get("Cache-Control") == "no-store"
