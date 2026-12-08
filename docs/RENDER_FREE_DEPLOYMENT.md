# Deploy ClarifyPath on Render Free

This is a public cloud deployment. After a successful deploy, your laptop can be shut down; Render serves the app from its infrastructure.

## Deploy from GitHub

1. Push this project folder to your public GitHub repository.
2. Sign in to Render at https://render.com/ and connect your GitHub account.
3. In the dashboard choose **New → Blueprint**.
4. Select the `Mithran-Mirarem/ClarifyPath` repository (or the repository you actually created).
5. Render should detect the root `render.yaml`. Review the service before applying it.
6. Confirm the service compute plan is **Free**. This package explicitly sets `plan: free`. Do not approve a paid plan if Render shows one.
7. Apply/deploy the Blueprint and wait for the first deploy to finish.
8. Open the generated `https://<service-name>.onrender.com` URL.

## Verify the deployed app

- Open the main URL in an incognito/private browser window. Confirm the page title and ClarifyPath branding.
- Open `/api/health` on the same domain. Confirm it returns `app: ClarifyPath`, version `1.3.5`, and a healthy status.
- Open `/docs` to confirm the API documentation loads.
- Create a fresh Website sample and a fresh Mobile App sample. Check Questions, Dependencies and Project brief.
- Do not submit the URL until the app has been tested from a browser that is not signed in to Render.

## Free-plan limitations (important)

- Free web services spin down after 15 minutes with no inbound traffic. The next request starts the service again; Render says this takes about one minute. The public URL remains the deployment URL, but the first visitor after idle may see a wake-up delay.
- The free service filesystem is ephemeral. The app's SQLite database and newly created projects are lost when the service spins down, restarts or redeploys. Judges should start a fresh sample in their browser. Do not rely on saved projects surviving a spin-down.
- Free Render Postgres is not a permanent workaround: free Postgres databases expire 30 days after creation.
- Free service plans are intended for testing/hobby use, not production.
- ClarifyPath currently has no login or tenant isolation. Use synthetic demo data only; do not enter confidential client information.

## Updating after deployment

With Git-based deployment enabled, pushing a new commit to the linked branch triggers an automatic deploy by default. The laptop is needed only to make and push code changes, not to keep the public app online.
