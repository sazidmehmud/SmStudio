#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$HOME/SmStudio"
termux-wake-lock || true
exec python main.py
