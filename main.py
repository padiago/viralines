import argparse
import os
from pathlib import Path

from crewai import Crew, Process
from dotenv import load_dotenv

from agents import ViralAgents
from tasks import ViralTasks

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def run(tema: str = "aleatorio", formato: str = "portrait"):
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        raise SystemExit(
            "❌ Falta GEMINI_API_KEY (o GOOGLE_API_KEY) en .env. "
            "Consigue una en Google AI Studio (https://aistudio.google.com/) y añádela a .env."
        )

    os.environ["INFOGRAPHIC_FORMAT"] = formato
    (BASE_DIR / "output").mkdir(parents=True, exist_ok=True)

    agents = ViralAgents()
    tasks = ViralTasks()

    guionista = agents.guionista_cursed_agent()
    director = agents.director_creativo_agent()
    maquetador = agents.maquetador_editorial_agent()
    notificador = agents.notificador_telegram_agent()

    tarea_guion = tasks.task_crear_guion_cursed(guionista)
    tarea_ilustracion = tasks.task_generar_ilustracion_limpia(director, tarea_guion)
    tarea_render = tasks.task_renderizar_infografia_final(
        maquetador, [tarea_guion, tarea_ilustracion]
    )
    tarea_telegram = tasks.task_enviar_borrador_telegram(
        notificador, [tarea_guion, tarea_render]
    )

    equipo = Crew(
        agents=[guionista, director, maquetador, notificador],
        tasks=[tarea_guion, tarea_ilustracion, tarea_render, tarea_telegram],
        verbose=True,
        process=Process.sequential,
    )

    print(
        f"🧪 Generando infografía cursed | Tema: {tema} | Formato: {formato} | Revisión: Telegram"
    )
    resultado = equipo.kickoff(inputs={"tema": tema})

    print("\n########################")
    print("## BORRADOR GENERADO  ##")
    print("########################\n")
    print(resultado)
    print(
        "\n👉 Cuando apruebes el borrador en Telegram, publícalo en X manualmente con:\n"
        "   .\\venv\\Scripts\\python.exe publish_x.py --imagen <ruta_png_final> --desde-guion\n"
    )
    return resultado


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generador CrewAI de infografías cursed con Gemini, Nano Banana, Playwright y Telegram."
    )
    parser.add_argument(
        "--tema",
        default="aleatorio",
        help="Tema irónico para la infografía (por defecto: aleatorio)",
    )
    parser.add_argument(
        "--formato",
        choices=["portrait", "square"],
        default=os.getenv("INFOGRAPHIC_FORMAT", "portrait"),
        help="Dimensiones del PNG final: portrait (1080x1350) o square (1080x1080)",
    )
    args = parser.parse_args()
    run(tema=args.tema, formato=args.formato)
