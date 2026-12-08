# Fix when localhost opens BriefMind instead of ClarifyPath

The previous local launch used port 8000, which may already be used by another project. The browser opens whichever app is serving the exact localhost port; a localhost URL does not identify an application by itself.

This release uses the dedicated local port **8765**.

1. Stop the old terminal window that was running the wrong app with `Ctrl+C` (if it is yours and safe to stop).
2. Extract this ZIP into a new folder.
3. Run `start_windows.bat` from this exact extracted folder. The script checks the ClarifyPath frontend and checks that port 8765 is free.
4. Open **http://127.0.0.1:8765**. Do not use port 8000 for this local build.
5. In a second terminal window, run `verify_windows.bat`. It checks the HTML title and `/api/health` identity/version.

A correct ClarifyPath page has the browser title `ClarifyPath — The discovery desk`; `/api/health` returns `app: ClarifyPath` and version `1.3.5`. ClarifyPath uses `/api/projects` endpoints. A request to `/api/sessions` is from another frontend and is not a ClarifyPath API route.

If 8765 is already in use, the launcher will stop rather than open an ambiguous URL. Close the app using it or contact support before changing the port.
