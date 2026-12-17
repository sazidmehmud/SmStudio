import os
import shutil
import sys

ART_LINES = [
    r"  _____             _____  _               _  _        ",
    r" /  ___|           /  ___|| |             | |(_)       ",
    r" \ `--.  _ __ ___  \ `--. | |_  _   _   __| | _   ___  ",
    r"  `--. \| '_ ` _ \  `--. \| __|| | | | / _` || | / _ \ ",
    r" /\__/ /| | | | | |/\__/ /| |_ | |_| || (_| || || (_) |",
    r" \____/ |_| |_| |_|\____/  \__| \__,_| \__,_||_| \___/ ",
]

COLORS = [114, 79, 44, 50, 43, 141]


def _use_color():
    if os.environ.get("NO_COLOR") or os.environ.get("SMSTUDIO_PLAIN"):
        return False
    try:
        return sys.stdout.isatty()
    except Exception:
        return False


def _cols():
    try:
        return shutil.get_terminal_size((80, 24)).columns
    except Exception:
        return 80


def print_banner(local_url=None, lan_url=None, app_name="SmStudio", tagline="Media Downloader & File Manager", version=None):
    cols = _cols()
    color = _use_color()
    max_w = max(len(l.rstrip()) for l in ART_LINES)
    big = cols >= (max_w + 2) or os.environ.get("SMSTUDIO_BIG_ASCII") == "1"

    if big:
        for idx, line in enumerate(ART_LINES):
            text = line.rstrip()
            if not text:
                print()
                continue
            pad = max(0, (cols - len(text)) // 2) if cols >= len(text) else 0
            if color:
                c = COLORS[idx % len(COLORS)]
                print(f"{' ' * pad}\033[38;5;{c}m{text}\033[0m")
            else:
                print(f"{' ' * pad}{text}")
    else:
        title = f"⚡ {app_name}  •  {tagline}"
        print(f"\033[1;38;5;114m{title}\033[0m" if color else title)

    line = f"{app_name} v{version} • {tagline}" if version else f"{app_name} • {tagline}"
    sep = "─" * min(cols, 56)
    if color:
        print(f"\033[38;5;45m{line}\033[0m")
        print(f"\033[38;5;240m{sep}\033[0m")
    else:
        print(line)
        print(sep)

    if local_url:
        print(f"  Local URL : {local_url}")
    if lan_url:
        print(f"  LAN URL   : {lan_url}")
    print("  Scan QR from another device:")
    print(f"\033[38;5;240m{sep}\033[0m" if color else sep)
