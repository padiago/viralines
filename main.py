import argparse
import json
import logging
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

from crewai import Crew, Process
from dotenv import load_dotenv
from PIL import Image

from agents import ViralAgents
from models import InfografiaCursed, ResultadoQA
from publish_x import publicar_en_x
from qa_visual import auditar_infografia
from renderer import renderizar_infografia_html, reset_last_rendered_png
from tasks import ViralTasks
from tools import (
    enviar_foto_telegram,
    enviar_texto_telegram,
    get_last_illustration,
    reset_last_illustration,
)

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
HISTORY_FILE = BASE_DIR / "history.json"
IG_QUEUE_DIR = BASE_DIR / "ig_queue"
IG_QUEUE_FILE = IG_QUEUE_DIR / "queue.json"
MAX_HISTORY_CONTEXT = 50
load_dotenv(BASE_DIR / ".env", override=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("viralines")


def _is_dry_run(cli_dry_run: bool) -> bool:
    if cli_dry_run:
        return True
    return (os.getenv("DRY_RUN") or "false").strip().lower() in (
        "1",
        "true",
        "yes",
        "si",
        "sí",
    )


def _extract_guion(tarea_guion) -> InfografiaCursed:
    output = getattr(tarea_guion, "output", None)
    pydantic_obj = getattr(output, "pydantic", None)
    if isinstance(pydantic_obj, InfografiaCursed):
        return pydantic_obj

    guion_file = OUTPUT_DIR / "ultimo_guion.json"
    if guion_file.is_file():
        return InfografiaCursed.model_validate_json(
            guion_file.read_text(encoding="utf-8")
        )

    raw_text = (getattr(output, "raw", None) or "").strip()
    if raw_text:
        return InfografiaCursed.model_validate_json(raw_text)

    raise RuntimeError("Could not extract structured InfografiaCursed script.")


def _extract_illustration_path(tarea_ilustracion) -> Path:
    art_path = get_last_illustration()
    if art_path and art_path.is_file():
        return art_path

    raw_text = (getattr(getattr(tarea_ilustracion, "output", None), "raw", None) or "").strip()
    matches = re.findall(r"[\w./\\-]+ilustracion_limpia_[\w-]+\.(?:png|jpg|jpeg|webp)", raw_text)
    for match in reversed(matches):
        candidate = Path(match)
        if candidate.is_file():
            return candidate
        rel_candidate = BASE_DIR / match
        if rel_candidate.is_file():
            return rel_candidate

    raise FileNotFoundError(
        f"Art Director did not produce a valid Nano Banana illustration file. Raw output: {raw_text[:300]}"
    )


def _load_history(history_path: Path = HISTORY_FILE) -> list[dict[str, str]]:
    if not history_path.is_file():
        return []
    try:
        data = json.loads(history_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [entry for entry in data if isinstance(entry, dict)]
        logger.warning("%s does not contain a JSON list; ignoring.", history_path.name)
    except Exception as exc:
        logger.warning("Could not read %s (%s); starting with empty history.", history_path.name, exc)
    return []


def _format_historial_temas(
    history_path: Path = HISTORY_FILE,
    limit: int = MAX_HISTORY_CONTEXT,
) -> str:
    entries = _load_history(history_path)[-limit:]
    if not entries:
        return "None yet."

    lines = []
    for entry in entries:
        fecha = str(entry.get("date", "")).strip()
        titulo = str(entry.get("titulo", "")).strip()
        subtitulo = str(entry.get("subtitulo", "")).strip()
        prefix = f"[{fecha}] " if fecha else ""
        if titulo and subtitulo:
            lines.append(f"- {prefix}{titulo} — {subtitulo}")
        elif titulo:
            lines.append(f"- {prefix}{titulo}")
    return "\n".join(lines) if lines else "None yet."


def _append_history(
    guion: InfografiaCursed,
    history_path: Path = HISTORY_FILE,
) -> None:
    entries = _load_history(history_path)
    entries.append(
        {
            "date": date.today().isoformat(),
            "titulo": guion.titulo,
            "subtitulo": guion.subtitulo,
        }
    )
    history_path.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    logger.info("Logged published topic to %s (total entries: %d)", history_path.name, len(entries))


def _enqueue_for_instagram(
    png_path: Path,
    guion: InfografiaCursed,
    queue_dir: Path = IG_QUEUE_DIR,
) -> Path:
    """Converts the approved PNG to RGB JPG (quality=92) and appends its title to ig_queue/queue.json."""
    queue_dir.mkdir(parents=True, exist_ok=True)
    queue_file = queue_dir / "queue.json"

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    jpg_filename = f"{timestamp}_infografia.jpg"
    jpg_path = queue_dir / jpg_filename

    with Image.open(png_path) as img:
        rgb_img = img.convert("RGB")
        rgb_img.save(jpg_path, format="JPEG", quality=92, optimize=True)

    queue_entries: list = []
    if queue_file.is_file():
        try:
            loaded = json.loads(queue_file.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                queue_entries = loaded
        except Exception as exc:
            logger.warning("Could not parse %s (%s); resetting queue list.", queue_file.name, exc)

    queue_entries.append(
        {
            "file": jpg_filename,
            "date": date.today().isoformat(),
            "titulo": guion.titulo,
        }
    )
    queue_file.write_text(
        json.dumps(queue_entries, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    logger.info("Queued %s for weekly Instagram carousel (queue size: %d)", jpg_filename, len(queue_entries))
    return jpg_path


def _ejecutar_intento_crew(
    tema: str,
    feedback_qa: str,
    historial_temas: str,
) -> tuple[InfografiaCursed, Path]:
    reset_last_illustration()
    reset_last_rendered_png()

    agents = ViralAgents()
    tasks = ViralTasks()

    # Keep CrewAI strictly for creative steps: structured script + Nano Banana artwork
    guionista = agents.guionista_cursed_agent()
    director = agents.director_creativo_agent()

    tarea_guion = tasks.task_crear_guion_cursed(guionista)
    tarea_ilustracion = tasks.task_generar_ilustracion_limpia(director, tarea_guion)

    equipo = Crew(
        agents=[guionista, director],
        tasks=[tarea_guion, tarea_ilustracion],
        verbose=True,
        process=Process.sequential,
    )

    equipo.kickoff(
        inputs={
            "tema": tema,
            "feedback_qa": feedback_qa,
            "historial_temas": historial_temas,
        }
    )

    guion = _extract_guion(tarea_guion)
    ruta_ilustracion = _extract_illustration_path(tarea_ilustracion)

    formato = (os.getenv("INFOGRAPHIC_FORMAT") or "portrait").strip().lower()
    if formato not in ("portrait", "square"):
        formato = "portrait"

    logger.info(
        "Rendering infographic deterministically via Playwright (plantilla=%s, formato=%s, art=%s)",
        guion.plantilla,
        formato,
        ruta_ilustracion.as_posix(),
    )
    ruta_png_final = renderizar_infografia_html(
        titulo=guion.titulo,
        subtitulo=guion.subtitulo,
        etiquetas=guion.etiquetas,
        ruta_imagen_limpia=ruta_ilustracion,
        plantilla=guion.plantilla,
        eje_x_izq=guion.eje_x_izq,
        eje_x_der=guion.eje_x_der,
        eje_y_arriba=guion.eje_y_arriba,
        eje_y_abajo=guion.eje_y_abajo,
        formato=formato,
    )

    return guion, ruta_png_final


def run(
    tema: str = "random",
    formato: str = "portrait",
    dry_run: bool = False,
    max_intentos: int = 3,
) -> dict[str, str]:
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        raise SystemExit(
            "❌ Missing GEMINI_API_KEY (or GOOGLE_API_KEY) in environment/.env."
        )

    dry_run_activo = _is_dry_run(dry_run)
    os.environ["INFOGRAPHIC_FORMAT"] = formato or "portrait"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    modo = "DRY_RUN (no X publish)" if dry_run_activo else "AUTONOMOUS PRODUCTION (X + Telegram)"
    logger.info(
        "Starting autonomous pipeline | Topic: %s | Format: %s | Mode: %s | Max QA: %d",
        tema,
        os.environ["INFOGRAPHIC_FORMAT"],
        modo,
        max_intentos,
    )

    historial_temas = _format_historial_temas()
    feedback_qa = "None (first attempt)."
    ultimo_motivo = "No attempt completed."
    guion_aprobado: InfografiaCursed | None = None
    png_aprobado: Path | None = None
    qa_final: ResultadoQA | None = None

    for intento in range(1, max_intentos + 1):
        logger.info("=== Attempt %d/%d ===", intento, max_intentos)
        try:
            guion, ruta_png = _ejecutar_intento_crew(
                tema=tema,
                feedback_qa=feedback_qa,
                historial_temas=historial_temas,
            )
            qa_result = auditar_infografia(ruta_png, guion.caption_x)
            logger.info(
                "QA result attempt %d/%d -> approved=%s | reason=%s",
                intento,
                max_intentos,
                qa_result.aprobado,
                qa_result.motivo,
            )

            if qa_result.aprobado:
                guion_aprobado = guion
                png_aprobado = ruta_png
                qa_final = qa_result
                break

            ultimo_motivo = qa_result.motivo
            feedback_qa = (
                f"Attempt {intento} was rejected by visual QA. "
                f"Reason: {ultimo_motivo}. Strictly fix this issue in the new script, "
                "keep all copy concise in dry-humor English with no hashtags in caption_x, "
                "and ensure the central illustration is completely free of text or artifacts."
            )
        except Exception as exc:
            ultimo_motivo = f"Technical error on attempt {intento}: {exc}"
            logger.exception("Failure on attempt %d/%d: %s", intento, max_intentos, exc)
            feedback_qa = (
                f"Attempt {intento} failed technically ({exc}). "
                "Generate a clean English concept and make sure every tool runs cleanly."
            )

    if guion_aprobado is None or png_aprobado is None or qa_final is None:
        alerta = (
            f"⚠️ Infographic canceled after {max_intentos} failed visual QA attempts "
            f"(NOT published on X).\nLast reason: {ultimo_motivo}"
        )
        logger.error(alerta)
        estado_tg = enviar_texto_telegram(alerta)
        logger.info("Telegram (failure alert): %s", estado_tg)
        return {
            "status": "failed_qa",
            "motivo": ultimo_motivo,
            "telegram": estado_tg,
        }

    # QA approved -> publish to X (or simulate in DRY_RUN) and notify Telegram
    pub_result = publicar_en_x(
        ruta_imagen=png_aprobado,
        texto=guion_aprobado.caption_x,
        dry_run=dry_run_activo,
    )

    if not dry_run_activo and pub_result["status"] == "published":
        _append_history(guion_aprobado)
        _enqueue_for_instagram(png_aprobado, guion_aprobado)
        tweet_url = pub_result["url"]
        mensaje_telegram = f"Published on X: {tweet_url}"
        logger.info("Published on X successfully: %s", tweet_url)
    else:
        mensaje_telegram = (
            f"[DRY_RUN] Infographic approved by visual QA (NOT published on X).\n"
            f"QA: {qa_final.motivo}\n"
            f"Caption: {guion_aprobado.caption_x}"
        )
        logger.info("DRY_RUN complete. Approved image: %s", png_aprobado.as_posix())

    estado_tg = enviar_foto_telegram(png_aprobado, mensaje_telegram)
    logger.info("Telegram (status notification): %s", estado_tg)

    return {
        "status": pub_result["status"],
        "url": pub_result.get("url", ""),
        "tweet_id": pub_result.get("tweet_id", ""),
        "imagen": png_aprobado.as_posix(),
        "qa_motivo": qa_final.motivo,
        "telegram": estado_tg,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Autonomous cursed infographic generator (CrewAI + Gemini + Nano Banana + Playwright + QA + X + Telegram)."
    )
    parser.add_argument(
        "--tema",
        default=(os.getenv("CURSED_TEMA") or "random").strip(),
        help="Optional topic for the infographic (default: random)",
    )
    parser.add_argument(
        "--formato",
        choices=["portrait", "square"],
        default=(os.getenv("INFOGRAPHIC_FORMAT") or "portrait").strip(),
        help="Final PNG dimensions: portrait (1080x1350) or square (1080x1080)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run Crew + Playwright + QA without posting to X (also via DRY_RUN=true)",
    )
    parser.add_argument(
        "--max-intentos",
        type=int,
        default=3,
        help="Maximum visual QA loop attempts (default: 3)",
    )
    args = parser.parse_args()

    resultado = run(
        tema=args.tema,
        formato=args.formato,
        dry_run=args.dry_run,
        max_intentos=args.max_intentos,
    )
    if resultado["status"] == "failed_qa":
        sys.exit(1)
