import os
import shutil
import subprocess
import sys

BIG_ART = [
    "  _____             _____  _               _  _         ",
    " /  ___|           /  ___|| |             | |(_)        ",
    " \\ `--.  _ __ ___  \\ `--. | |_  _   _   __| | _   ___   ",
    "  `--. \\| '_ ` _ \\  `--. \\| __|| | | | / _` || | / _ \\  ",
    " /\\__/ /| | | | | |/\\__/ /| |_ | |_| || (_| || || (_) | ",
    " \\____/ |_| |_| |_|\\____/  \\__| \\__,_| \\__,_||_| \\___/  ",
]

SMALL_ART = [
    " ___ _  _  ___ _  _ ___ _____ ___  ",
    "/ __| || |/ __| || |   \\_ _| _ \\ ",
    "\\__ \\ __ | (_ | __ | |) | | |   / ",
    "|___/_||_|\\___|_||_|___/___|_|_\\  ",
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
        out = subprocess.check_output(
            ["stty", "size"], stderr=subprocess.DEVNULL, text=True, timeout=2
        ).strip()
        parts = out.split()
        if len(parts) == 2 and parts[1].isdigit():
            cols = int(parts[1])
            if cols > 10:
                return cols
    except Exception:
        pass
    try:
        c = shutil.get_terminal_size((80, 24)).columns
        if c > 10:
            return c
    except Exception:
        pass
    return 80


def _print_art(lines, color):
    for idx, line in enumerate(lines):
        text = line.rstrip()
        if not text:
            print()
            continue
        if color:
            c = COLORS[idx % len(COLORS)]
            print(f"\033[38;5;{c}m{text}\033[0m")
        else:
            print(text)


def print_banner(local_url=None, lan_url=None, app_name="SmStudio",
                 tagline="Media Downloader & File Manager", version=None):
    cols = _cols()
    color = _use_color()

    big_w = max(len(l.rstrip()) for l in BIG_ART)
    small_w = max(len(l.rstrip()) for l in SMALL_ART)
    force_big = os.environ.get("SMSTUDIO_BIG_ASCII") == "1"

    if cols >= big_w + 2 or (force_big and cols >= big_w):
        _print_art(BIG_ART, color)
    elif cols >= small_w + 1:
        _print_art(SMALL_ART, color)
    else:
        title = f"⚡ {app_name} • {tagline}"
        print(f"\033[1;38;5;114m{title}\033[0m" if color else title)

    line = f"{app_name} v{version} • {tagline}" if version else f"{app_name} • {tagline}"
    sep = "─" * min(cols, 48)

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
