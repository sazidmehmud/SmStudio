<div align="center">
<img src="https://raw.githubusercontent.com/sazidmehmud/SmStudio/main/web/assets/dev/cover.jpg" width="100%" />
<h1>🎬 SmStudio</h1>
<p><b>Self-Hosted • Media Downloader & File Manager PWA</b><br/>Python FastAPI + yt-dlp + ffmpeg</p>
</div>
<div align="center">
<a href="https://t.me/SazidMehmud18"><img src="https://img.shields.io/badge/Telegram-SazidMehmud18-26A5E4?style=for-the-badge&logo=telegram"></a>
<a href="mailto:sazidmehmudemail@gmail.com"><img src="https://img.shields.io/badge/Gmail-Contact-EA4335?style=for-the-badge&logo=gmail"></a>
<a href="https://github.com/sazidmehmud"><img src="https://img.shields.io/badge/GitHub-Follow-181717?style=for-the-badge&logo=github"></a>
</div>

## 🚀 Quick Install (Termux)

    pkg install -y git && git clone https://github.com/sazidmehmud/SmStudio.git && cd SmStudio && bash scripts/setup_termux.sh && python main.py

পরে চালু করতে শুধু: `python main.py` (বা `bash scripts/start.sh`)

## ✨ Features
- 📥 যেকোনো লিংক: YouTube, Facebook, TikTok, Instagram, Direct MP4/MP3
- 🎚️ কোয়ালিটি: 144p-4K, M4A, MP3 128/192/320kbps
- ⚡ 16 fragments + optional aria2 + লাইভ SSE প্রোগ্রেস
- ⏳ Queue: Cancel/Retry + All/Active/Done/Failed ফিল্টার
- 🔁 Re-download + অটো থাম্বনেইল
- 📁 File Manager: Search, Grid/List, Play, Share, Rename, Delete
- ▶️ Player: লক-স্ক্রিন কন্ট্রোল, 0.5x-2x স্পিড, ±5s, Resume, Mini-player
- 📱 PWA: Splash, Shortcuts, Maskable icons, Install button
- 🧭 Android Back Button + Exit confirmation
- ⚙️ Settings, About Dev, Support, Terms, Privacy পেজ
## 🕘 Version History
| Version | Date | Highlights |
|---|---|---|
| v2.0.0 | 2026-12-18 | Glass UI, Back Button, MediaSession, Settings, About, Thumbnails |
| v1.1.0 | 2026-12-17 | Speed boost, SVG icons, native feel |
| v1.0.0 | 2026-12-17 | Initial release |

## 👤 About Dev
**Sm Mehmud** (`</> Sm Mehmud`)
- Telegram: https://t.me/SazidMehmud18
- Email: sazidmehmudemail@gmail.com
- GitHub: https://github.com/sazidmehmud

## 📂 Storage & Run
- Files: `/sdcard/SmStudio` (fallback: `~/SmStudio/downloads`)
- Run: `python main.py` বা `bash scripts/start.sh`
- App: `http://127.0.0.1:8080` • API Docs: `http://127.0.0.1:8080/docs`

## ⚖️ Legal
For personal and authorized use only.
Made with ❤️ on Termux by Sm Mehmud


<details>
<summary><b>🖥️ ASCII Logo</b></summary>

```text
  _____             _____  _               _  _        
 /  ___|           /  ___|| |             | |(_)       
 \ `--.  _ __ ___  \ `--. | |_  _   _   __| | _   ___  
  `--. \| '_ ` _ \  `--. \| __|| | | | / _` || | / _ \ 
 /\__/ /| | | | | |/\__/ /| |_ | |_| || (_| || || (_) |
 \____/ |_| |_| |_|\____/  \__| \__,_| \__,_||_| \___/ 
```

</details>
---

## 📦 Installation (Step-by-Step)

### Prerequisites
- Android + **Termux** (F-Droid version recommended)
- Internet connection
- ~500 MB free storage (Python + ffmpeg + yt-dlp)

### One-Liner (fresh Termux)
    pkg install -y git && git clone https://github.com/sazidmehmud/SmStudio.git && cd SmStudio && bash scripts/setup_termux.sh && python main.py

### Manual Step-by-Step
1. Update Termux:
       pkg update -y && pkg upgrade -y
2. Grant storage permission (approve popup):
       termux-setup-storage
3. Install system packages:
       pkg install -y python ffmpeg git openssl libxml2 libxslt termux-api aria2
4. Clone the repo:
       git clone https://github.com/sazidmehmud/SmStudio.git
       cd SmStudio
5. Install Python dependencies:
       pip install --upgrade pip wheel setuptools
       pip install -r requirements.txt
6. Run SmStudio:
       python main.py

> If `pydantic-core` fails on Python 3.14:
> `pip install pydantic-core==2.41.5 --index-url https://termux-user-repository.github.io/pypi/ --only-binary=:all:`

---

## 🗑️ Uninstallation (Clean Removal)

### 1. Stop SmStudio
In Termux press `Ctrl + C` (if `python main.py` or `start.sh` is running).

### 2. Remove the app & code
    rm -rf ~/SmStudio

### 3. (Optional) Delete downloaded media
    rm -rf /sdcard/SmStudio

### 4. (Optional) Remove saved GitHub token
    rm -f ~/.git-credentials

### 5. (Optional) Uninstall system packages
    pkg uninstall -y python ffmpeg aria2
    pkg uninstall -y openssl libxml2 libxslt termux-api

### 6. Clear PWA data
Browser → Site settings → `127.0.0.1:8080` → Clear & reset  
(or uninstall the installed SmStudio PWA from the home screen).

---

## 🔄 Update SmStudio

    cd ~/SmStudio
    git pull origin main
    pip install -r requirements.txt --upgrade
    python main.py

---

## 🩺 Troubleshooting

| Problem | Fix |
|---|---|
| `git: command not found` | `pkg install -y git` |
| `ModuleNotFoundError: pydantic` | Install `pydantic-core` wheel (note above) |
| `ffmpeg not found` | `pkg install -y ffmpeg` |
| Files show 0 | Keep server running + `termux-setup-storage` |
| Slow downloads | `pkg install -y aria2` |
| Old UI cached | Clear browser storage / reinstall PWA |
| Server stops in background | Termux notification → wake lock; battery unrestricted |

---

**SmStudio v2.0.0** • Personal & authorized use only • `</> Sm Mehmud`

---
## ⚠️ Termux N.B.
- Correct command: `pip install -r requirements.txt` (must use `-r`)
- Install system packages first: `pkg install -y python ffmpeg git openssl libxml2 libxslt termux-api aria2`
- Easiest setup: `bash scripts/setup_termux.sh`
