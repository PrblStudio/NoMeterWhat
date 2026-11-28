"""波形（Waveform）與示波器（Oscilloscope）。"""

import numpy as np
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QImage, QPainter, QPolygonF

from . import dsp
from .base import ModuleBase, qc, make_pen, draw_label


class WaveformModule(ModuleBase):
    NAME = "waveform"
    TITLE = "波形"
    HINT = "聲音隨時間的大小。可依低／中／高頻上色。"
    DEFAULT_STRETCH = 4
    HISTORY = 2400
    OPTIONS = [
        dict(key="channels", label="聲道", type="choice", default="mix",
             choices=[("mix", "合併"), ("split", "L 在上、R 在下")]),
        dict(key="color", label="上色方式", type="choice", default="band",
             choices=[("band", "依頻段（低/中/高）"), ("level", "依音量"), ("flat", "單色")]),
        dict(key="speed", label="捲動速度 (像素/秒)", type="choice", default=60,
             choices=[("20", 20), ("40", 40), ("60", 60), ("100", 100), ("160", 160)]),
        dict(key="scale", label="縱軸", type="choice", default="db",
             choices=[("db", "dB（小聲也看得到）"), ("linear", "線性")]),
        dict(key="split_hz", label="低／中分界 (Hz)", type="choice", default=250,
             choices=[("150", 150), ("250", 250), ("400", 400)]),
        dict(key="split_hz2", label="中／高分界 (Hz)", type="choice", default=4000,
             choices=[("2000", 2000), ("4000", 4000), ("6000", 6000)]),
    ]

    def __init__(self, ctx):
        super().__init__(ctx)
        self.rebuild()

    def on_theme(self):
        self.rebuild()

    def rebuild(self):
        H = self.HISTORY
        self.mx = np.zeros((2, H), np.float32)       # 每欄最大值（各聲道）
        self.mn = np.zeros((2, H), np.float32)
        self.bw = np.zeros((3, H), np.float32)       # 每欄低/中/高能量比例
        self.bw[1] = 1.0
        self.acc = 0.0
        self.split = dsp.BandSplitter(self.rate, self.opt_float("split_hz", 250),
                                      self.opt_float("split_hz2", 4000), nch=1)
        self.pend_l = np.zeros(0, np.float32)
        self.pend_r = np.zeros(0, np.float32)
        self.img = None            # 已上色的環狀影像；高度改變時才整張重畫
        self.img_h = 0
        self.pos = H
        self._qimg = None

    def process(self, frame):
        self.pend_l = np.concatenate((self.pend_l, frame.l))
        self.pend_r = np.concatenate((self.pend_r, frame.r))
        self.acc += frame.dt * self.opt_float("speed", 60)
        ncol = int(self.acc)
        n = len(self.pend_l)
        if ncol <= 0 or n == 0:
            if n > self.rate * 2:           # 速度極慢時避免暫存無限增長
                self.pend_l = self.pend_l[-self.rate:]
                self.pend_r = self.pend_r[-self.rate:]
            return
        self.acc -= ncol
        ncol = min(ncol, n, 128)
        l, r = self.pend_l, self.pend_r
        self.pend_l = np.zeros(0, np.float32)
        self.pend_r = np.zeros(0, np.float32)
        lo, mid, hi = self.split.process((l + r) * 0.5, 0)
        edges = np.linspace(0, n, ncol + 1).astype(int)
        newmx = np.zeros((2, ncol), np.float32)
        newmn = np.zeros((2, ncol), np.float32)
        neww = np.zeros((3, ncol), np.float32)
        for i in range(ncol):
            a, b = edges[i], max(edges[i + 1], edges[i] + 1)
            for c, x in enumerate((l, r)):
                seg = x[a:b]
                newmx[c, i] = seg.max()
                newmn[c, i] = seg.min()
            e = np.array([np.mean(lo[a:b] ** 2), np.mean(mid[a:b] ** 2), np.mean(hi[a:b] ** 2)])
            s = e.sum()
            neww[:, i] = e / s if s > 1e-14 else np.array([0.0, 1.0, 0.0])
        for arr, new in ((self.mx, newmx), (self.mn, newmn), (self.bw, neww)):
            arr[:, :-ncol] = arr[:, ncol:].copy()
            arr[:, -ncol:] = new
        if self.img is not None and self.img_h == max(1, self.height()):
            self._push(self.mx[:, -ncol:], self.mn[:, -ncol:], self.bw[:, -ncol:])

    def _scale(self, v):
        """-1~1 的振幅 → -1~1 的顯示高度。"""
        if self.opts.get("scale", "db") == "linear":
            return np.clip(v, -1.0, 1.0)
        a = np.abs(v)
        db = 20.0 * np.log10(np.maximum(a, 1e-6))
        h = np.clip(1.0 + db / 60.0, 0.0, 1.0)
        return np.sign(v) * h

    def _render(self, mxs, mns, bw, H):
        """把一批欄位畫成 (H, 欄數, 3) 的 RGB 像素。"""
        th = self.theme
        k = mxs.shape[1]
        img = np.empty((H, k, 3), np.uint8)
        img[:] = np.array(th.bg, np.uint8)
        split = self.opts.get("channels", "mix") == "split"
        lanes = [(0, 0.0), (1, 1.0)] if split else [(None, 0.0)]
        nl = len(lanes)
        mode = self.opts.get("color", "band")
        anchors = np.array([th.rgb(0.42), th.rgb(0.72), th.rgb(1.0)], np.float32)
        rows = np.arange(H)[:, None]
        lane_h = H / nl
        for ch, i0 in lanes:
            if ch is None:
                top_v = np.maximum(mxs[0], mxs[1])
                bot_v = np.minimum(mns[0], mns[1])
            else:
                top_v, bot_v = mxs[ch], mns[ch]
            ymid = (i0 + 0.5) * lane_h
            half = lane_h * 0.5 - 1
            y_top = ymid - self._scale(top_v) * half
            y_bot = ymid - self._scale(bot_v) * half
            y_top = np.minimum(y_top, y_bot - 0.8)
            m = (rows >= np.floor(y_top)[None, :]) & (rows <= np.ceil(y_bot)[None, :])
            if mode == "band":
                col = (bw.T[:, :, None] * anchors[None, :, :]).sum(axis=1)
            elif mode == "level":
                lvl = np.clip(np.maximum(np.abs(top_v), np.abs(bot_v)), 0, 1) ** 0.5
                col = np.maximum(th.lut[(lvl * 255).astype(np.uint8)].astype(np.float32), 40)
            else:
                col = np.tile(np.array(th.rgb(0.75), np.float32), (k, 1))
            colimg = np.broadcast_to(col.astype(np.uint8)[None, :, :], (H, k, 3))
            img = np.where(m[:, :, None], colimg, img)
        if split:
            img[H // 2] = np.array(th.grid, np.uint8)
        return img.astype(np.uint8)

    def _push(self, mxs, mns, bw):
        H = self.HISTORY
        k = mxs.shape[1]
        if self.pos + k > 2 * H:
            self.img[:, :H] = self.img[:, self.pos - H:self.pos].copy()
            self.pos = H
        self.img[:, self.pos:self.pos + k] = self._render(mxs, mns, bw, self.img_h)
        self.pos += k

    def _full_redraw(self):
        H = self.HISTORY
        self.img_h = max(1, self.height())
        self.img = np.empty((self.img_h, 2 * H, 3), np.uint8)
        self.img[:] = np.array(self.theme.bg, np.uint8)
        self.img[:, :H] = self._render(self.mx, self.mn, self.bw, self.img_h)
        self.pos = H
        self._qimg = QImage(self.img.data, 2 * H, self.img_h, 2 * H * 3, QImage.Format_RGB888)

    def paintEvent(self, ev):
        p = QPainter(self)
        self.paint_background(p)
        W, H = max(1, self.width()), max(1, self.height())
        if self.img is None or self.img_h != H:
            self._full_redraw()
        n = int(min(W, self.HISTORY))
        p.drawImage(QRectF(float(W - n), 0.0, float(n), float(H)), self._qimg,
                    QRectF(float(self.pos - n), 0.0, float(n), float(H)))
        p.end()


class OscilloscopeModule(ModuleBase):
    NAME = "oscilloscope"
    TITLE = "示波器"
    HINT = "放大看波形的形狀，並可偵測音高。"
    DEFAULT_STRETCH = 3
    OPTIONS = [
        dict(key="window_ms", label="時間範圍 (毫秒)", type="choice", default=20,
             choices=[("5", 5), ("10", 10), ("20", 20), ("40", 40), ("80", 80)]),
        dict(key="mode", label="模式", type="choice", default="trigger",
             choices=[("trigger", "觸發（穩定波形）"), ("pitch", "音高同步（顯示音高）"),
                      ("free", "自由")]),
        dict(key="channels", label="聲道", type="choice", default="lr",
             choices=[("lr", "L + R 疊在一起"), ("mix", "合併"), ("left", "L"), ("right", "R")]),
        dict(key="gain", label="增益 (倍)", type="choice", default=1.0,
             choices=[("1", 1.0), ("2", 2.0), ("4", 4.0), ("8", 8.0)]),
    ]

    def __init__(self, ctx):
        super().__init__(ctx)
        self.traces = {}
        self.pitch = None
        self.phold = 0.0
        self.rebuild()

    def rebuild(self):
        self.n = max(64, int(self.rate * self.opt_float("window_ms", 20) / 1000.0))

    def process(self, frame):
        mode = self.opts.get("mode", "trigger")
        pitch = None
        l, r = frame.engine.latest(self.n * 3)
        mono = (l + r) * 0.5
        start = 0
        n = self.n
        if mode == "pitch":
            pitch, conf = dsp.detect_pitch(mono[-max(self.n * 2, 2048):], self.rate)
            if pitch:
                period = int(round(self.rate / pitch))
                n = max(period * max(1, int(self.n // period)), period)
                n = min(n, self.n * 2)
            start = dsp.find_trigger(mono[:self.n], self.n)
        elif mode == "trigger":
            start = dsp.find_trigger(mono[:self.n], self.n)
        if mode != "free" and start + n > len(mono):
            start = 0
        if mode == "free":
            start = len(mono) - n
        ch = self.opts.get("channels", "lr")
        sel = {"lr": {"L": l, "R": r}, "mix": {"M": mono}, "left": {"L": l}, "right": {"R": r}}[ch]
        self.traces = {k: v[start:start + n] for k, v in sel.items()}
        self.pitch = pitch
        if pitch:
            self.phold = 1.0

    def paintEvent(self, ev):
        p = QPainter(self)
        self.paint_background(p)
        th = self.theme
        W, H = self.width(), self.height()
        gain = self.opt_float("gain", 1.0)
        p.setPen(make_pen(th.grid, 1))
        p.drawLine(0, H // 2, W, H // 2)
        for q in (0.25, 0.75):
            p.drawLine(int(W * q), 0, int(W * q), H)
        p.drawLine(W // 2, 0, W // 2, H)
        for i, (name, x) in enumerate(self.traces.items()):
            if len(x) < 2:
                continue
            xs = np.linspace(0, W - 1, len(x))
            if len(x) > W * 2:                       # 點太多時抽稀，畫起來比較快
                step = len(x) // (W * 2) + 1
                x, xs = x[::step], xs[::step]
            ys = H / 2 - np.clip(x * gain, -1, 1) * (H / 2 - 2)
            poly = QPolygonF([QPointF(a, b) for a, b in zip(xs.tolist(), ys.tolist())])
            col = th.rgb(0.8) if i == 0 else th.rgb(0.5)
            p.setPen(make_pen(col, 1.4, 230))
            p.drawPolyline(poly)
        if self.opts.get("mode") == "pitch" and self.pitch:
            f = self.pitch
            note, cents = dsp.note_name(f)
            draw_label(p, 4, 2, 140, 14, f"{f:.1f} Hz  {note}", th.accent, 8, bold=True)
        p.end()
