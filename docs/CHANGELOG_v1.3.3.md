# ClarifyPath v1.3.3 — Final screenshot-driven refinement

## Acceptance-check corrections

- Removed the duplicated product-catalogue navigation test appearing under both the cart/payment and browse/order requirements.
- Kept the requirements distinct: product-page/cart/payment verification is separate from catalogue browsing and order-record verification.
- Payment testing now waits for a client-approved provider and non-production test procedure, then covers supported success, decline/cancel and controlled retry/timeout outcomes without real charges or duplicate orders.
- The vague word “modern” now prompts the client to define the expected qualities using approved references and observable attributes before the website is evaluated.
- The mobile-web constraint now produces a concrete responsive journey check on client-approved device/browser/viewport combinations, including layout, control and overflow checks.
- The external-services decision becomes payment-aware when the source request mentions online payments, while keeping the provider and test environment unresolved.

## Dependency map clarity

- Graph edges now carry a `kind`: `workflow` for operational dependencies and `verification` for links into Definition of Done.
- The UI distinguishes the two line types and adds a legend, reducing the visual dominance of the many “must be verified by” traceability edges.
- Incremented the dependency graph version so saved projects are rebuilt with the new edge metadata.

## Migration and tests

- Incremented acceptance-check ruleset to version 5 and dependency graph to version 4.
- Existing projects keep requirement IDs, client answers, conflicts, event history and revisions during upgrades.
- Added regression tests for duplicate catalogue checks, vague “modern” wording, responsive mobile checks, payment-provider test planning and graph metadata migration.

## Verification

- Expected automated suite: **40 tests passed**.
- Frontend JavaScript syntax, Python compilation, HTML/CSS parsing, clean-extraction package test and HTTP smoke check are part of the final packaging pass.
