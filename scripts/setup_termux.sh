#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$HOME/SmStudio" || exit 1

echo "[1/8] Termux update..."
pkg update -y || true
pkg upgrade -y || true

echo "[2/8] Storage permission..."
termux-setup-storage || true
sleep 2

echo "[3/8] DNS..."
mkdir -p "$PREFIX/etc"
printf "nameserver 8.8.8.8\nnameserver 1.1.1.1\n" > "$PREFIX/etc/resolv.conf"

echo "[4/8] System packages..."
pkg install -y python ffmpeg git openssl libxml2 libxslt termux-api aria2 || true

echo "[5/8] pip upgrade..."
python -m pip install --upgrade pip wheel setuptools

echo "[6/8] typing-extensions (main PyPI) + pydantic-core (TUR wheel)..."
pip install --no-cache-dir --index-url https://pypi.org/simple "typing-extensions>=4.14.1"
pip uninstall -y pydantic pydantic-core || true
pip install --no-cache-dir --no-deps \
  --index-url https://termux-user-repository.github.io/pypi/ \
  pydantic-core==2.41.5

echo "[7/8] requirements.txt..."
pip install -r requirements.txt

echo "[8/8] Verify imports..."
python - << 'PY'
for m in ("fastapi","uvicorn","yt_dlp","qrcode","pydantic","aiofiles","multipart"):
    try:
        __import__(m); print("  ✓", m)
    except Exception as e:
        print("  ✗", m, e)
PY

echo "✅ Setup complete — run: python ~/SmStudio/main.py"
