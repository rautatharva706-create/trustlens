"""Hybrid Real-Time AI & Explainable Python NLP Engine (IBM Course 7).

Tier 1 (Live Mode): Real-time inference via SambaNova Cloud LLM (ai_client.py)
when SAMBANOVA_API_KEY is configured and active.
Tier 2 (Offline / Fallback Mode): Deterministic generalizing Python NLP
combining morphological keyword lexicons, phrase/HTTP-status detectors,
negation handling, an in-memory Multinomial Naive Bayes text classifier, and
real-time sentence quality / grammar & spelling diagnostics.
"""
import math
import re
from collections import Counter, defaultdict

import ai_client

TOKEN_RE = re.compile(r"[a-z0-9']+")
WORD_RE = re.compile(r"[A-Za-z']+")
URL_RE = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
DUP_WORD_RE = re.compile(r"\b([a-z]+)\s+\1\b", re.IGNORECASE)
REPEAT_PUNCT_RE = re.compile(r"([!?.,])\1{2,}")
CONSONANT_RUN_RE = re.compile(r"[bcdfghjklmnpqrstvwxyz]{5,}", re.IGNORECASE)
VOWEL_RE = re.compile(r"[aeiouy]", re.IGNORECASE)

_TYPO_FIXES = {
    "teh": "the", "recieve": "receive", "seperate": "separate", "occured": "occurred",
    "untill": "until", "definately": "definitely", "wierd": "weird", "alot": "a lot",
    "thier": "their", "becuase": "because", "wich": "which", "verry": "very",
    "goood": "good", "badd": "bad", "sentce": "sentence", "recoginze": "recognize",
    "chack": "check", "wrk": "work", "wrking": "working", "lgoin": "login",
    "paymnet": "payment", "suport": "support", "serivce": "service", "chekout": "checkout",
    "doesnt": "doesn't", "dont": "don't", "wont": "won't", "cant": "can't",
    "isnt": "isn't", "didnt": "didn't", "im": "I'm", "ive": "I've", "wrost": "worst",
}
_TECH_ACRONYMS = {"http", "https", "html", "sql", "xss", "sqli", "ssl", "tls", "csv", "jwt", "sdk", "sms", "otp"}
_GRAMMAR_PATTERNS = [
    (re.compile(r"(?<!\bdoes\s)(?<!\bdid\s)(?<!\bwill\s)(?<!\bwould\s)(?<!\bcan\s)"
                r"(?<!\bcould\s)(?<!\bdo\s)\bnot work\b", re.IGNORECASE),
     "Missing auxiliary verb before 'not work' (use 'does not work' or 'is not working')."),
    (re.compile(r"\b(?:is|was|are|were|looks|seems)\s+broke\b", re.IGNORECASE),
     "Use past participle 'broken' instead of 'broke'."),
    (re.compile(r"\b(?:it|app|system|page|button|server|service|checkout)\s+"
                r"(?:crash|work|fail|freeze|load|respond)\b", re.IGNORECASE),
     "Check verb agreement (for example: 'crashes', 'works', 'fails', or past tense)."),
    (re.compile(r"\bvery\s+much\s+(?:good|bad|fast|slow|nice)\b", re.IGNORECASE),
     "Avoid 'very much' before basic adjectives (use 'very good', 'very fast', etc.)."),
]

POSITIVE = {
    "fast", "reliable", "smooth", "great", "love", "excellent", "amazing",
    "awesome", "good", "happy", "perfect", "easy", "helpful", "best",
    "fantastic", "stable", "intuitive", "quick", "nice", "wonderful",
    "clean", "responsive", "solid", "snappy", "impressed", "seamless",
    "loved", "recommend", "recommended", "brilliant", "superb",
    "delightful", "effortless", "accurate", "dependable", "improved",
}
NEGATIVE = {
    "terrible", "bad", "slow", "crash", "crashes", "crashed", "crashing",
    "error", "errors", "bug", "bugs", "broken", "fail", "failed", "failure",
    "failing", "worst", "horrible", "awful", "hate", "useless", "severe",
    "outage", "down", "timeout", "refund", "declined", "unusable",
    "frustrating", "issue", "issues", "unresponsive", "unavailable",
    "degraded", "freeze", "freezing", "froze", "frozen", "hang", "hanging",
    "hung", "lag", "lagging", "sluggish", "rejected", "stuck", "blank",
    "corrupted", "nightmare", "disappointed", "painful", "waste", "unreliable",
    "dropped", "disconnect", "disconnected", "deducted", "overcharged",
}
NEGATORS = {
    "not", "no", "never", "isn't", "wasn't", "don't", "doesn't", "didn't",
    "cannot", "can't", "unable", "won't", "wont", "hardly", "neither",
}
INCIDENT_AREAS = {
    "payment", "payments", "checkout", "login", "logon", "auth", "crash",
    "crashes", "crashed", "crashing", "outage", "latency", "timeout",
    "billing", "performance", "api", "service", "server", "database",
    "application", "app", "system", "card", "subscription", "renewal",
    "account", "signin", "otp", "2fa", "gateway", "network", "dashboard",
}
INCIDENT_FAILURES = {
    "crash", "crashes", "crashed", "crashing", "fail", "failed", "failure",
    "failing", "error", "errors", "down", "outage", "severe", "major",
    "timeout", "broken", "bug", "slow", "declined", "unable", "can't",
    "cannot", "issue", "issues", "unresponsive", "unavailable", "degraded",
    "freeze", "freezing", "froze", "frozen", "hang", "hanging", "hung",
    "rejected", "stuck", "overcharged", "deducted", "500", "502", "503", "504",
}
INCIDENT_PHRASES = (
    ("charged twice", "billing"), ("double charge", "billing"),
    ("won't load", "performance"), ("wont load", "performance"),
    ("doesn't work", "service"), ("doesnt work", "service"),
    ("can't pay", "payment"), ("cant pay", "payment"),
    ("can't sign in", "login"), ("locked out", "login"),
    ("gateway timeout", "api"), ("bad gateway", "api"),
    ("takes forever", "performance"), ("blank screen", "app"),
    ("keeps crashing", "crash"), ("memory leak", "performance"),
    ("rate limit", "api"),
)
SPAM_PHRASES = (
    "buy now", "click here", "free money", "limited offer", "act now",
    "you won", "winner", "100% free", "earn money", "promo code",
    "claim prize", "free gift", "earn $", "work from home", "guaranteed income",
)
POSITIVE_STEMS = {
    "fast", "reliab", "smooth", "great", "lov", "excell", "amaz", "awesom",
    "good", "happi", "perfect", "easi", "help", "best", "fantast", "stabl",
    "intuit", "quick", "wonder", "respons", "snapp", "impress", "seamless",
    "recommend", "brillian", "superb", "delight", "improv",
}
NEGATIVE_STEMS = {
    "terribl", "bad", "slow", "crash", "error", "bug", "broken", "fail",
    "worst", "horribl", "aw", "hat", "useless", "sever", "outag", "down",
    "timeout", "refund", "declin", "unus", "frustrat", "issu", "unrespons",
    "unavail", "degrad", "freez", "froz", "hang", "lag", "sluggish",
    "reject", "stuck", "corrupt", "nightmar", "disappoint", "pain", "wast",
    "unreliab", "overcharg", "disconnect",
}

PRIORITY_LABELS = {
    "P1": "CRITICAL INCIDENT",
    "P2": "BLOCKED THREAT",
    "P3": "STANDARD FEEDBACK",
}

_TRAINING_DATA = [
    ("POSITIVE", "Super fast, reliable, smooth, and responsive cloud platform."),
    ("POSITIVE", "Really impressed with how clean and intuitive the new release feels."),
    ("POSITIVE", "Best developer experience we adopted this year, works seamlessly."),
    ("POSITIVE", "Customer support was helpful and everything works wonderfully."),
    ("POSITIVE", "Love the performance upgrade, pages open instantly and feel solid."),
    ("POSITIVE", "Great stability and effortless onboarding for our entire team."),
    ("NEGATIVE", "Terrible experience, buttons do not respond and UI feels clunky."),
    ("NEGATIVE", "Awful update, ruined our workflow and wasted two hours today."),
    ("NEGATIVE", "Very disappointed with the sluggish dashboard and confusing menus."),
    ("NEGATIVE", "Horrible product quality, completely unusable on mobile devices."),
    ("NEGATIVE", "Frustrating bugs everywhere and support never replied to tickets."),
    ("NEGATIVE", "Worst release yet, things keep breaking after yesterday's patch."),
    ("P1", "Checkout service crash and severe latency error on payment API."),
    ("P1", "Card got charged twice during subscription renewal and checkout failed."),
    ("P1", "Users locked out of login portal with 504 gateway timeout errors."),
    ("P1", "Major performance degradation, dashboard takes 30 seconds and throws 500."),
    ("P1", "Production database down and mobile app freezes on every payment."),
    ("P1", "Cannot sign in with OTP and billing service is completely unresponsive."),
    ("SPAM", "Buy now! Click here http://promo-bot.test for free money!"),
    ("SPAM", "Earn $500 daily from home, limited offer, claim prize at bit.ly/cash."),
    ("SPAM", "You won a free gift! Use promo code WINNER at http://deal.test now."),
    ("SPAM", "100% free guaranteed income, act now and click http://offer.test."),
    ("NEUTRAL", "The parcel arrived on Tuesday afternoon."),
    ("NEUTRAL", "Updated the workspace documentation and version number to 2.1."),
    ("NEUTRAL", "Scheduled maintenance window is planned for next Sunday."),
    ("NEUTRAL", "The package contains two cables and a setup guide."),
]


def _stem(token):
    if len(token) <= 4:
        return token
    if token.endswith("ies") and len(token) > 5:
        return token[:-3] + "i"
    for suffix in ("ingly", "edly", "ing", "ied", "ies", "ed", "ly", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def _features(text):
    tokens = TOKEN_RE.findall(text.lower())
    stems = [_stem(t) for t in tokens]
    bigrams = [f"{stems[i]}_{stems[i + 1]}" for i in range(len(stems) - 1)]
    return stems + bigrams


class _NaiveBayesTriage:
    """Lightweight deterministic Naive Bayes classifier trained at startup."""

    def __init__(self, samples):
        self.class_counts = Counter()
        self.word_counts = defaultdict(Counter)
        self.vocab = set()
        self.total_docs = len(samples)
        for label, text in samples:
            self.class_counts[label] += 1
            for feat in _features(text):
                self.word_counts[label][feat] += 1
                self.vocab.add(feat)
        self.vocab_size = max(1, len(self.vocab))
        self.totals = {lbl: sum(cnt.values()) for lbl, cnt in self.word_counts.items()}

    def predict(self, text):
        feats = _features(text)
        if not feats:
            return "NEUTRAL", 0.0
        log_probs = {}
        for label, doc_count in self.class_counts.items():
            lp = math.log(doc_count / self.total_docs)
            denom = self.totals[label] + self.vocab_size
            wc = self.word_counts[label]
            for feat in feats:
                lp += math.log((wc[feat] + 1.0) / denom)
            log_probs[label] = lp
        max_lp = max(log_probs.values())
        exp_scores = {lbl: math.exp(lp - max_lp) for lbl, lp in log_probs.items()}
        norm = sum(exp_scores.values())
        probs = {lbl: val / norm for lbl, val in exp_scores.items()}
        best_label = max(probs, key=probs.get)
        return best_label, probs[best_label]


_NB_MODEL = _NaiveBayesTriage(_TRAINING_DATA)


def check_sentence(text):
    """Evaluate sentence grammar, spelling, clarity and produce a correction suggestion."""
    clean = " ".join((text or "").split())
    if not clean:
        return {
            "is_correct": False,
            "status": "INVALID / EMPTY",
            "score": 0,
            "issues": ["Input is empty."],
            "suggestion": "Enter a complete sentence.",
            "source": "Local Grammar & Clarity Engine",
        }

    issues = []
    penalty = 0
    words = WORD_RE.findall(clean)
    lowered_words = [w.lower() for w in words]

    # Gibberish & structure checks
    if len(words) < 3:
        issues.append("Sentence is very short (fewer than 3 words); add more context.")
        penalty += 25

    gibberish = []
    for w in lowered_words:
        if w in _TECH_ACRONYMS or len(w) < 4:
            continue
        if CONSONANT_RUN_RE.search(w) or not VOWEL_RE.search(w):
            gibberish.append(w)
    if gibberish:
        issues.append("Unrecognized or gibberish word(s): " + ", ".join(gibberish[:3]) + ".")
        penalty += 35

    # Spelling / typo checks
    typos = []
    for w in lowered_words:
        if w in _TYPO_FIXES and w not in typos:
            typos.append(w)
    if typos:
        pairs = [f"'{t}' -> '{_TYPO_FIXES[t]}'" for t in typos[:4]]
        issues.append("Possible spelling/contraction fix: " + ", ".join(pairs) + ".")
        penalty += 15 * min(3, len(typos))

    if re.search(r"\bi\b", clean):
        issues.append("Pronoun 'i' should be capitalized as 'I'.")
        penalty += 10

    # Grammar pattern checks
    for pattern, message in _GRAMMAR_PATTERNS:
        if pattern.search(clean):
            issues.append(message)
            penalty += 20

    # Capitalization, repetition & punctuation
    if clean[0].islower():
        issues.append("Sentence should begin with a capital letter.")
        penalty += 10
    dup = DUP_WORD_RE.search(clean)
    if dup:
        issues.append(f"Repeated consecutive word: '{dup.group(1)}'.")
        penalty += 15
    if REPEAT_PUNCT_RE.search(clean):
        issues.append("Excessive repeated punctuation detected.")
        penalty += 10
    if len(words) >= 3 and clean[-1] not in ".!?":
        issues.append("Missing ending punctuation (., !, or ?).")
        penalty += 10

    # Build auto-suggested correction
    suggested = clean
    for bad, fix in _TYPO_FIXES.items():
        suggested = re.sub(rf"\b{re.escape(bad)}\b", fix, suggested, flags=re.IGNORECASE)
    suggested = re.sub(r"\bi\b", "I", suggested)
    suggested = DUP_WORD_RE.sub(r"\1", suggested)
    suggested = REPEAT_PUNCT_RE.sub(r"\1", suggested)
    suggested = re.sub(r"\bnot work\b", "does not work", suggested, flags=re.IGNORECASE)
    suggested = re.sub(r"\b(is|was|are|were)\s+broke\b", r"\1 broken", suggested, flags=re.IGNORECASE)
    if suggested and suggested[0].islower():
        suggested = suggested[0].upper() + suggested[1:]
    if len(words) >= 3 and suggested[-1] not in ".!?":
        suggested += "."

    score = max(10, min(100, 100 - penalty))
    if gibberish and penalty >= 35:
        status = "GIBBERISH / INVALID"
    elif issues:
        status = "NEEDS CORRECTION"
    else:
        status = "CORRECT SENTENCE"

    return {
        "is_correct": not issues,
        "status": status,
        "score": score,
        "issues": issues,
        "suggestion": "Sentence is clear, properly punctuated, and grammatically valid." if not issues else suggested,
        "source": "Local Grammar & Clarity Engine",
    }


def _negation_blocked(tokens, index):
    """Return True if the token is negated by an immediately preceding negator."""
    for back in (1, 2):
        if index >= back and tokens[index - back] in NEGATORS:
            return True
    return False


def _active(tokens, vocabulary):
    """Words from vocabulary that are present and not negated."""
    found = []
    for index, token in enumerate(tokens):
        if token in vocabulary and not _negation_blocked(tokens, index) and token not in found:
            found.append(token)
    return found


def analyze(text, security_report=None):
    """Classify sentiment, urgency, spam, priority, and sentence correctness."""
    threats = (security_report or {}).get("threat_types", [])
    lowered = text.lower()
    tokens = TOKEN_RE.findall(lowered)
    positive, negative = [], []
    for index, token in enumerate(tokens):
        negated = _negation_blocked(tokens, index)
        stem = _stem(token)
        if token in POSITIVE or (stem in POSITIVE_STEMS and token not in NEGATIVE):
            (negative if negated else positive).append(f"not {token}" if negated else token)
        elif token in NEGATIVE or (stem in NEGATIVE_STEMS and token not in POSITIVE):
            (positive if negated else negative).append(f"not {token}" if negated else token)
    positive = list(dict.fromkeys(positive))
    negative = list(dict.fromkeys(negative))

    spam_hits = [p for p in SPAM_PHRASES if p in lowered]
    urls = URL_RE.findall(text)
    spam_score = len(spam_hits) + (len(urls) if urls else 0)
    is_spam = spam_score >= 2
    spam_keywords = spam_hits + ([f"url({len(urls)})" if len(urls) > 1 else "url"] if urls else [])

    areas = _active(tokens, INCIDENT_AREAS)
    failures = _active(tokens, INCIDENT_FAILURES)
    for phrase, area in INCIDENT_PHRASES:
        if phrase in lowered:
            if area not in areas:
                areas.append(area)
            if phrase not in failures:
                failures.append(phrase)

    score = len(positive) - len(negative)
    is_p1 = bool(areas and failures) and score <= 0
    incident = list(dict.fromkeys(areas + failures))

    if is_p1 and score == 0 and not positive:
        score = -1
        for cue in ("cannot", "can't", "unable", "won't", "wont", "doesn't"):
            if cue in tokens and cue not in negative:
                negative.append(cue)

    nb_label, nb_prob = _NB_MODEL.predict(text)
    used_nb = False
    if not is_spam and score == 0 and not positive and not negative:
        if nb_label == "SPAM" and nb_prob >= 0.72:
            is_spam = True
            used_nb = True
        elif nb_label == "P1" and nb_prob >= 0.62:
            is_p1 = True
            used_nb = True
            score = -1
        elif nb_label in ("POSITIVE", "NEGATIVE") and nb_prob >= 0.62:
            score = 1 if nb_label == "POSITIVE" else -1
            used_nb = True

    if is_spam:
        sentiment, confidence = "SPAM / FLAGGED", min(99, 60 + 10 * max(1, spam_score))
    elif score > 0:
        sentiment = "POSITIVE"
        confidence = min(98, round(nb_prob * 100) if used_nb else 50 + 15 * score)
    elif score < 0:
        sentiment = "NEGATIVE"
        confidence = min(98, round(nb_prob * 100) if used_nb else 50 + 15 * abs(score))
    else:
        sentiment, confidence = "NEUTRAL", (55 if positive else 60)

    if threats:
        priority = "P2"
        reason = (f"Security engine detected {', '.join(threats)} input; blocked as a threat "
                  "before incident triage.")
    elif is_spam:
        priority = "P2"
        reason = f"Spam score {spam_score} (promotional phrases/URL); blocked as a threat."
    elif is_p1:
        priority = "P1"
        reason = ("Failure cues (" + ", ".join(failures) + ") combined with critical area ("
                  + ", ".join(areas) + ") indicate a service incident.")
    else:
        priority = "P3"
        reason = "No threat or critical-incident pattern; routed as ordinary feedback."

    urgency = {"P1": "CRITICAL", "P2": "HIGH"}.get(priority, "MEDIUM" if sentiment == "NEGATIVE" else "LOW")
    nb_note = f" Naive Bayes prior={nb_label} ({round(nb_prob * 100)}%)." if used_nb else ""
    explanation = (
        f"Hybrid Python NLP: {len(positive)} positive vs {len(negative)} negative cue(s) "
        f"-> {sentiment}. Spam score {spam_score}.{nb_note} "
        "Lightweight offline rules + Naive Bayes (no external deep-learning download)."
    )
    return {
        "sentiment": sentiment,
        "confidence": confidence,
        "matched_keywords": {
            "positive": positive,
            "negative": negative,
            "spam": spam_keywords,
            "incident": incident,
        },
        "urgency": urgency,
        "spam": is_spam,
        "priority": priority,
        "priority_label": PRIORITY_LABELS[priority],
        "priority_reason": reason,
        "explanation": explanation,
        "sentence_check": check_sentence(text),
    }


def analyze_review(product_name, category, cleaned_text, security_report=None,
                   settings=None, allow_cooldown=False):
    """Run Tier 1 SambaNova real-time LLM when available, with Tier 2 hybrid fallback."""
    live_result, ai_status = ai_client.analyze_with_sambanova(
        product_name, category, cleaned_text, settings,
        security_report=security_report, allow_cooldown=allow_cooldown,
    )
    if live_result is not None:
        return live_result

    fallback = analyze(cleaned_text, security_report=security_report)
    if ai_status["status"] == "DISABLED":
        mode = "Hybrid Local NLP (Offline/Testing)"
    elif ai_status.get("http_status"):
        mode = f"Hybrid Local NLP (SambaNova HTTP {ai_status['http_status']})"
    else:
        mode = f"Hybrid Local NLP ({ai_status['status']})"
    fallback["analysis_mode"] = mode
    fallback["ai_status"] = ai_status
    return fallback
