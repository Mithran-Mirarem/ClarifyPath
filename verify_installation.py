"""Verify that the local URL serves the intended ClarifyPath build, not another app."""
import json
import sys
from urllib.request import urlopen
from urllib.error import URLError, HTTPError

BASE = "http://127.0.0.1:8765"
EXPECTED_VERSION = "1.3.5"
EXPECTED_TITLE = "ClarifyPath — The discovery desk"

try:
    with urlopen(BASE + "/", timeout=5) as response:
        page = response.read().decode("utf-8", errors="replace")
    with urlopen(BASE + "/api/health", timeout=5) as response:
        health = json.loads(response.read().decode("utf-8"))
except (URLError, HTTPError, TimeoutError, OSError, json.JSONDecodeError) as exc:
    print(f"FAIL: Could not verify ClarifyPath at {BASE}: {exc}")
    sys.exit(1)

checks = {
    "ClarifyPath page title": EXPECTED_TITLE in page,
    "ClarifyPath API identity": health.get("app") == "ClarifyPath",
    "Expected version": health.get("version") == EXPECTED_VERSION,
    "BriefMind branding absent": "BriefMind" not in page,
}
for label, passed in checks.items():
    print(f"{'PASS' if passed else 'FAIL'}  {label}")

if not all(checks.values()):
    print("This URL is not serving the expected ClarifyPath build. Check which process owns port 8765.")
    sys.exit(1)

print(f"\nVerified: ClarifyPath v{EXPECTED_VERSION} at {BASE}")
