# ClarifyPath technical architecture

## Runtime architecture

```mermaid
flowchart TD
    A[Browser UI<br/>HTML + CSS + JavaScript] -->|same-origin JSON| B[FastAPI API]
    B --> C[Pydantic validation]
    C --> D[Sentence segmentation + intent rules]
    D --> E[Evidence-linked requirement records]
    E --> F[NetworkX directed acyclic graph]
    F --> G[Priority scoring<br/>0.40I + 0.30D + 0.20U + 0.10B]
    G --> H[Question queue + draft checks]
    H --> I[(SQLite project store)]
    I --> B
    B -->|workspace / brief| A
```

The browser and API are served by one FastAPI process. The browser handles the user interface and local recent-project IDs. The API owns requirement extraction, evidence/status handling, graph generation, priority scoring, revision alignment, brief generation and persistence.

## Evidence and status rules

1. The original request is split into source sentences. Each sentence becomes a candidate requirement retaining its exact source quotation.
2. Intent classification distinguishes the main deliverable from feature, constraint, responsibility and timeline sentences; it does not use incidental nouns alone.
3. Rule-based vague terms (for example `modern`, `quickly`, `next quarter`) start as `unclear`. Missing decisions have no evidence quotation and are not treated as extracted facts.
4. The mobile template treats “offline” as a stated capability, not a full offline data/synchronisation design. If the request does not define local records/photos and reconnect sync/retry behaviour, a separate missing decision is raised.
5. A client answer becomes evidence. A different later answer creates a conflict and returns the item to `unclear`; a person must select the governing answer.
6. The brief includes only `confirmed` requirements in confirmed scope. Open decisions remain “To be confirmed”; suggested checks are drafts pending client confirmation.

## Dependency graph

The graph is a directed acyclic NetworkX model. All explicit source requirements connect to Definition of Done when the template has that decision. Missing decision nodes point to the requirements they govern. Field-inspection workflow relationships include inspection records → supervisor review, inspection records → offline availability, and supervisor review → approval notification. These are labelled suggestions derived from words in the request, not additional requirements or client-approved facts.

The graph UI computes topological layers, wraps labels, preserves the full requirement in an SVG title/accessibility label, and scrolls horizontally when needed.

## Priority model

`P(q) = 0.40I + 0.30D + 0.20U + 0.10B`

- `I` — starting impact weight for decision type.
- `D` — graph degree and dependency relationships.
- `U` — uncertainty; missing decisions score higher than vague wording.
- `B` — estimated blocker coverage from graph relationships and missing status.

The UI shows every factor. The baseline follows the current requirement order. Three repeatable calibration cases are synthetic engineering examples, not user research or validation with practitioners. The weights are not trained or statistically validated.

## Revision matching and stable IDs

When the request changes, exact source sentences are matched across insertions/deletions first. Similar sentences within replacement spans may be paired when text similarity is sufficiently high, then reopened for confirmation. Unchanged source statements retain their old requirement IDs, answers and history; existing template decisions retain IDs by semantic key. New items receive IDs above the current maximum. This protects the activity log from silently pointing to a different requirement after a new sentence is inserted. The comparison remains a practical text-alignment aid, not a full semantic version-control system.

## Persistence and security boundary

SQLite connections use WAL mode, foreign keys, a busy timeout and explicit commit/rollback/close. Recent project IDs are stored in the current browser's localStorage; there is no server-wide list endpoint. The service has no login, authentication or tenant isolation. Anyone who knows a project UUID can access that project, so public deployments must use synthetic/demo data only. CORS is off by default and can be enabled with an explicit origin allow-list.

## Current constraints

- Local deterministic parser only; no hosted LLM is configured or called.
- Vanilla JavaScript/custom CSS frontend; the Round 1 React/TypeScript/Tailwind stack was not implemented in this build.
- Sentence segmentation and phrase rules can miss implied requirements or context.
- Dependency links, priorities and acceptance checks are transparent, context-aware suggestions and require human review.
- No client notification, contract sign-off, native mobile binary, authentication or tenant isolation is provided.
- Public hosting needs participant-managed repository and hosting accounts. SQLite persistence needs a durable mounted disk if records must survive service replacement.
