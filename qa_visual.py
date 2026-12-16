"""Automated multimodal visual QA auditing with Google Gemini."""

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

_QA_PROMPT_TEMPLATE = """You are a demanding art director and senior comedy editor auditing a cursed editorial infographic before it is automatically published to X (Twitter).

Proposed X caption:
\"\"\"{caption_x}\"\"\"

Inspect the attached PNG image closely and strictly evaluate these 3 criteria:
1. Typography & Layout: Any of our 3 editorial templates is valid — a 2x2 numbered steps grid (`steps_grid`), a 2x2 quadrant matrix with X/Y axis labels (`matrix_2x2`), or a 4-stage vertical decision flowchart with arrows and a side illustration (`flowchart`). Check that NO text (title, subtitle, axis labels, connector tags, or diagram blocks) is clipped, overflowing, overlapping the illustration, cramped, or illegible.
2. Central Illustration Quality: Does the central AI illustration have severe visual artifacts, fake grey-and-white checkerboard/grid backgrounds, unintentional grotesque distortions, or garbled/unwanted text, letters, or numbers embedded inside the artwork?
3. Comedy, Language & Caption Fit: Is all copy in natural, sharp, dry-humor English? Does the joke/diagram make instant sense (including axis logic if it's a 2x2 matrix, or progression logic if it's a flowchart) and pair well with the caption? Also verify the caption is punchy (<= 240 characters) and contains NO hashtags (#).

Decision rules:
- Return aprobado=true ONLY if all 3 criteria pass cleanly and the post is ready to publish as-is.
- Return aprobado=false for any clear defect in any criterion, explaining in 'motivo' (in English) exactly what failed and how to fix it on the next attempt.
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
        or "gemini-4-hydrogen"
    ).strip()
    if "/" in model:
        model = model.split("/", 1)[1]
    return model


def auditar_infografia(
    ruta_imagen: str | Path,
    caption_x: str,
) -> ResultadoQA:
    """Evaluates with multimodal Gemini whether the rendered PNG infographic is ready for X."""
    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "Missing GEMINI_API_KEY (or GOOGLE_API_KEY) for visual QA auditing."
        )

    img_path = _resolve_image_path(ruta_imagen)
    if not img_path.is_file():
        return ResultadoQA(
            aprobado=False,
            motivo=f"Rendered PNG file not found for QA audit: {ruta_imagen}",
        )

    raw_bytes = img_path.read_bytes()
    mime_type = _detect_mime_type(raw_bytes)
    model_name = _get_qa_model()
    prompt = _QA_PROMPT_TEMPLATE.format(caption_x=caption_x.strip())

    logger.info("Running visual QA with %s on %s", model_name, img_path.as_posix())

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=[
            types.Part.from_bytes(data=raw_bytes, mime_type=mime_type),
            prompt,
        ],
        config=types.GenerateContentConfig(
            temperature=0.0,  # Hardcoded deterministic QA; never inherits GEMINI_TEMPERATURE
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
            motivo="Gemini visual QA returned an empty response; rejecting as a precaution.",
        )

    data = json.loads(raw_text)
    return ResultadoQA.model_validate(data)
