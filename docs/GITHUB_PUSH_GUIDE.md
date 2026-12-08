# GitHub publication guide — ClarifyPath v1.3.5

The v1.3.5 project ZIP is source-ready but does not contain a Git remote or a GitHub repository URL. These steps publish the extracted source under your GitHub account.

## 1. Create the empty repository

1. Sign in to GitHub and choose **New repository**.
2. Repository name: `ClarifyPath` (or another name you prefer).
3. Set visibility to **Public** if judges need to inspect the code.
4. Do not initialise it with a README, `.gitignore` or licence. Those files are already included in this project.
5. Copy the HTTPS repository URL GitHub displays.

## 2. Push from Windows PowerShell

Extract the ZIP, open PowerShell in the folder that contains `README.md`, then run:

```powershell
git init
git add .
git status
git commit -m "ClarifyPath Round 2 build v1.3.5"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/ClarifyPath.git
git push -u origin main
```

Replace the remote URL with the exact HTTPS URL for the repository you created. GitHub may ask you to authenticate through the browser or Git Credential Manager.

If Git has not been configured on this computer, set the commit identity first:

```powershell
git config --global user.name "VP Mithramoorthy"
git config --global user.email "miramithran30@gmail.com"
```

## 3. Check the repository before submitting

- Confirm `README.md`, `backend/`, `frontend/`, `docs/`, `requirements.txt`, `Dockerfile` and `render.yaml` appear in the repository.
- Confirm `.venv/`, `.env`, SQLite database files and logs are not staged or published. The project `.gitignore` excludes these paths.
- Do not add confidential client data, credentials or personal data. Use the bundled synthetic sample briefs for a public demo.
- Copy the public GitHub repository URL into the submission only after opening it in a private/incognito browser window.

## 4. Public deployment is separate

A GitHub repository is not a running project URL. The package contains a Dockerfile and Render Blueprint configuration, but no public deployment is created automatically. Connect the repository to a supported host, deploy the single FastAPI service, and test the live URL in a private/incognito browser window before submitting it as the functioning project link.

The current local URL `http://127.0.0.1:8765` is only accessible on the computer running ClarifyPath and must not be submitted as a public judge URL.
