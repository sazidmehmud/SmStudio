"""
SmStudio root launcher.
Run from anywhere with:  python ~/SmStudio/main.py
or from inside project:  python main.py
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    import uvicorn
    from app.config import HOST, PORT
except Exception as exc:
    print("❌ Startup failed. Did you run scripts/setup_termux.sh ?")
    print(f"   Error: {exc}")
    sys.exit(1)


def main() -> None:
    from app.utils.helpers import get_lan_ip, print_terminal_qr

    lan_ip = get_lan_ip()
    local_url = f"http://127.0.0.1:{PORT}"
    lan_url = f"http://{lan_ip}:{PORT}"

    print("=" * 56)
    print("  SmStudio  •  Media Downloader & File Manager")
    print("=" * 56)
    print(f"  Local URL : {local_url}")
    print(f"  LAN URL   : {lan_url}")
    print("  Scan QR from another device:")
    print("-" * 56)
    print_terminal_qr(lan_url)
    print("-" * 56)
    print("  Press Ctrl+C to stop.\n")

    uvicorn.run(
        "app.main:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
