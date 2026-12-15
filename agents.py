import os
from pathlib import Path

import yaml
from crewai import Agent, LLM

from tools import (
    generar_imagen_nano_banana,
    renderizar_infografia_html,
)

BASE_DIR = Path(__file__).resolve().parent


def _build_gemini_llm() -> LLM:
    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "Falta GEMINI_API_KEY (o GOOGLE_API_KEY) en el archivo .env para conectar con Google Gemini."
        )

    raw_model = (os.getenv("GEMINI_MODEL") or "gemini-3.8-flash").strip()
    model_name = raw_model if "/" in raw_model else f"gemini/{raw_model}"
    temperature = float((os.getenv("GEMINI_TEMPERATURE") or "0.7").strip())

    return LLM(
        model=model_name,
        api_key=api_key,
        temperature=temperature,
    )


class ViralAgents:
    def __init__(self):
        self.llm = _build_gemini_llm()
        agents_path = BASE_DIR / "config" / "agents.yaml"
        with open(agents_path, "r", encoding="utf-8") as file:
            self.config = yaml.safe_load(file)

    def guionista_cursed_agent(self) -> Agent:
        return Agent(
            role=self.config["guionista_cursed"]["role"],
            goal=self.config["guionista_cursed"]["goal"],
            backstory=self.config["guionista_cursed"]["backstory"],
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
        )

    def director_creativo_agent(self) -> Agent:
        return Agent(
            role=self.config["director_arte"]["role"],
            goal=self.config["director_arte"]["goal"],
            backstory=self.config["director_arte"]["backstory"],
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
            tools=[generar_imagen_nano_banana],
        )

    def maquetador_editorial_agent(self) -> Agent:
        return Agent(
            role=self.config["maquetador_editorial"]["role"],
            goal=self.config["maquetador_editorial"]["goal"],
            backstory=self.config["maquetador_editorial"]["backstory"],
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
            tools=[renderizar_infografia_html],
        )
