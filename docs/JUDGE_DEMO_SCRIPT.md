# Judge demonstration script (4–6 minutes)

Use synthetic request data only. ClarifyPath uses deterministic rules and transparent scoring; its calibration examples are synthetic, not interviews or statistical validation.

## 1. Website request analysis

1. Open the application and click **Load a working example** with **Website / Web application** selected.
2. Analyse the request.
3. On Overview, show the requirement counts and next-best clarification question.
4. Open Requirements. Show exact source quotations, unclear terms such as “modern” and “quickly”, and missing decisions with no fabricated evidence.

## 2. Prioritisation and dependency map

1. Open Questions and point to impact, dependency, uncertainty and blocker-coverage scores.
2. Compare adaptive rank with source-order baseline.
3. Run the three synthetic calibration scenarios.
4. Open Dependencies. Explain that arrows are transparent, reviewable suggestions, not client-approved project facts.

## 3. Answer and conflict handling

1. Answer an open decision.
2. Submit a different answer to the same requirement.
3. Show both answers in the conflict card.
4. Choose **Keep existing** or **Accept latest**. Explain that a person resolves the conflict and the event history retains both versions.

## 4. Revision identity and scope tracking

1. Open Change history.
2. Insert a new sentence at the beginning of the request without changing the existing sentences.
3. Click **Compare revision**.
4. Show that the insertion is marked as added; unchanged requirements retain their IDs, answers and event references. Change one other sentence separately and show only that item reopened for confirmation.

## 5. Mobile / field-inspection workflow

1. Create a new project, select **Mobile application**, load the working example and analyse it.
2. In Requirements, show inspection/photo submission, supervisor review, offline operation, approval notification and Android pilot.
3. Point out that “next quarter” remains an unclear timeline and that offline use does not automatically settle which data/photos are available locally or how reconnect sync/retry works.
4. Show missing decisions for Definition of Done, user roles and offline data/synchronisation.
5. Open Dependencies and show inspection → review, review → notification, offline requirement → Definition of Done, and source requirements feeding into Definition of Done.

## 6. Acceptance traceability and brief

1. Open Requirements and show requirement-specific draft checks with **Client confirmation required**.
2. Explain the Definition-of-Done check asks the client to supply device/OS, workflow, measurable performance and permitted defect criteria; no unknown values are made up.
3. Open Project brief, edit the Markdown if needed, and download it.
4. Emphasise that only Confirmed items appear in confirmed scope, while suggested checks are still drafts and unresolved decisions remain open.

## Honest limitations to disclose

- The parser and prioritisation are deterministic rules/heuristics, not a hosted LLM or trained prediction model.
- The three-scenario comparison is synthetic testing, not completed user research.
- The MVP has no authentication or tenant isolation and is for synthetic/demo data only.
- The app generates draft checks and a Markdown brief; it does not send notifications, sign contracts or build a native mobile application.
