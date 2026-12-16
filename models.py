from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

PlantillaTipo = Literal["steps_grid", "matrix_2x2", "flowchart"]


class InfografiaCursed(BaseModel):
    """Strict structured script for a cursed infographic / absurd diagram."""

    plantilla: PlantillaTipo = Field(
        ...,
        description=(
            "Editorial layout template that best amplifies the joke: "
            "'steps_grid' (4 numbered steps in a 2x2 grid), "
            "'matrix_2x2' (2x2 quadrant matrix with X and Y axes), or "
            "'flowchart' (4-stage escalating decision flow with arrows)."
        ),
    )
    titulo: str = Field(
        ...,
        description=(
            "Short, deadpan, eye-catching English title for the infographic "
            "(max ~55 characters, serious editorial tone with absurd dry humor)."
        ),
    )
    subtitulo: str = Field(
        ...,
        description=(
            "Brief ironic subtitle or deadpan context in natural English "
            "(1 short sentence styled like a technical manual or scientific study)."
        ),
    )
    etiquetas: list[str] = Field(
        ...,
        description=(
            "List of 4 short, punchy, absurd blocks/labels in English (4 to 10 words each). "
            "For 'matrix_2x2', order them strictly as: [top-left, top-right, bottom-left, bottom-right]. "
            "For 'steps_grid' and 'flowchart', order them chronologically from 1 to 4."
        ),
    )
    eje_x_izq: Optional[str] = Field(
        default=None,
        description=(
            "Short 1-3 word label for the LEFT side of the X-axis. "
            "REQUIRED when plantilla is 'matrix_2x2'; null otherwise."
        ),
    )
    eje_x_der: Optional[str] = Field(
        default=None,
        description=(
            "Short 1-3 word label for the RIGHT side of the X-axis. "
            "REQUIRED when plantilla is 'matrix_2x2'; null otherwise."
        ),
    )
    eje_y_arriba: Optional[str] = Field(
        default=None,
        description=(
            "Short 1-3 word label for the TOP of the Y-axis. "
            "REQUIRED when plantilla is 'matrix_2x2'; null otherwise."
        ),
    )
    eje_y_abajo: Optional[str] = Field(
        default=None,
        description=(
            "Short 1-3 word label for the BOTTOM of the Y-axis. "
            "REQUIRED when plantilla is 'matrix_2x2'; null otherwise."
        ),
    )
    prompt_imagen_limpia: str = Field(
        ...,
        description=(
            "Detailed English prompt for Nano Banana describing ONLY the central "
            "illustration in a clean flat vector or minimalist editorial style, "
            "explicitly stating 'isolated on a pure solid white background (#FFFFFF), "
            "clean flat white backdrop, NO checkerboard, NO grid' and 'NO text, NO letters, "
            "NO numbers, NO labels, NO typography, NO watermarks'."
        ),
    )
    caption_x: str = Field(
        ...,
        description=(
            "Short, punchy, dry-humor English caption for X (Twitter). "
            "STRICT maximum of 240 characters and MUST contain NO hashtags (#)."
        ),
    )

    @field_validator("titulo", "subtitulo", "prompt_imagen_limpia", "caption_x")
    @classmethod
    def validate_not_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("eje_x_izq", "eje_x_der", "eje_y_arriba", "eje_y_abajo")
    @classmethod
    def normalize_optional_axis(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("etiquetas")
    @classmethod
    def validate_etiquetas(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not (3 <= len(cleaned) <= 4):
            raise ValueError(
                f"etiquetas must contain 4 items (received: {len(cleaned)})."
            )
        return cleaned

    @field_validator("caption_x")
    @classmethod
    def validate_caption_x(cls, value: str) -> str:
        if len(value) > 240:
            raise ValueError(
                f"caption_x exceeds the 240-character limit ({len(value)} characters)."
            )
        if "#" in value:
            raise ValueError("caption_x must not contain hashtags (#).")
        return value

    @model_validator(mode="after")
    def validate_layout_requirements(self) -> "InfografiaCursed":
        if self.plantilla == "matrix_2x2":
            missing_axes = [
                name
                for name in ("eje_x_izq", "eje_x_der", "eje_y_arriba", "eje_y_abajo")
                if not getattr(self, name)
            ]
            if missing_axes:
                raise ValueError(
                    f"matrix_2x2 requires all 4 axis labels; missing: {', '.join(missing_axes)}."
                )
            if len(self.etiquetas) != 4:
                raise ValueError(
                    f"matrix_2x2 requires exactly 4 quadrant items (received: {len(self.etiquetas)})."
                )
        return self


class ResultadoQA(BaseModel):
    """Structured verdict from Gemini multimodal visual QA."""

    aprobado: bool = Field(
        ...,
        description=(
            "True ONLY if the infographic is ready to publish with zero visual, "
            "layout, or conceptual defects; False if it must be regenerated."
        ),
    )
    motivo: str = Field(
        ...,
        description=(
            "Brief, actionable English explanation of the verdict. If aprobado=False, "
            "specify exactly what failed (clipped/overlapping text, illustration "
            "artifacts, unwanted embedded text, broken humor, or hashtags in caption) "
            "so the next attempt can fix it."
        ),
    )

    @field_validator("motivo")
    @classmethod
    def validate_motivo_not_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("motivo cannot be empty.")
        return cleaned
