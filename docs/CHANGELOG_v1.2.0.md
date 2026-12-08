# ClarifyPath v1.2.0 — Release notes

## Definition of Done

- Replaced the generic missing-Definition-of-Done fallback with a two-stage release-readiness draft.
- For the Field Inspection Android pilot, asks the client to define target Android device models and OS versions, mandatory end-to-end workflows, measurable performance targets (metric, threshold, units and test conditions), and permitted open-defect severity/count.
- Leaves unspecified values open; it does not invent device models, OS versions or numeric performance thresholds.
- Adds release-candidate execution records: pass/fail, build ID, device/OS or environment, date, observed evidence and linked defects.
- Keeps all generated checks explicitly pending client confirmation.

## Saved-project migration

- Acceptance-check rules are versioned.
- Projects created with the previous rule set are refreshed and persisted on first read, so users can keep their existing SQLite database and project IDs.

## Readability

- Increased body text and line height in source-evidence quotations, draft acceptance checks, source-request text and review notes.
- Kept small mono labels and metadata compact to preserve the editorial hierarchy.

## Verification

- Automated test suite: 11 passed.
- Python compile check passed.
- API smoke check reports version 1.2.0.
- Generated a fresh Field Inspection Mobile App brief to verify the exported Markdown carries the updated Definition-of-Done checks.
