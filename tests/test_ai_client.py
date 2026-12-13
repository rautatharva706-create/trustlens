import json
from unittest.mock import MagicMock

import requests

import ai_client
import nlp_engine
import security
from app import create_app


def test_sambanova_live_inference_and_security_precedence(monkeypatch):
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "choices": [{
            "message": {
                "content": json.dumps({
                    "sentiment": "POSITIVE",
                    "priority": "P3",
                    "urgency": "LOW",
                    "confidence": 94,
                    "spam": False,
                    "keywords": ["snappy", "responsive"],
                    "priority_reason": "Positive user experience.",
                    "explanation": "Customer praised speed.",
                })
            }
        }]
    }
    monkeypatch.setattr(ai_client._SESSION, "post", lambda *a, **kw: fake_resp)

    settings = {"AI_ENABLED": True, "SAMBANOVA_API_KEY": "test-dummy-key", "SAMBANOVA_MODEL": "gemma-4-31B-it"}
    sec = security.inspect_input("Great snappy app")
    res = nlp_engine.analyze_review("Portal", "ui", sec["cleaned_text"], security_report=sec, settings=settings)
    assert res["sentiment"] == "POSITIVE" and res["priority"] == "P3"
    assert res["ai_status"]["status"] == "LIVE"
    assert "SambaNova" in res["analysis_mode"]

    # Security engine P2 block must override LLM output if a threat was detected
    xss_sec = security.inspect_input("<script>alert(1)</script> Great snappy app")
    xss_res = nlp_engine.analyze_review(
        "Portal", "login", xss_sec["cleaned_text"], security_report=xss_sec, settings=settings
    )
    assert xss_res["priority"] == "P2" and xss_res["ai_status"]["status"] == "LIVE"


def test_sambanova_http_402_falls_back_gracefully(monkeypatch, tmp_path):
    fake_resp = MagicMock()
    fake_resp.status_code = 402
    fake_resp.json.return_value = {
        "error": {"code": "PAYMENT_METHOD_REQUIRED", "message": "Add a payment method."}
    }
    monkeypatch.setattr(ai_client._SESSION, "post", lambda *a, **kw: fake_resp)

    app = create_app({
        "TESTING": True,
        "AI_ENABLED": True,
        "SAMBANOVA_API_KEY": "secret-should-never-leak",
        "SAMBANOVA_MODEL": "gemma-4-31B-it",
        "LOG_DIR": str(tmp_path),
    })
    client = app.test_client()
    body = client.post("/api/analyze", json={
        "product_name": "Billing",
        "category": "payments",
        "review": "My card got charged twice during subscription renewal and nobody answers!",
    }).get_json()["data"]

    assert body["priority"] == "P1" and body["sentiment"] == "NEGATIVE"
    assert body["ai_status"]["status"] == "FALLBACK"
    assert body["ai_status"]["http_status"] == 402
    assert body["ai_status"]["error_code"] == "PAYMENT_METHOD_REQUIRED"
    assert "secret-should-never-leak" not in json.dumps(body)


def test_sambanova_network_error_falls_back(monkeypatch):
    def _boom(*args, **kwargs):
        raise requests.Timeout("timed out")

    monkeypatch.setattr(ai_client._SESSION, "post", _boom)
    settings = {"AI_ENABLED": True, "SAMBANOVA_API_KEY": "test-dummy-key"}
    sec = security.inspect_input("Really impressed with how clean and snappy the dashboard feels!")
    res = nlp_engine.analyze_review("App", "ui", sec["cleaned_text"], security_report=sec, settings=settings)
    assert res["sentiment"] == "POSITIVE"
    assert res["ai_status"]["status"] == "NETWORK_ERROR"
