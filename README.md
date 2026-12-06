# Máquina Autónoma de Virales (CrewAI + Google Gemini + Nano Banana + X/Twitter)

Sistema multi-agente en CrewAI que diseña acertijos matemáticos virales, genera su ilustración con **Nano Banana** (Google Gemini Image), redacta el tuit perfecto y lo publica de forma autónoma en **X (Twitter)**.

## Agentes (`config/agents.yaml` y `config/tasks.yaml`)

1. **Diseñador de Acertijos Lógicos (`matematico`)**: crea 3 ecuaciones visuales con jerarquía de operaciones y solución verificada.
2. **Director Creativo Visual (`director_arte`)**: redacta el prompt en inglés y genera la imagen PNG con **Nano Banana** (`google-genai`).
3. **Redactor Viral para X (`redactor_social`)**: escribe el tuit (< 260 caracteres) sin revelar la respuesta.
4. **Community Manager Autónomo (`publicador_twitter`)**: valida imagen y longitud, publica en **X (Twitter)** y opcionalmente avisa por **Telegram**.

## Configuración rápida

1. Copia `.env.example` a `.env` (o completa las variables en tu `.env` actual):
   - **`GEMINI_API_KEY`**: consíguela gratis/con cuota en [Google AI Studio](https://aistudio.google.com/).
     - `GEMINI_MODEL`: modelo de texto para los agentes (por defecto `gemini-3.8-flash`; también puedes usar `gemini-4-hydrogen`, `gemini-2.5-pro`, etc.).
     - `GEMINI_IMAGE_MODEL`: modelo Nano Banana para imágenes (`gemini-3.1-flash-image`, `gemini-nano-banana-2.1`, `gemini-3-pro-image`, etc.).
   - **Credenciales de X (Twitter)** en el [X Developer Portal](https://developer.x.com/):
     - Crea una App con permisos **Read and Write** (OAuth 1.0a) y genera `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET`.
   - **`DRY_RUN`**: déjalo en `true` para probar todo el flujo localmente sin publicar todavía en X; cámbialo a `false` cuando quieras publicación real.

## Ejecución

Activa el entorno virtual o ejecuta directamente con el Python del `venv`:

```powershell
# Prueba segura sin publicar en X (recomendado la primera vez)
.\venv\Scripts\python.exe main.py --dry-run

# Elegir un tema concreto
.\venv\Scripts\python.exe main.py --tema "café y croissants" --dry-run

# Publicación real en X (asegúrate de tener DRY_RUN=false en .env)
.\venv\Scripts\python.exe main.py
```

Las imágenes generadas y los últimos textos se guardan en `output/`.
