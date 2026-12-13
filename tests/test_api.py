import os

import pytest


def post(client, review, product="Widget", category=""):
    payload = {"product_name": product, "review": review}
    if category:
        payload["category"] = category
    return client.post("/api/analyze", json=payload)


def test_index_and_health(client):
    assert client.get("/").status_code == 200
    assert client.get("/health").get_json()["status"] == "UP"


def test_analyze_positive(client):
    response = post(client, "The new cloud release is super fast, reliable, and smooth!", category="ui")
    body = response.get_json()
    assert response.status_code == 201 and body["status"] == "ok"
    data = body["data"]
    assert data["sentiment"] == "POSITIVE" and data["priority"] == "P3"
    assert data["category"] == "ui"
    assert {c["course_id"] for c in data["concepts_activated"]} >= {7, 8, 13, 14, 15}


def test_analyze_critical_updates_metrics(client):
    post(client, "Checkout service crash and severe latency error on payment API!", category="payments")
    kpis = client.get("/api/metrics").get_json()["data"]["kpis"]
    assert kpis["p1_incidents"] == 1 and kpis["total_requests"] == 1


def test_analyze_xss_is_neutralized(client):
    data = post(client, "<script>alert('hacked')</script> Terrible bug in login!").get_json()["data"]
    assert data["priority"] == "P2" and data["security"]["xss"]
    assert "<script" not in data["sanitized_review"]


def test_analyze_spam(client):
    data = post(client, "Buy now! Click here http://promo-bot.test for free money!").get_json()["data"]
    assert data["sentiment"] == "SPAM / FLAGGED" and data["priority"] == "P2"


def test_validation_and_content_type(client):
    assert client.post("/api/analyze", json={"review": "hi"}).status_code == 400
    assert client.post("/api/analyze", data="x", content_type="text/plain").status_code == 415
    assert client.post("/api/analyze", data="{bad", content_type="application/json").status_code == 400


def test_oversized_request_rejected(client):
    big = {"product_name": "P", "review": "a" * 40000}
    assert client.post("/api/analyze", json=big).status_code == 413


def test_reviews_logs_concepts_and_implementation(client):
    post(client, "Great and amazing product")
    assert client.get("/api/reviews").get_json()["data"]["total"] == 1
    assert client.get("/api/logs").get_json()["data"]["logs"]
    courses = client.get("/api/concepts").get_json()["data"]["courses"]
    assert len(courses) == 15
    assert next(c for c in courses if c["course_id"] == 8)["activation_count"] >= 1
    assert client.get("/api/reviews?limit=abc").status_code == 400

    impl = client.get("/api/implementation/13")
    assert impl.status_code == 200
    assert impl.get_json()["data"]["preview"]["file"] == "security.py"
    assert client.get("/api/implementation/99").status_code == 404


def test_live_preview_does_not_inflate_metrics(client):
    res = client.post("/api/preview", json={
        "product_name": "App",
        "review": "teh dashboard is very slow and crashes",
    })
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["preview"] is True
    assert data["sentiment"] == "NEGATIVE"
    assert not data["sentence_check"]["is_correct"]
    assert client.get("/api/metrics").get_json()["data"]["kpis"]["total_requests"] == 0


def test_git_endpoint(client):
    import project_info
    res = client.get("/api/git?active=1")
    assert res.status_code == 200
    git = res.get_json()["data"]
    assert "branch" in git and "commit" in git and "commits" in git
    assert "sync_status" in git and "github" in git and "ci" in git
    assert project_info.parse_github_slug("https://github.com/user/repo.git") == "user/repo"
    assert project_info.parse_github_slug("git@github.com:user/repo.git") == "user/repo"
    ci_pass = project_info.ci_status({
        "reachable": True,
        "latest_run": {"run_number": 1, "conclusion": "success", "status": "completed",
                       "branch": "main", "sha": "abc1234"},
    })
    assert ci_pass["status"] == "PASSING"


def test_unknown_route_returns_json_error(client):
    response = client.get("/nope")
    assert response.status_code == 404 and response.get_json()["status"] == "error"


@pytest.mark.skipif(os.environ.get("TRUSTLENS_SELFCHECK") == "1", reason="avoid recursive self-check")
def test_self_check_endpoint(client):
    body = client.post("/api/run-self-check").get_json()["data"]
    assert body["total"] > 0 and body["failed"] == 0
    assert body["bdd"]["total"] >= 2 and body["bdd"]["failed"] == 0
