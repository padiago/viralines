"""One-time local OAuth 2.0 Authorization Code + PKCE setup script for X API v2.

Run this script ONCE locally to authorize your X account and obtain your initial
X_REFRESH_TOKEN (with scopes: tweet.read tweet.write users.read media.write offline.access).

Prerequisites in .env:
    X_CLIENT_ID=...
    X_CLIENT_SECRET=...

In the X Developer Portal, make sure your App has:
    - Type of App: Web App, Automated App or Bot (Confidential client)
    - Callback URI / Redirect URL: http://localhost:8000/callback
"""

import base64
import hashlib
import os
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

AUTHORIZE_URL = "https://x.com/i/oauth2/authorize"
TOKEN_URL = "https://api.x.com/2/oauth2/token"
REDIRECT_URI = "http://localhost:8000/callback"
SCOPES = "tweet.read tweet.write users.read media.write offline.access"
CALLBACK_HOST = "127.0.0.1"
CALLBACK_PORT = 8000


def generate_pkce_pair() -> tuple[str, str]:
    """Generates a PKCE (code_verifier, S256 code_challenge) pair."""
    code_verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return code_verifier, code_challenge


def build_authorization_url(
    client_id: str,
    code_challenge: str,
    state: str,
) -> str:
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code_for_tokens(
    client_id: str,
    client_secret: str,
    code: str,
    code_verifier: str,
) -> dict:
    """Exchanges the OAuth 2.0 authorization code for access_token and refresh_token."""
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT_URI,
        "code_verifier": code_verifier,
        "client_id": client_id,
    }
    resp = requests.post(
        TOKEN_URL,
        auth=(client_id, client_secret),
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Error exchanging authorization code ({resp.status_code}): {resp.text}"
        )
    return resp.json()


class _ReusableHTTPServer(HTTPServer):
    allow_reuse_address = True


def capture_oauth_callback(expected_state: str) -> str:
    """Starts a temporary local server on port 8000 to capture the OAuth callback code."""
    result: dict[str, str | None] = {"code": None, "error": None}

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"Not Found")
                return

            qs = parse_qs(parsed.query)
            error = qs.get("error", [None])[0]
            state = qs.get("state", [None])[0]
            code = qs.get("code", [None])[0]

            if error:
                result["error"] = f"Authorization denied by X: {error}"
                body = f"<h2>Authorization failed</h2><p>{error}</p>".encode("utf-8")
                status = 400
            elif state != expected_state:
                result["error"] = "Invalid OAuth state parameter (CSRF check failed)."
                body = b"<h2>Invalid state parameter</h2><p>Please retry auth_x.py.</p>"
                status = 400
            elif not code:
                result["error"] = "Callback did not include an authorization code."
                body = b"<h2>Missing code</h2><p>Please retry auth_x.py.</p>"
                status = 400
            else:
                result["code"] = code
                body = (
                    b"<html><body style='font-family:sans-serif;padding:40px;'>"
                    b"<h2>Authorization received!</h2>"
                    b"<p>You can close this tab and return to your terminal.</p>"
                    b"</body></html>"
                )
                status = 200

            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args) -> None:
            return

    server = _ReusableHTTPServer((CALLBACK_HOST, CALLBACK_PORT), CallbackHandler)
    try:
        while result["code"] is None and result["error"] is None:
            server.handle_request()
    finally:
        server.server_close()

    if result["error"]:
        raise RuntimeError(result["error"])
    assert result["code"] is not None
    return result["code"]


def main() -> None:
    client_id = (os.getenv("X_CLIENT_ID") or "").strip()
    client_secret = (os.getenv("X_CLIENT_SECRET") or "").strip()

    if not client_id or not client_secret:
        raise SystemExit(
            "❌ Missing X_CLIENT_ID or X_CLIENT_SECRET in .env.\n"
            "Add both OAuth 2.0 credentials from the X Developer Portal and run again."
        )

    code_verifier, code_challenge = generate_pkce_pair()
    state = secrets.token_urlsafe(24)
    auth_url = build_authorization_url(client_id, code_challenge, state)

    print("\n=== X OAuth 2.0 Authorization (PKCE) ===")
    print(f"Callback server listening on {REDIRECT_URI}")
    print("\nOpening browser... If it does not open automatically, paste this URL:\n")
    print(auth_url)
    print()

    webbrowser.open(auth_url)
    code = capture_oauth_callback(expected_state=state)
    print("Authorization code captured. Exchanging for OAuth 2.0 tokens...")

    token_data = exchange_code_for_tokens(
        client_id=client_id,
        client_secret=client_secret,
        code=code,
        code_verifier=code_verifier,
    )

    refresh_token = token_data.get("refresh_token")
    granted_scope = token_data.get("scope", "")
    if not refresh_token:
        raise RuntimeError(
            "X did not return a refresh_token. Ensure 'offline.access' scope is enabled."
        )

    print("\n✅ OAuth 2.0 tokens obtained successfully!")
    print(f"Granted scopes: {granted_scope}")
    print("\nCopy this value into your local .env AND into GitHub Secrets as X_REFRESH_TOKEN:\n")
    print(f"X_REFRESH_TOKEN={refresh_token}\n")


if __name__ == "__main__":
    main()
