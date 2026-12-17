import shutil
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import quote

from app.config import DOWNLOAD_DIR
from app.core.thumbnails import thumbnail_url_for
from app.schemas import FileItem, FilesResponse
from app.utils.helpers import format_size, media_kind_from_ext, sanitize_filename


DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)


def get_download_dir() -> Path:
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return DOWNLOAD_DIR.resolve()


def safe_resolve(name: str) -> Optional[Path]:
    if not name or "\x00" in name:
        return None
    raw = name.strip()
    if not raw or raw in {".", ".."}:
        return None
    if "/" in raw or "\\" in raw:
        return None

    base = get_download_dir()
    candidate = (base / raw).resolve()
    try:
        candidate.relative_to(base)
    except ValueError:
        return None

    if candidate == base:
        return None
    return candidate


def unique_destination(filename: str) -> Path:
    base = get_download_dir()
    safe_name = sanitize_filename(filename)
    candidate = base / safe_name
    if not candidate.exists():
        return candidate

    stem = candidate.stem
    suffix = candidate.suffix
    idx = 1
    while True:
        alt = base / f"{stem}_{idx}{suffix}"
        if not alt.exists():
            return alt
        idx += 1


def stream_url_for(name: str) -> str:
    return f"/api/files/stream/{quote(name)}"


def list_files() -> FilesResponse:
    base = get_download_dir()
    items: List[FileItem] = []
    try:
        entries = list(base.iterdir())
    except Exception:
        entries = []

    for p in entries:
        if not p.is_file():
            continue
        if p.name.startswith("."):
            continue
        try:
            stat = p.stat()
            kind = media_kind_from_ext(p.name)
            thumb_url = None
            if kind in {"video", "audio"}:
                thumb_url = thumbnail_url_for(p.name)
            items.append(
                FileItem(
                    name=p.name,
                    size=stat.st_size,
                    mtime=stat.st_mtime,
                    ext=p.suffix.lower().lstrip("."),
                    kind=kind,
                    thumbnail=thumb_url,
                    stream_url=stream_url_for(p.name),
                )
            )
        except Exception:
            continue

    items.sort(key=lambda x: x.mtime, reverse=True)
    return FilesResponse(directory=str(base), files=items)


def delete_file(name: str) -> Tuple[bool, str]:
    path = safe_resolve(name)
    if path is None:
        return False, "Invalid file name"
    if not path.exists() or not path.is_file():
        return False, "File not found"
    try:
        path.unlink()
        return True, "File deleted"
    except Exception as exc:
        return False, f"Delete failed: {exc}"


def rename_file(name: str, new_name: str) -> Tuple[bool, str, Optional[str]]:
    path = safe_resolve(name)
    if path is None:
        return False, "Invalid file name", None
    if not path.exists() or not path.is_file():
        return False, "File not found", None

    clean_new = sanitize_filename(new_name, fallback=path.stem)
    if not Path(clean_new).suffix and path.suffix:
        clean_new = f"{clean_new}{path.suffix}"

    dest = safe_resolve(clean_new)
    if dest is None:
        return False, "Invalid new name", None
    if dest.exists() and dest != path:
        return False, "A file with that name already exists", None

    try:
        path.rename(dest)
        return True, "Renamed", dest.name
    except Exception as exc:
        return False, f"Rename failed: {exc}", None


def storage_stats() -> dict:
    base = get_download_dir()
    count = 0
    total = 0
    try:
        for p in base.iterdir():
            if p.is_file() and not p.name.startswith("."):
                try:
                    total += p.stat().st_size
                    count += 1
                except Exception:
                    continue
    except Exception:
        pass

    free = None
    disk_total = None
    disk_used = None
    disk_percent = 0.0
    try:
        usage = shutil.disk_usage(base)
        free = usage.free
        disk_total = usage.total
        disk_used = usage.used
        if disk_total and disk_total > 0:
            disk_percent = round((disk_used / disk_total) * 100.0, 2)
    except Exception:
        pass

    return {
        "directory": str(base),
        "file_count": count,
        "total_bytes": total,
        "total_human": format_size(total),
        "free_bytes": free,
        "free_human": format_size(free) if free is not None else None,
        "disk_total_bytes": disk_total,
        "disk_used_bytes": disk_used,
        "disk_free_bytes": free,
        "disk_percent": disk_percent,
    }
