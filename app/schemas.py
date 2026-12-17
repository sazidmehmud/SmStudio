from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class FormatOption(BaseModel):
    id: str
    label: str
    kind: Literal["video", "audio", "file"]
    ext: Optional[str] = None
    height: Optional[int] = None
    filesize: Optional[int] = None
    bitrate: Optional[float] = None
    format_selector: str
    note: Optional[str] = None


class MediaInfo(BaseModel):
    url: str
    title: str
    platform: str = "generic"
    thumbnail: Optional[str] = None
    duration: Optional[float] = None
    uploader: Optional[str] = None
    is_audio: bool = False
    source: Literal["yt-dlp", "direct"] = "yt-dlp"
    options: List[FormatOption] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    url: str


class AnalyzeResponse(BaseModel):
    ok: bool = True
    media: MediaInfo


class DownloadRequest(BaseModel):
    url: str
    title: Optional[str] = None
    option: FormatOption


class DownloadTask(BaseModel):
    id: str
    url: str
    title: str
    kind: str
    status: Literal["queued", "downloading", "processing", "completed", "error", "cancelled"]
    progress: float = 0.0
    speed: Optional[float] = None
    eta: Optional[int] = None
    downloaded_bytes: int = 0
    total_bytes: Optional[int] = None
    filename: Optional[str] = None
    error: Optional[str] = None
    created_at: float
    updated_at: float
    format_selector: Optional[str] = None
    ext: Optional[str] = None
    height: Optional[int] = None
    bitrate: Optional[float] = None
    source: Optional[str] = None


class DownloadsResponse(BaseModel):
    tasks: List[DownloadTask]


class FileItem(BaseModel):
    name: str
    size: int
    mtime: float
    ext: str
    kind: Literal["video", "audio", "image", "other"]
    thumbnail: Optional[str] = None
    stream_url: str


class FilesResponse(BaseModel):
    directory: str
    files: List[FileItem]


class SimpleResponse(BaseModel):
    ok: bool = True
    message: Optional[str] = None



class SystemInfo(BaseModel):
    app: str
    version: str
    python: str
    yt_dlp: Optional[str] = None
    ffmpeg: Optional[str] = None
    ffprobe: Optional[str] = None
    aria2c: Optional[str] = None
    download_dir: str
    platform: str


class AppSettings(BaseModel):
    default_quality: str = "best"
    max_downloads: int = 2


class AppSettingsUpdate(BaseModel):
    default_quality: Optional[str] = None
    max_downloads: Optional[int] = None
