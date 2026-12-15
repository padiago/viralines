from pydantic import BaseModel, Field, field_validator


class InfografiaCursed(BaseModel):
    """Estructura estricta del guion de una infografía cursed / diagrama absurdo."""

    titulo: str = Field(
        ...,
        description=(
            "Título corto, contundente y llamativo para la infografía "
            "(máximo ~65 caracteres, tono editorial serio pero absurdo)."
        ),
    )
    subtitulo: str = Field(
        ...,
        description=(
            "Bajada irónica o contexto breve que refuerza la broma "
            "(1 frase corta, estilo manual técnico o estudio científico)."
        ),
    )
    etiquetas: list[str] = Field(
        ...,
        description=(
            "Lista de 3 a 4 puntos cortos o etiquetas absurdas para el diagrama "
            "(cada punto debe ser breve, irónico y directo)."
        ),
    )
    prompt_imagen_limpia: str = Field(
        ...,
        description=(
            "Prompt detallado en INGLÉS para Nano Banana describiendo ÚNICAMENTE la "
            "ilustración central en estilo vectorial plano o editorial limpio sobre fondo "
            "neutro. Debe indicar explícitamente: NO text, NO letters, NO numbers, "
            "NO labels, NO watermarks."
        ),
    )
    caption_x: str = Field(
        ...,
        description=(
            "Texto corto, irónico y provocativo en español para publicar en X (Twitter), "
            "con máximo 260 caracteres incluyendo emojis y 1-2 hashtags opcionales."
        ),
    )

    @field_validator("titulo", "subtitulo", "prompt_imagen_limpia", "caption_x")
    @classmethod
    def validar_no_vacio(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned

    @field_validator("etiquetas")
    @classmethod
    def validar_etiquetas(cls, value: list[str]) -> list[str]:
        limpias = [item.strip() for item in value if item and item.strip()]
        if not (3 <= len(limpias) <= 4):
            raise ValueError(
                f"etiquetas debe contener entre 3 y 4 puntos (recibidos: {len(limpias)})."
            )
        return limpias

    @field_validator("caption_x")
    @classmethod
    def validar_longitud_caption_x(cls, value: str) -> str:
        if len(value) > 280:
            raise ValueError(
                f"caption_x supera el límite de 280 caracteres ({len(value)})."
            )
        return value


class ResultadoQA(BaseModel):
    """Resultado estructurado de la auditoría visual multimodal con Gemini."""

    aprobado: bool = Field(
        ...,
        description=(
            "True únicamente si la infografía está lista para publicarse sin fallos "
            "visuales ni de concepto; False si debe regenerarse."
        ),
    )
    motivo: str = Field(
        ...,
        description=(
            "Explicación breve y accionable en español del veredicto. Si aprobado=False, "
            "detalla qué falló (texto cortado/solapado, artefactos, texto roto en la "
            "ilustración o desconexión con el caption) para corregirlo en el siguiente intento."
        ),
    )

    @field_validator("motivo")
    @classmethod
    def validar_motivo_no_vacio(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("motivo no puede estar vacío.")
        return cleaned
