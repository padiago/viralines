import base64
import html
import json
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Literal

from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
LAST_RENDER_FILE = OUTPUT_DIR / "ultimo_render.json"

FORMATS: dict[str, tuple[int, int]] = {
    "portrait": (1080, 1350),
    "square": (1080, 1080),
}


def _detect_mime_type(image_path: Path, raw_bytes: bytes) -> str:
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw_bytes.startswith(b"RIFF") and raw_bytes[8:12] == b"WEBP":
        return "image/webp"
    guessed, _ = mimetypes.guess_type(str(image_path))
    return guessed or "image/png"


def _image_to_data_uri(image_path: Path) -> str:
    raw_bytes = image_path.read_bytes()
    mime_type = _detect_mime_type(image_path, raw_bytes)
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def build_infographic_html(
    titulo: str,
    subtitulo: str,
    etiquetas: list[str],
    image_data_uri: str,
    width: int = 1080,
    height: int = 1350,
    badge_text: str = "UNSOLICITED TECHNICAL GUIDE · FIG. 01",
    footer_note: str = "SOURCE: PERSONAL EXPERIENCE & QUESTIONABLE DECISIONS",
) -> str:
    """Builds the editorial HTML+CSS layout to render the cursed infographic."""
    safe_titulo = html.escape(titulo.strip())
    safe_subtitulo = html.escape(subtitulo.strip())
    safe_badge = html.escape(badge_text)
    safe_footer = html.escape(footer_note)

    items = [e.strip() for e in etiquetas if e and e.strip()][:4]
    grid_cols = "1fr 1fr" if len(items) == 4 else "1fr 1fr 1fr"
    is_square = width == height

    cards_html = "\n".join(
        f"""
        <div class="label-card">
            <div class="label-num">{idx:02d}</div>
            <div class="label-text">{html.escape(text)}</div>
        </div>
        """
        for idx, text in enumerate(items, start=1)
    )

    title_size = "50px" if is_square else "58px"
    subtitle_size = "23px" if is_square else "25px"
    card_text_size = "20px" if is_square else "22px"
    outer_pad = "46px" if is_square else "58px"
    section_gap = "24px" if is_square else "32px"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={width}, initial-scale=1.0" />
<style>
  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}

  html, body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background-color: #F4F1EA;
    color: #141413;
    font-family: "Inter", "Segoe UI", "Helvetica Neue", Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}

  .canvas {{
    width: {width}px;
    height: {height}px;
    padding: {outer_pad};
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: {section_gap};
    background-color: #F4F1EA;
    background-image:
      radial-gradient(#D8D2C5 1px, transparent 1px);
    background-size: 24px 24px;
    position: relative;
  }}

  .frame {{
    width: 100%;
    height: 100%;
    background: #FCFBF8;
    border: 3px solid #141413;
    box-shadow: 10px 10px 0px #141413;
    padding: 40px 44px 32px 44px;
    display: flex;
    flex-direction: column;
    gap: 26px;
  }}

  .header {{
    display: flex;
    flex-direction: column;
    gap: 14px;
    border-bottom: 2px solid #141413;
    padding-bottom: 22px;
  }}

  .meta-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }}

  .badge {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: #141413;
    color: #FCFBF8;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    padding: 7px 14px;
  }}

  .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #E04F33;
    display: inline-block;
  }}

  .edition {{
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #5C5850;
    text-transform: uppercase;
  }}

  .title {{
    font-size: {title_size};
    font-weight: 900;
    line-height: 1.06;
    letter-spacing: -0.025em;
    color: #141413;
  }}

  .subtitle {{
    font-size: {subtitle_size};
    font-weight: 500;
    line-height: 1.35;
    color: #46433D;
  }}

  .visual-stage {{
    flex: 1 1 auto;
    min-height: 0;
    width: 100%;
    background: transparent;
    border: none;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 12px;
    position: relative;
    overflow: hidden;
  }}

  .visual-stage img {{
    max-width: 100%;
    max-height: 100%;
    width: 100%;
    height: 100%;
    object-fit: contain;
    background: transparent;
    mix-blend-mode: multiply;
    display: block;
  }}

  .labels-grid {{
    display: grid;
    grid-template-columns: {grid_cols};
    gap: 16px;
  }}

  .label-card {{
    background: #F4F1EA;
    border: 2px solid #141413;
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}

  .label-num {{
    display: inline-block;
    width: fit-content;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 0.1em;
    color: #FCFBF8;
    background: #E04F33;
    padding: 3px 9px;
  }}

  .label-text {{
    font-size: {card_text_size};
    font-weight: 700;
    line-height: 1.28;
    color: #141413;
  }}

  .footer {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 1.5px solid #D8D2C5;
    padding-top: 14px;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #6B665D;
    text-transform: uppercase;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <main class="frame">
      <header class="header">
        <div class="meta-row">
          <div class="badge"><span class="dot"></span>{safe_badge}</div>
          <div class="edition">PEER-REVIEWED (ALLEGEDLY)</div>
        </div>
        <h1 class="title">{safe_titulo}</h1>
        <p class="subtitle">{safe_subtitulo}</p>
      </header>

      <section class="visual-stage">
        <img src="{image_data_uri}" alt="Central diagram illustration" />
      </section>

      <section class="labels-grid">
        {cards_html}
      </section>

      <footer class="footer">
        <span>{safe_footer}</span>
        <span>DIAGRAMMATIC ARCHIVE</span>
      </footer>
    </main>
  </div>
</body>
</html>
"""


def renderizar_infografia(
    titulo: str,
    subtitulo: str,
    etiquetas: list[str],
    ruta_imagen_limpia: str | Path,
    formato: Literal["portrait", "square"] = "portrait",
    output_path: str | Path | None = None,
) -> Path:
    """Renders the HTML+CSS infographic with headless Playwright Chromium into a local PNG."""
    img_path = Path(str(ruta_imagen_limpia).strip().strip('"').strip("'"))
    if not img_path.is_file():
        rel_candidate = BASE_DIR / img_path
        if rel_candidate.is_file():
            img_path = rel_candidate
        else:
            raise FileNotFoundError(
                f"Clean illustration not found at: {ruta_imagen_limpia}"
            )

    width, height = FORMATS.get(formato, FORMATS["portrait"])
    image_data_uri = _image_to_data_uri(img_path)
    html_content = build_infographic_html(
        titulo=titulo,
        subtitulo=subtitulo,
        etiquetas=etiquetas,
        image_data_uri=image_data_uri,
        width=width,
        height=height,
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        final_path = OUTPUT_DIR / f"infografia_cursed_{timestamp}.png"
    else:
        final_path = Path(output_path)
        final_path.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": width, "height": height},
                device_scale_factor=1,
            )
            page.set_content(html_content, wait_until="load")
            page.screenshot(
                path=str(final_path),
                type="png",
                clip={"x": 0, "y": 0, "width": width, "height": height},
            )
        finally:
            browser.close()

    if output_path is None:
        try:
            rel_path = final_path.relative_to(BASE_DIR).as_posix()
        except ValueError:
            rel_path = final_path.as_posix()
        LAST_RENDER_FILE.write_text(
            json.dumps({"ruta_png_final": rel_path}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return final_path


def reset_last_rendered_png() -> None:
    """Limpia el puntero al último PNG renderizado antes de iniciar un nuevo intento."""
    if LAST_RENDER_FILE.exists():
        LAST_RENDER_FILE.unlink()


def get_last_rendered_png() -> Path | None:
    """Devuelve la ruta del último PNG renderizado por Playwright si existe en disco."""
    if not LAST_RENDER_FILE.is_file():
        return None
    try:
        data = json.loads(LAST_RENDER_FILE.read_text(encoding="utf-8"))
        raw_path = str(data.get("ruta_png_final", "")).strip()
        if not raw_path:
            return None
        candidate = Path(raw_path)
        if candidate.is_file():
            return candidate
        rel_candidate = BASE_DIR / raw_path
        if rel_candidate.is_file():
            return rel_candidate
    except Exception:
        return None
    return None
