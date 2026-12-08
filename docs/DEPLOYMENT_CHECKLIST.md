# ClarifyPath deployment checklist

This package is a tested local MVP. A public URL is not created by extracting the ZIP. The participant must connect their own GitHub and hosting accounts and verify the deployed service.

## 1. Prepare the repository

1. Extract the project directory.
2. Create an empty public GitHub repository named `clarifypath-round2` (do not add a second README or license on GitHub).
3. From the project root, run:

```bash
git init
git add .
git commit -m "Build ClarifyPath Round 2 MVP"
git branch -M main
git remote add origin https://github.com/<your-github-username>/clarifypath-round2.git
git push -u origin main
```

Use your real GitHub username. Do not backdate commits or claim unaided manual coding. Disclose use of ChatGPT as a coding assistant according to the organiser's rules.

## 2. Deploy on Render

1. Sign in to Render and choose **New → Blueprint**.
2. Connect the public repository.
3. Confirm it detects `render.yaml`, the Docker runtime and root `Dockerfile`.
4. Deploy and wait for `/api/health` to report `status: ok`.
5. Open the service URL in a private/incognito browser window.

The container runs as a non-root user and listens on the platform-provided `PORT`. The image is built from the root Dockerfile. CORS is disabled by default; if you configure it, specify exact HTTP(S) origins. Wildcard CORS is rejected at startup. The Docker image includes only runtime requirements. For durable project data, attach a persistent disk, create a writable directory on it, and set `CLARIFYPATH_DB` to a database path on that disk. Do not assume the container's ephemeral filesystem survives service replacement or redeployment.

## 3. Live judge check

- Open the home page without signing in.
- Load the Website sample, analyse it and inspect evidence, vague wording and unresolved decisions.
- Answer a question, submit a different answer and resolve the resulting conflict.
- Revise the request by inserting a sentence at the start; verify unchanged requirements retain their IDs/answers and only the actual addition appears as added.
- Load the Mobile Application sample. Verify the offline requirement is separate from the unresolved local-data/synchronisation decision and that “next quarter” remains an unclear timeline.
- Inspect the dependency graph: inspection → supervisor review, review → notification, and every source requirement → Definition of Done.
- Generate and download the Markdown brief. Draft checks must remain marked as pending client confirmation.
- Run the three-scenario prioritisation comparison. Describe these as synthetic checks, not human validation.
- Confirm `https://<your-service-host>/api/health` returns `status: ok` and the expected version.

## 4. Security and data warning

**This MVP has no login, authentication or tenant isolation.** A person who knows a project UUID can read or modify that workspace. The API no longer exposes a server-wide project-list endpoint, but this does not substitute for authentication. Use only synthetic/demo data on a public deployment; never enter confidential client information or personal data.

CORS is disabled by default. If a separate frontend origin is intentionally used, set `CORS_ORIGINS` to a comma-separated list of exact trusted origins. Do not use `*` for a public deployment.

Before sharing the URL, test it in an incognito window and verify the main workflow without any developer tools or local files. Do not submit a localhost or placeholder URL.
