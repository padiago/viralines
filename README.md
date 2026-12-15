# Máquina Autónoma de Infografías Cursed (CrewAI + Gemini + Nano Banana + Playwright + QA + X + Telegram)

Pipeline 100% autónomo listo para ejecutarse localmente o a diario en **GitHub Actions**:

1. **Generación (`main.py` -> CrewAI + Gemini + Nano Banana + Playwright)**:
   - `guionista_cursed` (`models.py` `InfografiaCursed`): genera JSON estricto (`titulo`, `subtitulo`, `etiquetas`, `prompt_imagen_limpia`, `caption_x`).
   - `director_arte` (`tools.py`): genera únicamente la ilustración limpia sin texto usando **Nano Banana** (`google-genai`).
   - `maquetador_editorial` (`renderer.py`): renderiza el cartel editorial (`1080x1350` o `1080x1080`) en HTML+CSS con **Playwright** (Chromium headless).
2. **Auditoría Visual Multimodal (`qa_visual.py`, hasta 3 intentos)**:
   - Gemini multimodal analiza el PNG final + `caption_x` y devuelve `ResultadoQA(aprobado, motivo)`.
   - Si rechaza (`aprobado=False`), registra el motivo y reintenta pasando el feedback al Crew (máximo 3 intentos).
   - Si falla los 3 intentos, **NO** publica en X y envía una alerta de texto a **Telegram** con el último motivo.
3. **Publicación en X y aviso en Telegram (`publish_x.py` + `tools.py`)**:
   - Si QA aprueba, publica directamente en **X** (`tweepy` v1.1 media + v2 tweet) y envía la foto por **Telegram** con `"Publicado en X: <URL>"`.
   - Con `DRY_RUN=true` (o `--dry-run`) ejecuta todo el flujo de prueba sin publicar en X.

## Ejecución local

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m playwright install chromium

# Prueba local segura sin publicar en X
.\venv\Scripts\python.exe main.py --dry-run

# Publicación autónoma real (asegúrate de tener DRY_RUN=false en .env)
.\venv\Scripts\python.exe main.py
```

## Despliegue en GitHub Actions

El workflow [`.github/workflows/daily_post.yml`](.github/workflows/daily_post.yml) se ejecuta todos los días a las **11:00 UTC** (12:00 hora España invierno / 13:00 verano) y también permite ejecución manual desde la pestaña **Actions** (`workflow_dispatch`, incluso con opción `dry_run`).

Configura estos **Repository Secrets** en GitHub (`Settings -> Secrets and variables -> Actions`):
- **Obligatorios**: `GEMINI_API_KEY`, `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET`
- **Recomendados (Telegram)**: `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`
- **Opcionales**: `GEMINI_MODEL`, `GEMINI_IMAGE_MODEL`, `GEMINI_QA_MODEL`, `DRY_RUN`
