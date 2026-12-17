import json
import platform
import re
import shutil
import subprocess
import sys
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.config import (
    APP_NAME,
    DOWNLOAD_DIR,
    SETTINGS_FILE,
    VERSION,
)
from app.core.downloader import download_manager
from app.schemas import AppSettings, AppSettingsUpdate, SimpleResponse, SystemInfo

router = APIRouter(prefix="/api", tags=["system"])

DEFAULTS = {"default_quality": "best", "max_downloads": 2}


def _cmd_version(cmd: list[str], pattern: Optional[str] = None) -> Optional[str]:
    try:
        res = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=8,
            text=True,
        )
        out = (res.stdout or "").strip()
        if not out:
            return None
        first = out.splitlines()[0].strip()
        if pattern:
            m = re.search(pattern, out)
            if m:
                return m.group(1)
        return first[:120]
    except Exception:
        return None


def _ytdlp_version() -> Optional[str]:
    try:
        import yt_dlp
        return getattr(yt_dlp.version, "__version__", None) or "installed"
    except Exception:
        return None


def _read_settings() -> AppSettings:
    data = dict(DEFAULTS)
    try:
        if SETTINGS_FILE.exists():
            raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data.update({k: raw[k] for k in DEFAULTS if k in raw})
    except Exception:
        pass
    try:
        data["max_downloads"] = max(1, min(int(data.get("max_downloads", 2)), 6))
    except Exception:
        data["max_downloads"] = 2
    return AppSettings(**data)


def _save_settings(s: AppSettings) -> None:
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(s.model_dump_json(indent=2), encoding="utf-8")
    except Exception:
        pass


@router.get("/system/info", response_model=SystemInfo)
def system_info():
    ffmpeg_ver = _cmd_version(["ffmpeg", "-version"], r"ffmpeg version (\S+)")
    ffprobe_ver = _cmd_version(["ffprobe", "-version"], r"ffprobe version (\S+)")
    aria_ver = _cmd_version(["aria2c", "--version"], r"aria2 version (\S+)")

    return SystemInfo(
        app=APP_NAME,
        version=VERSION,
        python=platform.python_version(),
        yt_dlp=_ytdlp_version(),
        ffmpeg=ffmpeg_ver if shutil.which("ffmpeg") else None,
        ffprobe=ffprobe_ver if shutil.which("ffprobe") else None,
        aria2c=aria_ver if shutil.which("aria2c") else None,
        download_dir=str(DOWNLOAD_DIR),
        platform=f"{platform.system()} {platform.machine()}",
    )


@router.post("/system/update-ytdlp", response_model=SimpleResponse)
def update_ytdlp():
    try:
        res = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=120,
            text=True,
        )
        tail = (res.stdout or "").strip()[-500:]
        if res.returncode != 0:
            raise HTTPException(status_code=500, detail=f"Update failed: {tail}")
        ver = _ytdlp_version() or "updated"
        return SimpleResponse(ok=True, message=f"yt-dlp updated to {ver}")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Update error: {exc}")


@router.get("/settings", response_model=AppSettings)
def get_settings():
    return _read_settings()


@router.post("/settings", response_model=AppSettings)
def update_settings(req: AppSettingsUpdate):
    current = _read_settings()
    updates = {}
    if req.default_quality is not None:
        q = str(req.default_quality).strip()
        if q not in {"best", "1080", "720", "480", "audio"}:
            raise HTTPException(status_code=400, detail="Invalid default_quality")
        updates["default_quality"] = q
    if req.max_downloads is not None:
        try:
            val = max(1, min(int(req.max_downloads), 6))
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid max_downloads")
        updates["max_downloads"] = val

    merged = current.model_dump()
    merged.update(updates)
    saved = AppSettings(**merged)
    _save_settings(saved)

    if "max_downloads" in updates:
        try:
            download_manager.set_max_concurrent(saved.max_downloads)
        except Exception:
            pass

    return saved
