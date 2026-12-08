# v1.3.5 — Local launch identity fix

- Moved local Windows/macOS/Linux launches from port 8000 to dedicated port 8765 to avoid collisions with other local projects.
- Added a preflight port-availability check to the Windows launcher.
- Added `verify_windows.bat` to check the ClarifyPath page title, API app identity and exact version.
- Added an explicit ClarifyPath favicon and local-launch troubleshooting notes.
- Removed the generated SQLite database from the release ZIP so the package starts with a clean database; copy an existing database into `data/` only when intentionally preserving local projects.
- The hosted Docker/Render service continues to use its hosting-provided `PORT` (normally 8000 inside the container).

- Diagnosed the reported BriefMind screen as a different app serving the old shared localhost port; `/api/sessions` is not a ClarifyPath endpoint and was not added.
