"""響度／峰值（Loudness）、立體聲（Stereometer）、VU 表。"""

import math

import numpy as np
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPolygonF, QPainterPath

from . import dsp
from .base import ModuleBase, qc, make_pen, draw_label, fmt_value


# ============================================================
class LoudnessModule(ModuleBase):
    NAME = "loudness"
    TITLE = "響度 / 峰值"
    HINT = "LUFS 響度、峰值、True Peak、動態範圍。點 PK/TP 格子重設峰值，點其他格子重設全部累計。"
    DEFAULT_STRETCH = 3
    OPTIONS = [
        dict(key="target", label="目標響度 (LUFS)", type="choice", default=-14.0,
             choices=[("無", 0.0), ("-14（串流）", -14.0), ("-16", -16.0), ("-23（廣播）", -23.0)]),
        dict(key="hold", label="PK / TP 保持時間", type="choice", default=0.0,
             choices=[("永久（手動重設）", 0.0), ("3 秒", 3.0), ("10 秒", 10.0)]),
        dict(key="show_lra", label="顯示 LRA", type="bool", default=True),
        dict(key="show_rms", label="顯示 RMS", type="bool", default=True),
        dict(key="show_tp", label="顯示 True Peak", type="bool", default=True),
    ]

    def __init__(self, ctx):
        super().__init__(ctx)
        self.rebuild()

    def rebuild(self):
        self.lm = dsp.LoudnessMeter(self.rate)
        self.tp = dsp.TruePeakMeter()
        self.peak = 0.0
        self.tp_max = 0.0
        self.tp_now = 0.0
        self.rms_pow = 0.0
        self.peak_now = 0.0
        self.hold_age = 0.0
        self._cell_rects = []

    def reset_peaks(self):
        self.peak = 0.0
        self.tp_max = 0.0
        self.hold_age = 0.0

    def reset(self):
        self.lm.reset()
        self.reset_peaks()

    def process(self, frame):
        l, r = frame.l, frame.r
        if len(l) == 0:
            return
        self.lm.process(l, r)
        pk = float(max(np.max(np.abs(l)), np.max(np.abs(r))))
        self.peak_now = pk
        tp = self.tp.process(l, r)
        self.tp_now = tp
        hold = self.opt_float("hold", 0.0)
        self.hold_age += frame.dt
        if hold > 0 and self.hold_age > hold:
            self.peak, self.tp_max = pk, tp
            self.hold_age = 0.0
        else:
            if pk > self.peak or tp > self.tp_max:
                self.hold_age = 0.0
            self.peak = max(self.peak, pk)
            self.tp_max = max(self.tp_max, tp)
        p = float(np.mean(l.astype(np.float64) ** 2 + r.astype(np.float64) ** 2) * 0.5)
        a = 1.0 - math.exp(-max(frame.dt, 1e-3) / 0.3)
        self.rms_pow += a * (p - self.rms_pow)

    def mousePressEvent(self, ev):
        """點 PK / TP 格子只重設峰值；點其他格子重設全部累計；連點兩下也是全部重設。"""
        win = self.window()
        if getattr(win, "is_frameless", lambda: False)():
            ev.ignore()                      # 無邊框時，按住拖曳要用來移動視窗
            return
        if ev.button() != Qt.LeftButton:
            ev.ignore()
            return
        x, y = float(ev.position().x()), float(ev.position().y())
        for lab, r in self._cell_rects:
            if r.contains(x, y):
                if lab in ("PK", "TP"):
                    self.reset_peaks()
                else:
                    self.reset()
                return

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.reset()

    def _cells(self):
        lm = self.lm
        rms = 10 * math.log10(self.rms_pow) if self.rms_pow > 1e-12 else -200.0
        cells = [
            ("M", "LUFS", lm.momentary, -50, 0, 1),
            ("S", "LUFS", lm.short_term, -50, 0, 1),
            ("I", "LUFS", lm.integrated, -50, 0, 1),
        ]
        if self.opts.get("show_lra", True):
            cells.append(("LRA", "LU", lm.lra, 0, 20, 1))
        cells.append(("PK", "dBFS", dsp.lin_to_db(self.peak, -200), -60, 0, 1))
        if self.opts.get("show_tp", True):
            cells.append(("TP", "dBTP", dsp.lin_to_db(self.tp_max, -200), -60, 3, 1))
        if self.opts.get("show_rms", True):
            cells.append(("RMS", "dBFS", rms, -60, 0, 1))
        return cells

    def paintEvent(self, ev):
        p = QPainter(self)
        self.paint_background(p)
        th = self.theme
        W, H = self.width(), self.height()
        cells = self._cells()
        n = len(cells)
        best = None
        for cols in range(1, n + 1):
            rows = math.ceil(n / cols)
            cw, ch = W / cols, H / rows
            score = min(cw / 2.2, ch)
            if best is None or score > best[0]:
                best = (score, cols, rows)
        _, cols, rows = best
        cw, ch = W / cols, H / rows
        target = self.opt_float("target", -14.0)
        self._cell_rects = []
        for i, (lab, unit, val, lo, hi, _) in enumerate(cells):
            cx, cy = (i % cols) * cw, (i // cols) * ch
            pad = 4
            x0, y0, w, h = cx + pad, cy + pad, cw - 2 * pad, ch - 2 * pad
            if w < 10 or h < 8:
                continue
            self._cell_rects.append((lab, QRectF(cx, cy, cw, ch)))
            valid = val is not None and val > -150
            frac = 0.0
            if valid:
                frac = min(1.0, max(0.0, (val - lo) / (hi - lo)))
            # 格子底色（深色，文字放在上面最清楚）
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 120))
            p.drawRoundedRect(QRectF(x0, y0, w, h), 3, 3)
            # 電平條：細條放在格子底部，不壓在文字後面
            strip = max(3.0, min(6.0, h * 0.14))
            sy = y0 + h - strip - 1
            p.setBrush(qc(th.grid, 200))
            p.drawRect(QRectF(x0 + 1, sy, w - 2, strip))
            if frac > 0:
                col = th.rgb(0.45 + 0.55 * frac)
                if lab in ("PK", "TP") and valid and val > -0.1:
                    col = th.warn
                p.setBrush(qc(col, 255))
                p.drawRect(QRectF(x0 + 1, sy, (w - 2) * frac, strip))
            if target and lab in ("M", "S", "I"):
                tx = x0 + 1 + (w - 2) * (target - lo) / (hi - lo)
                p.setPen(make_pen(th.accent, 1.5, 255))
                p.drawLine(int(tx), int(sy - 2), int(tx), int(sy + strip + 1))
            p.setBrush(Qt.NoBrush)
            txt = fmt_value(val if valid else (None if val is None else -200.0), 1)
            ty, th_ = y0, h - strip - 2
            vsize = max(8, min(th_ * 0.40, w * 0.17, 24))
            lsize = max(7, min(th_ * 0.28, 12))
            warn = lab in ("PK", "TP") and valid and val > -0.1
            draw_label(p, x0 + 6, ty, w * 0.40, th_, lab, th.subtext, int(lsize), bold=True)
            draw_label(p, x0, ty, w - 6, th_, txt, th.warn if warn else th.text, int(vsize),
                       mono=True, bold=True, flags=Qt.AlignRight | Qt.AlignVCenter)
            if th_ > 40:
                draw_label(p, x0, ty + 2, w - 6, 12, unit, th.subtext, 7,
                           flags=Qt.AlignRight | Qt.AlignTop)
        p.end()


# ============================================================
class StereometerModule(ModuleBase):
    NAME = "stereometer"
    TITLE = "立體聲"
    HINT = "向量示波器 + 左右平衡 + 立體寬度。游標停在色條上有白話說明。"
    DEFAULT_STRETCH = 2
    RES = 128
    OPTIONS = [
        dict(key="mode", label="顯示模式", type="choice", default="scaled",
             choices=[("scaled", "Scaled（dB 刻度，小聲也清楚）"),
                      ("linear", "Linear（線性，Mid/Side）"),
                      ("lissajous", "Lissajous（L-R 斜線）")]),
        dict(key="persist", label="殘影時間", type="choice", default=0.82,
             choices=[("短", 0.65), ("中", 0.82), ("長", 0.92)]),
        dict(key="gain", label="增益 (倍)", type="choice", default=1.0,
             choices=[("1", 1.0), ("2", 2.0), ("4", 4.0)]),
    ]
    ZONE_TEXT = {
        "mono": "單聲道：左右完全一樣",
        "stereo": "正常立體聲",
        "wide": "很寬：左右差異大，轉成單聲道時可能變小聲",
        "phase": "相位問題：左右接近反相，轉單聲道會消失",
    }

    def __init__(self, ctx):
        super().__init__(ctx)
        self.setMouseTracking(True)
        self.rebuild()

    def rebuild(self):
        self.img = np.zeros((self.RES, self.RES), np.float32)
        self.stats = dsp.StereoStats(0.3)
        self.res = None
        self._ref = None

    def process(self, frame):
        self.stats.update(frame.l, frame.r, max(frame.dt, 1e-3))
        self.res = self.stats.results()
        self.img *= float(self.opts.get("persist", 0.82)) ** (frame.dt * 60.0)
        if frame.n:
            l, r = frame.l, frame.r
            if frame.n > 4096:
                l, r = l[-4096:], r[-4096:]
            x, y = dsp.scope_xy(l, r, self.opts.get("mode", "scaled"),
                                self.opt_float("gain", 1.0))
            dsp.splat(self.img, x, y, 0.35)

    def _layout(self):
        W, H = self.width(), self.height()
        bar_h = 10
        pad = 4
        if H >= W * 0.9 or H > 100:
            # 上面示波器，下面兩條
            size = min(W - 2 * pad, H - 2 * bar_h - 4 * pad)
            if size < 24:
                size = max(24, min(W, H) - 2 * pad)
            scope = QRectF((W - size) / 2, pad, size, size)
            bal = QRectF(pad, scope.bottom() + pad, W - 2 * pad, bar_h)
            wid = QRectF(pad, bal.bottom() + pad, W - 2 * pad, bar_h)
        else:
            size = H - 2 * pad
            scope = QRectF(pad, pad, size, size)
            bx = scope.right() + 8
            bw = max(10, W - bx - pad)
            bal = QRectF(bx, H / 2 - bar_h - 4, bw, bar_h)
            wid = QRectF(bx, H / 2 + 4, bw, bar_h)
        return scope, bal, wid

    def event(self, ev):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QToolTip
        if ev.type() == QEvent.ToolTip:
            scope, bal, wid = self._layout()
            pos = ev.pos()
            if self.res is not None:
                if wid.adjusted(0, -4, 0, 4).contains(float(pos.x()), float(pos.y())):
                    z = dsp.WIDTH_ZONES[dsp.width_zone_index(self.res["width"])][4]
                    QToolTip.showText(ev.globalPos(), self.ZONE_TEXT[z], self)
                    return True
                if bal.adjusted(0, -4, 0, 4).contains(float(pos.x()), float(pos.y())):
                    b = self.res["balance_db"]
                    side = "右" if b > 0.5 else ("左" if b < -0.5 else "置中")
                    QToolTip.showText(ev.globalPos(), f"{side} {abs(b):.1f} dB" if side != "置中" else "置中", self)
                    return True
            QToolTip.hideText()
            ev.ignore()
            return True
        return super().event(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        self.paint_background(p)
        th = self.theme
        scope, bal, wid = self._layout()
        # 向量示波器
        res = self.RES
        idx = np.clip(np.sqrt(np.clip(self.img, 0, 1)) * 255.0, 0, 255).astype(np.uint8)
        arr = np.ascontiguousarray(th.lut[idx])
        self._ref = arr
        qi = QImage(arr.data, res, res, res * 3, QImage.Format_RGB888)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(scope, qi)
        p.setPen(make_pen(th.grid, 1, 220))
        cx, cy = scope.center().x(), scope.center().y()
        p.drawLine(QPointF(cx, scope.top()), QPointF(cx, scope.bottom()))
        p.drawLine(QPointF(scope.left(), cy), QPointF(scope.right(), cy))
        p.setBrush(Qt.NoBrush)
        p.drawRect(scope)
        mode = self.opts.get("mode", "scaled")
        if mode == "lissajous":
            p.drawLine(QPointF(scope.left(), scope.bottom()), QPointF(scope.right(), scope.top()))
        draw_label(p, scope.left() + 2, scope.top(), 12, 12, "L", th.text, 8, bold=True)
        draw_label(p, scope.right() - 14, scope.top(), 12, 12, "R", th.text, 8,
                   Qt.AlignRight | Qt.AlignVCenter)

        # 左右平衡條
        p.setPen(Qt.NoPen)
        p.setBrush(qc(th.grid, 170))
        p.drawRoundedRect(bal, 4, 4)
        p.setPen(make_pen(th.subtext, 1, 160))
        p.drawLine(QPointF(bal.center().x(), bal.top()), QPointF(bal.center().x(), bal.bottom()))
        # 寬度條：依分區上色
        p.setPen(Qt.NoPen)
        zone_cols = [0.35, 0.55, 0.8, 0.0]
        for i, z in enumerate(dsp.WIDTH_ZONES):
            c = th.warn if i == 3 else th.rgb(zone_cols[i])
            p.setBrush(qc(c, 110 if i != 3 else 120))
            p.drawRect(QRectF(wid.left() + z[2] * wid.width(), wid.top(),
                              (z[3] - z[2]) * wid.width(), wid.height()))
        if self.res is not None:
            b = max(-1.0, min(1.0, self.res["balance"]))
            bx = bal.center().x() + b * bal.width() / 2
            p.setBrush(qc(th.accent))
            p.drawEllipse(QPointF(bx, bal.center().y()), 5, 5)
            wp = dsp.width_to_pos(self.res["width"])
            wx = wid.left() + wp * wid.width()
            p.setBrush(qc(th.text))
            p.drawRect(QRectF(wx - 1.5, wid.top() - 2, 3, wid.height() + 4))
        p.end()


# ============================================================
class VuModule(ModuleBase):
    NAME = "vu"
    TITLE = "VU 表"
    HINT = "傳統指針式 VU，0 VU 對應的電平可調。"
    DEFAULT_STRETCH = 2
    OPTIONS = [
        dict(key="ref", label="0 VU 對應 (dBFS)", type="choice", default=-18.0,
             choices=[("-18（歐洲/常用）", -18.0), ("-20", -20.0), ("-14", -14.0), ("-12", -12.0)]),
        dict(key="channels", label="聲道", type="choice", default="two",
             choices=[("two", "L / R 兩支"), ("one", "合併一支")]),
    ]
    MARKS = [-20, -10, -7, -5, -3, 0, 3]

    def __init__(self, ctx):
        super().__init__(ctx)
        self.rebuild()

    def rebuild(self):
        self.vb = dsp.VuBallistics()
        self.vals = [-60.0, -60.0]

    def process(self, frame):
        self.vb.update(frame.l, frame.r, self.rate, max(frame.dt, 1e-3))
        self.vals = [self.vb.vu(0, self.opt_float("ref", -18.0)),
                     self.vb.vu(1, self.opt_float("ref", -18.0))]

    @staticmethod
    def _angle(vu):
        # -20 → -50°，0 → +20°，+3 → +40°（相對於垂直向上）
        pts = [(-20, -50.0), (-10, -28.0), (-5, -12.0), (0, 20.0), (3, 40.0)]
        v = max(-20.0, min(3.0, vu))
        for (a, aa), (b, bb) in zip(pts, pts[1:]):
            if v <= b:
                return aa + (v - a) / (b - a) * (bb - aa)
        return 40.0

    DW, DH = 170.0, 74.0            # 刻度盤的固定設計尺寸；視窗大小只決定整體縮放，不會裁切

    def _draw_meter(self, p, rect, vu):
        th = self.theme
        p.setPen(Qt.NoPen)
        p.setBrush(qc(th.grid, 90))
        p.drawRoundedRect(rect, 4, 4)
        s = min(rect.width() / self.DW, rect.height() / self.DH)
        if s <= 0.05:
            return
        p.save()
        p.translate(rect.center().x() - self.DW * s / 2, rect.center().y() - self.DH * s / 2)
        p.scale(s, s)
        design = QRectF(0.0, 0.0, self.DW, self.DH)
        p.setClipRect(design)
        pivot = QPointF(self.DW / 2, 104.0)
        radius = 92.0
        for m in self.MARKS:
            a = math.radians(self._angle(m))
            sx, sy = math.sin(a), -math.cos(a)
            r0 = radius * 0.86
            r1 = radius * (0.96 if m in (-20, -10, 0, 3) else 0.92)
            col = th.warn if m > 0 else th.text
            p.setPen(make_pen(col, 1.3, 210))
            p.drawLine(QPointF(pivot.x() + sx * r0, pivot.y() + sy * r0),
                       QPointF(pivot.x() + sx * r1, pivot.y() + sy * r1))
            if m in (-20, -10, -5, 0, 3):
                rr = radius * 0.74
                draw_label(p, pivot.x() + sx * rr - 12, pivot.y() + sy * rr - 7, 24, 14,
                           f"{m:+d}" if m else "0", col, 8, Qt.AlignCenter, bold=True)
        a = math.radians(self._angle(vu))
        sx, sy = math.sin(a), -math.cos(a)
        p.setPen(make_pen(th.rgb(0.85), 1.8))
        p.drawLine(pivot, QPointF(pivot.x() + sx * radius * 0.92, pivot.y() + sy * radius * 0.92))
        draw_label(p, 4, self.DH - 14, 30, 12, "VU", th.subtext, 8, bold=True)
        p.restore()

    def paintEvent(self, ev):
        p = QPainter(self)
        self.paint_background(p)
        W, H = self.width(), self.height()
        pad = 4
        p.setRenderHint(QPainter.Antialiasing, True)
        if self.opts.get("channels", "two") == "one":
            self._draw_meter(p, QRectF(pad, pad, W - 2 * pad, H - 2 * pad),
                             max(self.vals))
        else:
            half = (W - 3 * pad) / 2
            self._draw_meter(p, QRectF(pad, pad, half, H - 2 * pad), self.vals[0])
            self._draw_meter(p, QRectF(2 * pad + half, pad, half, H - 2 * pad), self.vals[1])
        p.end()
