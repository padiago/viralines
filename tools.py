import json
import os
from datetime import datetime
from pathlib import Path

from crewai.tools import tool
from dotenv import load_dotenv
from google import genai
from google.genai import types

from renderer import renderizar_infografia
from telegram_utils import enviar_foto_telegram, enviar_texto_telegram

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
LAST_ILLUSTRATION_FILE = OUTPUT_DIR / "ultima_ilustracion.json"

load_dotenv(BASE_DIR / ".env")

_NO_TEXT_GUARDRAIL = (
    " Strictly NO text, NO letters, NO numbers, NO labels, NO typography, "
    "NO captions, NO watermarks anywhere in the image. Pure clean editorial vector "
    "illustration, isolated on a pure solid white background (#FFFFFF), clean flat "
    "white backdrop, NO checkerboard, NO grid."
)

_WHITE_BG_GUARDRAIL = (
    " Isolated on a pure solid white background (#FFFFFF), clean flat white backdrop, "
    "NO checkerboard, NO grid."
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


@tool("Nano Banana Image Generator")
def generar_imagen_nano_banana(prompt: str) -> str:
    """Generates ONLY the clean central illustration (no text) using Nano Banana (Google Gemini Image) and saves it locally."""
    api_key = _get_gemini_api_key()
    if not api_key:
        return "Error: Missing GEMINI_API_KEY or GOOGLE_API_KEY in .env."

    model_name = (os.getenv("GEMINI_IMAGE_MODEL") or "gemini-nano-banana-3").strip()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    clean_prompt = prompt.strip()
    if "no text" not in clean_prompt.lower():
        clean_prompt = f"{clean_prompt}.{_NO_TEXT_GUARDRAIL}"
    elif "no checkerboard" not in clean_prompt.lower():
        clean_prompt = f"{clean_prompt}.{_WHITE_BG_GUARDRAIL}"

    print(f"🎨 Generating clean illustration with Nano Banana ({model_name}): {clean_prompt[:75]}...")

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
            return "Error: Nano Banana returned no content in the response."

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
                LAST_ILLUSTRATION_FILE.write_text(
                    json.dumps({"ruta_ilustracion": rel_path}, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                return (
                    f"Clean illustration generated successfully with Nano Banana and saved to: {rel_path}"
                )

        return "Error: Nano Banana response contained no image data."

    except Exception as exc:
        return f"Error generating illustration with Nano Banana ({model_name}): {exc}"


def reset_last_illustration() -> None:
    """Clears the pointer to the last generated Nano Banana illustration."""
    if LAST_ILLUSTRATION_FILE.exists():
        LAST_ILLUSTRATION_FILE.unlink()


def get_last_illustration() -> Path | None:
    """Returns the path of the last Nano Banana illustration if it exists on disk."""
    if not LAST_ILLUSTRATION_FILE.is_file():
        return None
    try:
        data = json.loads(LAST_ILLUSTRATION_FILE.read_text(encoding="utf-8"))
        raw_path = str(data.get("ruta_ilustracion", "")).strip()
        if not raw_path:
            return None
        candidate = _resolve_image_path(raw_path)
        return candidate if candidate.is_file() else None
    except Exception:
        return None


@tool("Editorial Infographic Renderer")
def renderizar_infografia_html(
    titulo: str,
    subtitulo: str,
    etiquetas: list[str],
    ruta_imagen_limpia: str,
    plantilla: str = "steps_grid",
    eje_x_izq: str = "",
    eje_x_der: str = "",
    eje_y_arriba: str = "",
    eje_y_abajo: str = "",
) -> str:
    """Lays out the title, subtitle, 4 blocks, layout template (steps_grid, matrix_2x2, flowchart), optional matrix axes, and clean illustration in HTML+CSS and renders the final PNG with Playwright."""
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
            f"Error: Infographic requires 4 blocks (received: {len(parsed_labels)})."
        )

    valid_templates = ("steps_grid", "matrix_2x2", "flowchart")
    selected_template = (plantilla or "steps_grid").strip()
    if selected_template not in valid_templates:
        selected_template = "steps_grid"

    # Fallback to output/ultimo_guion.json if matrix axes were omitted in tool call
    if selected_template == "matrix_2x2" and not all(
        [eje_x_izq.strip(), eje_x_der.strip(), eje_y_arriba.strip(), eje_y_abajo.strip()]
    ):
        guion_file = OUTPUT_DIR / "ultimo_guion.json"
        if guion_file.is_file():
            try:
                guion_data = json.loads(guion_file.read_text(encoding="utf-8"))
                eje_x_izq = eje_x_izq.strip() or str(guion_data.get("eje_x_izq") or "")
                eje_x_der = eje_x_der.strip() or str(guion_data.get("eje_x_der") or "")
                eje_y_arriba = eje_y_arriba.strip() or str(guion_data.get("eje_y_arriba") or "")
                eje_y_abajo = eje_y_abajo.strip() or str(guion_data.get("eje_y_abajo") or "")
            except Exception:
                pass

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
            plantilla=selected_template,
            eje_x_izq=eje_x_izq or None,
            eje_x_der=eje_x_der or None,
            eje_y_arriba=eje_y_arriba or None,
            eje_y_abajo=eje_y_abajo or None,
        )
        rel_path = final_path.relative_to(BASE_DIR).as_posix()
        return (
            f"Final infographic ({selected_template}) rendered with Playwright and saved to: {rel_path}"
        )
    except Exception as exc:
        return f"Error rendering infographic with Playwright: {exc}"


@tool("Telegram Notifier")
def enviar_telegram(ruta_imagen: str, texto_caption: str) -> str:
    """CrewAI tool wrapper to send a local PNG image and caption to Telegram."""
    return enviar_foto_telegram(ruta_imagen, texto_caption)
