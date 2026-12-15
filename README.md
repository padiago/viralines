# Autonomous Cursed Infographic Bot (CrewAI + Gemini + Nano Banana + Playwright + X OAuth 2.0)

100% autonomous pipeline generating dry-humor English cursed infographics, auditing them with multimodal Gemini QA, publishing via **X API v2 (OAuth 2.0 User Context + Refresh Token rotation)**, and notifying **Telegram**.

## 1. One-time X OAuth 2.0 Setup (`auth_x.py`)

In the [X Developer Portal](https://developer.x.com/):
1. Under **User authentication settings**, enable **OAuth 2.0** with **Read and write** permissions.
2. App type: **Web App, Automated App or Bot** (Confidential client).
3. Callback URI / Redirect URL: `http://localhost:8000/callback`.
4. Copy **Client ID** and **Client Secret** into `.env` as `X_CLIENT_ID` and `X_CLIENT_SECRET`.
5. Run once locally to authorize and print your initial `X_REFRESH_TOKEN`:

```powershell
.\venv\Scripts\python.exe auth_x.py
```

Copy the printed `X_REFRESH_TOKEN` into your `.env` and into GitHub Repository Secrets.

## 2. Local Execution

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m playwright install chromium

# Safe local test (skips X publish & refresh token rotation)
.\venv\Scripts\python.exe main.py --dry-run

# Full autonomous run (rotates X_REFRESH_TOKEN in local .env automatically)
.\venv\Scripts\python.exe main.py
```

## 3. GitHub Actions Deployment

[`.github/workflows/daily_post.yml`](.github/workflows/daily_post.yml) runs daily at **11:00 UTC** and supports manual runs (`workflow_dispatch`, with optional `tema` and `dry_run`).

Configure these **Repository Secrets** (`Settings -> Secrets and variables -> Actions`):
- **Required**: `GEMINI_API_KEY`, `X_CLIENT_ID`, `X_CLIENT_SECRET`, `X_REFRESH_TOKEN`, `GH_PAT` *(Personal Access Token with `repo` / Actions Secrets write permission so the workflow automatically rotates `X_REFRESH_TOKEN` after each run)*
- **Telegram**: `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`
- **Optional**: `GEMINI_MODEL`, `GEMINI_IMAGE_MODEL`, `GEMINI_QA_MODEL`, `DRY_RUN`
