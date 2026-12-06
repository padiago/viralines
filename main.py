import argparse
import os
from pathlib import Path

from crewai import Crew, Process
from dotenv import load_dotenv

from agents import ViralAgents
from tasks import ViralTasks

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def run(tema: str = "aleatorio", dry_run: bool = False):
    if dry_run:
        os.environ["DRY_RUN"] = "true"

    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        raise SystemExit(
            "❌ Falta GEMINI_API_KEY (o GOOGLE_API_KEY) en .env. "
            "Consigue una en Google AI Studio (https://aistudio.google.com/) y añádela a .env."
        )

    (BASE_DIR / "output").mkdir(parents=True, exist_ok=True)

    agents = ViralAgents()
    tasks = ViralTasks()

    matematico = agents.matematico_agent()
    director = agents.director_creativo_agent()
    redactor = agents.redactor_social_agent()
    publicador = agents.publicador_twitter_agent()

    tarea_logica = tasks.task_inventar_problema(matematico)
    tarea_imagen = tasks.task_crear_imagen_viral(director, tarea_logica)
    tarea_tuit = tasks.task_redactar_tuit(redactor, [tarea_logica, tarea_imagen])
    tarea_publicar = tasks.task_publicar_tuit(
        publicador, [tarea_logica, tarea_imagen, tarea_tuit]
    )

    equipo = Crew(
        agents=[matematico, director, redactor, publicador],
        tasks=[tarea_logica, tarea_imagen, tarea_tuit, tarea_publicar],
        verbose=True,
        process=Process.sequential,
    )

    modo = "DRY_RUN (simulación)" if os.getenv("DRY_RUN", "false").lower() in ("1", "true", "yes", "si", "sí") else "PRODUCCIÓN (X/Twitter)"
    print(f"🤖 Iniciando máquina de virales | Tema: {tema} | Modo: {modo}")
    resultado = equipo.kickoff(inputs={"tema": tema})

    print("\n########################")
    print("## PROCESO TERMINADO ##")
    print("########################\n")
    print(resultado)
    return resultado


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Máquina autónoma de acertijos virales para X (Twitter)")
    parser.add_argument("--tema", default="aleatorio", help="Tema del acertijo (por defecto: aleatorio)")
    parser.add_argument("--dry-run", action="store_true", help="Ejecuta todo sin publicar en X (Twitter)")
    args = parser.parse_args()
    run(tema=args.tema, dry_run=args.dry_run)
