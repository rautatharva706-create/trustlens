import os
import sys
import tempfile

from behave import given, then, when

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app import create_app  # noqa: E402


@given("the TrustLens app is running")
def step_app(context):
    app = create_app({"TESTING": True, "LOG_DIR": tempfile.mkdtemp()})
    context.client = app.test_client()


@when('I submit the review "{text}"')
def step_submit(context, text):
    context.data = context.client.post(
        "/api/analyze", json={"product_name": "Demo", "review": text}).get_json()["data"]


@then('the priority is "{priority}"')
def step_priority(context, priority):
    assert context.data["priority"] == priority


@then('the security status is "{status}"')
def step_security(context, status):
    assert context.data["security"]["status"] == status
