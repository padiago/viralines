import json
import os
from datetime import datetime
from pathlib import Path

import requests
from crewai.tools import tool
from dotenv import load_dotenv
from google import genai
from google.genai import types

from renderer import renderizar_infografia

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"

load_dotenv(BASE_DIR / ".env")

_NO_TEXT_GUARDRAIL = (
    " Strictly NO text, NO letters, NO numbers, NO labels, NO typography, "
    "NO captions, NO watermarks anywhere in the image. Pure clean editorial vector "
    "illustration on a plain solid neutral light background."
)

_MIME_TO_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}


def _get_gemini_api_key() -> str | None:
    return (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip() or None


def _resolve_image_path(ruta_imagen: str | Path) -> Path:
    cleaned = str(ruta_imagen).strip().strip('"').strip("'")
    candidate = Path(cleaned)
    if candidate.is_file():
        return candidate
    rel_candidate = BASE_DIR / cleaned
    if rel_candidate.is_file():
        return rel_candidate
    return candidate


@tool("Generador de Imagenes Nano Banana")
def generar_imagen_nano_banana(prompt: str) -> str:
    """Genera únicamente la ilustración central limpia (sin texto) usando Nano Banana (Google Gemini Image) y la guarda localmente."""
    api_key = _get_gemini_api_key()
    if not api_key:
        return "Error: Falta GEMINI_API_KEY o GOOGLE_API_KEY en el archivo .env."

    model_name = (os.getenv("GEMINI_IMAGE_MODEL") or "gemini-3.1-flash-image").strip()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    clean_prompt = prompt.strip()
    if "no text" not in clean_prompt.lower():
        clean_prompt = f"{clean_prompt}.{_NO_TEXT_GUARDRAIL}"

    print(f"🎨 Generando ilustración limpia con Nano Banana ({model_name}): {clean_prompt[:75]}...")

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=[clean_prompt],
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

        for part in parts:
            inline_data = getattr(part, "inline_data", None)
            if inline_data is None:
                continue

            raw_bytes = getattr(inline_data, "data", None)
            if raw_bytes:
                mime_type = getattr(inline_data, "mime_type", "image/png") or "image/png"
                ext = _MIME_TO_EXT.get(mime_type.lower(), ".png")
                filepath = OUTPUT_DIR / f"ilustracion_limpia_{timestamp}{ext}"
                filepath.write_bytes(raw_bytes)
                rel_path = filepath.relative_to(BASE_DIR).as_posix()
                return (
                    f"Ilustración limpia generada exitosamente con Nano Banana y guardada en: {rel_path}"
                )

        return "Error: La respuesta de Nano Banana no contenía ninguna imagen."

    except Exception as exc:
        return f"Error al generar ilustración con Nano Banana ({model_name}): {exc}"


@tool("Renderizador de Infografia Editorial")
def renderizar_infografia_html(
    titulo: str,
    subtitulo: str,
    etiquetas: list[str],
    ruta_imagen_limpia: str,
) -> str:
    """Maqueta título, subtítulo, etiquetas y la ilustración limpia en HTML+CSS y renderiza el PNG final con Playwright."""
    parsed_labels: list[str]
    if isinstance(etiquetas, str):
        try:
            loaded = json.loads(etiquetas)
            parsed_labels = loaded if isinstance(loaded, list) else [etiquetas]
        except json.JSONDecodeError:
            parsed_labels = [line.strip("-• ") for line in etiquetas.splitlines() if line.strip()]
    else:
        parsed_labels = [str(item).strip() for item in etiquetas if str(item).strip()]

    if not (3 <= len(parsed_labels) <= 4):
        return (
            f"Error: Se requieren entre 3 y 4 etiquetas para la infografía (recibidas: {len(parsed_labels)})."
        )

    formato = (os.getenv("INFOGRAPHIC_FORMAT") or "portrait").strip().lower()
    if formato not in ("portrait", "square"):
        formato = "portrait"

    try:
        final_path = renderizar_infografia(
            titulo=titulo,
            subtitulo=subtitulo,
            etiquetas=parsed_labels,
            ruta_imagen_limpia=ruta_imagen_limpia,
            formato=formato,
        )
        rel_path = final_path.relative_to(BASE_DIR).as_posix()
        return f"Infografía final renderizada con Playwright y guardada en: {rel_path}"
    except Exception as exc:
        return f"Error al renderizar la infografía con Playwright: {exc}"


def enviar_foto_telegram(ruta_imagen: str | Path, texto_caption: str) -> str:
    """Envía una foto local con texto informativo a Telegram si hay credenciales configuradas."""
    token = (os.getenv("TELEGRAM_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()

    if not token or not chat_id:
        return "Telegram no configurado; notificación con foto omitida."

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
            return "Notificación con foto enviada a Telegram con éxito."
        return f"Error Telegram ({resp.status_code}): {resp.text}"

    except Exception as exc:
        return f"Error enviando foto a Telegram: {exc}"


def enviar_texto_telegram(mensaje: str) -> str:
    """Envía un mensaje de texto simple a Telegram (p. ej. alertas de fallo de QA)."""
    token = (os.getenv("TELEGRAM_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()

    if not token or not chat_id:
        return "Telegram no configurado; alerta de texto omitida."

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": mensaje.strip()[:4000]}

    try:
        resp = requests.post(url, data=payload, timeout=30)
        if resp.status_code == 200:
            return "Alerta de texto enviada a Telegram con éxito."
        return f"Error Telegram ({resp.status_code}): {resp.text}"
    except Exception as exc:
        return f"Error enviando texto a Telegram: {exc}"


@tool("Notificador de Telegram")
def enviar_telegram(ruta_imagen: str, texto_caption: str) -> str:
    """Herramienta CrewAI para enviar una imagen PNG local y un texto a Telegram."""
    return enviar_foto_telegram(ruta_imagen, texto_caption)
