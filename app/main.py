from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import APP_NAME, APP_TAGLINE, VERSION, WEB_DIR
from app.core.downloader import download_manager
from app.api import analyze as analyze_api
from app.api import download as download_api
from app.api import files as files_api
from app.api import system as system_api


@asynccontextmanager
async def lifespan(app: FastAPI):
    download_manager.start()
    yield


app = FastAPI(title=APP_NAME, version=VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# FastAPI 0.168 + Starlette 1.10 compatibility: register routes directly
for _router in (
    analyze_api.router,
    download_api.router,
    files_api.router,
    system_api.router,
):
    for _route in _router.routes:
        app.router.routes.append(_route)


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "app": APP_NAME,
        "version": VERSION,
        "tagline": APP_TAGLINE,
    }


WEB_DIR.mkdir(parents=True, exist_ok=True)
index_file = WEB_DIR / "index.html"

@app.get("/downloads", include_in_schema=False)
def downloads_redirect():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/?tab=downloads")

@app.get("/favicon.ico", include_in_schema=False)
def favicon_ico():
    fav = WEB_DIR / "favicon.svg"
    if fav.exists():
        return FileResponse(fav, media_type="image/svg+xml")
    raise HTTPException(status_code=204)


PAGE_FILES = {
    "/settings": "settings.html",
    "/about": "about.html",
    "/terms": "terms.html",
    "/privacy": "privacy.html",
    "/support": "support.html",
    "/offline": "offline.html",
}


@app.get("/", include_in_schema=False)
def root_page():
    if index_file.exists():
        return FileResponse(index_file)
    return HTMLResponse(
        "<!doctype html><html><body style='font-family:sans-serif;"
        "background:#0f0f12;color:#eaeaea;padding:40px'>"
        "<h1>SmStudio backend is running</h1>"
        "<p>Frontend web/index.html not found.</p>"
        "</body></html>"
    )


for _url, _filename in PAGE_FILES.items():
    def _make_handler(fname: str):
        def _handler():
            target = WEB_DIR / fname
            if target.exists():
                return FileResponse(target)
            raise HTTPException(status_code=404, detail=f"{fname} not found")
        return _handler

    app.add_api_route(
        _url,
        _make_handler(_filename),
        methods=["GET"],
        include_in_schema=False,
    )

app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
