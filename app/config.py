import os
from pathlib import Path

APP_NAME = "SmStudio"
APP_TAGLINE = "Media Downloader & File Manager"
VERSION = "2.0.0"
PWA_ID = "/"

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

HISTORY_FILE = DATA_DIR / "history.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
THUMB_DIR = DATA_DIR / "thumbs"
THUMB_DIR.mkdir(parents=True, exist_ok=True)

HOST = os.environ.get("SMSTUDIO_HOST", "0.0.0.0")
PORT = int(os.environ.get("SMSTUDIO_PORT", "8080"))
MAX_CONCURRENT_DOWNLOADS = int(os.environ.get("SMSTUDIO_MAX_DOWNLOADS", "2"))

DEV_INFO = {
    "name": "Sm Mehmud",
    "tagline": "</> Sm Mehmud",
    "role": "Developer • SmStudio",
    "bio": "Building SmStudio — a self-hosted media downloader & file manager PWA.",
    "telegram": "https://t.me/SmMehmud18",
    "email": "sazidmehmudemail@gmail.com",
    "github": "https://github.com/sazidmehmud",
    "project": "https://github.com/sazidmehmud/SmStudio",
}


def _resolve_download_dir() -> Path:
    env_dir = os.environ.get("SMSTUDIO_DOWNLOAD_DIR")
    candidates = []
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.append(Path("/sdcard/SmStudio"))
    candidates.append(BASE_DIR / "downloads")

    for p in candidates:
        try:
            p.mkdir(parents=True, exist_ok=True)
            test = p / ".smstudio_write_test"
            test.write_text("ok", encoding="utf-8")
            test.unlink(missing_ok=True)
            return p.resolve()
        except Exception:
            continue

    fallback = BASE_DIR / "downloads"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback.resolve()


DOWNLOAD_DIR = _resolve_download_dir()
