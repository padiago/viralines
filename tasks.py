from pathlib import Path

import yaml
from crewai import Task

from models import InfografiaCursed

BASE_DIR = Path(__file__).resolve().parent


class ViralTasks:
    def __init__(self):
        tasks_path = BASE_DIR / "config" / "tasks.yaml"
        with open(tasks_path, "r", encoding="utf-8") as file:
            self.config = yaml.safe_load(file)

    def task_crear_guion_cursed(self, agent) -> Task:
        return Task(
            description=self.config["crear_guion_cursed"]["description"],
            expected_output=self.config["crear_guion_cursed"]["expected_output"],
            agent=agent,
            output_pydantic=InfografiaCursed,
            output_file=str(BASE_DIR / "output" / "ultimo_guion.json"),
        )

    def task_generar_ilustracion_limpia(self, agent, context_task) -> Task:
        return Task(
            description=self.config["generar_ilustracion_limpia"]["description"],
            expected_output=self.config["generar_ilustracion_limpia"]["expected_output"],
            agent=agent,
            context=[context_task],
        )

    def task_renderizar_infografia_final(self, agent, context_tasks) -> Task:
        return Task(
            description=self.config["renderizar_infografia_final"]["description"],
            expected_output=self.config["renderizar_infografia_final"]["expected_output"],
            agent=agent,
            context=context_tasks,
        )

    def task_enviar_borrador_telegram(self, agent, context_tasks) -> Task:
        return Task(
            description=self.config["enviar_borrador_telegram"]["description"],
            expected_output=self.config["enviar_borrador_telegram"]["expected_output"],
            agent=agent,
            context=context_tasks,
            output_file=str(BASE_DIR / "output" / "ultimo_reporte.txt"),
        )
