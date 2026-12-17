import os
import re
import socket
import time
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

VIDEO_EXTS = {
    ".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".flv", ".3gp", ".ts", ".wmv",
}
AUDIO_EXTS = {
    ".mp3", ".m4a", ".wav", ".opus", ".ogg", ".flac", ".aac", ".wma", ".amr",
}
IMAGE_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp",
}

_INVALID_NAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_MULTI_SPACE = re.compile(r"\s+")


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def format_size(num_bytes: Optional[float]) -> str:
    if num_bytes is None:
        return "—"
    try:
        n = float(num_bytes)
    except Exception:
        return "—"
    if n < 0:
        return "—"
    units = ["B", "KB", "MB", "GB", "TB"]
    idx = 0
    while n >= 1024 and idx < len(units) - 1:
        n /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(n)} {units[idx]}"
    return f"{n:.2f} {units[idx]}"


def format_speed(bytes_per_sec: Optional[float]) -> str:
    if not bytes_per_sec or bytes_per_sec <= 0:
        return "—"
    return f"{format_size(bytes_per_sec)}/s"


def format_eta(seconds: Optional[int]) -> str:
    if seconds is None or seconds < 0:
        return "—"
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}s"
    mins, sec = divmod(seconds, 60)
    if mins < 60:
        return f"{mins}m {sec}s"
    hours, mins = divmod(mins, 60)
    return f"{hours}h {mins}m"


def sanitize_filename(name: str, fallback: str = "smstudio_file") -> str:
    name = (name or "").strip()
    name = _INVALID_NAME_CHARS.sub("_", name)
    name = _MULTI_SPACE.sub(" ", name)
    name = name.strip(" .\t\r\n")

    if not name:
        return fallback

    p = Path(name)
    stem = p.stem if p.suffix else name
    suffix = p.suffix if p.suffix else ""

    if len(stem) > 140:
        stem = stem[:140].rstrip(" ._-")
    if not stem:
        stem = fallback

    clean = f"{stem}{suffix}"
    if clean in {".", ".."} or clean.startswith("."):
        clean = fallback + clean
    return clean


def media_kind_from_ext(path_or_name: str) -> str:
    ext = Path(path_or_name).suffix.lower()
    if ext in VIDEO_EXTS:
        return "video"
    if ext in AUDIO_EXTS:
        return "audio"
    if ext in IMAGE_EXTS:
        return "image"
    return "other"


def guess_platform(url: str) -> str:
    try:
        host = (urlparse(url).netloc or "").lower()
    except Exception:
        host = ""
    host = host.replace("www.", "").replace("m.", "")
    mapping = {
        "youtube.com": "YouTube",
        "youtu.be": "YouTube",
        "facebook.com": "Facebook",
        "fb.watch": "Facebook",
        "tiktok.com": "TikTok",
        "instagram.com": "Instagram",
        "twitter.com": "X (Twitter)",
        "x.com": "X (Twitter)",
        "soundcloud.com": "SoundCloud",
        "vimeo.com": "Vimeo",
        "dailymotion.com": "Dailymotion",
        "pinterest.com": "Pinterest",
    }
    for key, label in mapping.items():
        if host.endswith(key) or host == key:
            return label
    if host:
        return host
    return "Generic"


def is_direct_media_url(url: str) -> bool:
    try:
        path = urlparse(url).path.lower()
    except Exception:
        return False
    ext = Path(path).suffix.lower()
    return ext in VIDEO_EXTS or ext in AUDIO_EXTS


def get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        finally:
            s.close()
        if ip:
            return ip
    except Exception:
        pass
    try:
        hostname_ip = socket.gethostbyname(socket.gethostname())
        if hostname_ip:
            return hostname_ip
    except Exception:
        pass
    return "127.0.0.1"


def print_terminal_qr(text: str) -> None:
    try:
        import qrcode
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=1,
            border=1,
        )
        qr.add_data(text)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
    except Exception:
        print(f"[QR unavailable] Open manually: {text}")


def now_ts() -> float:
    return time.time()
