# ClarifyPath v1.3.1 — Stabilization release

## Requirement classification and missing decisions

- Replaced incidental keyword-order classification with intent-first source classification. A lead sentence such as “Build a mobile app…” is a deliverable; a separate shopping-cart sentence is a feature; a deadline or quarter is a timeline; explicit offline conditions are constraints.
- A mobile request that says “work offline” no longer suppresses the missing decision about which records/photos must be available offline and how reconnect sync/retry should behave.
- A bare “Android release” or “website launch” does not count as a complete timeline. An explicit date, date window, quarter/year or deadline is needed. Vague terms such as “next quarter” and “quickly” remain unclear.
- Timeline acceptance checks now attach to source statements classified as timeline items.

## Dependency model

- Added explicit inspection-to-review, inspection-to-offline, review-to-notification relationships where the request wording supports them.
- Every explicit source requirement continues to link to Definition of Done.
- Missing role/data-handling decisions link to the source workflows they govern.
- The graph remains a directed acyclic graph for deterministic topological display.
- The graph algorithm version is now 3; old saved projects rebuild their graph on first read.

## Stable history and revision IDs

- Existing requirement IDs are retained across revisions for unchanged or matched source statements and existing template decisions.
- Newly added source statements/decisions receive IDs above the existing maximum, preventing old event-log references from silently pointing to a different requirement.
- Static baseline ranking now follows the current request order rather than numeric ID order.
- Submitting identical request text no longer creates an empty revision.
- The new state migration re-analyses older requests, adds the separate offline-data decision where needed, refreshes categories and graph edges, and preserves exact-match client answers/history.

## Privacy and runtime reliability

- Removed the unauthenticated server-wide project-list endpoint. The browser's recent-project selector uses IDs stored locally and fetches each workspace individually.
- CORS is disabled by default; an explicit origin allow-list is required for cross-origin use.
- Added security headers and `Cache-Control: no-store` for API responses.
- SQLite connections now commit/rollback and close deterministically; WAL, foreign-key enforcement and a busy timeout remain enabled.
- Added non-whitespace request validation, a dev requirements file and a Windows test launcher.
- Local launchers bind to loopback; the Docker service binds to all interfaces for hosting.


## Final stabilization pass

- Added an explicit `Offline data and synchronisation` missing decision to the mobile template. An offline capability statement no longer implies local data retention or reconnect/retry policy is fully specified.
- A release statement such as “Android release for the first pilot next quarter” is classified as an unclear timeline. “Next quarter” is not silently treated as an exact date; an Android release without any date now creates a missing timeline decision.
- Added release-readiness draft checks that request client-owned Android models/OS, end-to-end workflows, measurable performance targets and permitted open-defect thresholds, then record pass/fail evidence against the release candidate. No unknown threshold or device version is invented.
- Expanded workflow edges (inspection → review, review → notification) and ensured offline requirements connect to Definition of Done. Graphs remain acyclic and the browser uses topological layers with wrapped accessible labels.
- Fixed requirement identity through revision, answer and migration flows. Inserting a sentence no longer shifts unchanged source IDs; subsequent answers keep IDs, revision counters, scope history and event references stable. Latest affected-dependency references are recalculated from the old and new graph versions.
- Made browser recent-project storage failure-tolerant, reset requirement filters when opening a new workspace, capped project titles at the API's supported length and provide feedback for whitespace-only answers.
- The health endpoint now checks SQLite readiness. Wildcard/malformed CORS origins are rejected; only explicit HTTP(S) origins can be configured. Docker runs under a non-root user and local launchers bind to loopback.
- The automated suite now includes revision-after-answer, migration-after-revision, dependency reference integrity and database-readiness regression tests.

## Verification record

- Backend automated suite: 29 passed.
- Python compile check: passed.
- JavaScript syntax check (`node --check frontend/app.js`): passed.
- HTTP smoke checks cover health, static asset serving, create/read/answer/conflict/resolve/revise/brief, graph structure, project migration, security headers and project-list removal.
- A rendered end-to-end browser test is not certified by this container; its Chromium policy blocked direct navigation to the local test server. The final browser appearance and deployed public URL still require a check on the participant's Windows machine/hosting account.
