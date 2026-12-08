# Field Inspection Mobile App

Project type: Mobile application

## Confirmed scope
- **Deliverable** — Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports.
- **Feature** — Supervisors should review each report.
- **Constraint** — It must work offline in areas with poor network coverage.
- **Feature** — Send a notification when a report is approved.

## Unresolved decisions
- **We need an Android release for the first pilot next quarter.** — To be confirmed. Question: What exact calendar date is the target launch, and which working milestone must be ready by then?
- **User roles** — To be confirmed. Question: Who will use the app, and are there different permissions or account types?
- **Definition of done** — To be confirmed. Question: What device, workflow and performance checks define an acceptable release?
- **Offline data and synchronisation** — To be confirmed. Question: Which inspection records and photos must be available offline, and what sync/retry behaviour should apply when connectivity returns?

## Suggested acceptance checks

> Draft test ideas generated from the request wording. These are not agreed acceptance criteria until the client reviews and confirms them. Open or conflicting requirements remain outside approved scope.

### R01 — Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports.
- **Status:** Confirmed
- **Evidence:** “Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports.”
- **Suggested checks (pending client confirmation):**
  - Using a technician test account, create an equipment inspection, attach at least one photo and submit it; verify the submitted report retains the equipment reference, entered details and retrievable photo attachment.

### R02 — Supervisors should review each report.
- **Status:** Confirmed
- **Evidence:** “Supervisors should review each report.”
- **Suggested checks (pending client confirmation):**
  - With a supervisor test account, open a submitted report, inspect its details and attachments, and record the agreed review decision; verify the report shows the resulting review status and the technician can see the updated state.

### R03 — It must work offline in areas with poor network coverage.
- **Status:** Confirmed
- **Evidence:** “It must work offline in areas with poor network coverage.”
- **Suggested checks (pending client confirmation):**
  - Enable airplane mode, create and save a report (including any attached photo), then reconnect; verify the saved report synchronises successfully, its content and attachment are intact, and retrying sync does not create a duplicate report.

### R04 — Send a notification when a report is approved.
- **Status:** Confirmed
- **Evidence:** “Send a notification when a report is approved.”
- **Suggested checks (pending client confirmation):**
  - Trigger report approval in a test workflow; verify the intended user receives one notification with the correct event/status and that opening it leads to the relevant item.

### R05 — To be confirmed — We need an Android release for the first pilot next quarter.
- **Status:** Unclear
- **Evidence:** “We need an Android release for the first pilot next quarter.”
- **Suggested checks (pending client confirmation):**
  - Install the release build on each client-approved Android test device/version; launch it and complete the main agreed workflow, including the permissions and device interactions used by that workflow.
  - Confirm the exact calendar date and milestone with the client; compare the agreed deliverables and dependencies against that date, then record any item that could prevent the milestone.

### R06 — To be confirmed — User roles
- **Status:** Missing
- **Suggested checks (pending client confirmation):**
  - After the client confirms the account types and permissions, create one test account per role; verify each can perform only its approved actions and cannot access another role's restricted records.

### R07 — To be confirmed — Definition of done
- **Status:** Missing
- **Suggested checks (pending client confirmation):**
  - Before release, ask the client to record supported Android device models and Android OS versions for the pilot; the mandatory end-to-end workflows; measurable performance targets (metric, threshold, units and test conditions); and the maximum permitted open-defect severity/count. Leave every unspecified value marked 'To be confirmed'; do not invent device versions, compatibility targets or numeric thresholds.
  - After the client approves the release-readiness record, execute each mandatory criterion against the release-candidate build. Record pass/fail, build identifier, target device/OS or environment, test date, observed result/evidence and any linked defect; mark the release ready only when every mandatory criterion passes or the client has explicitly approved a documented exception.

### R08 — To be confirmed — Offline data and synchronisation
- **Status:** Missing
- **Suggested checks (pending client confirmation):**
  - After the client identifies which inspection fields and photo attachments must be available offline, create and save a sample report without a connection; reconnect and verify the agreed sync/retry behaviour, retained content and attachment, and absence of duplicate records.

## Clarification questions
1. What device, workflow and performance checks define an acceptable release?
2. Which inspection records and photos must be available offline, and what sync/retry behaviour should apply when connectivity returns?
3. Who will use the app, and are there different permissions or account types?
4. What exact calendar date is the target launch, and which working milestone must be ready by then?

---
Generated by ClarifyPath. Confirm all scope with the client before treating this brief as an agreement.