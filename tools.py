import os
from datetime import datetime
from io import BytesIO
from pathlib import Path

import requests
import tweepy
from crewai.tools import tool
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"

load_dotenv(BASE_DIR / ".env")


def _get_gemini_api_key() -> str | None:
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")


def _resolve_image_path(ruta_imagen: str) -> Path:
    cleaned = ruta_imagen.strip().strip('"').strip("'")
    candidate = Path(cleaned)
    if candidate.is_file():
        return candidate
    rel_candidate = BASE_DIR / cleaned
    if rel_candidate.is_file():
        return rel_candidate
    return candidate


@tool("Generador de Imagenes Nano Banana")
def generar_imagen_nano_banana(prompt: str) -> str:
    """Genera una imagen a partir de un prompt en inglés usando Nano Banana (Google Gemini Image) y la guarda como PNG local."""
    api_key = _get_gemini_api_key()
    if not api_key:
        return "Error: Falta GEMINI_API_KEY o GOOGLE_API_KEY en el archivo .env."

    model_name = os.getenv("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image").strip()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"🎨 Generando imagen con Nano Banana ({model_name}): {prompt[:70]}...")

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=[prompt],
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
            ),
        )

        parts = getattr(response, "parts", None)
        if not parts and getattr(response, "candidates", None):
            parts = response.candidates[0].content.parts

        if not parts:
            return "Error: Nano Banana no devolvió contenido en la respuesta."

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"viral_puzzle_{timestamp}.png"
        filepath = OUTPUT_DIR / filename

        for part in parts:
            inline_data = getattr(part, "inline_data", None)
            if inline_data is None:
                continue

            if hasattr(part, "as_image"):
                img = part.as_image()
                img.save(str(filepath))
                rel_path = filepath.relative_to(BASE_DIR).as_posix()
                return f"Imagen generada exitosamente con Nano Banana y guardada en: {rel_path}"

            raw_bytes = getattr(inline_data, "data", None)
            if raw_bytes:
                pil_img = Image.open(BytesIO(raw_bytes))
                pil_img.save(filepath, format="PNG")
                rel_path = filepath.relative_to(BASE_DIR).as_posix()
                return f"Imagen generada exitosamente con Nano Banana y guardada en: {rel_path}"

        return "Error: La respuesta de Nano Banana no contenía ninguna imagen."

    except Exception as exc:
        return f"Error al generar imagen con Nano Banana ({model_name}): {exc}"


@tool("Publicar en X (Twitter)")
def publicar_en_twitter(texto_tuit: str, ruta_imagen: str) -> str:
    """Publica un tuit con una imagen PNG adjunta en X (Twitter). Valida la longitud (<=280 caracteres) y soporta modo DRY_RUN."""
    texto = texto_tuit.strip()
    if not texto:
        return "Error: El texto del tuit está vacío."
    if len(texto) > 280:
        return (
            f"Error: El tuit tiene {len(texto)} caracteres y supera el límite de 280. "
            "Acórtalo a 260 caracteres o menos y vuelve a intentarlo."
        )

    img_path = _resolve_image_path(ruta_imagen)
    if not img_path.is_file():
        return f"Error: No se encontró el archivo de imagen en '{ruta_imagen}'."

    dry_run = os.getenv("DRY_RUN", "false").strip().lower() in ("1", "true", "yes", "si", "sí")
    if dry_run:
        return (
            f"[DRY_RUN] Publicación simulada correctamente (no enviada a X). "
            f"Longitud: {len(texto)}/280 caracteres. Imagen verificada: {img_path.as_posix()}."
        )

    api_key = os.getenv("X_API_KEY") or os.getenv("TWITTER_API_KEY")
    api_secret = os.getenv("X_API_SECRET") or os.getenv("TWITTER_API_SECRET")
    access_token = os.getenv("X_ACCESS_TOKEN") or os.getenv("TWITTER_ACCESS_TOKEN")
    access_token_secret = os.getenv("X_ACCESS_TOKEN_SECRET") or os.getenv("TWITTER_ACCESS_TOKEN_SECRET")

    if not all([api_key, api_secret, access_token, access_token_secret]):
        return (
            "Error: Faltan credenciales de X/Twitter en .env "
            "(X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_TOKEN_SECRET)."
        )

    try:
        auth = tweepy.OAuth1UserHandler(
            api_key,
            api_secret,
            access_token,
            access_token_secret,
        )
        api_v1 = tweepy.API(auth)

        client_v2 = tweepy.Client(
            consumer_key=api_key,
            consumer_secret=api_secret,
            access_token=access_token,
            access_token_secret=access_token_secret,
        )

        media = api_v1.media_upload(filename=str(img_path))
        response = client_v2.create_tweet(text=texto, media_ids=[media.media_id])
        tweet_id = response.data["id"]
        tweet_url = f"https://x.com/i/web/status/{tweet_id}"
        return f"Tuit publicado con éxito en X. ID: {tweet_id} | URL: {tweet_url}"

    except Exception as exc:
        return f"Error al publicar en X (Twitter): {exc}"


@tool("Notificador de Telegram")
def enviar_telegram(ruta_imagen: str, texto_caption: str) -> str:
    """Envía opcionalmente una foto local y un resumen a Telegram si TELEGRAM_TOKEN y TELEGRAM_CHAT_ID están configurados."""
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    if not token or not chat_id:
        return "Telegram no configurado en .env; notificación opcional omitida."

    img_path = _resolve_image_path(ruta_imagen)
    if not img_path.is_file():
        return f"Error: No se encontró la imagen '{ruta_imagen}' para enviar a Telegram."

    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    caption = texto_caption.strip()[:1020]

    try:
        with open(img_path, "rb") as foto:
            payload = {"chat_id": chat_id, "caption": caption}
            files = {"photo": foto}
            resp = requests.post(url, data=payload, files=files, timeout=30)

        if resp.status_code == 200:
            return "Notificación enviada a Telegram con éxito."
        return f"Error Telegram ({resp.status_code}): {resp.text}"

    except Exception as exc:
        return f"Error enviando a Telegram: {exc}"
