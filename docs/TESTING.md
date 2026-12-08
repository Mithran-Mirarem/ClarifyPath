# Testing record — ClarifyPath v1.3.5

Run from the project root:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Expected result for this package: **43 passed**.

The test suite covers:

- API health, version, SQLite readiness, cache and security headers
- Static homepage, ClarifyPath page title, JavaScript, CSS and custom favicon delivery
- Versioned `/api/health` identity check (`app: ClarifyPath`, version `1.3.5`); confirms the wrong BriefMind app is not being served
- No `/api/sessions` frontend dependency; ClarifyPath uses `/api/projects` routes
- Project creation, evidence-linked extraction and exact quote retention
- Non-whitespace validation for new and revised requests
- Intent-first category classification for deliverables, role-driven features (including admin inventory management), responsibilities, constraints and timelines
- Vague timeline handling and missing exact date decisions
- Mobile app template and separate offline-data/synchronisation clarification
- Context-sensitive acceptance checks for inspection/photos, supervisor review, offline sync, notifications, Android pilot and Definition of Done; role-specific regression tests prevent unrelated upload-validation and duplicate checkout checks
- Draft-pending-client-confirmation status and generated Markdown brief
- Question queue scoring and refresh after answers
- Conflict preservation and explicit human resolution
- Contradiction-safe acceptance suggestions and brief output
- NetworkX dependency graph relationships, including offline-to-Definition-of-Done, report-to-review and review-to-notification edges
- Directed acyclic graph invariant
- Stable source requirement IDs across inserted/edited sentences, after subsequent answers and during migration
- Scope revision history and no-op revision handling, including current dependency-reference integrity after insertions and edits
- Migration of earlier saved projects without losing client answers or changing existing Definition-of-Done IDs; v1.3.1 clothing-store projects are migrated to the corrected inventory classification and content-owner checks
- Removal of the unauthenticated project-list endpoint
- Safe localStorage fallback behavior, new-workspace filter reset, answer input validation and title-length alignment
- Three repeatable synthetic calibration scenarios
- Screenshot-matched field-inspection metrics, adaptive question order, dependency invariants and draft brief output
- Isolation between separate e-commerce and field-inspection workspaces during revision-history updates

Static frontend checks include `node --check frontend/app.js`, presence of the accessible graph labels/tooltip text and responsive graph CSS. The application was also exercised through FastAPI TestClient and HTTP smoke tests.

**Browser-test limitation:** The container's Chromium policy blocked direct navigation to its local Uvicorn test server (`ERR_BLOCKED_BY_ADMINISTRATOR`). This package therefore does not claim a full rendered browser end-to-end test. The participant must check the final app in Chrome after extraction and verify the public deployment URL after hosting. For local Windows runs, port 8765 is reserved for ClarifyPath and `verify_windows.bat` checks the active page/API identity.
