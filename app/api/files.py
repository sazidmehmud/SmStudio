import mimetypes
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core import file_manager
from app.core.downloader import download_manager
from app.core.thumbnails import ensure_thumbnail, probe_media_meta, thumbnail_url_for
from app.schemas import FilesResponse, SimpleResponse
from app.utils.helpers import media_kind_from_ext

router = APIRouter(prefix="/api", tags=["files"])


class RenameRequest(BaseModel):
    new_name: str


@router.get("/files", response_model=FilesResponse)
def list_files():
    return file_manager.list_files()


@router.get("/storage")
def storage():
    return file_manager.storage_stats()


@router.get("/files/thumb/{name}")
def file_thumb(name: str):
    path = file_manager.safe_resolve(name)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    kind = media_kind_from_ext(path.name)
    if kind == "image":
        mt = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        return FileResponse(path, media_type=mt)

    thumb = ensure_thumbnail(path)
    if thumb is None or not thumb.exists():
        raise HTTPException(status_code=404, detail="Thumbnail unavailable")
    return FileResponse(thumb, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@router.get("/files/meta/{name}")
def file_meta(name: str):
    path = file_manager.safe_resolve(name)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    stat = path.stat()
    kind = media_kind_from_ext(path.name)
    meta = probe_media_meta(path)

    source_url = None
    try:
        for task in download_manager.list_tasks():
            if task.filename == path.name and task.url:
                source_url = task.url
                break
    except Exception:
        pass

    return {
        "name": path.name,
        "size": stat.st_size,
        "mtime": stat.st_mtime,
        "kind": kind,
        "ext": path.suffix.lower().lstrip("."),
        "duration": meta.get("duration"),
        "width": meta.get("width"),
        "height": meta.get("height"),
        "codec": meta.get("codec"),
        "source_url": source_url,
        "stream_url": file_manager.stream_url_for(path.name),
        "download_url": f"/api/files/download/{path.name}",
        "thumbnail_url": thumbnail_url_for(path.name) if kind in {"video", "audio"} else None,
    }


@router.get("/files/stream/{name}")
def stream_file(name: str):
    path = file_manager.safe_resolve(name)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type)


@router.get("/files/download/{name}")
def download_file(name: str):
    path = file_manager.safe_resolve(name)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, filename=path.name, media_type="application/octet-stream")


@router.delete("/files/{name}", response_model=SimpleResponse)
def delete_file(name: str):
    ok, msg = file_manager.delete_file(name)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return SimpleResponse(ok=True, message=msg)


@router.post("/files/{name}/rename", response_model=SimpleResponse)
def rename_file(name: str, req: RenameRequest):
    ok, msg, new_name = file_manager.rename_file(name, req.new_name)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return SimpleResponse(ok=True, message=f"Renamed to {new_name}")
