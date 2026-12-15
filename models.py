from pydantic import BaseModel, Field, field_validator


class InfografiaCursed(BaseModel):
    """Strict structured script for a cursed infographic / absurd diagram."""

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
            "List of 3 to 4 short, punchy, absurd labels or diagram callouts in English "
            "(each 4 to 10 words, deadpan and witty)."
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

    @field_validator("etiquetas")
    @classmethod
    def validate_etiquetas(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not (3 <= len(cleaned) <= 4):
            raise ValueError(
                f"etiquetas must contain between 3 and 4 items (received: {len(cleaned)})."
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
