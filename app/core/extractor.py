import os
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from app.schemas import FormatOption, MediaInfo
from app.utils.helpers import (
    guess_platform,
    is_direct_media_url,
    media_kind_from_ext,
    sanitize_filename,
)

BROWSER_UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36"
)


class ExtractionError(Exception):
    pass


def _format_filesize(fmt: Dict[str, Any]) -> Optional[int]:
    for key in ("filesize", "filesize_approx"):
        val = fmt.get(key)
        if isinstance(val, (int, float)) and val > 0:
            return int(val)
    return None


def _pick_thumbnail(info: Dict[str, Any]) -> Optional[str]:
    thumb = info.get("thumbnail")
    if thumb:
        return thumb
    thumbs = info.get("thumbnails") or []
    if isinstance(thumbs, list) and thumbs:
        valid = [t for t in thumbs if isinstance(t, dict) and t.get("url")]
        if valid:
            valid.sort(
                key=lambda t: (t.get("width") or 0) * (t.get("height") or 0),
                reverse=True,
            )
            return valid[0].get("url")
    return None


def probe_direct_url(url: str) -> Optional[Dict[str, Any]]:
    if not is_direct_media_url(url):
        return None
    headers = {"User-Agent": BROWSER_UA, "Accept": "*/*"}
    try:
        req = urllib.request.Request(url, method="HEAD", headers=headers)
        with urllib.request.urlopen(req, timeout=12) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            clen = resp.headers.get("Content-Length")
            size = int(clen) if clen and clen.isdigit() else None
            accept_ranges = (resp.headers.get("Accept-Ranges") or "").lower()
            return {
                "content_type": ctype,
                "size": size,
                "supports_ranges": "bytes" in accept_ranges,
                "final_url": resp.geturl(),
            }
    except Exception:
        try:
            hdrs = dict(headers)
            hdrs["Range"] = "bytes=0-0"
            req = urllib.request.Request(url, method="GET", headers=hdrs)
            with urllib.request.urlopen(req, timeout=12) as resp:
                ctype = (resp.headers.get("Content-Type") or "").lower()
                crange = resp.headers.get("Content-Range") or ""
                accept_ranges = (resp.headers.get("Accept-Ranges") or "").lower()
                size = None
                if "/" in crange:
                    tail = crange.split("/")[-1].strip()
                    if tail.isdigit():
                        size = int(tail)
                return {
                    "content_type": ctype,
                    "size": size,
                    "supports_ranges": ("bytes" in accept_ranges) or bool(crange),
                    "final_url": resp.geturl(),
                }
        except Exception:
            return None


def _build_direct_media(url: str) -> Optional[MediaInfo]:
    info = probe_direct_url(url)
    if info is None:
        return None

    parsed = urlparse(info.get("final_url") or url)
    fname = Path(parsed.path).name or "direct_file"
    ext = Path(fname).suffix.lower().lstrip(".")
    kind = media_kind_from_ext(fname)
    size = info.get("size")
    title = sanitize_filename(Path(fname).stem, fallback="Direct Media")

    options: List[FormatOption] = []

    if kind == "video":
        options.append(
            FormatOption(
                id="direct_video",
                label=f"Original Video ({ext.upper() or 'FILE'})",
                kind="video",
                ext=ext or "mp4",
                filesize=size,
                format_selector="DIRECT",
                note="Multi-connection direct download" if info.get("supports_ranges") else "Direct download from link",
            )
        )
        options.append(
            FormatOption(
                id="direct_mp3",
                label="MP3 Audio (192 kbps)",
                kind="audio",
                ext="mp3",
                bitrate=192,
                format_selector="DIRECT",
                note="Extract audio from direct video link",
            )
        )
    elif kind == "audio":
        options.append(
            FormatOption(
                id="direct_audio",
                label=f"Original Audio ({ext.upper() or 'FILE'})",
                kind="audio",
                ext=ext or "mp3",
                filesize=size,
                format_selector="DIRECT",
                note="Multi-connection direct download" if info.get("supports_ranges") else "Direct download from link",
            )
        )
        options.append(
            FormatOption(
                id="direct_m4a",
                label="M4A Audio",
                kind="audio",
                ext="m4a",
                format_selector="DIRECT",
                note="Remux/convert audio to M4A",
            )
        )
    else:
        options.append(
            FormatOption(
                id="direct_file",
                label=f"Original File ({ext.upper() or 'FILE'})",
                kind="file",
                ext=ext or "bin",
                filesize=size,
                format_selector="DIRECT",
                note="Direct file download",
            )
        )

    return MediaInfo(
        url=info.get("final_url") or url,
        title=title,
        platform=guess_platform(url),
        thumbnail=None,
        duration=None,
        uploader=None,
        is_audio=(kind == "audio"),
        source="direct",
        options=options,
    )


def _extract_once(url: str, ydl_opts: Dict[str, Any]) -> Dict[str, Any]:
    import yt_dlp

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(url, download=False)


def _extract_with_ytdlp(url: str) -> Optional[MediaInfo]:
    try:
        import yt_dlp  # noqa: F401
    except Exception as exc:
        raise ExtractionError(
            "yt-dlp ইনস্টল নেই। Termux-এ চালান: pip install -U yt-dlp"
        ) from exc

    base_opts: Dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "extract_flat": False,
        "nocheckcertificate": True,
        "geo_bypass": True,
        "cachedir": False,
        "http_headers": {
            "User-Agent": BROWSER_UA,
            "Accept-Language": "en-US,en;q=0.9",
        },
    }

    fast_opts = dict(base_opts)
    fast_opts["extractor_args"] = {
        "youtube": {"player_client": ["ios", "android", "web_safari"]}
    }

    info: Optional[Dict[str, Any]] = None
    last_exc: Optional[Exception] = None

    for opts in (fast_opts, base_opts):
        try:
            info = _extract_once(url, opts)
            break
        except Exception as exc:
            last_exc = exc
            continue

    if info is None:
        msg = str(last_exc or "Unknown error")
        low = msg.lower()
        if "unsupported url" in low:
            raise ExtractionError(
                "এই লিংকটি সাপোর্ট করছে না। অন্য লিংক চেষ্টা করুন বা সরাসরি ফাইল লিংক দিন।"
            )
        if "sign in" in low or "login" in low or "cookies" in low:
            raise ExtractionError(
                "এই কনটেন্টের জন্য লগইন/কুকিজ দরকার হতে পারে। পাবলিক লিংক চেষ্টা করুন।"
            )
        if "private" in low:
            raise ExtractionError("ভিডিওটি প্রাইভেট বা রেস্ট্রিক্টেড।")
        raise ExtractionError(f"লিংক বিশ্লেষণ ব্যর্থ: {msg[:200]}")

    if not info:
        raise ExtractionError("কোনো মিডিয়া তথ্য পাওয়া যায়নি।")

    if info.get("_type") in {"playlist", "multi_video"}:
        entries = info.get("entries") or []
        first = next((e for e in entries if isinstance(e, dict)), None)
        if not first:
            raise ExtractionError("প্লেলিস্টে কোনো ভিডিও পাওয়া যায়নি।")
        info = first

    formats = info.get("formats") or []
    video_formats = [
        f
        for f in formats
        if isinstance(f, dict)
        and (f.get("vcodec") not in (None, "none"))
        and isinstance(f.get("height"), (int, float))
        and f.get("height", 0) > 0
    ]
    audio_formats = [
        f
        for f in formats
        if isinstance(f, dict)
        and (f.get("acodec") not in (None, "none"))
        and (f.get("vcodec") in (None, "none"))
    ]

    heights = sorted(
        {int(f["height"]) for f in video_formats if f.get("height")}, reverse=True
    )
    heights = [h for h in heights if h >= 144]
    if len(heights) > 10:
        keep = heights[:8]
        if heights[-1] not in keep:
            keep.append(heights[-1])
        heights = keep

    best_audio_size = None
    if audio_formats:
        sized = [f for f in audio_formats if _format_filesize(f)]
        if sized:
            sized.sort(key=lambda f: _format_filesize(f) or 0, reverse=True)
            best_audio_size = _format_filesize(sized[0])

    options: List[FormatOption] = []

    if video_formats:
        options.append(
            FormatOption(
                id="video_best",
                label="Best Video (Auto)",
                kind="video",
                ext="mp4",
                format_selector=(
                    "bestvideo[ext=mp4]+bestaudio[ext=m4a]/"
                    "bestvideo+bestaudio/best"
                ),
                note="Highest available quality",
            )
        )

        for h in heights:
            v_candidates = [f for f in video_formats if int(f.get("height", 0)) == h]
            v_candidates.sort(key=lambda f: _format_filesize(f) or 0, reverse=True)
            v_size = _format_filesize(v_candidates[0]) if v_candidates else None
            est = None
            if v_size is not None or best_audio_size is not None:
                est = (v_size or 0) + (best_audio_size or 0)
                if est == 0:
                    est = None

            label = f"{h}p MP4"
            if h >= 2160:
                label += " (4K)"
            elif h >= 1440:
                label += " (2K)"
            elif h >= 1080:
                label += " (Full HD)"
            elif h >= 720:
                label += " (HD)"

            options.append(
                FormatOption(
                    id=f"video_{h}",
                    label=label,
                    kind="video",
                    ext="mp4",
                    height=h,
                    filesize=est,
                    format_selector=(
                        f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
                        f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"
                    ),
                    note="Video + Audio merged",
                )
            )

    abr = None
    if audio_formats:
        abrs = [
            f.get("abr")
            for f in audio_formats
            if isinstance(f.get("abr"), (int, float))
        ]
        if abrs:
            abr = float(max(abrs))

    options.append(
        FormatOption(
            id="audio_m4a",
            label="M4A Audio (Original/Best)",
            kind="audio",
            ext="m4a",
            filesize=best_audio_size,
            bitrate=abr,
            format_selector="bestaudio[ext=m4a]/bestaudio/best",
            note="Keep original audio quality",
        )
    )

    for kbps in (320, 192, 128):
        options.append(
            FormatOption(
                id=f"audio_mp3_{kbps}",
                label=f"MP3 Audio ({kbps} kbps)",
                kind="audio",
                ext="mp3",
                bitrate=float(kbps),
                format_selector="bestaudio/best",
                note=f"Convert to MP3 {kbps}kbps",
            )
        )

    if not options:
        raise ExtractionError(
            "এই লিংক থেকে কোনো ডাউনলোডযোগ্য ফরম্যাট পাওয়া যায়নি।"
        )

    title_raw = info.get("title") or "Untitled Media"
    title = sanitize_filename(str(title_raw), fallback="Untitled Media")
    platform = guess_platform(url)
    is_audio_only = (not video_formats) or info.get("vcodec") == "none"

    duration = info.get("duration")
    if isinstance(duration, (int, float)):
        duration = float(duration)
    else:
        duration = None

    return MediaInfo(
        url=url,
        title=title,
        platform=platform,
        thumbnail=_pick_thumbnail(info),
        duration=duration,
        uploader=info.get("uploader") or info.get("channel"),
        is_audio=bool(is_audio_only),
        source="yt-dlp",
        options=options,
    )


def analyze_url(url: str) -> MediaInfo:
    clean = (url or "").strip()
    if not clean:
        raise ExtractionError("লিংক দিন।")
    if not (clean.startswith("http://") or clean.startswith("https://")):
        raise ExtractionError("সঠিক http/https লিংক দিন।")

    direct = _build_direct_media(clean)
    if direct is not None:
        return direct

    return _extract_with_ytdlp(clean)
