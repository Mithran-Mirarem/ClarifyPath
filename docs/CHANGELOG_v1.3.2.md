# ClarifyPath v1.3.2 — Analysis and acceptance-check refinement

## Fixes

- Reclassify application actions performed by a named role (for example, an admin managing inventory) as features rather than responsibility assignments.
- Preserve explicit first-person/client/owner commitments (for example, supplying product photos and descriptions) as responsibilities.
- Do not infer file-upload validation from a content owner saying they will provide photos. Upload-validation checks require an explicit product upload action and are not attached to responsibility statements.
- Separate order creation from cart/checkout/payment testing. “Customers can browse products and place orders” now suggests an order-record check without assuming a payment provider; explicit cart/payment requirements retain the checkout test.
- Phrase payment-provider test-mode usage conditionally so the acceptance suggestion does not assume a provider feature that has not been selected.

## Migration and verification

- Incremented the analysis and acceptance-check versions so existing saved projects are re-analysed on first read while unchanged answers, stable requirement IDs and revision history are retained.
- Added regression tests for role-action classification, client-supplied content, and order-vs-payment acceptance checks.
- Expected automated suite: 33 passing tests.
