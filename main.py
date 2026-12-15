import argparse
import logging
import os
import re
import sys
from pathlib import Path

from crewai import Crew, Process
from dotenv import load_dotenv

from agents import ViralAgents
from models import InfografiaCursed, ResultadoQA
from publish_x import publicar_en_x
from qa_visual import auditar_infografia
from renderer import get_last_rendered_png, reset_last_rendered_png
from tasks import ViralTasks
from tools import enviar_foto_telegram, enviar_texto_telegram

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
load_dotenv(BASE_DIR / ".env")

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

    raise RuntimeError("No se pudo obtener el guion estructurado InfografiaCursed.")


def _extract_rendered_png(tarea_render) -> Path | None:
    png_path = get_last_rendered_png()
    if png_path and png_path.is_file():
        return png_path

    raw_text = (getattr(getattr(tarea_render, "output", None), "raw", None) or "").strip()
    matches = re.findall(r"[\w./\\-]+infografia_cursed_[\w-]+\.png", raw_text)
    for match in reversed(matches):
        candidate = Path(match)
        if candidate.is_file():
            return candidate
        rel_candidate = BASE_DIR / match
        if rel_candidate.is_file():
            return rel_candidate
    return None


def _ejecutar_intento_crew(
    tema: str,
    feedback_qa: str,
) -> tuple[InfografiaCursed, Path]:
    reset_last_rendered_png()

    agents = ViralAgents()
    tasks = ViralTasks()

    guionista = agents.guionista_cursed_agent()
    director = agents.director_creativo_agent()
    maquetador = agents.maquetador_editorial_agent()

    tarea_guion = tasks.task_crear_guion_cursed(guionista)
    tarea_ilustracion = tasks.task_generar_ilustracion_limpia(director, tarea_guion)
    tarea_render = tasks.task_renderizar_infografia_final(
        maquetador, [tarea_guion, tarea_ilustracion]
    )

    equipo = Crew(
        agents=[guionista, director, maquetador],
        tasks=[tarea_guion, tarea_ilustracion, tarea_render],
        verbose=True,
        process=Process.sequential,
    )

    equipo.kickoff(inputs={"tema": tema, "feedback_qa": feedback_qa})

    guion = _extract_guion(tarea_guion)
    ruta_png_final = _extract_rendered_png(tarea_render)
    if ruta_png_final is None or not ruta_png_final.is_file():
        raise FileNotFoundError(
            "El maquetador no generó ningún archivo PNG final renderizado con Playwright."
        )

    return guion, ruta_png_final


def run(
    tema: str = "aleatorio",
    formato: str = "portrait",
    dry_run: bool = False,
    max_intentos: int = 3,
) -> dict[str, str]:
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        raise SystemExit(
            "❌ Falta GEMINI_API_KEY (o GOOGLE_API_KEY) en el entorno/.env."
        )

    dry_run_activo = _is_dry_run(dry_run)
    os.environ["INFOGRAPHIC_FORMAT"] = formato or "portrait"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    modo = "DRY_RUN (sin publicar en X)" if dry_run_activo else "PRODUCCIÓN AUTÓNOMA (X + Telegram)"
    logger.info(
        "Iniciando pipeline autónomo | Tema: %s | Formato: %s | Modo: %s | Max QA: %d",
        tema,
        os.environ["INFOGRAPHIC_FORMAT"],
        modo,
        max_intentos,
    )

    feedback_qa = "Ninguno (primer intento)."
    ultimo_motivo = "No se completó ningún intento."
    guion_aprobado: InfografiaCursed | None = None
    png_aprobado: Path | None = None
    qa_final: ResultadoQA | None = None

    for intento in range(1, max_intentos + 1):
        logger.info("=== Intento %d/%d ===", intento, max_intentos)
        try:
            guion, ruta_png = _ejecutar_intento_crew(
                tema=tema,
                feedback_qa=feedback_qa,
            )
            qa_result = auditar_infografia(ruta_png, guion.caption_x)
            logger.info(
                "Resultado QA intento %d/%d -> aprobado=%s | motivo=%s",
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
                f"El intento {intento} fue rechazado por auditoría visual QA. "
                f"Motivo: {ultimo_motivo}. Corrige este problema en el nuevo guion "
                f"y asegúrate de que los textos sean cortos y la ilustración esté libre de errores."
            )
        except Exception as exc:
            ultimo_motivo = f"Error técnico en el intento {intento}: {exc}"
            logger.exception("Fallo en el intento %d/%d: %s", intento, max_intentos, exc)
            feedback_qa = (
                f"El intento {intento} falló técnicamente ({exc}). "
                "Genera un concepto limpio y asegúrate de completar todas las herramientas."
            )

    if guion_aprobado is None or png_aprobado is None or qa_final is None:
        alerta = (
            f"⚠️ Infografía cancelada tras {max_intentos} intentos fallidos de QA visual "
            f"(NO se publicó en X).\nÚltimo motivo: {ultimo_motivo}"
        )
        logger.error(alerta)
        estado_tg = enviar_texto_telegram(alerta)
        logger.info("Telegram (alerta de fallo): %s", estado_tg)
        return {
            "status": "failed_qa",
            "motivo": ultimo_motivo,
            "telegram": estado_tg,
        }

    # QA aprobado -> publicar en X (o simular en DRY_RUN) y enviar aviso informativo a Telegram
    pub_result = publicar_en_x(
        ruta_imagen=png_aprobado,
        texto=guion_aprobado.caption_x,
        dry_run=dry_run_activo,
    )

    if pub_result["status"] == "published":
        tweet_url = pub_result["url"]
        mensaje_telegram = f"Publicado en X: {tweet_url}"
        logger.info("Publicado en X con éxito: %s", tweet_url)
    else:
        mensaje_telegram = (
            f"[DRY_RUN] Infografía aprobada por QA visual (NO publicada en X).\n"
            f"QA: {qa_final.motivo}\n"
            f"Caption: {guion_aprobado.caption_x}"
        )
        logger.info("Modo DRY_RUN completado. Imagen aprobada: %s", png_aprobado.as_posix())

    estado_tg = enviar_foto_telegram(png_aprobado, mensaje_telegram)
    logger.info("Telegram (notificación informativa): %s", estado_tg)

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
        description="Máquina autónoma de infografías cursed (CrewAI + Gemini + Nano Banana + Playwright + QA + X + Telegram)."
    )
    parser.add_argument(
        "--tema",
        default=(os.getenv("CURSED_TEMA") or "aleatorio").strip(),
        help="Tema irónico para la infografía (por defecto: aleatorio)",
    )
    parser.add_argument(
        "--formato",
        choices=["portrait", "square"],
        default=(os.getenv("INFOGRAPHIC_FORMAT") or "portrait").strip(),
        help="Dimensiones del PNG final: portrait (1080x1350) o square (1080x1080)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Ejecuta Crew + Playwright + QA sin publicar en X (también activable con DRY_RUN=true)",
    )
    parser.add_argument(
        "--max-intentos",
        type=int,
        default=3,
        help="Número máximo de intentos del bucle de QA visual (por defecto: 3)",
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
