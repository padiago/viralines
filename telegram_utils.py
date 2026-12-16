"""Lightweight Telegram notification helpers shared across daily and weekly scripts."""

import os
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _resolve_image_path(ruta_imagen: str | Path) -> Path:
    cleaned = str(ruta_imagen).strip().strip('"').strip("'")
    candidate = Path(cleaned)
    if candidate.is_file():
        return candidate
    rel_candidate = BASE_DIR / cleaned
    if rel_candidate.is_file():
        return rel_candidate
    return candidate


def enviar_foto_telegram(ruta_imagen: str | Path, texto_caption: str) -> str:
    """Sends a local image with an informative caption to Telegram if configured."""
    token = (os.getenv("TELEGRAM_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()

    if not token or not chat_id:
        return "Telegram not configured; photo notification skipped."

    img_path = _resolve_image_path(ruta_imagen)
    if not img_path.is_file():
        return f"Error: Image '{ruta_imagen}' not found for Telegram notification."

    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    caption = texto_caption.strip()[:1020]

    try:
        with open(img_path, "rb") as foto:
            payload = {"chat_id": chat_id, "caption": caption}
            files = {"photo": foto}
            resp = requests.post(url, data=payload, files=files, timeout=30)

        if resp.status_code == 200:
            return "Telegram photo notification sent successfully."
        return f"Telegram error ({resp.status_code}): {resp.text}"

    except Exception as exc:
        return f"Error sending Telegram photo: {exc}"


def enviar_texto_telegram(mensaje: str) -> str:
    """Sends a plain text message to Telegram (alerts or confirmations)."""
    token = (os.getenv("TELEGRAM_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()

    if not token or not chat_id:
        return "Telegram not configured; text alert skipped."

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": mensaje.strip()[:4000]}

    try:
        resp = requests.post(url, data=payload, timeout=30)
        if resp.status_code == 200:
            return "Telegram text message sent successfully."
        return f"Telegram error ({resp.status_code}): {resp.text}"
    except Exception as exc:
        return f"Error sending Telegram text message: {exc}"
