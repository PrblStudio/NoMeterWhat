"""程式進入點：錯誤記錄、建立視窗。"""

import os
import sys
import time
import traceback

from .settings import config_dir

LOG_PATH = os.path.join(config_dir(), "nmwmeter.log")


def resource_path(rel: str) -> str:
    """原始碼執行與打包成 exe 後，都能找到附帶的檔案（圖示）。"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


def log_error(text: str):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + text.rstrip() + "\n")
    except OSError:
        pass


def _excepthook(exc_type, exc, tb):
    log_error("未處理的錯誤：\n" + "".join(traceback.format_exception(exc_type, exc, tb)))
    if sys.stderr is not None:                 # 打包成無視窗 exe 時沒有 stderr
        sys.__excepthook__(exc_type, exc, tb)


def main():
    sys.excepthook = _excepthook
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    if sys.platform == "win32":
        try:                                   # 讓工作列顯示我們自己的圖示，而不是 Python 的
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PrblStudio.NoMeterWhat")
        except Exception:
            pass
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
    from .window import MainWindow
    app = QApplication(sys.argv)
    app.setApplicationName("NoMeterWhat")
    app.setWindowIcon(QIcon(resource_path(os.path.join("assets", "nmw.png"))))
    win = MainWindow()
    win.show()
    code = app.exec()
    sys.exit(code)
