# TrustLens — Detailed Technical & Academic Documentation

**Author:** Atharva Sunil Raut  
**Program:** IBM DevOps and Software Engineering Professional Certificate (15 Courses)

---

## 1. Architectural Philosophy: Modular Monolith & Live Transparency
TrustLens is built around two core engineering principles:
1. **Honest Scope:** A lightweight local Python/Flask application should never pretend to run distributed Kubernetes clusters or deep-learning transformers. Where IBM certificate concepts are architectural or pre-configured rather than runtime-deployed (Courses 3, 9, 10, 12), TrustLens explicitly labels them `DEMONSTRATED`, `CONFIGURED`, or `NOT DEPLOYED`.
2. **Single Source of Truth (`concept_registry.py`):** The 15-course mapping, status legend, module paths, and live activation records live in `concept_registry.py`. Both the Concept Inspector (`GET /api/concepts`), the live code preview modal (`GET /api/implementation/<course_id>`), and review badges read from this single authoritative backend source.

---

## 2. End-to-End Request Lifecycle (`POST /api/analyze`)
Every review submission executes a timed 6-stage pipeline:
1. **Request Initialization (`before_request` in `app.py`):** Assigns a 12-char `request_id`, starts `time.perf_counter()`, and increments `obs.in_flight` for tracked routes.
2. **Validation (`security.validate_review_payload`):** Enforces `application/json` (`415`), size bounds via `MAX_CONTENT_LENGTH` (`413`), strips ASCII control characters, validates `product_name` (1–100 chars), `review` (3–1000 chars), and normalizes optional `category` (`general`, `payments`, `login`, `performance`, `ui`, `support`, `other`). Invalid requests activate Courses 8 and 13 and return HTTP `400`.
3. **Security Inspection (`security.inspect_input` + `merge_reports`):** Scans both `review` and `product_name` against XSS patterns (`script_tag`, `event_handler`, `javascript_uri`, `html_injection`), SQLi patterns (`sql_union_select`, `sql_tautology`, `sql_destructive`, `sql_comment_tail`), and malicious URL heuristics (`suspicious_url`). Produces `sanitized` (`html.escape(..., quote=True)`) for safe display and `cleaned_text` (tags stripped) for NLP.
4. **Hybrid Real-Time AI & Explainable NLP (`ai_client.py` + `nlp_engine.py`):**
   - **Tier 1 (SambaNova Cloud LLM):** Uses a pooled `requests.Session()` to `https://api.sambanova.ai/v1/chat/completions` (`SAMBANOVA_MODEL`, default `gemma-4-31B-it`), validating/clamping returned JSON and preserving `security.py` P2 threat overrides against prompt injection.
   - **Tier 2 (Generalizing Local Hybrid NLP Fallback):** Automatically activates when offline, in test mode, or if SambaNova returns an error (such as HTTP 402 `PAYMENT_METHOD_REQUIRED`), combining morphological stem matching, phrase/HTTP-status detectors, negation handling, and an in-memory Multinomial Naive Bayes classifier.
   - Assigns priority in strict precedence: **P2 (Blocked Threat)** > **P1 (Critical Incident)** > **P3 (Standard Feedback)**, with human-readable `priority_reason`, `explanation`, and honest `ai_status`.
5. **Persistence & Telemetry (`storage.py` & `observability.py`):** Inserts the record via parameterized SQL (`INSERT INTO reviews ... VALUES (?, ?, ?, ?)`), updates Golden Signal KPIs, writes a structured JSON entry to the rolling buffer and `logs/trustlens.jsonl`.
6. **Concept Activation & Response (`concept_registry.py`):** Records timestamped activations for Courses 8, 13, 7, 1, 2, 10, 14, and 15, returning HTTP `201` with `stages`, `concepts_activated`, `security`, and NLP fields.

---

## 3. Complete 15-Course Implementation & Verification Matrix

| Course | Title (Prompt / Official Coursera) | Status | Backend Module | Visible UI Element | Trigger Action |
|---|---|---|---|---|---|
| 1 | Introduction to DevOps | `IMPLEMENTED` | `app.py`, `project_info.py` | 6-Stage DevOps Pipeline & CALMS cards | Submit review |
| 2 | Introduction to Cloud Computing | `IMPLEMENTED` (local) | `config.py`, `.env.example` | `12-Factor Stateless Mode` pill & Environment card | Startup / `/health` |
| 3 | Introduction to Agile Development and Scrum | `DEMONSTRATED` | `project_info.py` (`sprint_board`) | Agile Sprint Board with Sprint 1–3 & Backlog badges | Page load / Engineering |
| 4 | Introduction to Software Engineering | `IMPLEMENTED` | Modular package layout | SDLC & Module Architecture card | Page load / Engineering |
| 5 | Software Engineering Tools & Practices (*Getting Started with Git and GitHub*) | `IMPLEMENTED` / `CONFIGURED` | `project_info.git_info()`, `.gitignore` | Header/Footer Branch & Commit pills | `git init` + commit |
| 6 | Linux Commands & Shell Scripting (*Hands-on Introduction...*) | `IMPLEMENTED` | `run.sh`, `run.bat` | Shell Automation card | Run `run.bat` / `run.sh` |
| 7 | Python for Data Science, AI & Development | `IMPLEMENTED` | `nlp_engine.py` | NLP tags, matched keywords, confidence bar | Analyze review |
| 8 | Developing AI Applications with Python and Flask | `IMPLEMENTED` | `app.py` | Interactive API Inspector & REST JSON envelopes | Any API action |
| 9 | Containers w/ Docker, Kubernetes & OpenShift | `DEMONSTRATED` (**NOT DEPLOYED**) | `project_info.containerization()` | Containers card (`NOT DEPLOYED` badges) | Open Engineering |
| 10 | Microservices and Serverless | `DEMONSTRATED` (modular monolith) | Cross-module boundaries | Component Architecture card & pipeline modules | Submit review |
| 11 | Introduction to Software Testing (*Test & Behavior Driven Dev.*) | `IMPLEMENTED` | `tests/`, `features/`, `selfcheck.py` | Live TDD, BDD & Security Self-Test panel | Click Self-Test button |
| 12 | CI/CD | `CONFIGURED` | `.github/workflows/ci.yml` | Header `CI/CD: CONFIGURED` pill & CI card | Push to GitHub |
| 13 | Application Security & DevSecOps (*App Security for Developers...*) | `IMPLEMENTED` | `security.py` | Dedicated **XSS Shield** card & security reports | Submit XSS / SQLi review |
| 14 | Site Reliability Engineering (*Monitoring & Observability...*) | `IMPLEMENTED` | `observability.py` | 4 Golden Signals, KPI cards, JSON Audit Logs | Any tracked request |
| 15 | Software Engineering Capstone (*DevOps Capstone Project*) | `IMPLEMENTED` | `concept_registry.py` + all modules | **IBM 15-Course Concept Inspector** & Code Modal | View Implementation / Analyze |

---

## 4. Security Threat Model & Controls
- **Stored/Reflected DOM XSS:** Prevented on the backend by HTML-escaping (`html.escape`) and on the frontend by exclusively using `document.createTextNode` / `element.textContent` (zero `innerHTML` usage). Enforced in-browser via strict `Content-Security-Policy` (`script-src 'self'; object-src 'none'; frame-ancestors 'none'`).
- **SQL Injection:** Prevented architecturally by parameterized `sqlite3` queries (`?` bindings) in `storage.py`. Pattern detection in `security.py` provides visibility and P2 threat blocking.
- **Clickjacking & MIME Sniffing:** Mitigated via `X-Frame-Options: DENY` and `X-Content-Type-Options: nosniff`.
- **Command Injection:** `project_info.py` only permits two hardcoded read-only `git` tuples (`_GIT_ALLOWED`), and `selfcheck.py` executes only fixed `pytest` and `behave` invocations with `shell=False`. Neither accepts user parameters.
- **Error Leakage & Secret Exposure:** Global `@app.errorhandler(Exception)` suppresses stack traces (`500 INTERNAL_ERROR`), and `config.py` never serializes `SECRET_KEY` to APIs or logs.

---

## 5. PPT-to-Project Consistency Map (10 Slides)
| Slide | Slide Topic | Project Correspondence Visible in Live UI |
|---|---|---|
| 1 | Project Identity & Author | Top bar: `TrustLens · Real-Time AI Review Intelligence`, Footer: `Atharva Sunil Raut` |
| 2 | Courses 1–5 | Pipeline & CALMS (`C1`), Stateless Pill (`C2`), Sprint Badges (`C3`), SDLC Card (`C4`), Git Footer (`C5`) |
| 3 | Courses 6–10 | Shell Scripts Card (`C6`), NLP Tags (`C7`), API Inspector (`C8`), `NOT DEPLOYED` Containers Card (`C9`), Modular Boundaries (`C10`) |
| 4 | Courses 11–15 | Live TDD/BDD Self-Test (`C11`), CI/CD Badge (`C12`), XSS Shield (`C13`), Golden Signals & JSON Logs (`C14`), Concept Inspector (`C15`) |
| 5 | Real-World Applications | Product category selector, P1 Outage Alerts, P2 Spam/XSS Blocking, P3 Feedback Triage |
| 6 | Actual TrustLens Architecture | 6-stage timed pipeline (`Validate -> Security -> NLP -> Route -> Store -> Observe`) + Engineering Module List |
| 7 | Course Mapping 1–8 | Concept Inspector Courses 1–8 + `View Implementation / Explain` live code modal |
| 8 | Course Mapping 9–15 | Concept Inspector Courses 9–15 + honest status legend (`IMPLEMENTED`, `ACTIVE`, `CONFIGURED`, `DEMONSTRATED`) |
| 9 | 7-Minute Demo Roadmap | 4 Preset buttons (`Positive`, `Critical`, `XSS`, `Spam`) + Self-Test + Logs |
| 10 | Conclusion & Takeaways | Live Concept Activity Timeline proving end-to-end activation counts |

---

## 6. Seven-Minute Academic Presentation Roadmap
- **0:00–0:30 · Introduction:** Problem of noisy/malicious product reviews; TrustLens goal.
- **0:30–1:30 · IBM 15-Course Integration:** Explain the single authoritative `concept_registry.py` and honest status vocabulary.
- **1:30–2:30 · Architecture & Concept Transparency:** Walk through the modular monolith (`app.py`, `security.py`, `nlp_engine.py`, `observability.py`, `storage.py`) and 12-Factor/Container honesty.
- **2:30–3:30 · NLP & Security:** Explain deterministic lexicon + negation rules and XSS/SQLi neutralization (`html.escape` + OWASP headers + `textContent`).
- **3:30–4:00 · Observability & Testing:** Explain the 4 Golden Signals, JSONL logs, and `pytest`/`behave`/`bandit` verification.
- **4:00–6:30 · Live Demo:**
  1. Click **1. Positive feedback** -> `POSITIVE / P3`, Courses 7, 8, 14, 15 activate.
  2. Click **2. Critical outage** -> `NEGATIVE / P1`, P1 KPI rises, `WARN` log appears.
  3. Click **3. XSS attack** -> **XSS Shield** triggers `THREAT NEUTRALIZED`, `<script>` escaped, Course 13 activates.
  4. Click **4. Spam** -> `SPAM / FLAGGED / P2`.
  5. Open **Concept Inspector** -> click **View Implementation / Explain** on Course 13 -> inspect live `security.py` code.
  6. Open **API Inspector** -> show real request/response JSON.
  7. Click **Run Live TDD & Security Self-Test** -> show live `pytest` + `behave` pass counts and Course 11 activation.
- **6:30–7:00 · Q&A:** Reference Known Limitations and Future Enhancements honestly.
