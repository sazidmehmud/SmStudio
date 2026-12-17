import hashlib
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from app.config import THUMB_DIR
from app.utils.helpers import media_kind_from_ext

_THUMB_LOCK = threading.Lock()


def _has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def _has_ffprobe() -> bool:
    return shutil.which("ffprobe") is not None


def thumb_cache_path(file_path: Path) -> Path:
    try:
        st = file_path.stat()
        key = f"{file_path.name}:{st.st_size}:{int(st.st_mtime)}"
    except Exception:
        key = file_path.name
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()[:16]
    return THUMB_DIR / f"{digest}.jpg"


def thumbnail_url_for(name: str) -> str:
    return f"/api/files/thumb/{quote(name)}"


def _run(cmd, timeout=25) -> bool:
    try:
        res = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
        return res.returncode == 0
    except Exception:
        return False


def ensure_thumbnail(file_path: Path) -> Optional[Path]:
    if not file_path.exists() or not file_path.is_file():
        return None
    if not _has_ffmpeg():
        return None

    kind = media_kind_from_ext(file_path.name)
    if kind not in {"video", "audio"}:
        return None

    out_path = thumb_cache_path(file_path)
    if out_path.exists() and out_path.stat().st_size > 0:
        return out_path

    with _THUMB_LOCK:
        if out_path.exists() and out_path.stat().st_size > 0:
            return out_path
        THUMB_DIR.mkdir(parents=True, exist_ok=True)
        tmp = out_path.with_suffix(".tmp.jpg")

        if kind == "video":
            ok = _run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-ss", "2", "-i", str(file_path),
                "-frames:v", "1",
                "-vf", "scale='min(480,iw)':-2",
                "-q:v", "4",
                str(tmp),
            ])
            if not ok or not tmp.exists() or tmp.stat().st_size == 0:
                ok = _run([
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-ss", "0.1", "-i", str(file_path),
                    "-frames:v", "1",
                    "-vf", "scale='min(480,iw)':-2",
                    "-q:v", "4",
                    str(tmp),
                ])
        else:
            # Try embedded album art (audio)
            ok = _run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(file_path),
                "-an", "-vcodec", "mjpeg",
                "-frames:v", "1",
                "-q:v", "4",
                str(tmp),
            ])

        if ok and tmp.exists() and tmp.stat().st_size > 0:
            try:
                tmp.replace(out_path)
                return out_path
            except Exception:
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
        else:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
    return None


def probe_media_meta(file_path: Path) -> dict:
    meta = {
        "duration": None,
        "width": None,
        "height": None,
        "codec": None,
        "audio_codec": None,
    }
    if not file_path.exists() or not _has_ffprobe():
        return meta
    try:
        res = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=codec_name,width,height:format=duration",
                "-of", "default=noprint_wrappers=1:nokey=0",
                str(file_path),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=15,
            text=True,
        )
        if res.returncode == 0 and res.stdout:
            for line in res.stdout.splitlines():
                if "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip()
                if k == "codec_name":
                    meta["codec"] = v
                elif k == "width":
                    meta["width"] = int(v) if v.isdigit() else None
                elif k == "height":
                    meta["height"] = int(v) if v.isdigit() else None
                elif k == "duration":
                    try:
                        meta["duration"] = float(v)
                    except Exception:
                        pass
    except Exception:
        pass
    return meta
