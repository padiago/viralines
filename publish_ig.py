"""Weekly Instagram Carousel publisher using Instagram Graph API v21.0.

Reads queued .jpg infographics from ig_queue/ (2 to 10 items), publishes them
as a single Instagram Carousel via GitHub raw URLs, cleans up published files
and ig_queue/queue.json, and sends a Telegram confirmation.
"""

import argparse
import json
import logging
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from telegram_utils import enviar_texto_telegram

BASE_DIR = Path(__file__).resolve().parent
IG_QUEUE_DIR = BASE_DIR / "ig_queue"
IG_QUEUE_FILE = IG_QUEUE_DIR / "queue.json"

GRAPH_API_BASE = "https://graph.facebook.com/v21.0"
DEFAULT_RAW_BASE_URL = "https://raw.githubusercontent.com/padiago/viralines/main/ig_queue"
MIN_CAROUSEL_ITEMS = 2
MAX_CAROUSEL_ITEMS = 10
POLL_TIMEOUT_SECONDS = 60
POLL_INTERVAL_SECONDS = 3

load_dotenv(BASE_DIR / ".env", override=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("publish_ig")


def _is_dry_run(cli_dry_run: bool) -> bool:
    if cli_dry_run:
        return True
    return (os.getenv("DRY_RUN") or "false").strip().lower() in (
        "1",
        "true",
        "yes",
        "si",
        "sí",
    )


def _load_queue_metadata(queue_file: Path = IG_QUEUE_FILE) -> list:
    if not queue_file.is_file():
        return []
    try:
        data = json.loads(queue_file.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except Exception as exc:
        logger.warning("Could not read %s (%s); proceeding without titles.", queue_file.name, exc)
    return []


def build_weekly_caption(published_files: list[Path], queue_entries: list) -> str:
    """Builds a concise deadpan English weekly archive caption listing queued titles."""
    titles_by_file: dict[str, str] = {}
    fallback_titles: list[str] = []

    for entry in queue_entries:
        if isinstance(entry, dict):
            filename = str(entry.get("file", "")).strip()
            titulo = str(entry.get("titulo", "")).strip()
            if filename and titulo:
                titles_by_file[filename] = titulo
            elif titulo:
                fallback_titles.append(titulo)
        elif isinstance(entry, str) and entry.strip():
            fallback_titles.append(entry.strip())

    selected_titles: list[str] = []
    for idx, jpg_path in enumerate(published_files):
        title = titles_by_file.get(jpg_path.name)
        if not title and idx < len(fallback_titles):
            title = fallback_titles[idx]
        if title:
            selected_titles.append(title)

    lines = [
        "Weekly Diagrammatic Archive.",
        "Peer-reviewed (allegedly).",
    ]
    if selected_titles:
        lines.append("")
        for num, title in enumerate(selected_titles, start=1):
            lines.append(f"{num:02d}. {title}")

    lines.extend(["", "Save for your next unnecessary meeting."])
    return "\n".join(lines)[:2200]


def _create_child_container(
    ig_user_id: str,
    access_token: str,
    image_url: str,
) -> str:
    url = f"{GRAPH_API_BASE}/{ig_user_id}/media"
    resp = requests.post(
        url,
        data={
            "image_url": image_url,
            "is_carousel_item": "true",
            "access_token": access_token,
        },
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Failed to create IG child container for {image_url} ({resp.status_code}): {resp.text}"
        )
    container_id = str(resp.json().get("id") or "").strip()
    if not container_id:
        raise RuntimeError(f"IG child container response missing id: {resp.text}")
    return container_id


def _create_carousel_container(
    ig_user_id: str,
    access_token: str,
    child_ids: list[str],
    caption: str,
) -> str:
    url = f"{GRAPH_API_BASE}/{ig_user_id}/media"
    resp = requests.post(
        url,
        data={
            "media_type": "CAROUSEL",
            "children": ",".join(child_ids),
            "caption": caption,
            "access_token": access_token,
        },
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Failed to create IG carousel container ({resp.status_code}): {resp.text}"
        )
    carousel_id = str(resp.json().get("id") or "").strip()
    if not carousel_id:
        raise RuntimeError(f"IG carousel container response missing id: {resp.text}")
    return carousel_id


def _poll_container_until_finished(
    container_id: str,
    access_token: str,
    timeout_seconds: int = POLL_TIMEOUT_SECONDS,
    poll_interval: int = POLL_INTERVAL_SECONDS,
) -> None:
    url = f"{GRAPH_API_BASE}/{container_id}"
    deadline = time.monotonic() + timeout_seconds

    while True:
        resp = requests.get(
            url,
            params={"fields": "status_code,status", "access_token": access_token},
            timeout=30,
        )
        if resp.status_code != 200:
            raise RuntimeError(
                f"Failed to poll IG container {container_id} ({resp.status_code}): {resp.text}"
            )
        payload = resp.json()
        status_code = str(payload.get("status_code") or "").upper()
        logger.info("IG carousel container %s status: %s", container_id, status_code or payload)

        if status_code == "FINISHED":
            return
        if status_code in ("ERROR", "EXPIRED"):
            raise RuntimeError(
                f"IG carousel container {container_id} failed with status {status_code}: {payload}"
            )
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Timed out after {timeout_seconds}s waiting for IG container {container_id} (last status: {status_code})."
            )
        time.sleep(poll_interval)


def _publish_carousel_container(
    ig_user_id: str,
    access_token: str,
    creation_id: str,
) -> str:
    url = f"{GRAPH_API_BASE}/{ig_user_id}/media_publish"
    resp = requests.post(
        url,
        data={
            "creation_id": creation_id,
            "access_token": access_token,
        },
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Failed to publish IG carousel {creation_id} ({resp.status_code}): {resp.text}"
        )
    media_id = str(resp.json().get("id") or "").strip()
    if not media_id:
        raise RuntimeError(f"IG media_publish response missing id: {resp.text}")
    return media_id


def _cleanup_published_queue(
    published_files: list[Path],
    queue_file: Path = IG_QUEUE_FILE,
) -> None:
    published_names = {p.name for p in published_files}
    for jpg_path in published_files:
        jpg_path.unlink(missing_ok=True)

    existing = _load_queue_metadata(queue_file)
    remaining = [
        entry
        for entry in existing
        if isinstance(entry, dict)
        and str(entry.get("file", "")).strip()
        and str(entry.get("file", "")).strip() not in published_names
    ]
    queue_file.parent.mkdir(parents=True, exist_ok=True)
    queue_file.write_text(
        json.dumps(remaining, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def publicar_carrusel_ig(
    queue_dir: Path = IG_QUEUE_DIR,
    dry_run: bool = False,
) -> dict[str, object]:
    """Publishes 2-10 queued JPG infographics as a weekly Instagram Carousel."""
    queue_file = queue_dir / "queue.json"
    jpg_files = sorted(queue_dir.glob("*.jpg")) if queue_dir.is_dir() else []

    if len(jpg_files) < MIN_CAROUSEL_ITEMS:
        logger.info(
            "Only %d JPG(s) in %s (minimum %d required for an Instagram Carousel). Exiting cleanly.",
            len(jpg_files),
            queue_dir.as_posix(),
            MIN_CAROUSEL_ITEMS,
        )
        return {"status": "skipped_too_few", "count": len(jpg_files)}

    selected_files = jpg_files[:MAX_CAROUSEL_ITEMS]
    queue_entries = _load_queue_metadata(queue_file)
    raw_base = (os.getenv("IG_GITHUB_RAW_BASE") or DEFAULT_RAW_BASE_URL).strip().rstrip("/")
    image_urls = [f"{raw_base}/{jpg.name}" for jpg in selected_files]
    caption = build_weekly_caption(selected_files, queue_entries)

    if _is_dry_run(dry_run):
        logger.info(
            "[DRY_RUN] Would publish %d slides to Instagram.\nURLs: %s\nCaption:\n%s",
            len(selected_files),
            image_urls,
            caption,
        )
        return {
            "status": "dry_run",
            "count": len(selected_files),
            "image_urls": image_urls,
            "caption": caption,
        }

    ig_user_id = (os.getenv("IG_USER_ID") or "").strip()
    ig_access_token = (os.getenv("IG_ACCESS_TOKEN") or "").strip()
    if not ig_user_id or not ig_access_token:
        raise RuntimeError(
            "Missing IG_USER_ID or IG_ACCESS_TOKEN in environment/.env."
        )

    logger.info("Creating %d child containers on Instagram Graph API v21.0...", len(selected_files))
    child_ids = [
        _create_child_container(ig_user_id, ig_access_token, img_url)
        for img_url in image_urls
    ]

    logger.info("Creating parent CAROUSEL container with %d children...", len(child_ids))
    carousel_id = _create_carousel_container(
        ig_user_id=ig_user_id,
        access_token=ig_access_token,
        child_ids=child_ids,
        caption=caption,
    )

    _poll_container_until_finished(
        container_id=carousel_id,
        access_token=ig_access_token,
    )

    published_id = _publish_carousel_container(
        ig_user_id=ig_user_id,
        access_token=ig_access_token,
        creation_id=carousel_id,
    )
    logger.info("Published Instagram Carousel successfully! Media ID: %s", published_id)

    _cleanup_published_queue(selected_files, queue_file=queue_file)

    tg_msg = (
        f"📸 Weekly Instagram Carousel published ({len(selected_files)} slides).\n"
        f"Instagram Media ID: {published_id}"
    )
    tg_status = enviar_texto_telegram(tg_msg)
    logger.info("Telegram confirmation: %s", tg_status)

    return {
        "status": "published",
        "media_id": published_id,
        "count": len(selected_files),
        "files": [p.name for p in selected_files],
        "telegram": tg_status,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publish queued cursed infographics as a weekly Instagram Carousel."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate queue, URLs, and caption without calling Instagram Graph API.",
    )
    args = parser.parse_args()
    publicar_carrusel_ig(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
