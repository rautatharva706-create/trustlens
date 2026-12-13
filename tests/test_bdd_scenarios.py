"""BDD-style Given/When/Then scenarios (mirrors features/*.feature for behave)."""


def given_review(client, text):
    return client.post("/api/analyze", json={"product_name": "Demo", "review": text})


def test_scenario_critical_incident_routing(client):
    # Given a customer reports a payment outage
    # When the review is submitted
    data = given_review(client, "Checkout service crash and severe latency error on payment API!").get_json()["data"]
    # Then it is routed as a P1 critical incident
    assert data["priority"] == "P1"


def test_scenario_xss_attack_is_blocked(client):
    data = given_review(client, "<script>alert('hacked')</script> Terrible bug in login!").get_json()["data"]
    assert data["security"]["status"] == "THREAT NEUTRALIZED" and data["priority"] == "P2"


def test_scenario_positive_feedback_is_standard(client):
    data = given_review(client, "The new cloud release is super fast, reliable, and smooth!").get_json()["data"]
    assert data["sentiment"] == "POSITIVE" and data["priority_label"] == "STANDARD FEEDBACK"
