# Context-aware acceptance-check suggestions

ClarifyPath creates deterministic, requirement-specific draft test ideas from the original source statement and selected project template. The UI and export label them **TEST NOTES · DRAFT / CLIENT CONFIRMATION REQUIRED**. They are not signed-off acceptance criteria, do not change requirement status, and never resolve a missing decision.

## Field-inspection example

| Source requirement | Draft check generated |
|---|---|
| Technician records equipment inspections, attaches photos and submits reports | Create an inspection with a technician test account, attach a photo, submit it, and verify the report retains its equipment reference, entered details and retrievable attachment. |
| Supervisors review reports | Open a submitted report with a supervisor test account, inspect its details and attachments, record the agreed review decision, and verify the resulting status is visible. |
| The app works offline | Save a report in airplane mode, reconnect, and verify its content and attachment synchronise intact without a duplicate record. |
| Notify when a report is approved | Trigger approval and verify the intended user receives one relevant notification that opens the report. |
| Android release for a pilot | Install on Android devices/versions approved by the client and complete the main agreed workflow. |
| “Next quarter” pilot timing | Ask the client for an exact calendar date and the milestone that must be ready by then. The phrase is treated as unclear, not as an exact date. |
| Definition of Done is missing | Ask the client to define supported Android device models/OS versions, mandatory workflows, measurable performance targets (metric, threshold, units and conditions), and permitted open-defect severity/count. Then record each approved release-candidate check as pass/fail with build ID, device/OS, date, evidence and linked defects. Do not invent unknown targets. |
| Offline data/synchronisation policy is missing | Ask which inspection fields/photos must be available offline and what reconnect, retry and duplicate-handling behaviour is expected. After confirmation, test offline creation, reconnection, successful sync, content/attachment integrity and repeat-sync behaviour. |
| User roles are missing | Ask the client to confirm account types and permissions. Then create a test account per agreed role and verify permitted actions and access boundaries. |

## Rules and safeguards

- The suggestion builder uses deterministic phrase and category rules; it does not call an external LLM.
- Checks attach to the source statement or missing-decision key they are intended to verify. Review the wording before client use.
- The words “works offline” do not silently define local data retention, which fields/photos remain accessible, reconnect synchronisation, retries or duplicate handling. Those remain an explicit missing decision until described.
- A mobile or website release statement does not automatically establish an exact launch date. “Next quarter” and “quickly” remain unclear until the client supplies a usable date/milestone.
- The Definition-of-Done draft asks for client-owned device/environment, workflow, performance and defect criteria. No numeric thresholds or device versions are invented.
- Every generated check carries `acceptance_criteria_status = draft_pending_client_confirmation`.
- The Markdown brief explicitly states that checks are draft ideas until the client reviews and confirms them.
- Legacy projects are re-analysed lazily when opened. Exact unchanged source sentences and semantic template keys retain answers/history; new decisions are added with new stable IDs.

## Testing

Run `python -m pip install -r requirements-dev.txt` followed by `python -m pytest -q` from the project root. Tests assert that offline, attachment, review, notification, Android, timeline, role and release-readiness checks attach to the appropriate requirements and do not invent a client-approved criterion.
