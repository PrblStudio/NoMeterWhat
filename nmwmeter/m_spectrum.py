"""頻譜分析（Spectrum Analyzer）與頻譜圖（Spectrogram）。"""

import numpy as np
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QImage, QPainter, QPolygonF, QLinearGradient, QBrush

from . import dsp
from .base import ModuleBase, qc, make_pen, draw_label, nice_ticks

FFT_CHOICES = [("2048", 2048), ("4096", 4096), ("8192", 8192), ("16384", 16384)]
FMIN, FMAX = 20.0, 20000.0
FREQ_TICKS = [50, 100, 200, 500, 1000, 2000, 5000, 10000]


def _channel_signal(l, r, mode: str):
    if mode == "left":
        return l
    if mode == "right":
        return r
    if mode == "mid":
        return (l + r) * 0.5
    if mode == "side":
        return (l - r) * 0.5
    return (l + r) * 0.5


def _x_of_freq(f, w):
    return (np.log(f) - np.log(FMIN)) / (np.log(FMAX) - np.log(FMIN)) * w


class SpectrumModule(ModuleBase):
    NAME = "spectrum"
    TITLE = "頻譜分析"
    HINT = "各頻率有多大聲。橫軸頻率，縱軸 dB。"
    DEFAULT_STRETCH = 3
    OPTIONS = [
        dict(key="channel", label="聲道", type="choice", default="stereo",
             choices=[("stereo", "L / R 分開"), ("mono", "合併 (L+R)"),
                      ("ms", "Mid / Side"), ("left", "只看 L"), ("right", "只看 R")]),
        dict(key="fft", label="FFT 大小", type="choice", default=8192,
             choices=FFT_CHOICES),
        dict(key="bands", label="頻帶數量", type="choice", default=256,
             choices=[("128", 128), ("256", 256), ("384", 384)]),
        dict(key="slope", label="傾斜補償 (dB/oct)", type="choice", default=0.0,
             choices=[("0（真實電平）", 0.0), ("3", 3.0), ("4.5", 4.5)]),
        dict(key="range", label="顯示範圍 (dB)", type="choice", default=90,
             choices=[("60", 60), ("75", 75), ("90", 90), ("110", 110)]),
        dict(key="release", label="下降速度 (dB/秒)", type="choice", default=30.0,
             choices=[("慢 15", 15.0), ("中 30", 30.0), ("快 80", 80.0)]),
        dict(key="peak_hold", label="峰值保持線", type="bool", default=True),
        dict(key="loudest", label="顯示最響頻率", type="bool", default=True),
        dict(key="target", label="顯示目標曲線", type="bool", default=True),
    ]

    def __init__(self, ctx):
        super().__init__(ctx)
        self.cur = {}
        self.hold = {}
        self.hold_t = {}
        self.loud = None
        self.rebuild()

    def rebuild(self):
        self.fft = self.opt_int("fft", 8192)
        self.nb = self.opt_int("bands", 256)
        self.mapper = dsp.LogBandMapper(self.rate, self.fft, FMIN, FMAX, self.nb)
        self.window, self.norm = dsp.hann_window(self.fft)
        self.slope_db = self.mapper.slope(self.opt_float("slope", 0.0))
        self.top = 6.0
        self.bottom = self.top - self.opt_float("range", 90)
        self.cur = {}
        self.hold = {}
        self.hold_t = {}

    def _series(self):
        ch = self.opts.get("channel", "stereo")
        if ch == "stereo":
            return [("L", 0.75), ("R", 0.45)]
        if ch == "ms":
            return [("M", 0.75), ("S", 0.45)]
        if ch == "mono":
            return [("M", 0.7)]
        return [("L" if ch == "left" else "R", 0.7)]

    def process(self, frame):
        l, r = frame.engine.latest(self.fft)
        ch = self.opts.get("channel", "stereo")
        sigs = {}
        if ch == "stereo":
            sigs = {"L": l, "R": r}
        elif ch == "ms":
            sigs = {"M": (l + r) * 0.5, "S": (l - r) * 0.5}
        else:
            sigs = {self._series()[0][0]: _channel_signal(l, r, ch)}
        dt = max(frame.dt, 1e-3)
        fall = self.opt_float("release", 30.0) * dt
        for name, x in sigs.items():
            db = dsp.spectrum_db(x, self.window, self.norm, self.mapper,
                                 self.slope_db, self.bottom - 20, self.top + 20)
            prev = self.cur.get(name)
            if prev is None:
                self.cur[name] = db
            else:
                self.cur[name] = np.maximum(db, prev - fall)
            h = self.hold.get(name)
            if h is None:
                self.hold[name] = self.cur[name].copy()
                self.hold_t[name] = np.zeros(self.nb)
            else:
                self.hold_t[name] += dt
                up = self.cur[name] >= h
                h[up] = self.cur[name][up]
                self.hold_t[name][up] = 0.0
                fallen = self.hold_t[name] > 1.5
                h[fallen] -= 20.0 * dt
        if self.opts.get("loudest", True):
            mono = (l + r) * 0.5
            self.loud = dsp.loudest_frequency(mono, self.window, self.norm, self.rate)

    def paintEvent(self, ev):
        p = QPainter(self)
        self.paint_background(p)
        th = self.theme
        W, H = self.width(), self.height()
        left_m, bot_m = 24, 12
        if W < 160 or H < 60:
            left_m, bot_m = 0, 0
        pw, ph = W - left_m - 2, H - bot_m - 2
        p.translate(left_m, 1)

        def ypos(db):
            return ph * (1.0 - (db - self.bottom) / (self.top - self.bottom))

        # 格線與刻度（只標單位必要的數字）
        small = left_m > 0
        for db in nice_ticks(self.bottom, self.top, max(2, int(ph / 28))):
            y = ypos(db)
            p.setPen(make_pen(th.grid, 1))
            p.drawLine(0, int(y), int(pw), int(y))
            if small and db < self.top - 1:
                draw_label(p, -left_m, y - 7, left_m - 3, 14, f"{db:.0f}", th.text, 8,
                           Qt.AlignRight | Qt.AlignVCenter)
        for f in FREQ_TICKS:
            x = _x_of_freq(f, pw)
            p.setPen(make_pen(th.grid, 1))
            p.drawLine(int(x), 0, int(x), int(ph))
            if small:
                draw_label(p, x - 20, ph + 1, 40, bot_m, dsp.format_freq(f), th.text, 8,
                           Qt.AlignHCenter | Qt.AlignVCenter)

        # 目標曲線
        tc = self.ctx.target
        if self.opts.get("target", True) and tc.db is not None and \
                self.ctx.settings.get("target", {}).get("enabled", True):
            self._draw_target(p, tc, pw, ph, ypos)

        xs = _x_of_freq(self.mapper.centers, pw)
        for name, tpos in self._series():
            db = self.cur.get(name)
            if db is None:
                continue
            col = th.rgb(tpos)
            ys = ypos(db)
            poly = QPolygonF()
            poly.append(QPointF(float(xs[0]), float(ph)))
            for x, y in zip(xs.tolist(), ys.tolist()):
                poly.append(QPointF(x, min(max(y, 0.0), ph)))
            poly.append(QPointF(float(xs[-1]), float(ph)))
            grad = QLinearGradient(0, 0, 0, ph)
            grad.setColorAt(0.0, qc(col, 150))
            grad.setColorAt(1.0, qc(col, 20))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(grad))
            p.drawPolygon(poly)
            p.setBrush(Qt.NoBrush)
            p.setPen(make_pen(th.rgb(min(1.0, tpos + 0.2)), 1.4))
            line = QPolygonF([QPointF(x, min(max(y, 0.0), ph))
                              for x, y in zip(xs.tolist(), ys.tolist())])
            p.drawPolyline(line)
            if self.opts.get("peak_hold", True) and name in self.hold:
                hy = ypos(self.hold[name])
                hl = QPolygonF([QPointF(x, min(max(y, 0.0), ph))
                                for x, y in zip(xs.tolist(), hy.tolist())])
                p.setPen(make_pen(th.text, 1, 110))
                p.drawPolyline(hl)

        if self.opts.get("loudest", True) and self.loud:
            f = self.loud
            x = _x_of_freq(f, pw)
            p.setPen(make_pen(th.accent, 1, 160, Qt.DashLine))
            p.drawLine(int(x), 0, int(x), int(ph))
            try:
                note, cents = dsp.note_name(f)
                txt = f"{dsp.format_freq(round(f, 1) if f < 1000 else round(f))} Hz  {note}"
            except ValueError:
                txt = f"{f:.0f} Hz"
            tx = x + 4 if x < pw - 110 else x - 106
            draw_label(p, tx, 2, 104, 14, txt, th.accent, 8, bold=True,
                       flags=(Qt.AlignLeft if x < pw - 110 else Qt.AlignRight) | Qt.AlignVCenter)
        p.end()

    def _draw_target(self, p, tc, pw, ph, ypos):
        th = self.theme
        # 目標曲線是平均頻譜，和即時曲線的整體高度不同，所以對齊「平均電平」後再比較形狀
        db = np.interp(self.mapper.centers, tc.centers, tc.db)
        cur = None
        for v in self.cur.values():
            cur = v if cur is None else np.maximum(cur, v)
        if cur is not None and cur.max() > self.bottom + 5:
            off = float(np.mean(cur[cur > self.bottom + 5]) - np.mean(db[cur > self.bottom + 5]))
        else:
            off = -float(np.max(db)) + self.top - 30
        xs = _x_of_freq(self.mapper.centers, pw)
        ys = ypos(db + off + self.slope_db)
        poly = QPolygonF([QPointF(x, min(max(y, 0.0), ph)) for x, y in zip(xs.tolist(), ys.tolist())])
        p.setPen(make_pen(th.warn, 1.6, 200, Qt.DashLine))
        p.drawPolyline(poly)


class SpectrogramModule(ModuleBase):
    NAME = "spectrogram"
    TITLE = "頻譜圖"
    HINT = "把頻譜隨時間畫成彩色圖，越亮越大聲。"
    DEFAULT_STRETCH = 5
    OPTIONS = [
        dict(key="orient", label="方向", type="choice", default="h",
             choices=[("h", "橫向（時間往左流）"), ("v", "直向（時間往下流）")]),
        dict(key="channel", label="聲道", type="choice", default="mono",
             choices=[("mono", "合併 (L+R)"), ("left", "L"), ("right", "R"),
                      ("mid", "Mid"), ("side", "Side")]),
        dict(key="fft", label="FFT 大小", type="choice", default=4096,
             choices=FFT_CHOICES),
        dict(key="speed", label="捲動速度 (像素/秒)", type="choice", default=90,
             choices=[("30", 30), ("60", 60), ("90", 90), ("150", 150), ("240", 240)]),
        dict(key="range", label="動態範圍 (dB)", type="choice", default=80,
             choices=[("60", 60), ("80", 80), ("100", 100)]),
        dict(key="slope", label="傾斜補償 (dB/oct)", type="choice", default=3.0,
             choices=[("0", 0.0), ("3", 3.0), ("4.5", 4.5)]),
        dict(key="bands", label="頻率解析度", type="choice", default=256,
             choices=[("128", 128), ("256", 256), ("384", 384)]),
    ]
    HISTORY = 2400

    def __init__(self, ctx):
        super().__init__(ctx)
        self.rebuild()

    def on_theme(self):
        self.rebuild()

    def rebuild(self):
        self.fft = self.opt_int("fft", 4096)
        self.nb = self.opt_int("bands", 256)
        self.mapper = dsp.LogBandMapper(self.rate, self.fft, FMIN, FMAX, self.nb)
        self.window, self.norm = dsp.hann_window(self.fft)
        self.slope_db = self.mapper.slope(self.opt_float("slope", 3.0))
        self.top = 0.0 if self.opt_float("slope", 3.0) == 0 else 6.0
        self.bottom = self.top - self.opt_float("range", 80)
        self.acc = 0.0
        # 直接把「已上色」的像素存在一塊 2 倍歷史長度的環狀影像裡：
        # 每個畫面只需寫入新增的幾欄，畫的時候不用複製、不用重新上色。
        H2 = 2 * self.HISTORY
        self.horiz = self.opts.get("orient", "h") == "h"
        shape = (self.nb, H2, 3) if self.horiz else (H2, self.nb, 3)
        self.img = np.empty(shape, np.uint8)
        self.img[:] = np.array(self.theme.lut[0], np.uint8)
        self.pos = self.HISTORY
        self._qimg = QImage(self.img.data, shape[1], shape[0], shape[1] * 3, QImage.Format_RGB888)

    def process(self, frame):
        speed = self.opt_float("speed", 90)
        self.acc += frame.dt * speed
        ncol = int(self.acc)
        if ncol <= 0:
            return
        self.acc -= ncol
        ncol = min(ncol, 64)
        l, r = frame.engine.latest(self.fft)
        x = _channel_signal(l, r, self.opts.get("channel", "mono"))
        db = dsp.spectrum_db(x, self.window, self.norm, self.mapper, self.slope_db,
                             self.bottom, self.top)
        idx = ((db - self.bottom) / (self.top - self.bottom) * 255.0).astype(np.int32)
        col = self.theme.lut[np.clip(idx, 0, 255)]               # (nb, 3)
        H = self.HISTORY
        if self.horiz:
            if self.pos + ncol > 2 * H:
                self.img[:, :H] = self.img[:, self.pos - H:self.pos].copy()
                self.pos = H
            self.img[:, self.pos:self.pos + ncol] = col[::-1][:, None, :]    # 低頻在下
            self.pos += ncol
        else:
            if self.pos - ncol < 0:
                self.img[H:2 * H] = self.img[self.pos:self.pos + H].copy()
                self.pos = H
            self.pos -= ncol
            self.img[self.pos:self.pos + ncol] = col[None, :, :]               # 新的在上

    def paintEvent(self, ev):
        p = QPainter(self)
        self.paint_background(p)
        W, H = self.width(), self.height()
        horiz = self.horiz
        span = W if horiz else H
        n = int(max(8, min(self.HISTORY, span)))
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        if horiz:
            src = QRectF(float(self.pos - n), 0.0, float(n), float(self.nb))
        else:
            src = QRectF(0.0, float(self.pos), float(self.nb), float(n))
        p.drawImage(QRectF(0.0, 0.0, float(W), float(H)), self._qimg, src)
        th = self.theme
        for f in (100, 1000, 10000):
            pos = float(_x_of_freq(f, 1.0))
            if horiz:
                y = H - pos * H
                p.setPen(make_pen(th.text, 1, 70))
                p.drawLine(0, int(y), 6, int(y))
                if H > 70:
                    draw_label(p, 8, y - 7, 40, 14, dsp.format_freq(f), th.text, 8, bold=True)
            else:
                x = pos * W
                p.setPen(make_pen(th.text, 1, 70))
                p.drawLine(int(x), 0, int(x), 6)
                if W > 200:
                    draw_label(p, x + 3, 6, 40, 14, dsp.format_freq(f), th.text, 8, bold=True)
        p.end()
