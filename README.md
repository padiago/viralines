# Generador de Infografías Cursed (CrewAI + Gemini + Nano Banana + Playwright + Telegram + X)

Sistema modular con **CrewAI** que crea infografías cursed, diagramas absurdos y consejos inútiles con humor irónico sobre el ecosistema de Google (**Gemini** + **Nano Banana**), renderiza el cartel final en **HTML + CSS con Playwright** y lo envía por **Telegram** para aprobación humana (*human-in-the-loop*). La publicación en **X (Twitter)** vive en un script desacoplado (`publish_x.py`).

## Arquitectura del flujo (`main.py`)

1. **`guionista_cursed`** (`config/agents.yaml` + `models.py`): genera salida JSON estricta validada con Pydantic (`InfografiaCursed`) mediante `output_pydantic`: `titulo`, `subtitulo`, `etiquetas` (3-4), `prompt_imagen_limpia` (en inglés, sin texto) y `caption_x`.
2. **`director_arte`** (`tools.py`): invoca **Nano Banana** (`google-genai`) para generar únicamente la ilustración central limpia sin texto ni números.
3. **`maquetador_editorial`** (`renderer.py` + `tools.py`): inyecta el JSON y la ilustración en base64 dentro de una plantilla editorial HTML+CSS (`1080x1350` o `1080x1080`) y captura el PNG final con **Playwright** (Chromium headless).
4. **`notificador_telegram`** (`tools.py`): envía el PNG final renderizado junto con el `caption_x` a **Telegram** para revisión manual.

## Publicación manual en X (`publish_x.py`)

Desacoplada del Crew (compatible con Free Tier: sube media vía API v1.1 y publica el tweet vía API v2 con `tweepy`):

```powershell
# Validar sin publicar
.\venv\Scripts\python.exe publish_x.py --imagen output/infografia_cursed_YYYYMMDD_HHMMSS.png --desde-guion --dry-run

# Publicar tras aprobar en Telegram (usando el caption guardado en output/ultimo_guion.json)
.\venv\Scripts\python.exe publish_x.py --imagen output/infografia_cursed_YYYYMMDD_HHMMSS.png --desde-guion

# O especificando texto manual
.\venv\Scripts\python.exe publish_x.py --imagen output/infografia_cursed_YYYYMMDD_HHMMSS.png --texto "Tu texto aquí"
```

## Instalación y ejecución

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m playwright install chromium

# Generar borrador y enviarlo a Telegram
.\venv\Scripts\python.exe main.py
.\venv\Scripts\python.exe main.py --tema "reuniones de trabajo innecesarias" --formato portrait
```
