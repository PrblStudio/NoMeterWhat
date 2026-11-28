"""所有模組共用的基底、環境與小工具。"""

import numpy as np
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QFont, QPen
from PySide6.QtWidgets import QWidget


def qc(rgb, alpha: int = 255) -> QColor:
    """(r, g, b) → QColor。一律轉成 int，避免 numpy 數字讓 Qt 報錯。"""
    return QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), int(alpha))


def make_pen(rgb, width: float = 1.0, alpha: int = 255, style=None) -> QPen:
    pen = QPen(qc(rgb, alpha))
    pen.setWidthF(float(width))
    if style is not None:
        pen.setStyle(style)
    return pen


def draw_label(p, x, y, w, h, text, rgb, size=8, flags=None, bold=False, mono=False, alpha=255,
               shadow=True):
    """畫一小段文字。預設加一層深色陰影，疊在彩色背景上也看得清楚。"""
    p.setFont(QFont("Consolas" if mono else "Segoe UI", int(size),
                    QFont.Bold if bold else QFont.Normal))
    if flags is None:
        flags = Qt.AlignLeft | Qt.AlignVCenter
    if shadow:
        p.setPen(QColor(0, 0, 0, 215))
        p.drawText(QRectF(float(x) + 1.0, float(y) + 1.0, float(w), float(h)), flags, text)
    p.setPen(qc(rgb, alpha))
    p.drawText(QRectF(float(x), float(y), float(w), float(h)), flags, text)


def fmt_value(v, digits: int = 1, floor: float = -70.0) -> str:
    """響度數值轉文字：沒有資料顯示 --，太小聲顯示 -∞。"""
    if v is None:
        return "--"
    if v <= floor:
        return "-∞"
    return f"{v:.{digits}f}"


class TargetCurve:
    """目標曲線（參考曲目的平均頻譜）。由背景執行緒填入，頻譜模組讀取。"""

    def __init__(self):
        self.centers = None
        self.db = None
        self.version = 0
        self.name = ""
        self.loading = False
        self.error = ""

    def set(self, centers, db, name: str = ""):
        self.centers = centers
        self.db = db
        self.name = name
        self.error = ""
        self.loading = False
        self.version += 1

    def clear(self):
        self.centers = None
        self.db = None
        self.name = ""
        self.error = ""
        self.loading = False
        self.version += 1


class Context:
    """各模組共用的環境：設定、主題、目標曲線。"""

    def __init__(self, settings, theme):
        self.settings = settings
        self.theme = theme
        self.target = TargetCurve()


class ModuleBase(QWidget):
    NAME = ""                 # 內部代號（也是設定檔裡的名字）
    TITLE = ""                # 設定視窗裡顯示的名字
    OPTIONS = []              # 選項定義：dict(key, label, type, default, ...)
    DEFAULT_STRETCH = 2       # 在橫條裡預設佔的寬度比例
    HINT = ""                 # 設定視窗裡的一句話說明

    def __init__(self, ctx: Context):
        super().__init__()
        self.ctx = ctx
        self.opts = ctx.settings.module_opts(self.NAME, self.OPTIONS)
        self.rate = 48000
        self.setMinimumSize(48, 32)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)     # 整個畫面都由我們自己畫

    @property
    def theme(self):
        return self.ctx.theme

    # ---- 子類別覆寫 ----
    def rebuild(self):
        """取樣率或選項改變時，重新建立濾波器、暫存陣列。"""

    def process(self, frame):
        """每個畫面更新時，收到「這一小段新聲音」。"""

    def reset(self):
        """使用者要求重設（例如重設 Integrated 響度）。"""

    def on_theme(self):
        """主題改變時重新計算需要的顏色。"""

    # ---- 共用 ----
    def set_rate(self, rate: int):
        self.rate = int(rate)
        self.rebuild()

    def options_changed(self):
        self.rebuild()
        self.update()

    def tick(self, frame):
        self.process(frame)
        self.update()

    def opt_float(self, key: str, default: float) -> float:
        try:
            return float(self.opts.get(key, default))
        except (TypeError, ValueError):
            return float(default)

    def opt_int(self, key: str, default: int) -> int:
        try:
            return int(float(self.opts.get(key, default)))
        except (TypeError, ValueError):
            return int(default)

    def paint_background(self, p):
        p.fillRect(0, 0, self.width(), self.height(), qc(self.theme.bg))


def nice_ticks(lo: float, hi: float, max_ticks: int):
    """在 lo~hi 之間挑出不超過 max_ticks 個、間隔為 10 的倍數的刻度。"""
    step = 10.0
    while (hi - lo) / step > max_ticks:
        step *= 2.0
    first = np.ceil(lo / step) * step
    return [float(v) for v in np.arange(first, hi + 1e-6, step)]
