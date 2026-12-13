# TrustLens — Real-Time AI Product Review & DevSecOps Triage

**Developed by:** Atharva Sunil Raut  
**Academic Foundation:** IBM DevOps and Software Engineering Professional Certificate (15 Courses)

TrustLens is a lightweight, offline-first Flask web application that triages product reviews in real time, protects against malicious payloads, tracks SRE Golden Signals and JSON audit logs, and exposes a **Live IBM Concept Transparency Dashboard** showing *which* IBM course concept runs on each action, *where* it lives in code, and *how* it operates.

---

## 1. Project Overview
Modern engineering teams receive mixed feedback streams combining positive praise, urgent production outages, promotional spam, and active security attacks (XSS/SQLi). TrustLens processes incoming reviews through a 6-stage pipeline (`Validate -> Security scan -> NLP analysis -> Priority routing -> Store -> Observe`) while simultaneously illuminating the corresponding IBM DevOps and Software Engineering concepts in real time.

## 2. Problem Statement
Ordinary sentiment-analysis demos fail to distinguish security attacks from product feedback, lack incident prioritization, omit observability, and present static course checklists instead of genuine implementation evidence. TrustLens solves this by tying every operational step to executable backend modules, honest architectural status indicators, and live concept inspection.

## 3. Objectives
- Classify reviews deterministically and offline using an explainable rule-based Python NLP engine.
- Route reviews into **P1 (Critical Incident)**, **P2 (Blocked Threat)**, and **P3 (Standard Feedback)** with explicit reasoning.
- Neutralize XSS, SQL-injection patterns, and suspicious URLs before NLP processing and enforce OWASP HTTP security headers.
- Provide real-time Golden Signals telemetry and structured JSON audit logs (`logs/trustlens.jsonl`).
- Run real `pytest` and `behave` BDD checks directly from the dashboard.
- Maintain strict academic honesty between genuinely implemented features, configured automation, and architectural demonstrations.

## 4. Technology Stack
- **Backend:** Python 3.10+, Flask, `python-dotenv`, `requests` (keep-alive session to SambaNova Cloud), SQLite (`:memory:` by default or configurable file)
- **AI / NLP:** Real-Time SambaNova Cloud LLM (`gemma-4-31B-it`, `SAMBANOVA_API_KEY` via `.env`) + Hybrid generalizing offline Python NLP fallback (morphological lexicons + phrase cues + Multinomial Naive Bayes)
- **Frontend:** HTML5, CSS3 (Clean White `#FFFFFF`/`#F8FAFC`, Primary Cobalt Blue `#0F62FE`/`#1E3A8A`, Single Ink Text `#111827`), Vanilla JavaScript (zero CDNs, zero external libraries)
- **Testing & Quality:** `pytest`, `behave`, `bandit`, `flake8`
- **CI/CD & Automation:** Git, GitHub Actions (`.github/workflows/ci.yml`), `run.bat` (Windows 11), `run.sh` (Linux/macOS)

## 5. System Architecture
TrustLens is designed as a **modular monolith** with explicit microservice-style module boundaries:
```text
Browser UI (HTML/CSS/Vanilla JS)
   │
   ▼  HTTP/JSON (CSP, nosniff, DENY, no-referrer)
app.py (Flask REST API & request pipeline)
   ├──▶ security.py           (Payload validation, XSS/SQLi/URL shield, OWASP headers)
   ├──▶ ai_client.py          (Persistent-session SambaNova Cloud real-time LLM client)
   ├──▶ nlp_engine.py         (Hybrid AI orchestration + generalizing Naive Bayes & rule fallback)
   ├──▶ storage.py            (Thread-safe parameterized SQLite persistence)
   ├──▶ observability.py      (4 Golden Signals, KPI counters, JSONL audit logs)
   ├──▶ concept_registry.py   (Authoritative 15-course registry + code excerpt inspector)
   ├──▶ selfcheck.py          (Real pytest + behave BDD test runner)
   └──▶ project_info.py       (Git metadata, CI workflow check, sprint board, SDLC/CALMS)
```

## 6. Folder Structure
```text
trustlens/
├── app.py                     # Flask application factory and REST API endpoints
├── config.py                  # 12-Factor environment configuration loader
├── security.py                # DevSecOps input validation, XSS/SQLi/URL scan, headers
├── nlp_engine.py              # Explainable rule-based NLP classifier & priority router
├── storage.py                 # Thread-safe parameterized SQLite repository
├── observability.py           # Golden signals telemetry and structured JSON logger
├── concept_registry.py        # Authoritative IBM 15-course mapping & code snippet reader
├── project_info.py            # Git, scripts, CI, sprint board, SDLC & container status
├── selfcheck.py               # Fixed-command pytest + behave execution & parser
├── templates/index.html       # Single-page responsive dashboard template
├── static/css/style.css       # Clean white & primary-blue accessible stylesheet
├── static/js/dashboard.js     # Vanilla JS UI controller (uses textContent only)
├── tests/                     # pytest suite (unit/TDD, security, API, BDD scenarios)
├── features/                  # behave Gherkin feature files & step definitions
├── logs/.gitkeep              # Runtime JSONL audit log directory
├── .github/workflows/ci.yml   # GitHub Actions CI pipeline (flake8, bandit, pytest, behave)
├── .env.example               # Example environment configuration (secrets never committed)
├── .flake8                    # Linting configuration
├── .gitignore                 # Ignore rules for venv, .env, caches, logs
├── pytest.ini                 # Pytest discovery settings
├── requirements.txt           # Python dependencies
├── run.bat                    # Windows 11 setup, test, scan, lint & run script
├── run.sh                     # Linux/macOS setup, test, scan, lint & run script
├── README.md                  # Complete project guide
└── PROJECT_DOCUMENTATION.md   # Deep technical & academic evaluation guide
```
*(Note: `storage.py`, `project_info.py`, and `selfcheck.py` cleanly separate database, project metadata, and test-runner concerns from `app.py`.)*

## 7. IBM 15-Course Mapping
Served dynamically by `GET /api/concepts` from `concept_registry.py` (including both project titles and verified Coursera curriculum titles):

| # | Course Title | Core Concept | Module / File | Runtime Status |
|---|---|---|---|---|
| 1 | Introduction to DevOps | DevOps culture & CALMS | `app.py`, `dashboard.js` | `IMPLEMENTED` |
| 2 | Introduction to Cloud Computing | Stateless 12-Factor config & `/health` | `config.py`, `.env.example` | `IMPLEMENTED` (local only) |
| 3 | Introduction to Agile Development and Scrum | Sprints, backlog, sprint badges | `project_info.py` | `DEMONSTRATED` |
| 4 | Introduction to Software Engineering | SDLC & modular architecture | Project layout | `IMPLEMENTED` |
| 5 | Introduction to Software Engineering Tools and Practices (*Getting Started with Git and GitHub*) | Git branch & commit tracking | `.git`, `.gitignore`, `project_info.py` | `IMPLEMENTED` / `CONFIGURED` if uninitialized |
| 6 | Introduction to Linux Commands and Shell Scripting (*Hands-on Introduction...*) | Shell & batch automation | `run.sh`, `run.bat` | `IMPLEMENTED` |
| 7 | Python for Data Science, AI and Development | Explainable Python NLP | `nlp_engine.py` | `IMPLEMENTED` |
| 8 | Developing AI Applications with Python and Flask | Flask REST API & JSON payloads | `app.py` | `IMPLEMENTED` |
| 9 | Introduction to Containers with Docker, Kubernetes & OpenShift | Containerization & orchestration design | `project_info.py` | `DEMONSTRATED` (**NOT DEPLOYED**) |
| 10 | Application Development using Microservices and Serverless | Service boundaries | `security.py`, `nlp_engine.py`, `storage.py`, `observability.py` | `DEMONSTRATED` (modular monolith) |
| 11 | Introduction to Software Testing (*Test and Behavior Driven Development*) | TDD, BDD, unit, security & API tests | `tests/`, `features/`, `selfcheck.py` | `IMPLEMENTED` |
| 12 | Continuous Integration and Continuous Delivery | GitHub Actions pipeline | `.github/workflows/ci.yml` | `CONFIGURED` (remote not queried) |
| 13 | Application Security and DevSecOps (*Application Security for Developers...*) | XSS/SQLi/URL shield, headers, Bandit | `security.py` | `IMPLEMENTED` |
| 14 | Introduction to Site Reliability Engineering (*Monitoring and Observability...*) | Golden Signals & JSON logs | `observability.py` | `IMPLEMENTED` |
| 15 | Software Engineering Capstone (*DevOps Capstone Project*) | End-to-end integration & Concept Inspector | All modules + `concept_registry.py` | `IMPLEMENTED` |

## 8. API Documentation
All `/api/*` endpoints return JSON in a consistent envelope (`{"status": "ok"|"error", "request_id": "...", "data"|"error": ...}`):
- `GET /` — Dashboard HTML page
- `GET /health` — Liveness status (`status`, `uptime_seconds`, `environment`)
- `POST /api/analyze` — Accepts JSON `{"product_name": str, "review": str, "category": str?}`; returns `201` with NLP results, security report, latency, pipeline stage timings, and activated courses (`400` validation error, `413` oversized, `415` non-JSON)
- `GET /api/reviews?limit=20` — Returns stored reviews
- `GET /api/metrics` — Returns KPIs and 4 Golden Signals
- `GET /api/logs?limit=30` — Returns recent structured JSON audit logs
- `GET /api/concepts` — Returns the authoritative 15-course registry, status legend, and live activation timeline
- `GET /api/implementation/<course_id>` — Returns read-only live code excerpt and metadata for course `1..15`
- `GET /api/project-info` — Returns Git, environment, scripts, CI, container status, sprint board, SDLC, and CALMS data
- `POST /api/run-self-check` — Runs real `pytest` and `behave` suites with fixed commands and returns parsed results

## 9. Security Implementation
- **Input Validation:** Strict type, length, control-character stripping, JSON Content-Type check (`415`), and `MAX_CONTENT_LENGTH` limit (`413`).
- **XSS & Injection Defense:** Regex detection for `<script>`, inline `on*=`, `javascript:`/`vbscript:`/`data:text/html`, HTML tags, SQL injection patterns, and suspicious URLs. Neutralized via `html.escape(text, quote=True)` and tag stripping prior to NLP.
- **Safe Rendering & SQL:** Dashboard JavaScript strictly uses `textContent` and DOM builders (never `innerHTML`). All SQLite statements use `?` placeholders; user SQL is never executed.
- **OWASP Response Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, strict `Content-Security-Policy`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` on `/api/*`.
- **Secret Management:** Loaded via `python-dotenv` / environment variables (`SECRET_KEY` auto-generated at startup if unset, never logged or returned to clients).

## 10. AI & NLP Methodology
`nlp_engine.py` + `ai_client.py` operate a two-tier real-time pipeline:
- **Tier 1 (Live AI via SambaNova Cloud):** Sends sanitized review text over a persistent HTTP keep-alive `requests.Session()` to `https://api.sambanova.ai/v1/chat/completions` (`SAMBANOVA_API_KEY` stored only in `.env`, never logged or hardcoded). Strictly validates/clamps the returned JSON and enforces `security.py` P2 threat precedence against prompt injection.
- **Tier 2 (Generalizing Hybrid Fallback):** If the API key is missing, in test mode, or SambaNova returns an upstream error (e.g. HTTP 402 billing required), TrustLens immediately runs morphological stem matching, HTTP/outage phrase detection, negation handling, and an in-memory Multinomial Naive Bayes classifier trained at startup in <2 ms (no large model downloads).

## 11. Testing Methodology
- **Unit & TDD (`tests/test_unit_tdd.py`):** Sentiment scoring, negation flipping, P1/P2/P3 rules, spam, determinism.
- **Security (`tests/test_security.py`):** Script tags, event handlers, `javascript:`/`vbscript:` URIs, SQLi patterns, malicious URLs, validation, OWASP headers.
- **API Integration (`tests/test_api.py`):** End-to-end REST endpoints, metrics updates, error codes (`400`, `404`, `413`, `415`), `/api/implementation/<id>`, `/api/run-self-check`.
- **BDD (`features/trustlens.feature` + `tests/test_bdd_scenarios.py`):** Given/When/Then scenarios executed via both `pytest` and `behave`.

## 12. CI/CD Workflow
`.github/workflows/ci.yml` configures GitHub Actions on `push` and `pull_request` to run `flake8 .`, `bandit -r . -ll -x ./venv,./tests`, `python -m pytest -v`, and `behave`. Locally, the dashboard honestly displays `CONFIGURED` without claiming a live remote pass.

## 13. Observability Implementation
`observability.py` measures the **4 Golden Signals**:
1. **Latency:** Average tracked request duration in milliseconds (`time.perf_counter()`).
2. **Traffic:** Tracked API request count (dashboard polling endpoints `/api/metrics`, `/api/logs`, `/api/concepts`, `/health` are excluded).
3. **Errors:** Percentage of tracked requests returning HTTP 4xx/5xx.
4. **Saturation:** Active in-flight HTTP requests (explicitly documented as app-level load only; host CPU/memory is not measured).
Structured JSON logs are kept in a thread-safe rolling buffer and appended to `logs/trustlens.jsonl`.

## 14. Installation
```bash
python -m venv venv
```
Activate on Windows 11:
```cmd
venv\Scripts\activate
```
Activate on Linux/macOS:
```bash
source venv/bin/activate
```
Install dependencies:
```bash
pip install -r requirements.txt
```
Optional `.env` setup:
```bash
copy .env.example .env
```

## 15. Execution
One-command startup with automated tests and security scans:
- **Windows 11:** `run.bat`
- **Linux/macOS:** `./run.sh`
- **Direct Flask launch:** `python app.py`

Then open `http://127.0.0.1:5000` in your browser.

### Optional: Pushing to GitHub & Triggering CI/CD
The local repository already includes `.github/workflows/ci.yml` and `.gitignore` (protecting `.env`). To publish to GitHub (`https://github.com/rautatharva706-create`):
1. Create an empty repository named `trustlens` on GitHub under `rautatharva706-create`.
2. Verify or set remote and push:
```bash
git remote -v
git push -u origin main
```
Once pushed, GitHub Actions will automatically run `flake8`, `bandit`, `pytest`, and `behave`.

## 16. Live Demonstration Guide (7-Minute Exam)
Use the four built-in presets in order:
1. **Positive feedback:** `"The new cloud release is super fast, reliable, and smooth!"` -> `POSITIVE`, `P3`, highlights Courses 7, 8, 14, 15.
2. **Critical outage:** `"Checkout service crash and severe latency error on payment API!"` -> `NEGATIVE`, `P1 Critical Incident`, increments P1 KPI and logs `WARN`.
3. **XSS attack:** `"<script>alert('hacked')</script> Terrible bug in login!"` -> `P2 Blocked Threat`, triggers **XSS Shield**, neutralizes `<script>`, activates Course 13.
4. **Spam:** `"Buy now! Click here http://promo-bot.test for free money!"` -> `SPAM / FLAGGED`, `P2 Blocked Threat`, activates Courses 7 and 13.

Then showcase **IBM 15-Course Concept Inspector** (click **View Implementation / Explain** on Course 13 or Course 7), **API Inspector**, **Run Live TDD & Security Self-Test**, and **JSON Audit Logs**.

## 17. Known Limitations
- Deterministic rule-based NLP only (no trained deep-learning model).
- Local modular monolith; Docker, Kubernetes, OpenShift, cloud hosting, and serverless functions are NOT deployed.
- In-memory SQLite (`:memory:`) resets stored reviews on restart unless `DB_PATH` is pointed to a file.
- Agile Sprint Board uses structured demonstration data (no live Jira integration).
- Git branch/commit pill reads `.git` locally and shows `UNAVAILABLE` until `git init` and an initial commit are created.
- Saturation measures in-flight requests only, not host CPU/RAM.

## 18. Future Enhancements
- Containerize via a hardened multi-stage `Dockerfile` and Kubernetes manifests.
- Add optional local ML sentiment model comparison alongside rule-based explanations.
- Persist reviews to PostgreSQL or file-backed SQLite by default.
- Query live GitHub Actions workflow status via authenticated REST API.
- Add role-based authentication and webhook incident alerts.
