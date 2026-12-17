#!/data/data/com.termux/files/usr/bin/bash
set -e
PROJECT_DIR="$HOME/SmStudio"
cd "$PROJECT_DIR"

echo "[1/8] Updating Termux packages..."
pkg update -y || true
pkg upgrade -y || true

echo "[2/8] Storage permission..."
termux-setup-storage || true
sleep 2

echo "[3/8] DNS setup..."
mkdir -p "$PREFIX/etc"
printf "nameserver 8.8.8.8\nnameserver 1.1.1.1\n" > "$PREFIX/etc/resolv.conf"

echo "[4/8] Installing system packages (python, ffmpeg, aria2, git...)..."
pkg install -y python ffmpeg aria2 git openssl libxml2 libxslt termux-api || true

echo "[5/8] Upgrading pip..."
python -m pip install --upgrade pip wheel setuptools

echo "[6/8] Installing pydantic-core Termux wheel (Python 3.14 safe)..."
pip install pydantic-core==2.41.5 \
  --index-url https://termux-user-repository.github.io/pypi/ \
  --only-binary=:all: || true

echo "[7/8] Installing Python requirements..."
pip install -r requirements.txt

echo "[8/8] Verifying imports..."
python - << 'PY'
mods = ["fastapi", "uvicorn", "yt_dlp", "qrcode", "pydantic", "aiofiles", "multipart"]
for m in mods:
    try:
        __import__(m)
        print(f"  ✓ {m}")
    except Exception as e:
        print(f"  ✗ {m}: {e}")
PY

echo "✅ Setup complete. Run: python ~/SmStudio/main.py"
