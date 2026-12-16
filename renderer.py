import base64
import html
import json
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Literal

from playwright.sync_api import sync_playwright

from models import InfografiaCursed, PlantillaTipo

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
LAST_RENDER_FILE = OUTPUT_DIR / "ultimo_render.json"

FORMATS: dict[str, tuple[int, int]] = {
    "portrait": (1080, 1350),
    "square": (1080, 1080),
}

_TEMPLATE_BADGES: dict[str, str] = {
    "steps_grid": "UNSOLICITED TECHNICAL GUIDE · FIG. 01",
    "matrix_2x2": "ANALYTICAL QUADRANT MATRIX · FIG. 02",
    "flowchart": "DECISION PROTOCOL FLOWCHART · FIG. 03",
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


def _build_steps_grid_body(
    items: list[str],
    image_data_uri: str,
    is_square: bool,
) -> tuple[str, str]:
    grid_cols = "1fr 1fr" if len(items) == 4 else "1fr 1fr 1fr"
    card_text_size = "19px" if is_square else "21px"

    css = f"""
  .visual-stage {{
    flex: 1 1 auto;
    min-height: 0;
    width: 100%;
    background: transparent;
    border: none;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 10px;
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
    padding: 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-width: 0;
    overflow: hidden;
  }}

  .label-num {{
    display: inline-block;
    width: fit-content;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.1em;
    color: #FCFBF8;
    background: #E04F33;
    padding: 3px 9px;
  }}

  .label-text {{
    font-size: {card_text_size};
    font-weight: 700;
    line-height: 1.26;
    color: #141413;
    overflow-wrap: break-word;
    word-wrap: break-word;
  }}
"""

    cards_html = "\n".join(
        f"""
        <div class="label-card">
          <div class="label-num">{idx:02d}</div>
          <div class="label-text">{html.escape(text)}</div>
        </div>
        """
        for idx, text in enumerate(items, start=1)
    )

    body = f"""
      <section class="visual-stage">
        <img src="{image_data_uri}" alt="Central diagram illustration" />
      </section>

      <section class="labels-grid">
        {cards_html}
      </section>
"""
    return css, body


def _build_matrix_2x2_body(
    items: list[str],
    image_data_uri: str,
    is_square: bool,
    eje_x_izq: str,
    eje_x_der: str,
    eje_y_arriba: str,
    eje_y_abajo: str,
) -> tuple[str, str]:
    padded = (items + ["—", "—", "—", "—"])[:4]
    art_height = "155px" if is_square else "235px"
    quad_text_size = "18px" if is_square else "21px"
    axis_col_w = "124px" if is_square else "132px"
    quad_pad = "16px 18px" if is_square else "22px 24px"

    safe_x_izq = html.escape((eje_x_izq or "LOW").strip())
    safe_x_der = html.escape((eje_x_der or "HIGH").strip())
    safe_y_arriba = html.escape((eje_y_arriba or "HIGH").strip())
    safe_y_abajo = html.escape((eje_y_abajo or "LOW").strip())

    css = f"""
  .matrix-art {{
    flex: 0 0 {art_height};
    height: {art_height};
    width: 100%;
    background: transparent;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }}

  .matrix-art img {{
    max-width: 100%;
    max-height: 100%;
    height: 100%;
    width: auto;
    object-fit: contain;
    background: transparent;
    mix-blend-mode: multiply;
    display: block;
  }}

  .matrix-wrapper {{
    flex: 1 1 auto;
    min-height: 0;
    display: grid;
    grid-template-rows: auto 1fr auto;
    gap: 10px;
    align-items: center;
  }}

  .axis-y-row {{
    display: flex;
    justify-content: center;
    align-items: center;
  }}

  .axis-pill {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: #141413;
    color: #FCFBF8;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 5px 12px;
    max-width: 100%;
    text-align: center;
    overflow-wrap: break-word;
    word-wrap: break-word;
  }}

  .axis-pill .arrow {{
    color: #E04F33;
    font-size: 12px;
    flex-shrink: 0;
  }}

  .matrix-middle {{
    display: grid;
    grid-template-columns: {axis_col_w} 1fr {axis_col_w};
    gap: 12px;
    align-items: center;
    height: 100%;
    min-height: 0;
  }}

  .axis-x-side {{
    display: flex;
    align-items: center;
    min-width: 0;
  }}

  .axis-x-left {{
    justify-content: flex-end;
  }}

  .axis-x-right {{
    justify-content: flex-start;
  }}

  .axis-x-tag {{
    background: #F4F1EA;
    border: 2px solid #141413;
    color: #141413;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: 6px 8px;
    line-height: 1.2;
    text-align: center;
    width: 100%;
    overflow-wrap: break-word;
    word-wrap: break-word;
  }}

  .axis-x-tag .arrow {{
    color: #E04F33;
  }}

  .quadrant-board {{
    position: relative;
    height: 100%;
    min-height: 0;
    display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 1fr 1fr;
    background: #F4F1EA;
    border: 2px solid #141413;
    overflow: hidden;
  }}

  .quadrant-cell {{
    padding: {quad_pad};
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 8px;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
    position: relative;
    z-index: 1;
  }}

  .quadrant-cell.q-tl {{
    border-right: 2.5px solid #141413;
    border-bottom: 2.5px solid #141413;
  }}

  .quadrant-cell.q-tr {{
    border-bottom: 2.5px solid #141413;
    background: #FCF4F1;
  }}

  .quadrant-cell.q-bl {{
    border-right: 2.5px solid #141413;
  }}

  .quad-tag {{
    display: inline-block;
    width: fit-content;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.1em;
    color: #FCFBF8;
    background: #141413;
    padding: 2px 8px;
  }}

  .quadrant-cell.q-tr .quad-tag {{
    background: #E04F33;
  }}

  .quad-text {{
    font-size: {quad_text_size};
    font-weight: 700;
    line-height: 1.24;
    color: #141413;
    overflow-wrap: break-word;
    word-wrap: break-word;
  }}

  .origin-dot {{
    position: absolute;
    top: 50%;
    left: 50%;
    width: 14px;
    height: 14px;
    border-radius: 50%;
    background: #E04F33;
    border: 2.5px solid #141413;
    transform: translate(-50%, -50%);
    z-index: 2;
    pointer-events: none;
  }}
"""

    quad_meta = [
        ("q-tl", "Q1", padded[0]),
        ("q-tr", "Q2", padded[1]),
        ("q-bl", "Q3", padded[2]),
        ("q-br", "Q4", padded[3]),
    ]
    quads_html = "\n".join(
        f"""
        <div class="quadrant-cell {cls_name}">
          <div class="quad-tag">{tag}</div>
          <div class="quad-text">{html.escape(text)}</div>
        </div>
        """
        for cls_name, tag, text in quad_meta
    )

    body = f"""
      <section class="matrix-art">
        <img src="{image_data_uri}" alt="Central diagram illustration" />
      </section>

      <section class="matrix-wrapper">
        <div class="axis-y-row">
          <div class="axis-pill"><span class="arrow">▲</span>{safe_y_arriba}</div>
        </div>

        <div class="matrix-middle">
          <div class="axis-x-side axis-x-left">
            <div class="axis-x-tag"><span class="arrow">◄</span> {safe_x_izq}</div>
          </div>

          <div class="quadrant-board">
            {quads_html}
            <div class="origin-dot"></div>
          </div>

          <div class="axis-x-side axis-x-right">
            <div class="axis-x-tag">{safe_x_der} <span class="arrow">►</span></div>
          </div>
        </div>

        <div class="axis-y-row">
          <div class="axis-pill"><span class="arrow">▼</span>{safe_y_abajo}</div>
        </div>
      </section>
"""
    return css, body


def _build_flowchart_body(
    items: list[str],
    image_data_uri: str,
    is_square: bool,
) -> tuple[str, str]:
    art_col_w = "285px" if is_square else "325px"
    node_pad = "13px 16px" if is_square else "17px 20px"
    node_text_size = "18px" if is_square else "21px"
    arrow_h = "26px" if is_square else "34px"
    connectors = ["THEN", "ESCALATES", "INEVITABLY"]

    css = f"""
  .flowchart-stage {{
    flex: 1 1 auto;
    min-height: 0;
    display: grid;
    grid-template-columns: {art_col_w} 1fr;
    gap: 26px;
    align-items: stretch;
  }}

  .flowchart-art-col {{
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    gap: 14px;
    background: transparent;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }}

  .flowchart-art-col img {{
    max-width: 100%;
    max-height: calc(100% - 34px);
    width: 100%;
    height: auto;
    object-fit: contain;
    background: transparent;
    mix-blend-mode: multiply;
    display: block;
  }}

  .art-caption {{
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #5C5850;
    border-top: 1.5px solid #D8D2C5;
    padding-top: 8px;
    width: 100%;
    text-align: center;
  }}

  .flowchart-nodes {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-width: 0;
    min-height: 0;
  }}

  .flow-node {{
    background: #F4F1EA;
    border: 2px solid #141413;
    padding: {node_pad};
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-width: 0;
    overflow: hidden;
  }}

  .flow-node.is-final {{
    background: #FCF4F1;
    border-color: #E04F33;
    box-shadow: 4px 4px 0px #141413;
  }}

  .flow-badge {{
    display: inline-block;
    width: fit-content;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #FCFBF8;
    background: #141413;
    padding: 2px 8px;
  }}

  .flow-node.is-final .flow-badge {{
    background: #E04F33;
  }}

  .flow-text {{
    font-size: {node_text_size};
    font-weight: 700;
    line-height: 1.24;
    color: #141413;
    overflow-wrap: break-word;
    word-wrap: break-word;
  }}

  .flow-connector {{
    flex: 1 1 {arrow_h};
    min-height: {arrow_h};
    display: flex;
    align-items: center;
    justify-content: center;
    position: relative;
  }}

  .connector-stem {{
    position: absolute;
    top: 0;
    bottom: 6px;
    left: 50%;
    width: 2.5px;
    background: #141413;
    transform: translateX(-50%);
  }}

  .connector-head {{
    position: absolute;
    bottom: 0;
    left: 50%;
    transform: translateX(-50%);
    width: 0;
    height: 0;
    border-left: 7px solid transparent;
    border-right: 7px solid transparent;
    border-top: 9px solid #141413;
  }}

  .connector-label {{
    position: relative;
    z-index: 1;
    margin-left: 112px;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #5C5850;
    background: #FCFBF8;
    padding: 2px 8px;
    border: 1.5px solid #D8D2C5;
  }}
"""

    nodes_parts: list[str] = []
    last_idx = len(items) - 1
    for idx, text in enumerate(items):
        is_final = idx == last_idx
        node_cls = "flow-node is-final" if is_final else "flow-node"
        badge_txt = f"{idx + 1:02d} · OUTCOME" if is_final else f"STAGE {idx + 1:02d}"
        nodes_parts.append(
            f"""
          <div class="{node_cls}">
            <div class="flow-badge">{badge_txt}</div>
            <div class="flow-text">{html.escape(text)}</div>
          </div>
"""
        )
        if not is_final:
            conn_label = connectors[idx] if idx < len(connectors) else "NEXT"
            nodes_parts.append(
                f"""
          <div class="flow-connector">
            <span class="connector-stem"></span>
            <span class="connector-head"></span>
            <span class="connector-label">{conn_label}</span>
          </div>
"""
            )

    body = f"""
      <section class="flowchart-stage">
        <div class="flowchart-art-col">
          <img src="{image_data_uri}" alt="Central diagram illustration" />
          <div class="art-caption">FIG. 03A · OBSERVED SUBJECT</div>
        </div>
        <div class="flowchart-nodes">
          {''.join(nodes_parts)}
        </div>
      </section>
"""
    return css, body


def build_infographic_html(
    titulo: str,
    subtitulo: str,
    etiquetas: list[str],
    image_data_uri: str,
    width: int = 1080,
    height: int = 1350,
    plantilla: PlantillaTipo = "steps_grid",
    eje_x_izq: str | None = None,
    eje_x_der: str | None = None,
    eje_y_arriba: str | None = None,
    eje_y_abajo: str | None = None,
    badge_text: str | None = None,
    footer_note: str = "SOURCE: PERSONAL EXPERIENCE & QUESTIONABLE DECISIONS",
) -> str:
    """Builds the editorial HTML+CSS layout for steps_grid, matrix_2x2, or flowchart."""
    layout = plantilla if plantilla in _TEMPLATE_BADGES else "steps_grid"
    safe_titulo = html.escape(titulo.strip())
    safe_subtitulo = html.escape(subtitulo.strip())
    safe_badge = html.escape(badge_text or _TEMPLATE_BADGES[layout])
    safe_footer = html.escape(footer_note)

    items = [e.strip() for e in etiquetas if e and e.strip()][:4]
    is_square = width == height

    if layout == "matrix_2x2":
        layout_css, layout_body = _build_matrix_2x2_body(
            items=items,
            image_data_uri=image_data_uri,
            is_square=is_square,
            eje_x_izq=eje_x_izq or "LOW",
            eje_x_der=eje_x_der or "HIGH",
            eje_y_arriba=eje_y_arriba or "HIGH",
            eje_y_abajo=eje_y_abajo or "LOW",
        )
    elif layout == "flowchart":
        layout_css, layout_body = _build_flowchart_body(
            items=items,
            image_data_uri=image_data_uri,
            is_square=is_square,
        )
    else:
        layout_css, layout_body = _build_steps_grid_body(
            items=items,
            image_data_uri=image_data_uri,
            is_square=is_square,
        )

    title_size = "44px" if is_square else ("50px" if layout == "matrix_2x2" else "54px")
    subtitle_size = "21px" if is_square else "23px"
    outer_pad = "42px" if is_square else "54px"
    frame_pad = "30px 36px 24px 36px" if is_square else "36px 42px 28px 42px"
    frame_gap = "18px" if is_square else ("20px" if layout == "matrix_2x2" else "24px")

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
    background-color: #F4F1EA;
    background-image: radial-gradient(#D8D2C5 1px, transparent 1px);
    background-size: 24px 24px;
    position: relative;
  }}

  .frame {{
    width: 100%;
    height: 100%;
    background: #FCFBF8;
    border: 3px solid #141413;
    box-shadow: 10px 10px 0px #141413;
    padding: {frame_pad};
    display: flex;
    flex-direction: column;
    gap: {frame_gap};
    overflow: hidden;
  }}

  .header {{
    display: flex;
    flex-direction: column;
    gap: 12px;
    border-bottom: 2px solid #141413;
    padding-bottom: 18px;
    flex-shrink: 0;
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
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    padding: 6px 13px;
  }}

  .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #E04F33;
    display: inline-block;
  }}

  .edition {{
    font-size: 13px;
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
    overflow-wrap: break-word;
    word-wrap: break-word;
  }}

  .subtitle {{
    font-size: {subtitle_size};
    font-weight: 500;
    line-height: 1.32;
    color: #46433D;
    overflow-wrap: break-word;
    word-wrap: break-word;
  }}

  {layout_css}

  .footer {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 1.5px solid #D8D2C5;
    padding-top: 12px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #6B665D;
    text-transform: uppercase;
    flex-shrink: 0;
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

      {layout_body}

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
    plantilla: PlantillaTipo = "steps_grid",
    eje_x_izq: str | None = None,
    eje_x_der: str | None = None,
    eje_y_arriba: str | None = None,
    eje_y_abajo: str | None = None,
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
        plantilla=plantilla,
        eje_x_izq=eje_x_izq,
        eje_x_der=eje_x_der,
        eje_y_arriba=eje_y_arriba,
        eje_y_abajo=eje_y_abajo,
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
            json.dumps(
                {"ruta_png_final": rel_path, "plantilla": plantilla},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    return final_path


def renderizar_infografia_html(
    titulo: str,
    subtitulo: str,
    etiquetas: list[str],
    ruta_imagen_limpia: str | Path,
    plantilla: PlantillaTipo = "steps_grid",
    eje_x_izq: str | None = None,
    eje_x_der: str | None = None,
    eje_y_arriba: str | None = None,
    eje_y_abajo: str | None = None,
    formato: Literal["portrait", "square"] | None = None,
    output_path: str | Path | None = None,
) -> Path:
    """Deterministic Python entrypoint for HTML+CSS Playwright rendering.

    Propagates Playwright or file errors directly so callers get full tracebacks.
    """
    selected_format: Literal["portrait", "square"] = (
        formato if formato in ("portrait", "square") else "portrait"
    )
    return renderizar_infografia(
        titulo=titulo,
        subtitulo=subtitulo,
        etiquetas=etiquetas,
        ruta_imagen_limpia=ruta_imagen_limpia,
        formato=selected_format,
        output_path=output_path,
        plantilla=plantilla,
        eje_x_izq=eje_x_izq,
        eje_x_der=eje_x_der,
        eje_y_arriba=eje_y_arriba,
        eje_y_abajo=eje_y_abajo,
    )


def renderizar_desde_guion(
    guion: InfografiaCursed,
    ruta_imagen_limpia: str | Path,
    formato: Literal["portrait", "square"] = "portrait",
    output_path: str | Path | None = None,
) -> Path:
    """Convenience router that renders directly from an InfografiaCursed Pydantic object."""
    return renderizar_infografia_html(
        titulo=guion.titulo,
        subtitulo=guion.subtitulo,
        etiquetas=guion.etiquetas,
        ruta_imagen_limpia=ruta_imagen_limpia,
        formato=formato,
        output_path=output_path,
        plantilla=guion.plantilla,
        eje_x_izq=guion.eje_x_izq,
        eje_x_der=guion.eje_x_der,
        eje_y_arriba=guion.eje_y_arriba,
        eje_y_abajo=guion.eje_y_abajo,
    )


def reset_last_rendered_png() -> None:
    """Clears the pointer to the last rendered PNG before starting a new attempt."""
    if LAST_RENDER_FILE.exists():
        LAST_RENDER_FILE.unlink()


def get_last_rendered_png() -> Path | None:
    """Returns the path of the last Playwright-rendered PNG if it exists on disk."""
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
