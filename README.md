# SmStudio

Self-hosted Media Downloader & File Manager PWA (FastAPI + yt-dlp + ffmpeg).

- Version: v2.0.0
- App: http://127.0.0.1:8080
- Docs: http://127.0.0.1:8080/docs
- Dev: Sm Mehmud (t.me/SmMehmud18)

## Features
- Paste any link: YouTube, Facebook, TikTok, Instagram, direct MP4/MP3
- Quality: 144p-4K, M4A, MP3 128/192/320kbps
- Fast downloads: 16 fragments + optional aria2
- Live progress (SSE), queue with Cancel/Retry
- Re-download with format chooser
- Auto thumbnails + file manager (Grid/List, Share, Rename, Delete)
- Player: lock-screen controls, speed 0.5x-2x, resume, mini-player
- PWA: splash, shortcuts, maskable icons, install button
- Android Back Button + exit confirmation
- Settings, About Dev, Support, Terms, Privacy pages

## Version History
| Version | Date | Highlights |
|---|---|---|
| v2.0.0 | 2026-12-18 | Glass UI, Back Button, MediaSession, Settings, About, Thumbnails |
| v1.1.0 | 2026-12-17 | Speed boost, SVG icons, native feel |
| v1.0.0 | 2026-12-17 | Initial release |

## Setup (Termux)
pkg update -y && pkg upgrade -y
termux-setup-storage
pkg install -y python ffmpeg git openssl libxml2 libxslt termux-api
pkg install -y aria2
pip install -r requirements.txt

## Run
python main.py
# or: bash scripts/start.sh

## Storage
/sdcard/SmStudio (fallback: ~/SmStudio/downloads)

## Legal
Personal and authorized use only.
