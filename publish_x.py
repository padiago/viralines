"""X (Twitter) API v2 publisher using OAuth 2.0 User Context with Refresh Token rotation.

Flow:
    A) Refresh OAuth 2.0 token at https://api.x.com/2/oauth2/token (Basic Auth).
    B) Persist the rotated refresh token immediately (.new_refresh_token + local .env).
    C) Upload the PNG via API v2 at https://api.x.com/2/media/upload.
    D) Create the tweet at https://api.x.com/2/tweets attaching media_id.

CLI usage:
    python publish_x.py --imagen output/infografia_cursed_20261215_183000.png --texto "Your caption"
    python publish_x.py --imagen output/infografia_cursed_20261215_183000.png --desde-guion
    python publish_x.py --imagen output/infografia_cursed_20261215_183000.png --texto "Test" --dry-run
"""

import argparse
import json
import logging
import mimetypes
import os
import re
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
NEW_REFRESH_TOKEN_FILE = BASE_DIR / ".new_refresh_token"
ENV_FILE = BASE_DIR / ".env"

TOKEN_URL = "https://api.x.com/2/oauth2/token"
MEDIA_UPLOAD_URL = "https://api.x.com/2/media/upload"
TWEETS_URL = "https://api.x.com/2/tweets"

load_dotenv(ENV_FILE)
logger = logging.getLogger(__name__)


def _resolve_image_path(ruta_imagen: str | Path) -> Path:
    cleaned = str(ruta_imagen).strip().strip('"').strip("'")
    candidate = Path(cleaned)
    if candidate.is_file():
        return candidate
    rel_candidate = BASE_DIR / cleaned
    if rel_candidate.is_file():
        return rel_candidate
    return candidate


def _detect_media_type(img_path: Path, raw_bytes: bytes) -> str:
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw_bytes.startswith(b"RIFF") and raw_bytes[8:12] == b"WEBP":
        return "image/webp"
    guessed, _ = mimetypes.guess_type(str(img_path))
    return guessed or "image/png"


def _load_x_oauth2_credentials() -> tuple[str, str, str]:
    client_id = (os.getenv("X_CLIENT_ID") or "").strip()
    client_secret = (os.getenv("X_CLIENT_SECRET") or "").strip()
    refresh_token = (os.getenv("X_REFRESH_TOKEN") or "").strip()

    if not all([client_id, client_secret, refresh_token]):
        raise RuntimeError(
            "Missing X OAuth 2.0 credentials in environment/.env "
            "(X_CLIENT_ID, X_CLIENT_SECRET, X_REFRESH_TOKEN). "
            "Run auth_x.py once locally to obtain your initial X_REFRESH_TOKEN."
        )
    return client_id, client_secret, refresh_token


def _update_local_env_refresh_token(new_refresh_token: str, env_path: Path = ENV_FILE) -> bool:
    """Updates X_REFRESH_TOKEN inside local .env while preserving all other lines."""
    if not env_path.is_file():
        return False

    content = env_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^X_REFRESH_TOKEN=.*$", flags=re.MULTILINE)
    new_line = f"X_REFRESH_TOKEN={new_refresh_token}"

    if pattern.search(content):
        updated = pattern.sub(lambda _: new_line, content, count=1)
    else:
        sep = "" if (not content or content.endswith("\n")) else "\n"
        updated = f"{content}{sep}{new_line}\n"

    env_path.write_text(updated, encoding="utf-8")
    return True


def _persist_rotated_refresh_token(
    new_refresh_token: str,
    token_file: Path = NEW_REFRESH_TOKEN_FILE,
    env_path: Path = ENV_FILE,
) -> None:
    """Persists the single-use rotated refresh token for GitHub Actions and local runs."""
    os.environ["X_REFRESH_TOKEN"] = new_refresh_token
    token_file.write_text(new_refresh_token, encoding="utf-8")

    github_output = (os.getenv("GITHUB_OUTPUT") or "").strip()
    if github_output:
        with open(github_output, "a", encoding="utf-8") as gh_out:
            gh_out.write("refresh_token_rotated=true\n")

    if (os.getenv("GITHUB_ACTIONS") or "").strip().lower() != "true":
        if _update_local_env_refresh_token(new_refresh_token, env_path=env_path):
            logger.info("Rotated X_REFRESH_TOKEN saved to local .env and %s.", token_file.name)
        else:
            logger.warning(
                "X_REFRESH_TOKEN rotated and saved to %s (no local .env found; update your secret manually).",
                token_file.name,
            )
    else:
        logger.info(
            "Rotated X_REFRESH_TOKEN written to %s for GitHub Actions secret update.",
            token_file.name,
        )


def refresh_oauth2_tokens(
    client_id: str,
    client_secret: str,
    refresh_token: str,
) -> tuple[str, str]:
    """Step A: Exchanges X_REFRESH_TOKEN for a fresh access_token and rotated refresh_token."""
    resp = requests.post(
        TOKEN_URL,
        auth=(client_id, client_secret),
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Failed to refresh X OAuth 2.0 token ({resp.status_code}): {resp.text}"
        )

    payload = resp.json()
    access_token = (payload.get("access_token") or "").strip()
    new_refresh_token = (payload.get("refresh_token") or "").strip()

    if not access_token:
        raise RuntimeError("X OAuth 2.0 refresh response did not include an access_token.")

    return access_token, new_refresh_token


def upload_media_v2(access_token: str, img_path: Path) -> str:
    """Step B: Uploads a local image using X API v2 /2/media/upload with OAuth 2.0 Bearer token."""
    raw_bytes = img_path.read_bytes()
    media_type = _detect_media_type(img_path, raw_bytes)

    resp = requests.post(
        MEDIA_UPLOAD_URL,
        headers={"Authorization": f"Bearer {access_token}"},
        files={"media": (img_path.name, raw_bytes, media_type)},
        data={
            "media_category": "tweet_image",
            "media_type": media_type,
        },
        timeout=120,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(
            f"Failed to upload media via X API v2 ({resp.status_code}): {resp.text}"
        )

    payload = resp.json()
    media_data = payload.get("data", payload) if isinstance(payload, dict) else {}
    media_id = str(
        media_data.get("id")
        or media_data.get("media_id_string")
        or payload.get("media_id_string")
        or ""
    ).strip()

    if not media_id:
        raise RuntimeError(f"X API v2 media upload did not return a media id: {payload}")
    return media_id


def create_tweet_v2(access_token: str, text: str, media_id: str) -> tuple[str, str]:
    """Step C: Creates a post on X API v2 /2/tweets attaching the uploaded media_id."""
    resp = requests.post(
        TWEETS_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        json={
            "text": text,
            "media": {"media_ids": [media_id]},
        },
        timeout=30,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(
            f"Failed to create tweet via X API v2 ({resp.status_code}): {resp.text}"
        )

    payload = resp.json()
    tweet_id = str(payload.get("data", {}).get("id") or "").strip()
    if not tweet_id:
        raise RuntimeError(f"X API v2 /2/tweets did not return a tweet id: {payload}")

    tweet_url = f"https://x.com/i/web/status/{tweet_id}"
    return tweet_id, tweet_url


def publicar_en_x(
    ruta_imagen: str | Path,
    texto: str,
    dry_run: bool = False,
) -> dict[str, str]:
    """Publishes a local PNG image with text to X using OAuth 2.0 + API v2."""
    texto_limpio = texto.strip()
    if not texto_limpio:
        raise ValueError("Tweet text cannot be empty.")
    if len(texto_limpio) > 280:
        raise ValueError(
            f"Tweet text is {len(texto_limpio)} characters and exceeds X's 280-char limit."
        )

    img_path = _resolve_image_path(ruta_imagen)
    if not img_path.is_file():
        raise FileNotFoundError(f"Image file not found at: {ruta_imagen}")

    if dry_run:
        return {
            "status": "dry_run",
            "imagen": img_path.as_posix(),
            "longitud": str(len(texto_limpio)),
            "texto": texto_limpio,
        }

    client_id, client_secret, current_refresh_token = _load_x_oauth2_credentials()

    # Step A: Refresh OAuth 2.0 tokens
    access_token, new_refresh_token = refresh_oauth2_tokens(
        client_id=client_id,
        client_secret=client_secret,
        refresh_token=current_refresh_token,
    )

    # Step D (immediately after refresh): Persist rotated refresh token so it is never lost
    if new_refresh_token:
        _persist_rotated_refresh_token(new_refresh_token)

    # Step B: Upload PNG via X API v2
    media_id = upload_media_v2(access_token=access_token, img_path=img_path)

    # Step C: Create tweet via X API v2
    tweet_id, tweet_url = create_tweet_v2(
        access_token=access_token,
        text=texto_limpio,
        media_id=media_id,
    )

    return {
        "status": "published",
        "tweet_id": tweet_id,
        "url": tweet_url,
        "media_id": media_id,
        "imagen": img_path.as_posix(),
    }


def _cargar_caption_desde_guion(ruta_guion: Path) -> str:
    if not ruta_guion.is_file():
        raise FileNotFoundError(f"Script file not found at: {ruta_guion}")
    data = json.loads(ruta_guion.read_text(encoding="utf-8"))
    caption = str(data.get("caption_x", "")).strip()
    if not caption:
        raise ValueError(f"File {ruta_guion} does not contain a valid 'caption_x' field.")
    return caption


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publish an infographic PNG and caption to X using OAuth 2.0 + API v2."
    )
    parser.add_argument(
        "--imagen",
        required=True,
        help="Path to the final PNG rendered by Playwright.",
    )
    parser.add_argument(
        "--texto",
        default=None,
        help="Tweet caption text (max 280 characters).",
    )
    parser.add_argument(
        "--desde-guion",
        action="store_true",
        help="Read caption_x automatically from output/ultimo_guion.json.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate image and text length without refreshing tokens or posting to X.",
    )
    args = parser.parse_args()

    texto = args.texto
    if not texto and args.desde_guion:
        texto = _cargar_caption_desde_guion(BASE_DIR / "output" / "ultimo_guion.json")

    if not texto:
        parser.error("Provide --texto '...' or pass --desde-guion.")

    resultado = publicar_en_x(
        ruta_imagen=args.imagen,
        texto=texto,
        dry_run=args.dry_run,
    )

    if resultado["status"] == "dry_run":
        print(
            f"✅ [DRY_RUN] Validation passed ({resultado['longitud']}/280 chars). "
            f"Image ready: {resultado['imagen']}"
        )
    else:
        print(f"🚀 Published on X: {resultado['url']} (ID: {resultado['tweet_id']})")


if __name__ == "__main__":
    main()
