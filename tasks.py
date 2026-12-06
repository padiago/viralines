from pathlib import Path

import yaml
from crewai import Task

BASE_DIR = Path(__file__).resolve().parent


class ViralTasks:
    def __init__(self):
        tasks_path = BASE_DIR / "config" / "tasks.yaml"
        with open(tasks_path, "r", encoding="utf-8") as file:
            self.config = yaml.safe_load(file)

    def task_inventar_problema(self, agent) -> Task:
        return Task(
            description=self.config["inventar_problema"]["description"],
            expected_output=self.config["inventar_problema"]["expected_output"],
            agent=agent,
        )

    def task_crear_imagen_viral(self, agent, context_task) -> Task:
        return Task(
            description=self.config["crear_imagen_viral"]["description"],
            expected_output=self.config["crear_imagen_viral"]["expected_output"],
            agent=agent,
            context=[context_task],
        )

    def task_redactar_tuit(self, agent, context_tasks) -> Task:
        return Task(
            description=self.config["redactar_tuit"]["description"],
            expected_output=self.config["redactar_tuit"]["expected_output"],
            agent=agent,
            context=context_tasks,
            output_file=str(BASE_DIR / "output" / "ultimo_tuit.txt"),
        )

    def task_publicar_tuit(self, agent, context_tasks) -> Task:
        return Task(
            description=self.config["publicar_tuit"]["description"],
            expected_output=self.config["publicar_tuit"]["expected_output"],
            agent=agent,
            context=context_tasks,
            output_file=str(BASE_DIR / "output" / "ultimo_reporte.txt"),
        )
