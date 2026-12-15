"""Auditoría visual multimodal automática con Google Gemini (QA Loop)."""

import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from models import ResultadoQA

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger(__name__)

_QA_PROMPT_TEMPLATE = """Eres un director de arte y editor jefe extremadamente exigente auditando una infografía cursed antes de publicarla automáticamente en X (Twitter).

Caption propuesto para X:
\"\"\"{caption_x}\"\"\"

Inspecciona con lupa la imagen adjunta y evalúa estrictamente estos 3 criterios:
1. Maquetación y tipografía: ¿Algún texto (título, subtítulo o etiquetas) aparece cortado, desbordado, solapado, apretado o ilegible?
2. Calidad de la ilustración central: ¿Tiene artefactos visuales graves, deformidades grotescas no intencionales o texto/letras/números rotos o incrustados dentro de la ilustración generada por IA?
3. Sentido y humor: ¿El concepto/chiste tiene sentido, se entiende en segundos y encaja bien con el caption propuesto?

Reglas de decisión:
- Devuelve aprobado=true SOLO si cumple correctamente los 3 criterios y está lista para publicar sin vergüenza.
- Devuelve aprobado=false ante cualquier fallo claro en alguno de los 3 criterios, explicando en 'motivo' exactamente qué falló y cómo corregirlo en el siguiente intento.
"""


def _resolve_image_path(ruta_imagen: str | Path) -> Path:
    cleaned = str(ruta_imagen).strip().strip('"').strip("'")
    candidate = Path(cleaned)
    if candidate.is_file():
        return candidate
    rel_candidate = BASE_DIR / cleaned
    if rel_candidate.is_file():
        return rel_candidate
    return candidate


def _detect_mime_type(raw_bytes: bytes) -> str:
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw_bytes.startswith(b"RIFF") and raw_bytes[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"


def _get_qa_model() -> str:
    model = (
        os.getenv("GEMINI_QA_MODEL")
        or os.getenv("GEMINI_MODEL")
        or "gemini-3.8-flash"
    ).strip()
    if "/" in model:
        model = model.split("/", 1)[1]
    return model


def auditar_infografia(
    ruta_imagen: str | Path,
    caption_x: str,
) -> ResultadoQA:
    """Evalúa con Gemini multimodal si la infografía PNG final es apta para publicar en X."""
    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "Falta GEMINI_API_KEY (o GOOGLE_API_KEY) para ejecutar la auditoría visual."
        )

    img_path = _resolve_image_path(ruta_imagen)
    if not img_path.is_file():
        return ResultadoQA(
            aprobado=False,
            motivo=f"No se encontró el archivo PNG final para auditar: {ruta_imagen}",
        )

    raw_bytes = img_path.read_bytes()
    mime_type = _detect_mime_type(raw_bytes)
    model_name = _get_qa_model()
    prompt = _QA_PROMPT_TEMPLATE.format(caption_x=caption_x.strip())

    logger.info("Ejecutando QA visual con %s sobre %s", model_name, img_path.as_posix())

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=[
            types.Part.from_bytes(data=raw_bytes, mime_type=mime_type),
            prompt,
        ],
        config=types.GenerateContentConfig(
            temperature=0.1,
            response_mime_type="application/json",
            response_schema=ResultadoQA,
        ),
    )

    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, ResultadoQA):
        return parsed

    raw_text = (getattr(response, "text", None) or "").strip()
    if not raw_text:
        return ResultadoQA(
            aprobado=False,
            motivo="Gemini QA devolvió una respuesta vacía; se rechaza por seguridad.",
        )

    data = json.loads(raw_text)
    return ResultadoQA.model_validate(data)
