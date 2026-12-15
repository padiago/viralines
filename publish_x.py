"""Módulo independiente para publicar en X (Twitter) tras aprobación humana.

Usa Tweepy con enfoque híbrido compatible con el Free Tier de X:
- API v1.1 (OAuth 1.0a) para subir la imagen (`media_upload`).
- API v2 (`Client.create_tweet`) para publicar el tweet adjuntando `media_ids`.

Uso por terminal:
    python publish_x.py --imagen output/infografia_cursed_20261215_183000.png --texto "Tu caption"
    python publish_x.py --imagen output/infografia_cursed_20261215_183000.png --desde-guion
    python publish_x.py --imagen output/infografia_cursed_20261215_183000.png --texto "Test" --dry-run
"""

import argparse
import json
import os
from pathlib import Path

import tweepy
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _resolve_image_path(ruta_imagen: str | Path) -> Path:
    cleaned = str(ruta_imagen).strip().strip('"').strip("'")
    candidate = Path(cleaned)
    if candidate.is_file():
        return candidate
    rel_candidate = BASE_DIR / cleaned
    if rel_candidate.is_file():
        return rel_candidate
    return candidate


def _load_x_credentials() -> tuple[str, str, str, str]:
    api_key = (os.getenv("X_API_KEY") or os.getenv("TWITTER_API_KEY") or "").strip()
    api_secret = (os.getenv("X_API_SECRET") or os.getenv("TWITTER_API_SECRET") or "").strip()
    access_token = (os.getenv("X_ACCESS_TOKEN") or os.getenv("TWITTER_ACCESS_TOKEN") or "").strip()
    access_token_secret = (
        os.getenv("X_ACCESS_TOKEN_SECRET") or os.getenv("TWITTER_ACCESS_TOKEN_SECRET") or ""
    ).strip()

    if not all([api_key, api_secret, access_token, access_token_secret]):
        raise RuntimeError(
            "Faltan credenciales de X en .env "
            "(X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_TOKEN_SECRET)."
        )
    return api_key, api_secret, access_token, access_token_secret


def publicar_en_x(
    ruta_imagen: str | Path,
    texto: str,
    dry_run: bool = False,
) -> dict[str, str]:
    """Publica una imagen PNG local junto con un texto en X (Twitter).

    Args:
        ruta_imagen: Ruta local al archivo PNG renderizado.
        texto: Texto del tweet (máximo 280 caracteres).
        dry_run: Si es True, valida archivo y longitud sin enviar nada a X.

    Returns:
        Diccionario con el estado de la publicación, `tweet_id` y `url`.
    """
    texto_limpio = texto.strip()
    if not texto_limpio:
        raise ValueError("El texto del tweet está vacío.")
    if len(texto_limpio) > 280:
        raise ValueError(
            f"El tweet tiene {len(texto_limpio)} caracteres y supera el límite de 280."
        )

    img_path = _resolve_image_path(ruta_imagen)
    if not img_path.is_file():
        raise FileNotFoundError(f"No se encontró la imagen en: {ruta_imagen}")

    if dry_run:
        return {
            "status": "dry_run",
            "imagen": img_path.as_posix(),
            "longitud": str(len(texto_limpio)),
            "texto": texto_limpio,
        }

    api_key, api_secret, access_token, access_token_secret = _load_x_credentials()

    # 1. Subida de media mediante API v1.1 (OAuth 1.0a User Context)
    auth = tweepy.OAuth1UserHandler(
        api_key,
        api_secret,
        access_token,
        access_token_secret,
    )
    api_v1 = tweepy.API(auth)
    media = api_v1.media_upload(filename=str(img_path))

    # 2. Creación del tweet mediante API v2 (compatible con Free Tier)
    client_v2 = tweepy.Client(
        consumer_key=api_key,
        consumer_secret=api_secret,
        access_token=access_token,
        access_token_secret=access_token_secret,
    )
    response = client_v2.create_tweet(
        text=texto_limpio,
        media_ids=[media.media_id],
    )
    tweet_id = str(response.data["id"])
    tweet_url = f"https://x.com/i/web/status/{tweet_id}"

    return {
        "status": "published",
        "tweet_id": tweet_id,
        "url": tweet_url,
        "imagen": img_path.as_posix(),
    }


def _cargar_caption_desde_guion(ruta_guion: Path) -> str:
    if not ruta_guion.is_file():
        raise FileNotFoundError(f"No existe el archivo de guion en: {ruta_guion}")
    data = json.loads(ruta_guion.read_text(encoding="utf-8"))
    caption = str(data.get("caption_x", "")).strip()
    if not caption:
        raise ValueError(f"El archivo {ruta_guion} no contiene un campo 'caption_x' válido.")
    return caption


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publica en X (Twitter) una infografía aprobada manualmente."
    )
    parser.add_argument(
        "--imagen",
        required=True,
        help="Ruta del archivo PNG final renderizado con Playwright.",
    )
    parser.add_argument(
        "--texto",
        default=None,
        help="Texto del tweet (máximo 280 caracteres).",
    )
    parser.add_argument(
        "--desde-guion",
        action="store_true",
        help="Usa automáticamente el campo caption_x de output/ultimo_guion.json.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Valida imagen y longitud del texto sin publicar realmente en X.",
    )
    args = parser.parse_args()

    texto = args.texto
    if not texto and args.desde_guion:
        texto = _cargar_caption_desde_guion(BASE_DIR / "output" / "ultimo_guion.json")

    if not texto:
        parser.error("Debes pasar --texto '...' o usar --desde-guion.")

    resultado = publicar_en_x(
        ruta_imagen=args.imagen,
        texto=texto,
        dry_run=args.dry_run,
    )

    if resultado["status"] == "dry_run":
        print(
            f"✅ [DRY_RUN] Validación correcta ({resultado['longitud']}/280 caracteres). "
            f"Imagen lista: {resultado['imagen']}"
        )
    else:
        print(f"🚀 Publicado en X con éxito: {resultado['url']} (ID: {resultado['tweet_id']})")


if __name__ == "__main__":
    main()
