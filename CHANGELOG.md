# Changelog

## [2.0.0] - 2026-12-18

### Added
- Dark Glassmorphism UI, modular CSS/JS, side Drawer, splash screen
- Android Back Button navigation + exit confirmation toast
- MediaSession lock-screen controls, player speed 0.5x-2x, ±5s skip, resume, mini-player
- Re-download with format chooser
- Auto thumbnails via ffmpeg (/api/files/thumb, /api/files/meta)
- Settings page, About Dev, Support, Terms, Privacy, Offline page
- Text selection/copy protection on UI, haptics, PWA shortcuts & maskable icons
- New APIs: /api/system/info, /api/system/update-ytdlp, /api/settings, /downloads, /favicon.ico

### Changed
- VERSION = 2.0.0, clean URLs, SVG icons everywhere
- Refactored app.js/player.js with Sm & SmNav namespaces
- SW cache v2.0.7, precache all pages, dynamic concurrency

### Fixed
- $ helper bug (getElementById), TDZ ReferenceError
- MP3 without album art thumbnail fallback
- /downloads and /favicon.ico 404s

## [1.1.0] - 2026-12-17

### Added
- Settings sheet, mini-player bar, SVG icon sprite, new favicon and PWA icons
- Downloads segment filters, Files Grid/List toggle, Share button, skeleton loader
- Live speed pill, storage usage bar, PWA install button, app shortcuts
- DELETE /api/downloads and disk_percent in /api/storage

### Changed
- Download speed: concurrent fragments, chunked HTTP, retries, optional aria2c
- Multi-part range downloader for direct links; EWMA smoothed speed
- Full UI redesign (no emoji icons, native app feel), SW cache v1.1.2

### Fixed
- Slow single-connection download, favicon 404, progress jitter, stale PWA cache

## [1.0.0] - 2026-12-17

### Added
- Initial release: FastAPI + yt-dlp, SSE live progress, file manager, PWA
