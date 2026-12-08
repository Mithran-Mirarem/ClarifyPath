# ClarifyPath — Round 2 Build (v1.3.5)

ClarifyPath turns a raw project request into an evidence-linked discovery workspace: candidate requirements, unresolved decisions, prioritized clarification questions, a transparent dependency map, draft acceptance checks and an editable project brief.

Version 1.3.5 is the screenshot-audited submission build. It retains the v1.3.3 commerce and dependency refinements, verifies the field-inspection dashboard against the supplied brief, and adds a cross-project history-isolation regression test.

**Participant:** VP Mithramoorthy  
**Hackathon:** CodeCrafters India 2026  
**Build:** Round 2 MVP, v1.3.5

## What the application does

1. Accepts a website/web-application or mobile-application request.
2. Splits the request into candidate requirements while retaining exact source quotations.
3. Classifies source statements as deliverables, features, constraints, responsibilities, acceptance or timeline items. Role actions such as an admin managing inventory are treated as application features; explicit client/owner commitments such as supplying product photos are treated as responsibilities. Vague wording such as “modern”, “quickly” and “next quarter” is flagged for clarification.
4. Adds missing-decision records when important information is not stated. For example, “works offline” does not automatically define which records/photos must be available locally or how synchronization and retry should work.
5. Builds a directed, acyclic NetworkX dependency model with human-readable relationship labels. Every explicit source requirement is connected to Definition of Done when that decision exists; relevant workflow relationships are added only when their source wording supports them.
6. Ranks open questions with the transparent heuristic `P(q) = 0.40I + 0.30D + 0.20U + 0.10B`, then compares the result with current source order.
7. Records answers, preserves conflicting answers until a person resolves them, and records activity events.
8. Compares revised request wording. Unchanged statements retain their requirement IDs, answers and history; changed wording is reopened for confirmation; new statements receive new IDs.
9. Generates an editable Markdown brief. Only confirmed requirements appear in confirmed scope. Suggested checks remain drafts pending client confirmation.

## Main workflows to demonstrate

Generated sample briefs are included at `docs/FIELD_INSPECTION_SAMPLE_BRIEF.md` and `docs/ECOMMERCE_SAMPLE_BRIEF.md`; both are produced by the current analysis and brief-generation code.


### Website / web application

Use **Load a working example** with the Website template. Review the source-linked requirements, vague wording, missing page/role/content/timeline/integration decisions, adaptive question order, dependency map and generated brief.

### Mobile application

Use **Load a working example** with the Mobile application template. The sample demonstrates a field-inspection workflow. ClarifyPath separates the offline requirement from the still-missing decision about local records/photos and reconnect synchronization. It also identifies “next quarter” as an unclear release timeline instead of silently accepting it as an exact date.

### Contradiction and revision tracking

Answer an open question. Submit a different answer for the same requirement and resolve the conflict using **Keep existing** or **Accept latest**. Then revise the original request by adding, removing or changing a sentence. Existing requirement IDs and activity references remain stable across the revision.

## Round 2 improvements

| Improvement | Implemented behaviour | Demo path |
|---|---|---|
| Adaptive question calibration | Weighted priority score, visible factor values and source-order comparison | Overview → Run 3-scenario comparison |
| Contradiction and scope tracking | Human conflict resolution, retained answer history, content-aligned revision matching and stable requirement IDs | Questions → answer twice → resolve; then Change history → Compare revision |
| Templates and acceptance traceability | Website/mobile templates, specific draft checks, structured Definition-of-Done release-readiness prompts and dependency links | Create both templates → Requirements / Dependency map / Project brief |

The three calibration scenarios are synthetic and repeatable. They are not interviews, user research or proof that the heuristic is statistically optimal.

## Product design

The frontend uses a custom editorial workbench direction: warm paper surfaces, graphite navigation, serif display headings, compact mono labels, and restrained olive/persimmon accents. It is built with HTML, custom CSS and vanilla JavaScript; no frontend build chain or component-library starter is required. The dependency map uses topological layers, wrapped node labels, full-text hover/accessibility labels and a horizontally scrollable canvas on smaller screens.

## Technology and implementation disclosure

- **API:** Python 3.11+, FastAPI, Pydantic
- **Dependency modelling:** NetworkX
- **Persistence:** SQLite with WAL mode, foreign-key enforcement, busy timeout and explicit connection cleanup
- **Client:** HTML, CSS and vanilla JavaScript
- **Tests:** pytest + FastAPI TestClient
- **AI processing:** Deterministic, evidence-first parsing and rule-based prioritization. No hosted LLM is called and no API key is required.

**Stack adjustment:** Round 1 proposed React + TypeScript + Tailwind. This Round 2 package uses dependency-free vanilla JavaScript and custom CSS served by FastAPI. This is an implementation adjustment for a single-service, low-friction judge demo; it is not described as a completed React application.

ChatGPT was used extensively as an AI coding assistant to generate and refine implementation code. This contribution should be disclosed to the organiser. The participant should review and be able to explain the submitted implementation rather than claim unaided manual coding. No third-party application-building plugin was used.

## Run locally on Windows

1. Install Python 3.11 or newer.
2. Extract the project ZIP into a normal writable folder.
3. Double-click `start_windows.bat`.
4. The script creates `.venv`, installs runtime dependencies, checks that the dedicated local port is free and starts the ClarifyPath server.
5. Open **http://127.0.0.1:8765** in a browser. Do not use port 8000; it may belong to another local app such as BriefMind. Keep the terminal window open while using the app; press `Ctrl+C` to stop it.

For manual setup:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

The Linux/macOS local launcher is `./start.sh`. It binds to loopback by default. The Docker container binds to `0.0.0.0` for its hosting environment.

The first launch needs an internet connection to install Python dependencies. Google Fonts may be fetched by the browser for typography; project text and answers are not sent to Google Fonts or an external LLM provider.

## Run tests

From the project root:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

On Windows, after the environment has been created once, `test_windows.bat` installs test dependencies and runs the test suite. The package is expected to report **43 passed** including the v1.3.5 launch-identity checks.

## Local launch identity

ClarifyPath uses port **8765** for local Windows/macOS/Linux runs so it does not collide with other projects that commonly use port 8000. The `/api/health` response identifies `app: ClarifyPath` and the running version. `verify_windows.bat` checks both the HTML page title and API identity. The ClarifyPath frontend calls `/api/projects`; a `/api/sessions` 404 belongs to a different frontend/backend and is not a ClarifyPath route.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health, version and parser mode |
| GET | `/api/templates` | Available project templates |
| GET | `/api/demo` | Website sample request |
| GET | `/api/calibration` | Three synthetic prioritization scenarios |
| POST | `/api/projects` | Analyse and create a workspace |
| GET | `/api/projects/{id}` | Read one workspace by its project ID |
| GET | `/api/projects/{id}/events` | Read that workspace's activity log |
| POST | `/api/projects/{id}/answer` | Record a client answer or create a conflict |
| POST | `/api/projects/{id}/resolve` | Resolve a conflict by human choice |
| POST | `/api/projects/{id}/revise` | Compare a revised request |
| GET | `/api/projects/{id}/brief` | Generate a Markdown project brief |

There is intentionally **no server-wide project-list endpoint**. Recent project IDs are retained in the current browser's local storage and fetched individually. This avoids an unauthenticated route that would enumerate every workspace stored by the service.

API documentation is at `http://127.0.0.1:8765/docs`; health check is at `http://127.0.0.1:8765/api/health`. After startup, run `verify_windows.bat` to confirm the page title, app identity and version.

## Deploy as one web service

The FastAPI service serves the API and frontend together. The package includes `Dockerfile` and `render.yaml` for a single Render Web Service.

1. Push this project folder to a GitHub repository.
2. In Render, choose **New → Blueprint**, connect the repository and confirm it detects `render.yaml` and the root Dockerfile.
3. Deploy and wait for `/api/health` to report `status: ok`.
4. Open the generated public URL in a private/incognito browser window and complete the demo workflow.
5. If durable project storage is needed, configure a persistent disk and set `CLARIFYPATH_DB` to a writable file path on that disk. A container's ephemeral filesystem may be replaced during restarts/deployments.

A public URL is **not** created by this ZIP. GitHub and hosting accounts, repository connection, any paid storage plan and submission of the actual deployment URL must be completed by the participant. Do not submit a `localhost` or placeholder URL.

## Security, privacy and limitations

- The current MVP has **no login, authentication or tenant isolation**. A person who knows a project UUID can read or modify that workspace. The removed project-list route prevents bulk enumeration but does not replace authentication. Use only synthetic/demo data on a public deployment; do not enter confidential client requests or personal data.
- CORS is disabled by default for cross-origin browser access. If a separate frontend origin is intentionally used, set `CORS_ORIGINS` to an explicit comma-separated allow-list; do not use `*` for a public deployment.
- SQLite is appropriate for a single-instance prototype. Production multi-user deployment requires authentication, authorization, rate limiting, managed persistence and an operational backup strategy.
- Extraction is sentence-based. Each source sentence is a candidate requirement; the user must review the register and may need to split or combine statements.
- Vague-term detection is rule-based and cannot identify every ambiguity or hidden dependency.
- Graph links, priority scores and acceptance checks are deterministic suggestions. They are not proof of necessity, trained predictions, client-approved conditions or release sign-off.
- A conflict requires a human decision. The app never silently selects which answer wins.
- Revision matching preserves identical source statements and matches likely edits using text similarity. It is an MVP revision aid, not a full semantic version-control engine; review its added/changed/removed results.
- No client notification, contract signature, external service call, hosted LLM integration or native mobile binary is produced by this application.

## Source tree

```text
clarifypath_round2/
├── backend/
│   ├── main.py
│   └── test_smoke.py
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── data/                         # runtime SQLite location; database files are ignored
├── docs/
├── VERSION
├── requirements.txt
├── requirements-dev.txt
├── start_windows.bat
├── test_windows.bat
├── start.sh
├── render.yaml
├── Dockerfile
├── .env.example
└── README.md
```
