#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$HOME/SmStudio" || exit 1

echo "[1/6] Termux update..."
pkg update -y || true
pkg upgrade -y || true

echo "[2/6] Storage permission (Allow চাপুন)..."
termux-setup-storage || true
sleep 2

echo "[3/6] System packages..."
pkg install -y python ffmpeg git openssl libxml2 libxslt termux-api aria2 || true

echo "[4/6] pip + typing-extensions..."
python -m pip install --upgrade pip wheel setuptools
pip install --no-cache-dir --index-url https://pypi.org/simple "typing-extensions>=4.14.1"

echo "[5/6] pydantic-core TUR wheel + requirements..."
pip uninstall -y pydantic pydantic-core || true
pip install --no-cache-dir --no-deps --index-url https://termux-user-repository.github.io/pypi/ pydantic-core==2.41.5
pip install -r requirements.txt

echo "[6/6] Verify..."
python -c "import fastapi,uvicorn,yt_dlp,qrcode,pydantic,aiofiles,multipart; print('✅ All imports OK')"
echo "✅ Setup complete. Run: cd ~/SmStudio && python main.py"
