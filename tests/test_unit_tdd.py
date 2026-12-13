import nlp_engine
import security


def run(text):
    return nlp_engine.analyze(text, security.inspect_input(text))


def test_positive_review_is_p3():
    r = run("The new cloud release is super fast, reliable, and smooth!")
    assert r["sentiment"] == "POSITIVE" and r["priority"] == "P3"
    assert {"fast", "reliable", "smooth"} <= set(r["matched_keywords"]["positive"])


def test_critical_incident_is_p1():
    r = run("Checkout service crash and severe latency error on payment API!")
    assert r["sentiment"] == "NEGATIVE" and r["priority"] == "P1"
    assert r["urgency"] == "CRITICAL"


def test_major_performance_and_login_incidents_are_p1():
    perf = run("Major performance issues in checkout API!")
    assert perf["priority"] == "P1" and perf["sentiment"] == "NEGATIVE"
    login = run("Cannot login to the payment portal")
    assert login["priority"] == "P1" and login["sentiment"] == "NEGATIVE"


def test_negated_incident_not_falsely_p1():
    r = run("No issues at all, payment is fast and smooth!")
    assert r["sentiment"] == "POSITIVE" and r["priority"] == "P3"


def test_neutral_review():
    r = run("The parcel arrived on Tuesday.")
    assert r["sentiment"] == "NEUTRAL" and r["priority"] == "P3"


def test_negation_flips_sentiment():
    assert run("This is not good at all")["sentiment"] == "NEGATIVE"


def test_spam_is_blocked_p2():
    r = run("Buy now! Click here http://promo-bot.test for free money!")
    assert r["sentiment"] == "SPAM / FLAGGED" and r["priority"] == "P2" and r["spam"]


def test_unseen_real_world_reviews_generalize():
    billing = run("My card got charged twice during subscription renewal!")
    assert billing["sentiment"] == "NEGATIVE" and billing["priority"] == "P1"

    praise = run("Really impressed with how clean, snappy, and seamless the new UI feels!")
    assert praise["sentiment"] == "POSITIVE" and praise["priority"] == "P3"

    complaint = run("Awful update, ruined our workflow and wasted two hours today.")
    assert complaint["sentiment"] == "NEGATIVE"


def test_sentence_quality_checker():
    good = nlp_engine.check_sentence("The new cloud release is super fast, reliable, and smooth!")
    assert good["is_correct"] and good["status"] == "CORRECT SENTENCE" and good["score"] == 100

    flawed = nlp_engine.check_sentence("teh app not work very bad")
    assert not flawed["is_correct"] and flawed["status"] == "NEEDS CORRECTION"
    assert flawed["issues"] and flawed["suggestion"] != "teh app not work very bad"

    gib = nlp_engine.check_sentence("xzqptlwk mnvprst")
    assert not gib["is_correct"] and gib["status"] == "GIBBERISH / INVALID"


def test_confidence_range_and_determinism():
    text = "Great and amazing but one bug"
    first, second = run(text), run(text)
    assert first == second
    assert 0 <= first["confidence"] <= 100
