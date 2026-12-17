import asyncio
import json
import time
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.core.downloader import download_manager
from app.schemas import (
    DownloadRequest,
    DownloadTask,
    DownloadsResponse,
    SimpleResponse,
)

router = APIRouter(prefix="/api", tags=["downloads"])


@router.post("/download", response_model=DownloadTask)
def start_download(req: DownloadRequest):
    if not (req.url or "").strip():
        raise HTTPException(status_code=400, detail="URL is required")
    task = download_manager.add_download(req.url, req.title, req.option)
    return task


@router.get("/downloads", response_model=DownloadsResponse)
def list_downloads():
    return DownloadsResponse(tasks=download_manager.list_tasks())


@router.get("/downloads/stream")
async def stream_downloads(request: Request):
    async def event_generator():
        last_payload = None
        last_sent = time.time()
        while True:
            if await request.is_disconnected():
                break

            tasks = [t.model_dump() for t in download_manager.list_tasks()]
            payload = json.dumps({"tasks": tasks}, ensure_ascii=False)

            if payload != last_payload:
                last_payload = payload
                last_sent = time.time()
                yield f"data: {payload}\n\n"
            elif time.time() - last_sent > 10:
                last_sent = time.time()
                yield ": heartbeat\n\n"

            await asyncio.sleep(0.8)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/downloads", response_model=SimpleResponse)
def clear_downloads():
    removed, msg = download_manager.clear_history()
    return SimpleResponse(ok=True, message=msg)


@router.delete("/downloads/{task_id}", response_model=SimpleResponse)
def delete_download_history(task_id: str):
    ok, msg = download_manager.delete_history_task(task_id)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return SimpleResponse(ok=True, message=msg)


@router.get("/downloads/{task_id}", response_model=DownloadTask)
def get_download(task_id: str):
    task = download_manager.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/downloads/{task_id}/cancel", response_model=SimpleResponse)
def cancel_download(task_id: str):
    ok, msg = download_manager.cancel_task(task_id)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return SimpleResponse(ok=True, message=msg)


@router.post("/downloads/{task_id}/retry", response_model=DownloadTask)
def retry_download(task_id: str):
    ok, msg, task = download_manager.retry_task(task_id)
    if not ok or task is None:
        raise HTTPException(status_code=400, detail=msg)
    return task
