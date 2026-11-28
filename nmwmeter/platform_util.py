"""Cross-platform helpers (Windows / macOS / Linux)."""

import os
import subprocess
import sys

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"


def open_path(path: str):
    """Open a file or folder with the system default app."""
    try:
        if IS_WIN:
            os.startfile(path)                       # only exists on Windows
        elif IS_MAC:
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except (OSError, AttributeError):
        pass


def shm_path() -> str:
    """File used to share audio with the DAW plugin on macOS / Linux (Windows uses a named mapping)."""
    p = os.environ.get("NMW_SHM")
    if p:
        return p
    return "/tmp/NMWAudio_v1.shm" if IS_MAC else "/dev/shm/NMWAudio_v1"
