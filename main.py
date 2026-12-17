"""
SmStudio root launcher.
Run:  python main.py   (or bash scripts/start.sh)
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
    from app.config import HOST, PORT, VERSION
    from app.utils.banner import print_banner
    from app.utils.helpers import get_lan_ip, print_terminal_qr
except Exception as exc:
    print("❌ Startup failed. Run: bash scripts/setup_termux.sh")
    print(f"   Error: {exc}")
    sys.exit(1)


def main() -> None:
    lan_ip = get_lan_ip()
    local_url = f"http://127.0.0.1:{PORT}"
    lan_url = f"http://{lan_ip}:{PORT}"

    print_banner(local_url, lan_url, version=VERSION)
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
