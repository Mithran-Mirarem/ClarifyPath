"""ClarifyPath Round 2 MVP API.
Built during the CodeCrafters India Round 2 window (5 Dec 2026 onward).
Recommendations are deterministic and rule-based by default; no request text is sent to an external LLM.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Literal
from urllib.parse import urlsplit

import networkx as nx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.getenv("CLARIFYPATH_DB", ROOT / "data" / "clarifypath.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
FRONTEND_DIR = ROOT / "frontend"
APP_VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip() if (ROOT / "VERSION").exists() else "1.3.5"
DEPENDENCY_GRAPH_VERSION = 4
PROJECT_ANALYSIS_VERSION = 4

app = FastAPI(title="ClarifyPath API", version=APP_VERSION, description="Evidence-linked project discovery and requirements engineering")
# Same-origin browser traffic works without CORS. Cross-origin access is opt-in
# through an explicit comma-separated allow-list; wildcard access is not default.
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()]
if "*" in CORS_ORIGINS:
    raise RuntimeError("Wildcard CORS is disabled. Set CORS_ORIGINS to explicit trusted origins.")
for configured_origin in CORS_ORIGINS:
    parsed_origin = urlsplit(configured_origin)
    if parsed_origin.scheme not in {"http", "https"} or not parsed_origin.netloc or parsed_origin.path or parsed_origin.query or parsed_origin.fragment:
        raise RuntimeError(f"Invalid CORS origin: {configured_origin!r}. Use an origin such as https://app.example.com.")
if CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["Content-Type"],
    )


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob:; connect-src 'self'; "
        "object-src 'none'; base-uri 'self'; frame-ancestors 'self'",
    )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

class AnalyzeRequest(BaseModel):
    request_text: str = Field(min_length=20, max_length=12000)
    project_type: Literal["website", "mobile_app"] = "website"
    title: str | None = Field(default=None, max_length=90)

    @field_validator("request_text")
    @classmethod
    def request_must_contain_non_whitespace_text(cls, value: str) -> str:
        if len(value.strip()) < 20:
            raise ValueError("Enter at least 20 non-whitespace characters in the project request.")
        return value

class AnswerRequest(BaseModel):
    requirement_id: str
    answer: str = Field(min_length=2, max_length=3000)

class ResolveRequest(BaseModel):
    requirement_id: str
    choice: Literal["latest", "existing"]

class ReviseRequest(BaseModel):
    updated_request: str = Field(min_length=20, max_length=12000)

    @field_validator("updated_request")
    @classmethod
    def revised_request_must_contain_non_whitespace_text(cls, value: str) -> str:
        if len(value.strip()) < 20:
            raise ValueError("Enter at least 20 non-whitespace characters in the revised request.")
        return value


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection and always commit/close it safely."""
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("""CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, project_type TEXT NOT NULL,
            request_text TEXT NOT NULL, state_json TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL,
            event_type TEXT NOT NULL, requirement_id TEXT, old_value TEXT,
            new_value TEXT, note TEXT, created_at TEXT NOT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_project_id_id ON events(project_id, id DESC)")

init_db()

VAGUE_TERMS = [
    "modern", "simple", "easy", "quickly", "asap", "soon", "user-friendly",
    "intuitive", "fast", "secure", "affordable", "robust", "scalable", "beautiful",
    "attractive", "professional", "smooth", "real-time", "flexible", "best",
    "next quarter", "this quarter", "early next year", "later this year"
]

TEMPLATES: dict[str, dict[str, Any]] = {
    "website": {
        "label": "Website / Web application",
        "missing": [
            ("page_scope", "Page scope", "Which pages or screens must the website include?", [r"\bpages?\b", r"\bscreens?\b", r"\blanding page\b"]),
            ("user_roles", "User roles", "Who will use the website, and what can each role view or change?", [r"\badmin\b", r"\bcustomer\b", r"\buser roles?\b", r"\bvisitor\b", r"\bstaff\b"]),
            ("content_owner", "Content ownership", "Who will provide and maintain the text, images and other content?", [r"\bcontent\b", r"\bphotos?\b", r"\bimages?\b", r"\bcopy\b", r"\bproducts?\b"]),
            ("timeline", "Timeline", "What is the target date, and which milestone must be ready by then?", [r"\bdeadline\b", r"\bby \w+", r"\bwithin \d+", r"\b(next|this|last)\s+(week|month|quarter|year)\b", r"\b(next\s+launch|launch date|release date)\b", r"\b(asap|soon|quickly)\b", r"\b20\d{2}\b"]),
            ("acceptance", "Definition of done", "What observable result will make the client accept the finished website?", [r"\bacceptance\b", r"\bdefinition of done\b", r"\bmust pass\b", r"\bcompleted when\b", r"\bworks when\b"]),
            ("integrations", "External services", "Which external services are required, and which provider or account should be used (for example, a payment gateway, maps, email or analytics)?", [r"\b(payment|maps?|email|analytics)\s*(gateway|provider|service|integration)\b", r"\bstripe\b", r"\brazorpay\b", r"\bpaypal\b", r"\bapi\b", r"\bintegration\b"]),
        ],
        "acceptance": {
            "page_scope": "Every agreed page is reachable from the agreed navigation and displays its approved content.",
            "user_roles": "Each agreed role can perform only the actions assigned to it.",
            "content_owner": "The agreed owner can supply or update the required content without developer guesswork.",
            "timeline": "The agreed milestone and date are recorded and reviewed with the client.",
            "acceptance": "The client can verify each agreed acceptance condition against the delivered website.",
            "integrations": "Every agreed external service completes its specified success and failure path.",
        },
    },
    "mobile_app": {
        "label": "Mobile application",
        "missing": [
            ("platform", "Target platforms", "Should the app support Android, iOS or both?", [r"\bandroid\b", r"\bios\b", r"\bplatforms?\b"]),
            ("user_roles", "User roles", "Who will use the app, and are there different permissions or account types?", [r"\badmin\b", r"\bcustomer\b", r"\buser roles?\b", r"\bparent\b", r"\bstaff\b"]),
            ("notifications", "Notifications", "Are push notifications required, and which events should trigger them?", [r"\bnotifications?\b", r"\bpush\b", r"\balerts?\b"]),
            ("timeline", "Release timeline", "What is the target release date or milestone?", [r"\bdeadline\b", r"\bby \w+", r"\bwithin \d+", r"\b(next|this|last)\s+(week|month|quarter|year)\b", r"\b(next\s+launch|launch date|release date)\b", r"\b20\d{2}\b"]),
            ("acceptance", "Definition of done", "What device, workflow and performance checks define an acceptable release?", [r"\bacceptance\b", r"\bdefinition of done\b", r"\btested on\b", r"\bcompleted when\b"]),
            ("data_storage", "Offline data and synchronisation", "Which inspection records and photos must be available offline, and what sync/retry behaviour should apply when connectivity returns?", [r"\bdata (?:must|should) be stored\b", r"\bdata retention\b", r"\bdata persistence\b", r"\blocal storage\b", r"\b(?:auto|automatic|background) sync\b", r"\bsynchroni[sz]ation strategy\b", r"\bsync (?:when|after|on) (?:the )?connection\b"]),
        ],
        "acceptance": {
            "platform": "The release installs and completes the core workflow on every agreed platform.",
            "user_roles": "Each agreed account type can access only its permitted features and data.",
            "data_storage": "Data persistence and any agreed offline/sync behaviour pass the defined test cases.",
            "notifications": "Each agreed event triggers the expected notification with the correct content.",
            "timeline": "The agreed release milestone and date are recorded and reviewed with the client.",
            "acceptance": "The app passes the agreed device and workflow checks before release.",
        },
    },
}

def category_for(sentence: str) -> str:
    """Classify a source sentence by its primary intent, not incidental nouns."""
    low = re.sub(r"\s+", " ", sentence.lower()).strip()

    # A sentence that states a real date, deadline, launch window or pilot
    # milestone is primarily temporal even when it also names a platform.
    timeline_patterns = (
        r"\b(next|this|last)\s+(week|month|quarter|year|launch|release|pilot)\b",
        r"\b(before|by|ahead of)\s+(our|the|its|a)\s+next\s+(launch|release|pilot)\b",
        r"\b(before|by|on|after)\s+(the\s+)?(launch|release|pilot|deadline|milestone)\b",
        r"\b(within|in)\s+\d+\s+(days?|weeks?|months?)\b",
        r"\b(target|due|launch|release)\s+(date|deadline|window|milestone)\b",
        r"\bdeadline\b|\bmilestone\b",
        r"\b(need|want|deliver|finish|complete)\b.{0,40}\b(quickly|asap|soon)\b",
        r"\b(before|by)\s+(our|the|its)\s+launch\b",
    )
    if any(re.search(pattern, low) for pattern in timeline_patterns):
        return "timeline"

    # Actions performed inside the product by a named role are features, not
    # ownership statements. In particular, "The admin should manage inventory"
    # describes application functionality; it is not a content-owner assignment.
    if re.search(
        r"\b(admin|administrator|manager|staff|supervisor|technician|operator)\s+(can|will|shall|should|must)\s+"
        r"(manage|maintain|update|approve|review|assign|create|edit|delete|track|view|process|record|submit)\b",
        low,
    ):
        return "feature"

    # Responsibility is reserved for an explicit supplier/owner commitment.
    if re.search(r"\b(i|we|client|owner)\s+(will|shall|should)\s+(provide|manage|maintain|approve|supply|update|own)\b", low) or \
       any(phrase in low for phrase in ("responsible for", "i will provide", "we will provide", "client will provide")):
        return "responsibility"

    if re.search(r"\b(acceptance criteria|definition of done|works when|completed when|must pass|success means)\b", low):
        return "acceptance"

    # Lead verbs make the main product/deliverable unambiguous. This prevents
    # incidental words such as "mobile" or "pages" from changing its category.
    if re.match(r"^(build|develop|create|design|implement|deliver|make)\b", low) and re.search(
        r"\b(website|web app|mobile app|mobile application|application|platform|portal|system|dashboard|software|product)\b", low
    ):
        return "deliverable"

    feature_patterns = (
        r"\b(login|log in|sign in|search|filter|cart|payment|dashboard|notification|booking|upload|report|checkout|order|browse|review|inventory|appointment)\b",
        r"\b(attach|submit|approve|reject|record|view|edit|update|track|export)\b",
    )
    if any(re.search(pattern, low) for pattern in feature_patterns):
        return "feature"

    if any(phrase in low for phrase in (
        "must work", "must remain", "only ", "cannot ", "should not", "budget", "responsive", "secure", "privacy", "offline", "poor network"
    )):
        return "constraint"

    if re.search(r"\b(website|web app|mobile app|mobile application|application|platform|portal|system|dashboard|software)\b", low):
        return "deliverable"
    return "feature"


IMPACT_BY_KEY = {
    "page_scope": .95, "user_roles": .90, "platform": .95, "integrations": .90,
    "data_storage": .90, "timeline": .82, "acceptance": .92, "content_owner": .72,
    "notifications": .58,
}



def exact_vague_terms(sentence: str) -> list[str]:
    low = sentence.lower()
    found = []
    for term in VAGUE_TERMS:
        if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", low):
            found.append(term)
    return found


def sentence_split(text: str) -> list[str]:
    chunks = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [part.strip() for part in chunks if part.strip()]


def make_requirement(rid: str, key: str, category: str, statement: str, status: str,
                     quote: str | None, vague: list[str], note: str = "") -> dict[str, Any]:
    return {
        "id": rid, "key": key, "category": category, "statement": statement,
        "status": status, "evidence_quote": quote,
        "evidence_source": "original_request" if quote else None,
        "vague_terms": vague, "review_note": note, "answer": None, "conflict": None,
        "history": [], "dependencies": [], "priority_score": 0.0,
        "factors": {"impact": 0.0, "dependency": 0.0, "uncertainty": 0.0, "blocker_coverage": 0.0},
        "question": None, "acceptance_criteria": "",
    }


def acceptance_suggestions(req: dict[str, Any], project_type: str, request_context: str = "") -> list[str]:
    """Return concrete, testable draft checks based on explicit request wording.

    These are suggestions, never client-approved criteria. The caller keeps their
    status explicitly marked as pending human confirmation.
    """
    key = req.get("key", "")
    if req.get("conflict"):
        return ["Resolve the conflicting client answers first. After a human selects the governing answer, regenerate and review the draft checks against that decision; do not use either conflicting version as approved scope."]
    text = (req.get("answer") or req.get("statement") or "").strip()
    low = text.lower()
    checks: list[str] = []

    # Template decisions: turn unanswered choices into a test plan without
    # pretending the missing choice has already been made.
    missing_checks = {
        "user_roles": [
            "After the client confirms the account types and permissions, create one test account per role; verify each can perform only its approved actions and cannot access another role's restricted records."
        ],
        "platform": [
            "Confirm the supported operating systems and minimum versions with the client; install the release on one agreed test device per platform and complete the primary user journey on each."
        ],
        "data_storage": [
            "After the client identifies which inspection fields and photo attachments must be available offline, create and save a sample report without a connection; reconnect and verify the agreed sync/retry behaviour, retained content and attachment, and absence of duplicate records."
        ],
        "notifications": [
            "Confirm the triggering events and recipients; trigger each agreed event and verify the intended recipient receives one notification with the correct status and destination."
        ],
        "timeline": [
            "Record the client-approved release date and milestone; compare the agreed deliverables with the release candidate and record any item that is not ready by the milestone."
        ],
        "page_scope": [
            "Confirm the page and screen list with the client; visit every agreed route from the navigation and verify the intended page and content load without a broken link."
        ],
        "content_owner": [
            "Confirm who supplies and approves each content type; upload one sample asset and verify the agreed owner can review or replace it before publication."
        ],
        "integrations": [
            "Confirm each external provider and its required behaviour; run one successful test transaction or request and one controlled failure case, then verify the app displays the agreed outcome."
        ],
    }
    if key == "acceptance" and not req.get("answer"):
        request_low = request_context.lower()
        if project_type == "mobile_app" and "android" in request_low:
            target_environment = "supported Android device models and Android OS versions for the pilot"
        elif project_type == "mobile_app":
            target_environment = "supported mobile device models and operating-system versions"
        elif project_type == "website":
            target_environment = "supported browser, operating-system, device and viewport combinations"
        else:
            target_environment = "supported target platforms and environments"
        return [
            f"Before release, ask the client to record {target_environment}; the mandatory end-to-end workflows; measurable performance targets (metric, threshold, units and test conditions); and the maximum permitted open-defect severity/count. Leave every unspecified value marked 'To be confirmed'; do not invent device versions, compatibility targets or numeric thresholds.",
            "After the client approves the release-readiness record, execute each mandatory criterion against the release-candidate build. Record pass/fail, build identifier, target device/OS or environment, test date, observed result/evidence and any linked defect; mark the release ready only when every mandatory criterion passes or the client has explicitly approved a documented exception."
        ]
    if key == "integrations" and not req.get("answer"):
        context_low = request_context.lower()
        if any(term in context_low for term in ("online payment", "payment gateway", "checkout", "card payment")):
            return [
                "Before implementation, ask the client to name the payment provider, merchant-account owner and approved integration flow; record whether a provider sandbox/test environment and test credentials are available. Keep the provider and any unspecified methods, currencies, fees or callback rules marked 'To be confirmed'; never place secrets in this brief.",
                "After the provider and test procedure are approved, exercise the supported successful, declined/cancelled and controlled retry or timeout cases in the provider's non-production environment (or its approved test procedure). Verify the order and payment states agree with the provider response, retries do not create duplicate orders or charges, and no real payment is taken during testing."
            ]
        return missing_checks[key]
    if key in missing_checks and not req.get("answer"):
        return missing_checks[key]
    if key == "user_roles" and req.get("answer"):
        return [f"Create one test account for each role and permission described in the client's answer ({text}); verify each account can perform its approved actions and cannot access restricted records belonging to another role."]
    if key == "acceptance" and req.get("answer"):
        return [f"Turn the client's definition of done ({text}) into individual pass/fail cases; run each case against the release candidate and record the build, environment and result."]
    if key == "platform" and req.get("answer"):
        return [f"Install the release on each platform and minimum version confirmed by the client ({text}); complete the primary journey on a representative device for every agreed target."]
    if key == "page_scope" and req.get("answer"):
        return [f"Use the page/screen list confirmed by the client ({text}); open every agreed route from the navigation and verify each shows the approved content without a broken link."]

    # Vague product-quality language needs a client-defined meaning before it
    # can become a meaningful pass/fail test. Do not turn words such as
    # "modern" into invented design or performance thresholds.
    if req.get("category") == "deliverable" and project_type == "website" and "modern" in low:
        return [
            "Ask the client what 'modern' means for this store before sign-off: request approved visual references or brand guidance and have the client identify the specific qualities that matter (for example, visual style, navigation, layout or other explicitly selected attributes). Record concrete examples and any measurable targets the client actually supplies; leave every unspecified item 'To be confirmed'.",
            "After the client approves that definition, review the release candidate against each agreed quality item on the approved pages and environments. Record the reference or criterion, page/device/browser, expected and observed result, evidence (such as a screenshot) and pass/fail; do not score the site against an assumed definition of 'modern'."
        ]

    # Domain and workflow checks. Keep the checks tied to verbs and nouns in the
    # source rather than inventing fields or business rules.
    if any(term in low for term in ("inspection", "field technician", "equipment")):
        check = "Using a technician test account, create an inspection for an equipment item, enter the inspection details stated in the agreed form, and submit it; verify the submitted report appears in the report list with its equipment reference and entered details."
        if any(term in low for term in ("photo", "photos", "image", "images", "attach")):
            check = "Using a technician test account, create an equipment inspection, attach at least one photo and submit it; verify the submitted report retains the equipment reference, entered details and retrievable photo attachment."
        checks.append(check)

    if any(term in low for term in ("supervisor", "review each report", "review reports", "supervisor review")):
        outcome = "approve or reject" if any(term in low for term in ("reject", "approve or reject")) else "record the agreed review decision"
        checks.append(f"With a supervisor test account, open a submitted report, inspect its details and attachments, and {outcome}; verify the report shows the resulting review status and the technician can see the updated state.")

    if any(term in low for term in ("offline", "poor network", "without network", "no connection", "sync", "synchronisation", "synchronization")):
        checks.append("Enable airplane mode, create and save a report (including any attached photo), then reconnect; verify the saved report synchronises successfully, its content and attachment are intact, and retrying sync does not create a duplicate report.")

    if any(term in low for term in ("notification", "notifications", "push notification", "alert")):
        event = "report approval" if any(term in low for term in ("approved", "approval", "report")) else "the agreed trigger event"
        checks.append(f"Trigger {event} in a test workflow; verify the intended user receives one notification with the correct event/status and that opening it leads to the relevant item.")

    if project_type == "website" and "mobile" in low and req.get("category") == "constraint":
        checks.append("Using the client-approved mobile device, browser and viewport combinations, complete the primary customer journey from product listing through product detail and the agreed cart/checkout steps. Verify text and images remain legible, controls and form fields are reachable and operable, content does not overlap or clip, and the primary workflow does not require unintended horizontal scrolling; record each tested device/browser/viewport and the observed result. Leave unsupported combinations to be confirmed by the client.")

    if "android" in low:
        checks.append("Install the release build on each client-approved Android test device/version; launch it and complete the main agreed workflow, including the permissions and device interactions used by that workflow.")
    elif "ios" in low:
        checks.append("Install the release build on each client-approved iOS test device/version; launch it and complete the main agreed workflow, including the permissions and device interactions used by that workflow.")
    elif "mobile release" in low:
        checks.append("Install the release build on each device and OS version agreed with the client; launch it and complete the main agreed mobile workflow, including the permissions and device interactions used by that workflow.")

    # Keep the two related commerce requirements distinct. Product-page/cart/
    # payment requirements cover the checkout transaction; a separate browse
    # and order requirement covers catalogue discovery and order creation.
    has_cart_or_payment = any(term in low for term in ("shopping cart", " cart", "checkout", "online payments", "payment"))
    has_browse_and_order = bool(re.search(r"\b(browse|view)\b.{0,45}\bproducts?\b", low) and re.search(r"\b(place|submit|create)\b.{0,25}\borders?\b", low)) or "place orders" in low
    if has_cart_or_payment:
        checks.append("As a customer, open a product page, add an available product to the cart, change the quantity and review the updated total. After the client confirms the payment provider and test procedure, complete checkout in the provider's non-production test environment (or approved test procedure); verify the order and payment states agree, and a retry does not create a duplicate order or charge.")
    elif has_browse_and_order:
        checks.append("As a customer, browse the product catalogue, open a product detail page and submit an order using the client-agreed order details; verify exactly one order record is created for the selected product with the expected order status, and a repeated submission does not duplicate it. Do not assume a payment provider or payment flow unless separately agreed.")
    elif any(term in low for term in ("browse products", "product pages", "product listings", "catalogue", "catalog")):
        checks.append("Open the product catalogue as a customer, visit a product detail page and return to the listing; verify the displayed product information and images match the approved content and navigation remains usable.")

    if any(term in low for term in ("manage inventory", "inventory", "stock")):
        checks.append("Sign in with the authorised inventory-management account, update the stock quantity for a test item and save; verify the new quantity is shown in the management view and the customer-facing availability reflects the agreed stock rule.")

    if any(term in low for term in ("search", "filter")):
        checks.append("Search or filter using a known matching value and a value with no matches; verify matching records are returned, irrelevant records are excluded, and the empty state is clear.")

    if any(term in low for term in ("login", "log in", "sign in", "authentication")):
        checks.append("Test a valid account and an invalid credential; verify the valid user reaches the authorised area and the invalid attempt is rejected without exposing protected content.")

    # File-validation cases are generated only when the request explicitly
    # asks the product to upload files. A client promising to provide photos
    # is a content-ownership responsibility, not an upload-validation feature.
    explicit_upload = re.search(r"\b(upload|uploading|file upload|attach files?|attach a file)\b", low)
    if explicit_upload and req.get("category") != "responsibility" and not any("photo attachment" in c or "photo" in c.lower() for c in checks):
        checks.append("Upload one valid file and one unsupported or oversized test file; verify the valid file is retained and the invalid file receives a clear validation message without corrupting the record.")

    if any(term in low for term in ("booking", "appointment", "reservation")):
        checks.append("Create a booking in an available slot, then attempt the same slot again; verify the first booking is recorded and the second request follows the agreed conflict or availability rule.")

    if any(term in low for term in ("provide product photos", "provide photos", "provide descriptions", "content")):
        checks.append("Use a representative content sample from the agreed content owner; verify the supplied text and assets appear in the correct place and can be reviewed before publication.")

    if key == "timeline" or req.get("category") == "timeline":
        checks.append("Confirm the exact calendar date and milestone with the client; compare the agreed deliverables and dependencies against that date, then record any item that could prevent the milestone.")

    if key == "acceptance":
        checks.append("Ask the client to turn each confirmed feature into an observable pass/fail example; run the examples against the release candidate and record the result rather than accepting a subjective statement such as 'done'.")

    if not checks:
        category = req.get("category", "feature")
        statement = req.get("statement", "the requirement")
        if category == "responsibility":
            checks.append(f"Ask the named owner to provide or approve the item described by '{statement}'; verify the approved material is available to the person or workflow that needs it.")
        elif category == "constraint":
            checks.append(f"Run the primary user workflow while applying the constraint '{statement}'; verify the workflow still completes and record the environment and observed result.")
        elif category == "deliverable":
            checks.append(f"Open the delivered {project_type.replace('_', ' ')} and complete the main journey described by '{statement}'; verify each named part is present and reachable.")
        elif category == "missing_decision":
            checks.append("Confirm the expected outcome and the test conditions with the client before turning this item into a release gate.")
        else:
            checks.append(f"Complete a representative user journey for '{statement}'; verify the expected result with the client and record a repeatable pass/fail example.")

    # Avoid duplicate checks when a requirement matches several related keywords.
    unique: list[str] = []
    for item in checks:
        if item not in unique:
            unique.append(item)
    return unique


def refresh_acceptance_suggestions(project_state: dict[str, Any], request_context: str = "") -> None:
    for req in project_state.get("requirements", []):
        checks = acceptance_suggestions(req, project_state.get("project_type", "website"), request_context)
        req["acceptance_checks"] = checks
        req["acceptance_criteria"] = " ".join(checks)
        req["acceptance_criteria_status"] = "draft_pending_client_confirmation"
        req["acceptance_criteria_label"] = "Suggested checks · client confirmation required"
    project_state["acceptance_check_version"] = ACCEPTANCE_CHECK_VERSION


def analyze_text(request_text: str, project_type: str) -> dict[str, Any]:
    template = TEMPLATES[project_type]
    requirements: list[dict[str, Any]] = []
    for idx, sentence in enumerate(sentence_split(request_text), start=1):
        low = sentence.lower()
        if len(sentence) < 8:
            continue
        # Do not claim extracted facts unless their exact words are in the source sentence.
        vague = exact_vague_terms(sentence)
        status = "unclear" if vague else "confirmed"
        note = ("Contains vague wording: " + ", ".join(vague) + ". Confirm the measurable meaning.") if vague else "Explicitly stated in the original request."
        category = category_for(sentence)
        key = f"source_{idx}"
        requirements.append(make_requirement(f"R{idx:02d}", key, category, sentence, status, sentence, vague, note))

    next_num = max((int(r["id"][1:]) for r in requirements), default=0) + 1
    missing_keys = []
    for key, label, prompt, patterns in template["missing"]:
        if not any(re.search(pattern, request_text, flags=re.I) for pattern in patterns):
            rid = f"R{next_num:02d}"
            next_num += 1
            req = make_requirement(rid, key, "missing_decision", label, "missing", None, [], "Not specified in the request. No value has been assumed.")
            req["question"] = prompt
            requirements.append(req)
            missing_keys.append(key)

    # Build an inspectable, semantic dependency graph. Edges are suggested
    # relationships and are always labelled for human review.
    graph_data, G = build_dependency_graph(requirements)

    project_state = {"project_type": project_type, "requirements": requirements, "graph": graph_data}
    refresh_acceptance_suggestions(project_state, request_text)
    rebuild_question_queue(project_state, graph_ready=True)

    return {
        "project_type": project_type, "template_label": template["label"],
        "acceptance_check_version": project_state["acceptance_check_version"],
        "dependency_graph_version": DEPENDENCY_GRAPH_VERSION,
        "analysis_version": PROJECT_ANALYSIS_VERSION,
        "requirements": requirements, "questions": project_state["questions"],
        "graph": project_state["graph"],
        "scope_changes": [], "revision_count": 1,
        "calibration": project_state["calibration"],
    }


def question_for(req: dict[str, Any]) -> str:
    key = req["key"]
    prompts = {
        "page_scope": "Which pages or screens must the website include?",
        "user_roles": "Who will use the product, and what can each role view or change?",
        "content_owner": "Who will provide and maintain the text, images and other content?",
        "timeline": "What is the target date, and which milestone must be ready by then?",
        "acceptance": "What observable result will make the client accept the finished product?",
        "integrations": "Which external services or APIs are required, and what must each one do?",
        "platform": "Should the app support Android, iOS or both?",
        "data_storage": "Which inspection records and photos must be available offline, and what sync/retry behaviour should apply when connectivity returns?",
        "notifications": "Are push notifications required, and which events should trigger them?",
    }
    if key in prompts: return prompts[key]
    if req.get("category") == "timeline":
        return "What exact calendar date is the target launch, and which working milestone must be ready by then?"
    if req["status"] == "unclear":
        term = req["vague_terms"][0] if req["vague_terms"] else "this wording"
        return f"What measurable outcome do you mean by '{term}'? Please give an example or acceptance threshold."
    return f"Can you clarify the expected behaviour and how the client will verify: {req['statement']}?"


def explain_score(req: dict[str, Any]) -> str:
    f = req["factors"]
    lead = "High impact" if f["impact"] >= .85 else "Moderate impact"
    dep = "and blocks downstream decisions" if f["dependency"] >= .60 else "with limited downstream dependencies"
    return f"{lead}; {dep}. Uncertainty is {f['uncertainty']:.2f}. The score makes the trade-off visible."


def build_dependency_graph(requirements: list[dict[str, Any]]) -> tuple[dict[str, Any], nx.DiGraph]:
    """Create transparent, sentence-aware dependency suggestions.

    The acceptance/definition-of-done requirement is a verification sink for
    explicit source requirements. Missing decision nodes point to source items
    whose actors, platform, storage, integration, content, or timing they govern.
    The graph is kept acyclic so its visual layering and priority calculations
    remain deterministic.
    """
    graph = nx.DiGraph()
    by_key = {r.get("key"): r for r in requirements}
    source_items = [r for r in requirements if re.fullmatch(r"source_\d+", str(r.get("key", "")))]
    for req in requirements:
        graph.add_node(req["id"], key=req.get("key"), status=req.get("status"))
        req["dependencies"] = []

    edges: list[dict[str, str]] = []

    def connect(source: dict[str, Any] | None, target: dict[str, Any] | None, relation: str) -> None:
        if not source or not target or source["id"] == target["id"]:
            return
        source_id, target_id = source["id"], target["id"]
        if graph.has_edge(source_id, target_id) or nx.has_path(graph, target_id, source_id):
            return
        edge_kind = "verification" if relation == "must be verified by" else "workflow"
        graph.add_edge(source_id, target_id, relation=relation, kind=edge_kind)
        if source_id not in target["dependencies"]:
            target["dependencies"].append(source_id)
        edges.append({"from": source_id, "to": target_id, "label": relation, "kind": edge_kind})

    # A definition-of-done decision verifies every explicit source requirement.
    acceptance = by_key.get("acceptance")
    if acceptance:
        for item in source_items:
            connect(item, acceptance, "must be verified by")

    # Workflow edges grounded in the shared nouns and events in the request.
    # They explain how one stated capability relates to another; they are not
    # presented as extra requirements or client-approved facts.
    for item in source_items:
        text = item.get("statement", "").lower()
        if any(term in text for term in ("inspection", "equipment", "field technician")):
            for other in source_items:
                other_text = other.get("statement", "").lower()
                if other["id"] != item["id"] and any(term in other_text for term in ("supervisor", "review each report", "review reports")):
                    connect(item, other, "creates reports reviewed by")
                if other["id"] != item["id"] and any(term in other_text for term in ("offline", "poor network", "no connection")):
                    connect(item, other, "inspection data must be available under")
        if any(term in text for term in ("supervisor", "review each report", "review reports")):
            for other in source_items:
                other_text = other.get("statement", "").lower()
                if other["id"] != item["id"] and any(term in other_text for term in ("notification", "approved", "approval")):
                    connect(item, other, "review outcome can trigger")

    decision_rules: dict[str, tuple[tuple[str, ...], str]] = {
        "user_roles": (("technician", "supervisor", "admin", "administrator", "customer", "client", "staff", "employee", "patient", "doctor", "reception", "operator", "inspector", "member", "user"), "defines access for"),
        "platform": (("android", "ios", "mobile app", "mobile application", "device", "platform"), "sets platform coverage for"),
        "data_storage": (("offline", "poor network", "no connection", "sync", "synchron", "store", "storage", "save", "record", "data"), "defines data handling for"),
        "notifications": (("notification", "alert", "push message"), "defines notification behaviour for"),
        "timeline": (("deadline", "launch", "release", "pilot", "milestone", "quarter", "week", "month", "date"), "sets delivery timing for"),
        "content_owner": (("content", "photo", "image", "description", "copy", "asset", "catalog", "catalogue"), "defines content ownership for"),
        "page_scope": (("page", "screen", "route", "navigation", "landing", "product listing"), "defines screen scope for"),
        "integrations": (("payment", "gateway", "maps", "email service", "analytics", "api", "external service", "integration"), "defines integration scope for"),
    }
    for key, (terms, relation) in decision_rules.items():
        decision = by_key.get(key)
        if not decision:
            continue
        for item in source_items:
            text = item.get("statement", "").lower()
            if any(term in text for term in terms):
                connect(decision, item, relation)

    # Keep the small template-level relationships where both nodes exist.
    template_pairs = [
        ("user_roles", "page_scope", "informs"),
        ("content_owner", "page_scope", "informs"),
        ("platform", "data_storage", "constrains"),
        ("user_roles", "data_storage", "informs"),
        ("integrations", "acceptance", "must be verified by"),
        ("page_scope", "acceptance", "must be verified by"),
        ("timeline", "acceptance", "must be verified by"),
        ("data_storage", "acceptance", "must be verified by"),
        ("notifications", "acceptance", "must be verified by"),
    ]
    for source_key, target_key, relation in template_pairs:
        connect(by_key.get(source_key), by_key.get(target_key), relation)

    # If an explicit acceptance statement was found in the source rather than
    # created as a missing template decision, use it as the verification sink.
    if not acceptance:
        explicit_acceptance = [
            r for r in source_items
            if re.search(r"\b(acceptance criteria|definition of done|must pass|completed when|works when)\b", r.get("statement", ""), re.I)
        ]
        if explicit_acceptance:
            sink = explicit_acceptance[-1]
            for item in source_items:
                connect(item, sink, "must be verified by")

    for req in requirements:
        req["dependencies"].sort(key=lambda rid: int(re.sub(r"\D", "", rid) or 0))

    graph_data = {
        "nodes": [
            {"id": r["id"], "label": r.get("key", r["id"]), "status": r.get("status", "missing"), "statement": r.get("statement", "")}
            for r in requirements
        ],
        "edges": edges,
        "is_acyclic": nx.is_directed_acyclic_graph(graph),
    }
    return graph_data, graph


def rebuild_question_queue(project_state: dict[str, Any], graph_ready: bool = False) -> None:
    """Refresh semantic dependencies and the adaptive queue from current state."""
    requirements = project_state.get("requirements", [])
    if not graph_ready or not project_state.get("graph"):
        graph_data, graph = build_dependency_graph(requirements)
        project_state["graph"] = graph_data
    else:
        graph_data = project_state["graph"]
        graph = nx.DiGraph()
        for node in graph_data.get("nodes", []):
            graph.add_node(node["id"])
        for edge in graph_data.get("edges", []):
            graph.add_edge(edge["from"], edge["to"], relation=edge.get("label", "informs"))

    node_by_id = {node["id"]: node for node in graph_data.get("nodes", [])}
    queue = []
    for req in requirements:
        node = node_by_id.get(req["id"])
        if node:
            node["status"] = req["status"]
        if req["status"] == "confirmed":
            continue
        impact = IMPACT_BY_KEY.get(req["key"], .65 if req["status"] == "missing" else .55)
        in_degree = graph.in_degree(req["id"])
        out_degree = graph.out_degree(req["id"])
        dependency = min(1.0, .20 + (in_degree + out_degree) * .18 + (.15 if req.get("dependencies") else 0))
        uncertainty = .95 if req["status"] == "missing" else .72
        blocker_coverage = min(1.0, .25 + (out_degree * .20) + (in_degree * .10) + (.20 if req["status"] == "missing" else 0))
        score = .40 * impact + .30 * dependency + .20 * uncertainty + .10 * blocker_coverage
        req["factors"] = {"impact": round(impact, 2), "dependency": round(dependency, 2), "uncertainty": round(uncertainty, 2), "blocker_coverage": round(blocker_coverage, 2)}
        req["priority_score"] = round(score, 3)
        req["question"] = req.get("question") or question_for(req)
        queue.append({"requirement_id": req["id"], "question": req["question"], "score": req["priority_score"],
                      "factors": req["factors"], "reason": explain_score(req), "status": req["status"]})
    request_order = {req["id"]: index for index, req in enumerate(requirements)}
    queue.sort(key=lambda q: (-q["score"], request_order.get(q["requirement_id"], 10**9)))
    static_order = [q["requirement_id"] for q in sorted(queue, key=lambda q: request_order.get(q["requirement_id"], 10**9))]
    static_rank = {rid: i + 1 for i, rid in enumerate(static_order)}
    for i, q in enumerate(queue, start=1):
        q["adaptive_rank"] = i
        q["static_rank"] = static_rank[q["requirement_id"]]
        q["rank_change"] = q["static_rank"] - q["adaptive_rank"]
    project_state["questions"] = queue
    project_state["dependency_graph_version"] = DEPENDENCY_GRAPH_VERSION
    project_state["calibration"] = {
        "formula": "P(q) = 0.40I + 0.30D + 0.20U + 0.10B",
        "description": "Adaptive score is compared with a stable source-order baseline. Scores are transparent heuristics, not trained predictions.",
        "adaptive_first": queue[0]["requirement_id"] if queue else None,
        "static_first": static_order[0] if static_order else None,
        "questions_moved": sum(1 for q in queue if q["adaptive_rank"] != q["static_rank"]),
    }


def title_from_request(text: str, fallback: str | None) -> str:
    if fallback and fallback.strip(): return fallback.strip()[:90]
    first = sentence_split(text)[0]
    return (first[:68] + "…") if len(first) > 68 else first


def store_project(project_id: str, title: str, state: dict[str, Any], request_text: str, created_at: str | None = None) -> None:
    created_at = created_at or now_iso()
    updated = now_iso()
    with db() as conn:
        conn.execute("""INSERT INTO projects(id,title,project_type,request_text,state_json,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET title=excluded.title, project_type=excluded.project_type,
            request_text=excluded.request_text,state_json=excluded.state_json,updated_at=excluded.updated_at""",
            (project_id, title, state["project_type"], request_text, json.dumps(state), created_at, updated))


ACCEPTANCE_CHECK_VERSION = 5


def migrate_project_state(old_state: dict[str, Any], request_text: str, project_type: str) -> dict[str, Any]:
    """Re-analyse legacy requests while retaining decisions for unchanged text."""
    refreshed = analyze_text(request_text, project_type)
    old_requirements = old_state.get("requirements", [])
    new_requirements = refreshed.get("requirements", [])
    old_sources = [r for r in old_requirements if re.fullmatch(r"source_\d+", str(r.get("key", "")))]
    new_sources = [r for r in new_requirements if re.fullmatch(r"source_\d+", str(r.get("key", "")))]
    source_matches, _, _ = align_source_requirements(old_sources, new_sources)
    old_templates = {r.get("key"): r for r in old_requirements if not re.fullmatch(r"source_\d+", str(r.get("key", "")))}

    # Preserve IDs before rebuilding graph references. This matters when a
    # legacy project had an inserted sentence before a later migration: its
    # IDs no longer correspond to the current source_N positions.
    matched_source_by_object = {id(current): source_matches.get(current["id"]) for current in new_sources}
    used_ids = {str(req.get("id")) for req in old_requirements if req.get("id")}
    next_id = max((int(re.sub(r"\D", "", rid) or 0) for rid in used_ids), default=0) + 1

    def allocate_id() -> str:
        nonlocal next_id
        while f"R{next_id:02d}" in used_ids:
            next_id += 1
        value = f"R{next_id:02d}"
        used_ids.add(value)
        next_id += 1
        return value

    for current in new_sources:
        previous = matched_source_by_object.get(id(current))
        current["id"] = previous["id"] if previous else allocate_id()
    for current in new_requirements:
        if not re.fullmatch(r"source_\d+", str(current.get("key", ""))):
            previous = old_templates.get(current.get("key"))
            current["id"] = previous["id"] if previous else allocate_id()

    def retain_human_state(previous: dict[str, Any], current: dict[str, Any]) -> None:
        current["history"] = previous.get("history", [])
        current["answer"] = previous.get("answer")
        current["conflict"] = previous.get("conflict")
        if current.get("conflict"):
            current["status"] = "unclear"
            current["review_note"] = "Conflicting client answers are preserved; resolve the conflict before treating this as agreed scope."
        elif current.get("answer"):
            current["status"] = "confirmed"
            current["evidence_quote"] = current["answer"]
            current["evidence_source"] = "client_answer"
            current["review_note"] = previous.get("review_note") or "Confirmed from the user's explicit answer."

    for current in new_sources:
        previous = matched_source_by_object.get(id(current))
        if previous and normalize_sentence(previous.get("statement", "")) == normalize_sentence(current.get("statement", "")):
            retain_human_state(previous, current)
    new_by_key = {r.get("key"): r for r in new_requirements}
    for key, previous in old_templates.items():
        current = new_by_key.get(key)
        if current and normalize_sentence(previous.get("statement", "")) == normalize_sentence(current.get("statement", "")):
            retain_human_state(previous, current)

    refreshed["revision_count"] = old_state.get("revision_count", 1)
    refreshed["scope_changes"] = old_state.get("scope_changes", [])
    refreshed["analysis_version"] = PROJECT_ANALYSIS_VERSION
    refresh_acceptance_suggestions(refreshed, request_text)
    rebuild_question_queue(refreshed)
    return refreshed


def get_project(project_id: str) -> dict[str, Any]:
    with db() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not row: raise HTTPException(404, "Project not found")
    state = json.loads(row["state_json"])
    needs_save = False
    if state.get("analysis_version") != PROJECT_ANALYSIS_VERSION:
        state = migrate_project_state(state, row["request_text"], row["project_type"])
        needs_save = True
    else:
        if state.get("acceptance_check_version") != ACCEPTANCE_CHECK_VERSION:
            refresh_acceptance_suggestions(state, row["request_text"])
            needs_save = True
        if state.get("dependency_graph_version") != DEPENDENCY_GRAPH_VERSION:
            rebuild_question_queue(state)
            needs_save = True
    if needs_save:
        store_project(row["id"], row["title"], state, row["request_text"], row["created_at"])
        with db() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    return {"id": row["id"], "title": row["title"], "project_type": row["project_type"],
            "request_text": row["request_text"], "state": state,
            "created_at": row["created_at"], "updated_at": row["updated_at"]}


def add_event(project_id: str, event_type: str, rid: str | None = None,
              old: str | None = None, new: str | None = None, note: str = "") -> None:
    with db() as conn:
        conn.execute("INSERT INTO events(project_id,event_type,requirement_id,old_value,new_value,note,created_at) VALUES(?,?,?,?,?,?,?)",
                     (project_id, event_type, rid, old, new, note, now_iso()))


@app.get("/api/health")
def health() -> dict[str, Any]:
    try:
        with db() as conn:
            conn.execute("SELECT 1").fetchone()
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Database is not ready") from exc
    return {
        "status": "ok", "database": "ok", "app": "ClarifyPath", "version": APP_VERSION,
        "engine": "deterministic-evidence-parser", "llm_configured": False,
    }


@app.get("/api/templates")
def templates() -> dict[str, Any]:
    return {key: {"label": value["label"], "missing_decisions": len(value["missing"])} for key, value in TEMPLATES.items()}


@app.post("/api/projects")
def create_project(payload: AnalyzeRequest) -> dict[str, Any]:
    project_id = str(uuid.uuid4())
    state = analyze_text(payload.request_text, payload.project_type)
    title = title_from_request(payload.request_text, payload.title)
    store_project(project_id, title, state, payload.request_text)
    add_event(project_id, "created", note="Initial request analyzed and evidence-linked requirements created.")
    return get_project(project_id)


@app.get("/api/projects/{project_id}")
def read_project(project_id: str) -> dict[str, Any]:
    return get_project(project_id)


@app.get("/api/projects/{project_id}/events")
def project_events(project_id: str) -> dict[str, Any]:
    get_project(project_id)
    with db() as conn:
        rows = conn.execute("SELECT * FROM events WHERE project_id=? ORDER BY id DESC LIMIT 100", (project_id,)).fetchall()
    return {"events": [dict(row) for row in rows]}


@app.post("/api/projects/{project_id}/answer")
def answer_question(project_id: str, payload: AnswerRequest) -> dict[str, Any]:
    project = get_project(project_id)
    working = project["state"]
    req = next((r for r in working["requirements"] if r["id"] == payload.requirement_id), None)
    if not req: raise HTTPException(404, "Requirement not found")
    answer = payload.answer.strip()
    if not answer: raise HTTPException(422, "Answer cannot be empty")
    previous = req.get("answer")
    req["history"].append({"value": answer, "type": "client_answer", "at": now_iso()})
    if previous and re.sub(r"\W+", " ", previous.lower()).strip() != re.sub(r"\W+", " ", answer.lower()).strip():
        req["conflict"] = {"existing": previous, "latest": answer, "created_at": now_iso()}
        req["status"] = "unclear"
        req["review_note"] = "Conflicting answers detected. Choose which statement should govern; both versions are preserved."
        add_event(project_id, "conflict_detected", req["id"], previous, answer, "Previous answer preserved; human resolution required.")
    else:
        req["answer"] = answer
        req["evidence_quote"] = answer
        req["evidence_source"] = "client_answer"
        req["status"] = "confirmed"
        req["review_note"] = "Confirmed from the user's explicit answer."
        add_event(project_id, "answer_recorded", req["id"], previous, answer, "Answer linked as evidence; requirement status updated.")
    # Re-run priority calculation, then carry forward answer state and immutable history.
    refreshed = analyze_text(project["request_text"], project["project_type"])
    # Answering a question must not reset revision metadata to a fresh project's
    # defaults; keep the user's existing scope comparison trail intact.
    refreshed["revision_count"] = working.get("revision_count", 1)
    refreshed["scope_changes"] = working.get("scope_changes", [])
    updated_by_key = {r["key"]: r for r in working["requirements"]}
    refreshed_by_key = {r["key"]: r for r in refreshed["requirements"]}
    for key, old_req in updated_by_key.items():
        target = refreshed_by_key.get(key)
        if target:
            # Re-analysis creates positional IDs; restore the workspace's stable
            # IDs before rebuilding graph/question references after an answer.
            target["id"] = old_req["id"]
            for field in ("status", "answer", "evidence_quote", "evidence_source", "review_note", "conflict", "history"):
                target[field] = old_req.get(field)
    refresh_acceptance_suggestions(refreshed, project["request_text"])
    rebuild_question_queue(refreshed)
    store_project(project_id, project["title"], refreshed, project["request_text"], project["created_at"])
    return get_project(project_id)


@app.post("/api/projects/{project_id}/resolve")
def resolve_conflict(project_id: str, payload: ResolveRequest) -> dict[str, Any]:
    project = get_project(project_id)
    state = project["state"]
    req = next((r for r in state["requirements"] if r["id"] == payload.requirement_id), None)
    if not req or not req.get("conflict"): raise HTTPException(404, "No unresolved conflict found")
    conflict = req["conflict"]
    chosen = conflict["latest"] if payload.choice == "latest" else conflict["existing"]
    rejected = conflict["existing"] if payload.choice == "latest" else conflict["latest"]
    req["answer"] = chosen
    req["evidence_quote"] = chosen
    req["evidence_source"] = "client_answer"
    req["status"] = "confirmed"
    req["conflict"] = None
    req["review_note"] = f"Conflict resolved by human review; selected the {payload.choice} answer. Both versions remain in history."
    req["history"].append({"value": rejected, "type": "not_selected", "at": now_iso()})
    req["history"].append({"value": chosen, "type": "human_resolution", "at": now_iso()})
    add_event(project_id, "conflict_resolved", req["id"], rejected, chosen, f"Human selected {payload.choice} answer.")
    refresh_acceptance_suggestions(state, project["request_text"])
    rebuild_question_queue(state)
    store_project(project_id, project["title"], state, project["request_text"], project["created_at"])
    return get_project(project_id)


def normalize_sentence(sentence: str) -> str:
    return re.sub(r"\W+", " ", sentence.lower(), flags=re.UNICODE).strip()


def align_source_requirements(old_items: list[dict[str, Any]], new_items: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], set[str], set[str]]:
    """Match source sentences across insertions, deletions and edits.

    Exact sentence matches are aligned first through SequenceMatcher opcodes.
    Remaining sentences inside replace blocks are paired only when textual
    similarity is strong enough; unrelated additions/removals stay separate.
    """
    old_norm = [normalize_sentence(r.get("statement", "")) for r in old_items]
    new_norm = [normalize_sentence(r.get("statement", "")) for r in new_items]
    matcher = difflib.SequenceMatcher(a=old_norm, b=new_norm, autojunk=False)
    matched: dict[str, dict[str, Any]] = {}
    used_old: set[str] = set()
    used_new: set[str] = set()

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for oi, nj in zip(range(i1, i2), range(j1, j2)):
                matched[new_items[nj]["id"]] = old_items[oi]
                used_old.add(old_items[oi]["id"])
                used_new.add(new_items[nj]["id"])
            continue
        if tag != "replace":
            continue
        old_gap = [old_items[i] for i in range(i1, i2)]
        new_gap = [new_items[j] for j in range(j1, j2)]
        candidates: list[tuple[float, int, int]] = []
        for oi, old_req in enumerate(old_gap):
            for nj, new_req in enumerate(new_gap):
                score = difflib.SequenceMatcher(
                    a=normalize_sentence(old_req.get("statement", "")).split(),
                    b=normalize_sentence(new_req.get("statement", "")).split(),
                    autojunk=False,
                ).ratio()
                if score >= 0.48:
                    candidates.append((score, oi, nj))
        for score, oi, nj in sorted(candidates, reverse=True):
            old_req, new_req = old_gap[oi], new_gap[nj]
            if old_req["id"] in used_old or new_req["id"] in used_new:
                continue
            matched[new_req["id"]] = old_req
            used_old.add(old_req["id"])
            used_new.add(new_req["id"])

    return matched, used_old, used_new


@app.post("/api/projects/{project_id}/revise")
def revise_request(project_id: str, payload: ReviseRequest) -> dict[str, Any]:
    project = get_project(project_id)
    if payload.updated_request.strip() == project["request_text"].strip():
        return project
    old_state = project["state"]
    new_state = analyze_text(payload.updated_request, project["project_type"])
    old_requirements = old_state.get("requirements", [])
    new_requirements = new_state.get("requirements", [])
    old_sources = [r for r in old_requirements if re.fullmatch(r"source_\d+", str(r.get("key", "")))]
    new_sources = [r for r in new_requirements if re.fullmatch(r"source_\d+", str(r.get("key", "")))]
    source_matches, matched_old_ids, matched_new_ids = align_source_requirements(old_sources, new_sources)
    old_templates = {r["key"]: r for r in old_requirements if not re.fullmatch(r"source_\d+", str(r.get("key", "")))}
    new_templates = {r["key"]: r for r in new_requirements if not re.fullmatch(r"source_\d+", str(r.get("key", "")))}
    matched_source_by_object = {id(new_req): source_matches.get(new_req["id"]) for new_req in new_sources}

    # Existing requirement IDs are stable across revisions so the activity log,
    # event references and dependency-history IDs never silently point elsewhere.
    used_ids = {req["id"] for req in old_requirements}
    next_id = max((int(re.sub(r"\D", "", rid) or 0) for rid in used_ids), default=0) + 1
    for req in new_requirements:
        if re.fullmatch(r"source_\d+", str(req.get("key", ""))):
            previous = matched_source_by_object.get(id(req))
        else:
            previous = old_templates.get(req["key"])
        if previous:
            req["id"] = previous["id"]
        else:
            while f"R{next_id:02d}" in used_ids:
                next_id += 1
            req["id"] = f"R{next_id:02d}"
            used_ids.add(req["id"])
            next_id += 1

    changes: list[dict[str, Any]] = []

    def carry_unchanged(old_req: dict[str, Any], new_req: dict[str, Any]) -> None:
        for field in ("status", "answer", "evidence_quote", "evidence_source", "review_note", "conflict", "history"):
            if field in old_req:
                new_req[field] = old_req[field]

    # Preserve state/history by sentence content, not the fragile source_N index.
    for new_req in new_sources:
        old_req = matched_source_by_object.get(id(new_req))
        if not old_req:
            changes.append({"key": new_req["key"], "requirement_id": new_req["id"], "before": "Not present", "after": new_req["statement"], "type": "added", "affected_dependencies": list(new_req.get("dependencies", []))})
            continue
        old_norm = normalize_sentence(old_req["statement"])
        new_norm = normalize_sentence(new_req["statement"])
        if old_norm == new_norm:
            carry_unchanged(old_req, new_req)
        else:
            affected = sorted(set(old_req.get("dependencies", []) + new_req.get("dependencies", [])))
            changes.append({"key": new_req["key"], "requirement_id": new_req["id"], "before": old_req["statement"], "after": new_req["statement"], "type": "changed", "affected_dependencies": affected})
            new_req["status"] = "unclear"
            new_req["answer"] = None
            new_req["conflict"] = None
            new_req["evidence_quote"] = new_req["statement"]
            new_req["evidence_source"] = "original_request"
            new_req["review_note"] = "The source wording changed. Reconfirm this requirement before using it as agreed scope."
            new_req["history"] = old_req.get("history", []) + [
                {"value": old_req["statement"], "type": "previous_scope", "at": now_iso()},
                {"value": new_req["statement"], "type": "scope_revision", "at": now_iso()},
            ]

    for old_req in old_sources:
        if old_req["id"] not in matched_old_ids:
            changes.append({"key": old_req["key"], "requirement_id": old_req["id"], "before": old_req["statement"], "after": "Removed from latest request", "type": "removed", "affected_dependencies": list(old_req.get("dependencies", []))})

    # Template-created decisions use stable semantic keys and are matched by key.
    for key in sorted(set(old_templates) | set(new_templates)):
        old_req = old_templates.get(key)
        new_req = new_templates.get(key)
        if old_req and new_req:
            if normalize_sentence(old_req["statement"]) == normalize_sentence(new_req["statement"]):
                carry_unchanged(old_req, new_req)
            else:
                changes.append({"key": key, "requirement_id": new_req["id"], "before": old_req["statement"], "after": new_req["statement"], "type": "changed", "affected_dependencies": sorted(set(old_req.get("dependencies", []) + new_req.get("dependencies", [])))})
                new_req["status"] = "missing" if new_req.get("evidence_quote") is None else "unclear"
                new_req["answer"] = None
                new_req["conflict"] = None
                new_req["review_note"] = "The decision wording changed. Reconfirm it before treating it as resolved."
                new_req["history"] = old_req.get("history", []) + [{"value": old_req["statement"], "type": "previous_decision", "at": now_iso()}, {"value": new_req["statement"], "type": "decision_revision", "at": now_iso()}]
        elif old_req and not new_req:
            changes.append({"key": key, "requirement_id": old_req["id"], "before": old_req["statement"], "after": "No longer generated from the latest request", "type": "removed", "affected_dependencies": list(old_req.get("dependencies", []))})
        elif new_req and not old_req:
            changes.append({"key": key, "requirement_id": new_req["id"], "before": "Not present", "after": new_req["statement"], "type": "added", "affected_dependencies": list(new_req.get("dependencies", []))})

    new_state["scope_changes"] = old_state.get("scope_changes", []) + changes
    new_state["revision_count"] = old_state.get("revision_count", 1) + 1
    refresh_acceptance_suggestions(new_state, payload.updated_request)
    rebuild_question_queue(new_state)

    # Dependencies are rebuilt after stable IDs have been assigned. Recompute
    # the latest change records from both graph versions so their references
    # cannot point to transient pre-remap IDs after an inserted sentence.
    old_edges = old_state.get("graph", {}).get("edges", [])
    new_edges = new_state.get("graph", {}).get("edges", [])
    latest_changes = new_state["scope_changes"][-len(changes):] if changes else []
    for change in latest_changes:
        requirement_id = change.get("requirement_id")
        related: set[str] = set()
        for edge in [*old_edges, *new_edges]:
            if edge.get("from") == requirement_id:
                related.add(edge.get("to"))
            elif edge.get("to") == requirement_id:
                related.add(edge.get("from"))
        related.discard(None)
        related.discard(requirement_id)
        change["affected_dependencies"] = sorted(
            related,
            key=lambda rid: (int(re.sub(r"\D", "", str(rid)) or 0), str(rid)),
        )

    store_project(project_id, project["title"], new_state, payload.updated_request, project["created_at"])
    add_event(project_id, "scope_revised", note=f"Request revision {new_state['revision_count']} recorded with {len(changes)} detected change(s).")
    return get_project(project_id)

@app.get("/api/projects/{project_id}/brief")
def project_brief(project_id: str) -> dict[str, Any]:
    project = get_project(project_id)
    state = project["state"]
    confirmed = [r for r in state["requirements"] if r["status"] == "confirmed"]
    unresolved = [r for r in state["requirements"] if r["status"] != "confirmed"]
    lines = [f"# {project['title']}", "", f"Project type: {state['template_label']}", "", "## Confirmed scope"]
    lines += [f"- **{r['category'].replace('_',' ').title()}** — {r['answer'] or r['statement']}" for r in confirmed] or ["- To be confirmed"]
    lines += ["", "## Unresolved decisions"]
    lines += [f"- **{r['statement']}** — To be confirmed. Question: {r.get('question') or question_for(r)}" for r in unresolved] or ["- None currently"]
    lines += ["", "## Suggested acceptance checks", "", "> Draft test ideas generated from the request wording. These are not agreed acceptance criteria until the client reviews and confirms them. Open or conflicting requirements remain outside approved scope."]
    for r in state["requirements"]:
        requirement_title = r["answer"] or r["statement"]
        if r["status"] != "confirmed":
            requirement_title = f"To be confirmed — {requirement_title}"
        lines += ["", f"### {r['id']} — {requirement_title}"]
        lines += [f"- **Status:** {r['status'].replace('_', ' ').title()}"]
        if r.get("evidence_quote"):
            lines += [f"- **Evidence:** “{r['evidence_quote']}”"]
        if r.get("conflict"):
            lines += ["- **Conflicting answers awaiting human resolution:**", f"  - Existing: {r['conflict'].get('existing', 'Not recorded')}", f"  - Latest: {r['conflict'].get('latest', 'Not recorded')}"]
        lines += ["- **Suggested checks (pending client confirmation):**"]
        for check in r.get("acceptance_checks") or [r.get("acceptance_criteria", "")]:
            if check:
                lines += [f"  - {check}"]
    lines += ["", "## Clarification questions"]
    lines += [f"{i}. {q['question']}" for i, q in enumerate(state["questions"], start=1)] or ["- No open questions"]
    lines += ["", "---", "Generated by ClarifyPath. Confirm all scope with the client before treating this brief as an agreement."]
    return {"markdown": "\n".join(lines), "confirmed_count": len(confirmed), "unresolved_count": len(unresolved)}


@app.get("/api/demo")
def demo_request() -> dict[str, str]:
    return {"request_text": "Build a modern e-commerce website for our local clothing store. It should have product pages, a shopping cart, and online payments. Customers can browse products and place orders. The admin should manage inventory. We need it quickly, ideally before our next launch. I will provide product photos and descriptions. The site must work on mobile.", "project_type": "website", "title": "Clothing Store E-commerce Website"}


@app.get("/api/calibration")
def calibration_scenarios() -> dict[str, Any]:
    """Run the scoring heuristic against a small, repeatable scenario set."""
    scenarios = [
        {"name": "E-commerce storefront", "type": "website", "text": "Build a modern online store with product listings, cart and online payments. Customers can browse and order. The store manager updates stock. We need it quickly before the seasonal launch."},
        {"name": "Clinic appointment website", "type": "website", "text": "Create a website where patients can view doctors and request appointments. Reception staff should manage bookings. It must be simple and secure. The clinic will provide doctor profiles."},
        {"name": "Field inspection mobile app", "type": "mobile_app", "text": "Develop a mobile app for field technicians to record equipment inspections, attach photos and submit reports. Supervisors review reports. It should work offline and send notifications when a review is complete."},
    ]
    results = []
    for scenario in scenarios:
        analysed = analyze_text(scenario["text"], scenario["type"])
        adaptive = analysed["questions"]
        static = sorted(adaptive, key=lambda q: q["static_rank"])
        results.append({
            "name": scenario["name"], "project_type": scenario["type"],
            "open_question_count": len(adaptive),
            "adaptive_first": adaptive[0] if adaptive else None,
            "static_first": static[0] if static else None,
            "adaptive_top": adaptive[:3], "static_top": static[:3],
            "questions_reordered": sum(1 for q in adaptive if q["adaptive_rank"] != q["static_rank"]),
        })
    return {"formula": "P(q) = 0.40I + 0.30D + 0.20U + 0.10B", "baseline": "Stable source-order question list", "disclaimer": "These are repeatable synthetic scenarios. The ranking is a transparent heuristic; this comparison is not user research or human validation.", "results": results}


if FRONTEND_DIR.exists():
    # Mount last so the explicit /api routes above always take precedence.
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
