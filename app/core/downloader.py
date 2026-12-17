import concurrent.futures
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

from app.config import HISTORY_FILE, MAX_CONCURRENT_DOWNLOADS
from app.core.file_manager import get_download_dir, unique_destination
from app.schemas import DownloadTask, FormatOption
from app.utils.helpers import new_id, now_ts, sanitize_filename

BROWSER_UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36"
)

FRAGMENT_WORKERS = int(os.environ.get("SMSTUDIO_FRAGMENTS", "16"))
DIRECT_CONNECTIONS = int(os.environ.get("SMSTUDIO_DIRECT_CONNS", "8"))
DIRECT_MIN_MULTIPART = 2 * 1024 * 1024  # 2 MB
CHUNK_SIZE = 1024 * 1024  # 1 MB


class TaskCancelled(Exception):
    pass


def _has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def _has_aria2c() -> bool:
    return shutil.which("aria2c") is not None


def _smooth(prev: Optional[float], curr: float, alpha: float = 0.35) -> float:
    if curr <= 0:
        return prev or 0.0
    if not prev or prev <= 0:
        return curr
    return prev * (1.0 - alpha) + curr * alpha


def _run_ffmpeg(args: List[str], cancel_event: threading.Event) -> None:
    if not _has_ffmpeg():
        raise RuntimeError(
            "ffmpeg ইনস্টল নেই। Termux-এ চালান: pkg install ffmpeg -y"
        )

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + args

    with tempfile.TemporaryFile() as errf:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=errf,
        )
        try:
            while proc.poll() is None:
                if cancel_event.is_set():
                    proc.terminate()
                    try:
                        proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise TaskCancelled("Cancelled during processing")
                time.sleep(0.15)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

        if proc.returncode != 0:
            errf.seek(0)
            tail = (errf.read() or b"").decode("utf-8", errors="ignore")[-400:].strip()
            raise RuntimeError(
                f"ffmpeg ব্যর্থ (code {proc.returncode}): {tail}"
            )


def _find_largest_media_file(directory: Path) -> Optional[Path]:
    candidates: List[Tuple[int, Path]] = []
    try:
        entries = list(directory.iterdir())
    except Exception:
        return None

    for p in entries:
        if not p.is_file():
            continue
        low = p.name.lower()
        if low.endswith(".part") or low.endswith(".ytdl") or low.endswith(".tmp"):
            continue
        if ".temp." in low or ".part-" in low:
            continue
        try:
            candidates.append((p.stat().st_size, p))
        except Exception:
            continue

    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


class DownloadManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._tasks: Dict[str, DownloadTask] = {}
        self._task_options: Dict[str, FormatOption] = {}
        self._cancel_events: Dict[str, threading.Event] = {}
        self._queue: "queue.Queue[Optional[str]]" = queue.Queue()
        self._workers: List[threading.Thread] = []
        self._started = False
        self._last_save_ts = 0.0
        self.max_concurrent = max(1, int(MAX_CONCURRENT_DOWNLOADS))
        self._active_count = 0
        self._active_cond = threading.Condition()

    def start(self) -> None:
        try:
            from app.api.system import _read_settings
            saved = _read_settings()
            self.max_concurrent = max(1, min(int(saved.max_downloads), 6))
        except Exception:
            pass
        with self._lock:
            if self._started:
                return
            self._load_history_locked()
            self._started = True

        worker_count = max(4, self.max_concurrent)
        for i in range(worker_count):
            t = threading.Thread(
                target=self._worker_loop,
                name=f"smstudio-worker-{i}",
                daemon=True,
            )
            t.start()
            self._workers.append(t)

    def _load_history_locked(self) -> None:
        if not HISTORY_FILE.exists():
            return
        try:
            raw = HISTORY_FILE.read_text(encoding="utf-8")
            data = json.loads(raw)
        except Exception:
            return
        if not isinstance(data, list):
            return

        for item in data:
            if not isinstance(item, dict):
                continue
            try:
                task = DownloadTask(**item)
            except Exception:
                continue

            if task.status in {"queued", "downloading", "processing"}:
                task.status = "error"
                task.error = "Interrupted (app restarted)"
                task.speed = None
                task.eta = None

            self._tasks[task.id] = task
            kind = task.kind if task.kind in {"video", "audio", "file"} else "video"
            self._task_options[task.id] = FormatOption(
                id="restored",
                label="Restored",
                kind=kind,  # type: ignore[arg-type]
                ext=task.ext,
                height=task.height,
                bitrate=task.bitrate,
                format_selector=task.format_selector or "best",
            )

    def _save_history_locked(self) -> None:
        try:
            items = [t.model_dump() for t in self._tasks.values()]
            items.sort(key=lambda x: x.get("created_at", 0))
            items = items[-200:]

            HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp = HISTORY_FILE.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(items, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(tmp, HISTORY_FILE)
            self._last_save_ts = time.time()
        except Exception:
            pass

    def _update_task(
        self, task_id: str, save: bool = False, **fields
    ) -> Optional[DownloadTask]:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return None
            for k, v in fields.items():
                if hasattr(task, k):
                    setattr(task, k, v)
            task.updated_at = now_ts()
            if save or (time.time() - self._last_save_ts >= 2.0):
                self._save_history_locked()
            return task

    def add_download(
        self, url: str, title: Optional[str], option: FormatOption
    ) -> DownloadTask:
        clean_url = (url or "").strip()
        if not title:
            parsed = urlparse(clean_url)
            stem = Path(parsed.path).stem
            title = sanitize_filename(
                stem or "SmStudio Media", fallback="SmStudio Media"
            )
        else:
            title = sanitize_filename(title, fallback="SmStudio Media")

        task_id = new_id()
        ts = now_ts()
        source = (
            "direct"
            if (option.format_selector or "").upper() == "DIRECT"
            else "yt-dlp"
        )

        task = DownloadTask(
            id=task_id,
            url=clean_url,
            title=title,
            kind=option.kind,
            status="queued",
            progress=0.0,
            downloaded_bytes=0,
            total_bytes=option.filesize,
            created_at=ts,
            updated_at=ts,
            format_selector=option.format_selector,
            ext=option.ext,
            height=option.height,
            bitrate=option.bitrate,
            source=source,
        )

        with self._lock:
            self._tasks[task_id] = task
            self._task_options[task_id] = option
            self._cancel_events[task_id] = threading.Event()
            self._save_history_locked()

        self._queue.put(task_id)
        return task

    def list_tasks(self) -> List[DownloadTask]:
        with self._lock:
            tasks = list(self._tasks.values())
        tasks.sort(key=lambda t: t.created_at, reverse=True)
        return tasks

    def get_task(self, task_id: str) -> Optional[DownloadTask]:
        with self._lock:
            return self._tasks.get(task_id)

    def clear_history(self) -> Tuple[int, str]:
        with self._lock:
            removed = 0
            for tid in list(self._tasks.keys()):
                task = self._tasks.get(tid)
                if task is None:
                    continue
                if task.status in {"completed", "error", "cancelled"}:
                    del self._tasks[tid]
                    self._task_options.pop(tid, None)
                    self._cancel_events.pop(tid, None)
                    removed += 1
            if removed:
                self._save_history_locked()
            return removed, f"Cleared {removed} tasks"

    def delete_history_task(self, task_id: str) -> Tuple[bool, str]:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return False, "Task not found"
            if task.status in {"queued", "downloading", "processing"}:
                return False, "Cancel the active download first"
            del self._tasks[task_id]
            self._task_options.pop(task_id, None)
            self._cancel_events.pop(task_id, None)
            self._save_history_locked()
            return True, "Removed from download list"

    def cancel_task(self, task_id: str) -> Tuple[bool, str]:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return False, "Task not found"
            if task.status == "completed":
                return False, "Already completed"
            if task.status == "cancelled":
                return True, "Already cancelled"
            if task.status == "queued":
                task.status = "cancelled"
                task.error = "Cancelled by user"
                task.updated_at = now_ts()
                self._save_history_locked()
                return True, "Cancelled"
            ev = self._cancel_events.get(task_id)
            if ev is not None:
                ev.set()
            task.error = "Cancelling..."
            task.updated_at = now_ts()
            self._save_history_locked()
            return True, "Cancellation requested"

    def retry_task(
        self, task_id: str
    ) -> Tuple[bool, str, Optional[DownloadTask]]:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return False, "Task not found", None
            if task.status not in {"error", "cancelled"}:
                return False, "Only failed/cancelled tasks can be retried", None

            option = self._task_options.get(task_id)
            if option is None:
                kind = (
                    task.kind if task.kind in {"video", "audio", "file"} else "video"
                )
                option = FormatOption(
                    id="retry",
                    label="Retry",
                    kind=kind,  # type: ignore[arg-type]
                    ext=task.ext,
                    height=task.height,
                    bitrate=task.bitrate,
                    format_selector=task.format_selector or "best",
                )
                self._task_options[task_id] = option

            task.status = "queued"
            task.error = None
            task.progress = 0.0
            task.downloaded_bytes = 0
            task.speed = None
            task.eta = None
            task.filename = None
            task.updated_at = now_ts()
            self._cancel_events[task_id] = threading.Event()
            self._save_history_locked()
            snapshot = task.model_copy(deep=True)

        self._queue.put(task_id)
        return True, "Queued for retry", snapshot

    def set_max_concurrent(self, value: int) -> int:
        value = max(1, min(int(value), 6))
        with self._active_cond:
            self.max_concurrent = value
            self._active_cond.notify_all()
        return self.max_concurrent

    def _acquire_slot_for_task(self, task_id: str) -> bool:
        with self._active_cond:
            while self._active_count >= self.max_concurrent:
                task = self._tasks.get(task_id)
                if task is None or task.status != "queued":
                    return False
                self._active_cond.wait(timeout=0.25)
            self._active_count += 1
            return True

    def _release_slot(self) -> None:
        with self._active_cond:
            if self._active_count > 0:
                self._active_count -= 1
            self._active_cond.notify_all()

    def _worker_loop(self) -> None:
        while True:
            task_id = self._queue.get()
            if task_id is None:
                return
            acquired = False
            try:
                with self._lock:
                    task = self._tasks.get(task_id)
                    status = task.status if task else None
                if status == "queued":
                    acquired = self._acquire_slot_for_task(task_id)
                    if acquired:
                        self._process_task(task_id)
            except Exception:
                pass
            finally:
                if acquired:
                    self._release_slot()
                self._queue.task_done()

    def _process_task(self, task_id: str) -> None:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None or task.status != "queued":
                return
            option = self._task_options.get(task_id)
            if option is None:
                return
            cancel_event = self._cancel_events.get(task_id)
            if cancel_event is None:
                cancel_event = threading.Event()
                self._cancel_events[task_id] = cancel_event
            self._update_task(
                task_id,
                save=True,
                status="downloading",
                error=None,
                progress=0.0,
                downloaded_bytes=0,
                speed=None,
                eta=None,
                filename=None,
            )

        temp_dir = get_download_dir() / f".tmp_{task_id}"
        shutil.rmtree(temp_dir, ignore_errors=True)
        temp_dir.mkdir(parents=True, exist_ok=True)

        try:
            source_path: Optional[Path] = None

            if (
                task.source == "direct"
                or (option.format_selector or "").upper() == "DIRECT"
            ):
                parsed = urlparse(task.url)
                orig_ext = Path(parsed.path).suffix.lower()
                if not orig_ext or len(orig_ext) > 8:
                    orig_ext = ".bin"
                source_path = temp_dir / f"source{orig_ext}"
                self._download_direct(
                    task_id=task_id,
                    url=task.url,
                    dest_path=source_path,
                    cancel_event=cancel_event,
                    total_hint=option.filesize,
                )
            else:
                self._download_with_ytdlp(task, option, temp_dir, cancel_event)
                source_path = _find_largest_media_file(temp_dir)
                if source_path is None:
                    raise RuntimeError("ডাউনলোড হওয়া ফাইল পাওয়া যায়নি")

            if cancel_event.is_set():
                raise TaskCancelled("Cancelled by user")

            final_path = self._finalize_media(
                task, option, source_path, cancel_event
            )

            try:
                final_size = final_path.stat().st_size
            except Exception:
                final_size = task.total_bytes

            self._update_task(
                task_id,
                save=True,
                status="completed",
                progress=100.0,
                filename=final_path.name,
                downloaded_bytes=int(final_size or 0),
                total_bytes=int(final_size) if final_size else task.total_bytes,
                speed=None,
                eta=0,
                error=None,
            )

        except TaskCancelled:
            self._update_task(
                task_id,
                save=True,
                status="cancelled",
                error="Cancelled by user",
                speed=None,
                eta=None,
            )
        except Exception as exc:
            if cancel_event.is_set():
                self._update_task(
                    task_id,
                    save=True,
                    status="cancelled",
                    error="Cancelled by user",
                    speed=None,
                    eta=None,
                )
            else:
                self._update_task(
                    task_id,
                    save=True,
                    status="error",
                    error=str(exc)[:400],
                    speed=None,
                    eta=None,
                )
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            with self._lock:
                self._cancel_events.pop(task_id, None)

    # ---------- direct downloader (multi-part range) ----------

    def _probe_ranges(self, url: str) -> Tuple[Optional[int], bool]:
        headers = {"User-Agent": BROWSER_UA, "Accept": "*/*"}
        try:
            req = urllib.request.Request(url, method="HEAD", headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                clen = resp.headers.get("Content-Length")
                size = int(clen) if clen and clen.isdigit() else None
                ar = (resp.headers.get("Accept-Ranges") or "").lower()
                return size, ("bytes" in ar)
        except Exception:
            return None, False

    def _download_direct(
        self,
        task_id: str,
        url: str,
        dest_path: Path,
        cancel_event: threading.Event,
        total_hint: Optional[int] = None,
    ) -> None:
        probed_size, supports_ranges = self._probe_ranges(url)
        total = probed_size or total_hint

        if (
            supports_ranges
            and total is not None
            and total >= DIRECT_MIN_MULTIPART
        ):
            self._download_direct_multipart(
                task_id=task_id,
                url=url,
                dest_path=dest_path,
                total=total,
                cancel_event=cancel_event,
            )
            return

        req = urllib.request.Request(
            url,
            headers={"User-Agent": BROWSER_UA, "Accept": "*/*"},
        )
        start = time.time()
        downloaded = 0
        smooth_speed: Optional[float] = None
        last_emit = 0.0

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                clen = resp.headers.get("Content-Length")
                if clen and clen.isdigit():
                    total = int(clen)
                elif total_hint and total_hint > 0:
                    total = int(total_hint)

                with open(dest_path, "wb") as f:
                    while True:
                        if cancel_event.is_set():
                            raise TaskCancelled("Cancelled by user")
                        chunk = resp.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)

                        now = time.time()
                        if now - last_emit >= 0.35:
                            elapsed = max(now - start, 0.001)
                            inst = downloaded / elapsed
                            smooth_speed = _smooth(smooth_speed, inst)
                            progress = 0.0
                            if total and total > 0:
                                progress = min(
                                    downloaded / total * 100.0, 99.5
                                )
                            eta = None
                            if total and total > downloaded and smooth_speed > 0:
                                eta = int((total - downloaded) / smooth_speed)

                            self._update_task(
                                task_id,
                                save=False,
                                status="downloading",
                                downloaded_bytes=downloaded,
                                total_bytes=total,
                                speed=smooth_speed,
                                eta=eta,
                                progress=progress,
                            )
                            last_emit = now
        except TaskCancelled:
            raise
        except Exception as exc:
            raise RuntimeError(f"ডাউনলোড ব্যর্থ: {str(exc)[:250]}") from exc

    def _download_direct_multipart(
        self,
        task_id: str,
        url: str,
        dest_path: Path,
        total: int,
        cancel_event: threading.Event,
    ) -> None:
        parts = max(2, min(DIRECT_CONNECTIONS, 12))
        part_size = max(CHUNK_SIZE, total // parts)
        ranges: List[Tuple[int, int, Path]] = []
        start_byte = 0
        idx = 0
        while start_byte < total:
            end_byte = min(start_byte + part_size - 1, total - 1)
            part_path = dest_path.with_suffix(dest_path.suffix + f".part{idx}")
            ranges.append((start_byte, end_byte, part_path))
            start_byte = end_byte + 1
            idx += 1

        lock = threading.Lock()
        state = {
            "downloaded": 0,
            "start": time.time(),
            "smooth": 0.0,
            "last_emit": 0.0,
        }

        def emit(force: bool = False) -> None:
            now = time.time()
            if not force and (now - state["last_emit"]) < 0.35:
                return
            state["last_emit"] = now
            with lock:
                dl = state["downloaded"]
            elapsed = max(now - state["start"], 0.001)
            inst = dl / elapsed
            sp = _smooth(state["smooth"] or None, inst)
            state["smooth"] = sp
            progress = min(dl / total * 100.0, 99.5) if total > 0 else 0.0
            eta = int((total - dl) / sp) if (sp > 0 and total > dl) else None
            self._update_task(
                task_id,
                save=False,
                status="downloading",
                downloaded_bytes=dl,
                total_bytes=total,
                speed=sp,
                eta=eta,
                progress=progress,
            )

        def fetch_part(part_range: Tuple[int, int, Path]) -> None:
            s_byte, e_byte, p_path = part_range
            headers = {
                "User-Agent": BROWSER_UA,
                "Accept": "*/*",
                "Range": f"bytes={s_byte}-{e_byte}",
            }
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=40) as resp, open(
                p_path, "wb"
            ) as f:
                while True:
                    if cancel_event.is_set():
                        raise TaskCancelled("Cancelled by user")
                    chunk = resp.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    f.write(chunk)
                    with lock:
                        state["downloaded"] += len(chunk)
                    emit()

        try:
            with concurrent.futures.ThreadPoolExecutor(
                max_workers=len(ranges)
            ) as ex:
                futures = [ex.submit(fetch_part, r) for r in ranges]
                for fut in concurrent.futures.as_completed(futures):
                    if cancel_event.is_set():
                        raise TaskCancelled("Cancelled by user")
                    fut.result()

            emit(force=True)

            if cancel_event.is_set():
                raise TaskCancelled("Cancelled by user")

            with open(dest_path, "wb") as out:
                for _, _, p_path in ranges:
                    with open(p_path, "rb") as src:
                        shutil.copyfileobj(src, out, length=CHUNK_SIZE)
                    try:
                        p_path.unlink()
                    except Exception:
                        pass

        finally:
            for _, _, p_path in ranges:
                try:
                    if p_path.exists():
                        p_path.unlink()
                except Exception:
                    pass

    # ---------- yt-dlp downloader ----------

    def _download_with_ytdlp(
        self,
        task: DownloadTask,
        option: FormatOption,
        temp_dir: Path,
        cancel_event: threading.Event,
    ) -> None:
        try:
            import yt_dlp
        except Exception as exc:
            raise RuntimeError(
                "yt-dlp ইনস্টল নেই। চালান: pip install -U yt-dlp"
            ) from exc

        class _Cancelled(Exception):
            pass

        smooth = {"speed": 0.0, "last": 0.0}

        def hook(d):
            if cancel_event.is_set():
                raise _Cancelled()
            status = d.get("status")
            if status == "downloading":
                downloaded = d.get("downloaded_bytes") or 0
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                raw_speed = d.get("speed")
                eta = d.get("eta")

                now = time.time()
                if isinstance(raw_speed, (int, float)) and raw_speed > 0:
                    smooth["speed"] = _smooth(
                        smooth["speed"] or None, float(raw_speed)
                    )
                sp = smooth["speed"] or None

                progress = 0.0
                if total and total > 0:
                    progress = min(float(downloaded) / float(total) * 100.0, 99.5)
                elif d.get("_percent_str"):
                    try:
                        pstr = str(d.get("_percent_str")).strip().replace("%", "")
                        progress = min(float(pstr), 99.5)
                    except Exception:
                        progress = task.progress

                if now - smooth["last"] >= 0.35 or status == "finished":
                    smooth["last"] = now
                    self._update_task(
                        task.id,
                        save=False,
                        status="downloading",
                        downloaded_bytes=int(downloaded),
                        total_bytes=int(total) if total else None,
                        speed=sp,
                        eta=int(eta) if isinstance(eta, (int, float)) else None,
                        progress=progress,
                    )
            elif status == "finished":
                self._update_task(
                    task.id,
                    save=True,
                    status="processing",
                    progress=99.5,
                    speed=None,
                    eta=None,
                )

        def pp_hook(d):
            if cancel_event.is_set():
                raise _Cancelled()
            if d.get("status") in {"started", "processing"}:
                self._update_task(
                    task.id,
                    save=False,
                    status="processing",
                    progress=max(task.progress, 98.5),
                )

        outtmpl = str(temp_dir / "media.%(ext)s")

        base_opts = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "skip_download": False,
            "noplaylist": True,
            "outtmpl": outtmpl,
            "format": option.format_selector or "best",
            "progress_hooks": [hook],
            "postprocessor_hooks": [pp_hook],
            "retries": 10,
            "fragment_retries": 10,
            "file_access_retries": 3,
            "socket_timeout": 30,
            "buffersize": 1024 * 1024,
            "http_chunk_size": 10 * 1024 * 1024,
            "nocheckcertificate": True,
            "geo_bypass": True,
            "concurrent_fragment_downloads": FRAGMENT_WORKERS,
            "http_headers": {
                "User-Agent": BROWSER_UA,
                "Accept-Language": "en-US,en;q=0.9",
            },
            "extractor_args": {
                "youtube": {"player_client": ["ios", "android", "web_safari"]}
            },
        }

        if option.kind == "video":
            base_opts["merge_output_format"] = "mp4"

        aria_opts = dict(base_opts)
        use_aria = _has_aria2c()
        if use_aria:
            aria_opts["external_downloader"] = {"default": "aria2c"}
            aria_opts["external_downloader_args"] = {
                "default": [
                    "-x", "16",
                    "-s", "16",
                    "-k", "1M",
                    "--console-log-level=error",
                    "--summary-interval=0",
                ]
            }

        # Fallback chain: aria2 fast -> native fast -> minimal safe
        attempts: List[Dict] = []
        if use_aria:
            attempts.append(aria_opts)
        attempts.append(base_opts)
        minimal = dict(base_opts)
        minimal.pop("extractor_args", None)
        minimal.pop("external_downloader", None)
        minimal.pop("external_downloader_args", None)
        attempts.append(minimal)

        last_exc: Optional[Exception] = None
        for opts in attempts:
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([task.url])
                return
            except _Cancelled:
                raise TaskCancelled("Cancelled by user")
            except Exception as exc:
                if cancel_event.is_set():
                    raise TaskCancelled("Cancelled by user") from exc
                last_exc = exc
                continue

        raise RuntimeError(f"yt-dlp ব্যর্থ: {str(last_exc)[:300]}")

    # ---------- ffmpeg finalization ----------

    def _finalize_media(
        self,
        task: DownloadTask,
        option: FormatOption,
        source_path: Path,
        cancel_event: threading.Event,
    ) -> Path:
        title = sanitize_filename(
            task.title or "SmStudio Media", fallback="SmStudio Media"
        )
        desired_ext = (
            option.ext or source_path.suffix.lstrip(".") or "bin"
        ).lower()
        actual_ext = source_path.suffix.lower().lstrip(".")

        needs_ffmpeg = False
        ffmpeg_args: Optional[List[str]] = None
        final_ext = desired_ext

        if option.kind == "audio":
            if desired_ext == "mp3":
                if actual_ext == "mp3":
                    final_ext = "mp3"
                else:
                    needs_ffmpeg = True
                    kbps = int(option.bitrate) if option.bitrate else 192
                    if kbps not in {128, 192, 256, 320}:
                        kbps = 192
                    ffmpeg_args = [
                        "-i", str(source_path),
                        "-vn",
                        "-c:a", "libmp3lame",
                        "-b:a", f"{kbps}k",
                    ]
                    final_ext = "mp3"
            elif desired_ext == "m4a":
                if actual_ext == "m4a":
                    final_ext = "m4a"
                else:
                    needs_ffmpeg = True
                    kbps = int(option.bitrate) if option.bitrate else 192
                    kbps = max(64, min(kbps, 320))
                    ffmpeg_args = [
                        "-i", str(source_path),
                        "-vn",
                        "-c:a", "aac",
                        "-b:a", f"{kbps}k",
                    ]
                    final_ext = "m4a"
            else:
                final_ext = desired_ext or actual_ext or "bin"

        elif option.kind == "video":
            final_ext = actual_ext or desired_ext or "mp4"
            if (
                desired_ext == "mp4"
                and actual_ext in {"mkv", "webm", "mov"}
                and _has_ffmpeg()
            ):
                needs_ffmpeg = True
                ffmpeg_args = ["-i", str(source_path), "-c", "copy"]
                final_ext = "mp4"
        else:
            final_ext = actual_ext or desired_ext or "bin"

        dest = unique_destination(f"{title}.{final_ext}")

        if needs_ffmpeg and ffmpeg_args is not None:
            self._update_task(
                task.id,
                save=True,
                status="processing",
                progress=max(task.progress, 98.0),
            )
            args = ffmpeg_args + [str(dest)]
            try:
                _run_ffmpeg(args, cancel_event)
            except TaskCancelled:
                try:
                    dest.unlink(missing_ok=True)
                except Exception:
                    pass
                raise
            except Exception:
                try:
                    dest.unlink(missing_ok=True)
                except Exception:
                    pass
                if (
                    option.kind == "video"
                    and final_ext == "mp4"
                    and actual_ext != "mp4"
                ):
                    dest = unique_destination(
                        f"{title}.{actual_ext or 'video'}"
                    )
                    shutil.move(str(source_path), str(dest))
                else:
                    raise

            try:
                if source_path.exists():
                    source_path.unlink()
            except Exception:
                pass
        else:
            shutil.move(str(source_path), str(dest))

        return dest


download_manager = DownloadManager()
