"""主視窗：橫條／四宮格版面、滑鼠移上去才出現的按鈕、彈出視窗、右鍵選單。"""

import os
import threading
import time

import numpy as np
from PySide6.QtCore import Qt, QTimer, QPoint, QRect, Signal, QObject
from PySide6.QtGui import QCursor, QAction, QColor
from PySide6.QtWidgets import (QWidget, QGridLayout, QHBoxLayout, QToolButton, QLabel,
                               QMenu, QSizeGrip, QVBoxLayout, QApplication, QFileDialog)

from . import appbar, dsp
from .platform_util import IS_MAC, open_path
from .recorder import Recorder, default_folder
from .base import Context, qc
from .capture import AudioEngine, Frame
from .m_levels import LoudnessModule, StereometerModule, VuModule
from .m_spectrum import SpectrogramModule, SpectrumModule
from .m_wave import OscilloscopeModule, WaveformModule
from .settings import MODULE_ORDER, Settings
from .theme import Theme

MODULE_CLASSES = {
    "spectrogram": SpectrogramModule,
    "spectrum": SpectrumModule,
    "stereometer": StereometerModule,
    "loudness": LoudnessModule,
    "waveform": WaveformModule,
    "oscilloscope": OscilloscopeModule,
    "vu": VuModule,
}

BAR_DEFAULT_H = 150


def _btn_style(theme):
    r, g, b = theme.text
    return (f"QToolButton{{background:rgba(20,14,30,190);color:rgb({r},{g},{b});border:none;"
            f"border-radius:4px;font-size:12px;min-width:22px;min-height:20px;}}"
            f"QToolButton:hover{{background:rgba(90,60,130,230);}}")


class TargetLoader(QObject):
    done = Signal(str)          # 錯誤訊息（空字串 = 成功）


class ModuleFrame(QWidget):
    """包住一個模組；滑鼠移上去才顯示 ◀ ⧉ ▶ ⚙ 四顆按鈕。"""

    def __init__(self, win, module):
        super().__init__()
        self.win = win
        self.module = module
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(module)
        self.box = QWidget(self)
        hl = QHBoxLayout(self.box)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(2)
        self.buttons = []
        for text, tip, fn in (("◀", "往左移", lambda: win.move_module(module.NAME, -1)),
                              ("⧉", "彈出／放回", lambda: win.toggle_popout(module.NAME)),
                              ("▶", "往右移", lambda: win.move_module(module.NAME, 1)),
                              ("⚙", "設定", lambda: win.open_settings(module.NAME))):
            b = QToolButton(self.box)
            b.setText(text)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            hl.addWidget(b)
            self.buttons.append(b)
        self.box.adjustSize()
        self.box.hide()
        self.restyle()

    def restyle(self):
        css = _btn_style(self.module.theme)
        for b in self.buttons:
            b.setStyleSheet(css)

    def resizeEvent(self, ev):
        self.box.adjustSize()
        self.box.move(max(0, self.width() - self.box.width() - 4), 4)
        super().resizeEvent(ev)

    def set_hover(self, on: bool):
        if on != self.box.isVisible():
            self.box.setVisible(on)
            if on:
                self.box.raise_()

    def mousePressEvent(self, ev):
        # 無邊框模式：在任何地方按住左鍵拖曳就能移動視窗
        if ev.button() == Qt.LeftButton and self.win.is_frameless() and not self.win.is_locked() \
                and not self.win.popped_has(self):
            h = self.win.windowHandle()
            if h is not None:
                h.startSystemMove()
                return
        super().mousePressEvent(ev)


class PopoutWindow(QWidget):
    def __init__(self, win, frame, name):
        super().__init__(None, Qt.Window)
        self.win = win
        self.frame = frame
        self.name = name
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(frame)
        self.setWindowTitle(frame.module.TITLE)
        self.resize(480, 300)
        if win.settings.get("always_on_top"):
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)

    def closeEvent(self, ev):
        self.win.popin(self.name)
        ev.accept()


class MainWindow(QWidget):
    def __init__(self, settings: Settings = None):
        super().__init__()
        self.settings = settings or Settings()
        d = self.settings.data
        self.theme = Theme(d["theme"].get("name", "inferno"), d["theme"].get("custom"))
        self.ctx = Context(self.settings, self.theme)
        self.engine = AudioEngine()
        self.recorder = Recorder(48000)
        self.recorder.folder = d.get("record_dir") or default_folder()
        try:                                       # 啟動時就建立錄音資料夾
            os.makedirs(self.recorder.folder, exist_ok=True)
        except OSError:
            pass
        self._flash_text = ""
        self._flash_until = 0.0
        self.modules = {}
        self.frames = {}
        self.popups = {}
        self.paused = False
        self.settings_dialog = None
        self._last_t = time.time()
        self._rate_ver = -1
        self._fps_note = None

        for name in MODULE_ORDER:
            m = MODULE_CLASSES[name](self.ctx)
            self.modules[name] = m
            self.frames[name] = ModuleFrame(self, m)

        self.setWindowTitle("NoMeterWhat")
        self.setMinimumSize(120, 60)
        self.setAcceptDrops(True)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(1)
        self.status = QLabel(self)
        self.status.setWordWrap(True)
        self.status.hide()
        self.rec_label = QLabel(self)
        self.rec_label.setStyleSheet("color: rgb(255,80,80); background: rgba(0,0,0,160);"
                                     "padding: 1px 6px; border-radius: 3px; font-weight: bold;")
        self.rec_label.hide()
        self.grip = QSizeGrip(self)
        self.grip.hide()
        self._apply_window_flags(first=True)
        self.apply_theme()
        self.relayout()
        geo = d.get("geometry")
        if d.get("dock"):
            pass                                   # 位置與大小由 apply_dock 決定
        elif isinstance(geo, list) and len(geo) == 4 and self._geo_visible(geo):
            self.setGeometry(*[int(v) for v in geo])
        else:
            self.resize(1000, BAR_DEFAULT_H if d["layout"] == "bar" else 520)

        self.engine.open(d.get("source", "default"))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(max(1, int(1000 / d["fps"])))
        self._load_saved_target()

    # ---------------------------------------------------------------- 基本
    def _geo_visible(self, geo):
        try:
            r = QRect(int(geo[0]), int(geo[1]), int(geo[2]), int(geo[3]))
            for s in QApplication.screens():
                if s.availableGeometry().intersects(r):
                    return geo[2] >= 100 and geo[3] >= 40
        except (TypeError, ValueError):
            pass
        return False

    def is_frameless(self):
        return bool(self.windowFlags() & Qt.FramelessWindowHint)

    def popped_has(self, frame):
        return any(f is frame for f in (self.frames[n] for n in self.popups))

    def _apply_window_flags(self, first=False):
        d = self.settings.data
        appbar.remove_all()                       # 視窗重建後 handle 會變，先解除舊的保留空間
        dock = bool(d.get("dock"))
        flags = Qt.Window
        if d.get("frameless") or dock:
            flags |= Qt.FramelessWindowHint
        if d.get("always_on_top") or dock:
            flags |= Qt.WindowStaysOnTopHint
        was_visible = self.isVisible()
        geo = self.geometry()
        self.setWindowFlags(flags)
        if not first and not dock:
            self.setGeometry(geo)
        if was_visible:
            self.show()
        self.grip.setVisible(bool(d.get("frameless")) and not dock)
        self._place_overlays()
        QTimer.singleShot(80, self.apply_dock)

    def is_docked(self):
        return bool(self.settings.data.get("dock"))

    def is_locked(self):
        """置頂或固定在上方時，位置鎖住不能拖動。"""
        d = self.settings.data
        return bool(d.get("dock") or d.get("always_on_top"))

    def _update_lock(self):
        self._lock_pos = (self.x(), self.y()) if self.is_locked() else None

    def apply_dock(self):
        """固定在螢幕最上方，寬度＝螢幕寬度，並請 Windows 把其他視窗的頂端往下讓。"""
        if not self.is_docked():
            appbar.remove_all()
            self._update_lock()
            return
        scr = self.screen() or QApplication.primaryScreen()
        dpr = float(scr.devicePixelRatio())
        g = scr.availableGeometry() if IS_MAC else scr.geometry()   # macOS: stay below the menu bar
        h = int(self.settings.data.get("dock_height", BAR_DEFAULT_H))
        rc = appbar.dock_top(int(self.winId()), int(g.x() * dpr), int(g.y() * dpr),
                             int(g.width() * dpr), int(h * dpr))
        if rc:
            l, t, r, b = rc
            self.setGeometry(round(l / dpr), round(t / dpr), round((r - l) / dpr), round((b - t) / dpr))
        else:
            self.setGeometry(g.x(), g.y(), g.width(), h)
        self._update_lock()

    def set_dock(self, on: bool):
        self.settings.set("dock", bool(on))
        self._apply_window_flags()

    def set_dock_height(self, h: int):
        self.settings.set("dock_height", int(min(900, max(60, h))))
        self.apply_dock()

    def _place_overlays(self):
        self.grip.move(self.width() - self.grip.width(), self.height() - self.grip.height())
        self.grip.raise_()
        self.status.setGeometry(8, self.height() - 22, max(50, self.width() - 40), 18)
        self.rec_label.adjustSize()
        self.rec_label.move(8, 6)

    def resizeEvent(self, ev):
        self._place_overlays()
        if not self.is_docked():
            self.settings.data["geometry"] = [self.x(), self.y(), self.width(), self.height()]
            self.settings.touch()
        super().resizeEvent(ev)

    def moveEvent(self, ev):
        lp = getattr(self, "_lock_pos", None)
        if lp is not None and self.is_locked() and (self.x(), self.y()) != lp \
                and not getattr(self, "_snapping", False):
            self._snapping = True
            self.move(lp[0], lp[1])           # 鎖定時被拖走就彈回原位
            self._snapping = False
            return
        if not self.is_docked():
            self.settings.data["geometry"] = [self.x(), self.y(), self.width(), self.height()]
            self.settings.touch()
        super().moveEvent(ev)

    def closeEvent(self, ev):
        for n in list(self.popups):
            self.popin(n)
        if not self.is_docked():
            self.settings.data["geometry"] = [self.x(), self.y(), self.width(), self.height()]
        self.settings.flush(force=True)
        self.timer.stop()
        saved = self.recorder.stop()
        appbar.remove_all()
        self.engine.shutdown()
        ev.accept()
        QApplication.quit()

    # ---------------------------------------------------------------- 版面
    def visible_names(self):
        d = self.settings.data
        return [n for n in d["order"] if d["visible"].get(n) and n not in self.popups]

    def relayout(self):
        while self.grid.count():
            self.grid.takeAt(0)
        names = self.visible_names()
        for n, fr in self.frames.items():
            if n not in names and n not in self.popups:
                fr.hide()
        layout = self.settings.data["layout"]
        for c in range(8):
            self.grid.setColumnStretch(c, 0)
        for r in range(8):
            self.grid.setRowStretch(r, 0)
        if layout == "quad":
            names = names[:4]
            for i, n in enumerate(names):
                self.grid.addWidget(self.frames[n], i // 2, i % 2)
                self.frames[n].show()
            for n in self.visible_names()[4:]:
                self.frames[n].hide()
            self.grid.setColumnStretch(0, 1)
            self.grid.setColumnStretch(1, 1)
            self.grid.setRowStretch(0, 1)
            self.grid.setRowStretch(1, 1)
        else:
            for i, n in enumerate(names):
                self.grid.addWidget(self.frames[n], 0, i)
                self.frames[n].show()
                self.grid.setColumnStretch(i, self.modules[n].DEFAULT_STRETCH)
            self.grid.setRowStretch(0, 1)
        self.status.raise_()
        self.grip.raise_()

    def set_layout(self, layout: str):
        if layout not in ("bar", "quad"):
            return
        self.settings.set("layout", layout)
        self.relayout()
        if self.is_docked():
            self.settings.set("dock_height", BAR_DEFAULT_H if layout == "bar" else 380)
            self.apply_dock()
            return
        if layout == "quad" and self.height() < 300:
            self.resize(max(self.width() // 2, 640), 480)
        if layout == "bar" and self.height() > 250:
            self.resize(max(self.width(), 900), BAR_DEFAULT_H)

    def set_visible(self, name: str, on: bool):
        self.settings.data["visible"][name] = bool(on)
        self.settings.touch()
        if not on and name in self.popups:
            self.popin(name)
        self.relayout()

    def move_module(self, name: str, step: int):
        order = self.settings.data["order"]
        vis = [n for n in order if self.settings.data["visible"].get(n)]
        if name not in vis:
            return
        i = vis.index(name)
        j = i + step
        if not 0 <= j < len(vis):
            return
        a, b = order.index(vis[i]), order.index(vis[j])
        order[a], order[b] = order[b], order[a]
        self.settings.touch()
        self.relayout()

    def set_order(self, order):
        self.settings.data["order"] = list(order)
        self.settings.touch()
        self.relayout()

    # ---------------------------------------------------------------- 彈出
    def toggle_popout(self, name: str):
        if name in self.popups:
            self.popin(name)
            return
        fr = self.frames[name]
        pw = PopoutWindow(self, fr, name)
        self.popups[name] = pw
        pw.show()
        self.relayout()

    def popin(self, name: str):
        pw = self.popups.pop(name, None)
        if pw is None:
            return
        fr = self.frames[name]
        pw.layout().removeWidget(fr)
        fr.setParent(self)
        self.relayout()
        pw.hide()
        pw.deleteLater()

    # ---------------------------------------------------------------- 設定動作
    def open_settings(self, focus_module=None):
        from .dialogs import SettingsDialog
        if self.settings_dialog is not None:
            self.settings_dialog.raise_()
            self.settings_dialog.activateWindow()
            if focus_module:
                self.settings_dialog.focus_module(focus_module)
            return
        dlg = SettingsDialog(self, focus_module)
        self.settings_dialog = dlg
        dlg.finished.connect(lambda _=0: setattr(self, "settings_dialog", None))
        dlg.show()

    def set_always_on_top(self, on: bool):
        self.settings.set("always_on_top", bool(on))
        self._apply_window_flags()
        for pw in self.popups.values():
            pw.setWindowFlag(Qt.WindowStaysOnTopHint, bool(on))
            pw.show()

    def set_frameless(self, on: bool):
        self.settings.set("frameless", bool(on))
        self._apply_window_flags()

    def toggle_frameless(self):
        if self.is_docked():
            return
        self.set_frameless(not self.settings.data.get("frameless"))

    def change_source(self, source_id: str):
        self.settings.set("source", source_id)
        self.engine.open(source_id)
        self._reset_all()

    def refresh_devices(self):
        self.engine.refresh_devices()

    def _reset_all(self):
        for m in self.modules.values():
            m.set_rate(self.engine.rate)
        self._rate_ver = self.engine.rate_version

    def module_options_changed(self, name: str):
        self.settings.touch()
        self.modules[name].options_changed()

    def set_fps(self, fps: int):
        fps = int(min(144, max(15, fps)))
        self.settings.set("fps", fps)
        self.timer.start(max(1, int(1000 / fps)))

    def apply_theme(self):
        d = self.settings.data["theme"]
        self.theme.set(d.get("name", "inferno"), d.get("custom"))
        for m in self.modules.values():
            m.on_theme()
            m.update()
        for f in self.frames.values():
            f.restyle()
        r, g, b = self.theme.text
        self.status.setStyleSheet(f"color: rgb({r},{g},{b}); background: rgba(0,0,0,150);"
                                  "padding: 1px 4px; border-radius: 3px;")
        from PySide6.QtGui import QPalette
        pal = self.palette()
        pal.setColor(QPalette.Window, qc(self.theme.bg))
        self.setPalette(pal)
        self.setAutoFillBackground(True)
        self.update()

    def set_theme(self, name: str, custom=None):
        self.settings.data["theme"] = {"name": name, "custom": custom}
        self.settings.touch()
        self.apply_theme()

    # ---------------------------------------------------------------- 目標曲線
    def _load_saved_target(self):
        path = self.settings.data["target"].get("path", "")
        if path:
            self.load_target(path)

    def load_target(self, path: str):
        import os
        tc = self.ctx.target
        tc.loading = True
        tc.error = ""
        self.settings.data["target"]["path"] = path
        self.settings.data["target"]["enabled"] = True
        self.settings.touch()

        def work():
            try:
                import soundfile as sf
                data, fs = sf.read(path, dtype="float32", always_2d=True)
                mono = data.mean(axis=1)
                res = dsp.compute_target_curve(mono, fs)
                if res is None:
                    raise ValueError("檔案太短或沒有聲音")
                tc.set(res[0], res[1], os.path.basename(path))
            except Exception as e:                                # noqa
                tc.clear()
                tc.error = f"無法讀取參考曲目：{e}"
        threading.Thread(target=work, daemon=True).start()

    def clear_target(self):
        self.ctx.target.clear()
        self.settings.data["target"]["path"] = ""
        self.settings.touch()

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        for u in ev.mimeData().urls():
            p = u.toLocalFile()
            if p.lower().endswith((".wav", ".mp3", ".flac", ".ogg", ".aiff", ".aif")):
                self.load_target(p)
                return

    # ---------------------------------------------------------------- 右鍵選單與按鍵
    def contextMenuEvent(self, ev):
        m = QMenu(self)
        a = m.addAction("設定…")
        a.triggered.connect(lambda: self.open_settings())
        a = m.addAction("繼續" if self.paused else "暫停（凍結畫面）")
        a.triggered.connect(self.toggle_pause)
        a = m.addAction("停止錄音" if self.recorder.recording else "開始錄音  (R)")
        a.triggered.connect(self.toggle_record)
        a = m.addAction("儲存最近 10 秒  (1)")
        a.triggered.connect(lambda: self.save_clip(10))
        a = m.addAction("儲存最近 60 秒  (2)")
        a.triggered.connect(lambda: self.save_clip(60))
        a = m.addAction("開啟錄音資料夾")
        a.triggered.connect(self.open_record_folder)
        m.addSeparator()
        a = m.addAction("切換：橫條 ↔ 四宮格")
        a.triggered.connect(lambda: self.set_layout("quad" if self.settings.data["layout"] == "bar" else "bar"))
        a = m.addAction("固定在螢幕上方")
        a.setCheckable(True)
        a.setChecked(self.is_docked())
        a.triggered.connect(self.set_dock)
        a = m.addAction("視窗置頂並鎖定位置")
        a.setCheckable(True)
        a.setChecked(bool(self.settings.data.get("always_on_top")))
        a.triggered.connect(self.set_always_on_top)
        a = m.addAction("無邊框")
        a.setEnabled(not self.is_docked())
        a.setCheckable(True)
        a.setChecked(bool(self.settings.data.get("frameless")))
        a.triggered.connect(self.set_frameless)
        a = m.addAction("重設響度累計")
        a.triggered.connect(self.modules["loudness"].reset)
        m.addSeparator()
        a = m.addAction("使用說明")
        a.triggered.connect(lambda: self.open_manual("zh"))
        a = m.addAction("User Manual (English)")
        a.triggered.connect(lambda: self.open_manual("en"))
        a = m.addAction("結束")
        a.triggered.connect(self.close)
        m.exec(ev.globalPos())

    def keyPressEvent(self, ev):
        k = ev.key()
        if k == Qt.Key_Space:
            self.toggle_pause()
        elif k == Qt.Key_R:
            self.toggle_record()
        elif k == Qt.Key_1:
            self.save_clip(10)
        elif k == Qt.Key_2:
            self.save_clip(60)
        elif k == Qt.Key_F11:
            self.toggle_frameless()
        elif k == Qt.Key_Escape and self.is_frameless() and not self.is_docked():
            self.set_frameless(False)
        else:
            super().keyPressEvent(ev)

    # ---------------------------------------------------------------- 錄音與剪輯
    def _flash(self, text: str, secs: float = 4.0):
        self._flash_text = text
        self._flash_until = time.time() + secs

    def set_record_dir(self, folder: str):
        self.settings.set("record_dir", folder)
        self.recorder.folder = folder or default_folder()
        try:
            os.makedirs(self.recorder.folder, exist_ok=True)
        except OSError:
            pass

    def save_clip(self, seconds: int):
        def done(path, err):
            # 在背景執行緒呼叫：只改文字，由主迴圈顯示
            import os
            self._flash(("已儲存：" + os.path.basename(path)) if path else err, 5.0)
        self.recorder.save_clip(seconds, done)

    def toggle_record(self):
        import os
        if self.recorder.recording:
            path = self.recorder.stop()
            self._flash("已儲存：" + os.path.basename(path) if path else "", 5.0)
        else:
            if self.recorder.start(self.settings.data.get("record_dir") or default_folder()):
                self._flash("開始錄音", 2.0)
            else:
                self._flash(self.recorder.last_error, 6.0)

    def open_manual(self, lang="zh"):
        try:
            from .app import resource_path
            open_path(resource_path(os.path.join("docs", "NMW_Manual_%s.html" % lang)))
        except ImportError:
            pass

    def open_record_folder(self):
        import os
        folder = self.recorder.folder
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            pass
        open_path(folder)

    def toggle_pause(self):
        self.paused = not self.paused
        # 暫停時不需要分析，把更新率降到 10 fps（只剩滑鼠按鈕與狀態檢查）
        self.timer.start(100 if self.paused else max(1, int(1000 / self.settings.data["fps"])))
        if not self.paused:
            self._last_t = time.time()

    # ---------------------------------------------------------------- 主迴圈
    def tick(self):
        now = time.time()
        dt = max(1e-4, min(now - self._last_t, 0.5))
        self._last_t = now
        eng = self.engine

        left, right = eng.pull(now)                      # 暫停時也持續收音，錄音才不會斷
        if eng.rate_version != self._rate_ver:
            self._reset_all()
        self.recorder.set_rate(eng.rate)
        self.recorder.feed(left, right)
        if not self.paused:
            frame = Frame(left, right, dt, eng.rate, eng, now)
            active = [n for n in self.modules if self.frames[n].isVisible()
                      or n in self.popups]
            for n in active:
                try:
                    self.modules[n].tick(frame)
                except Exception:                               # 單一模組出錯不要拖垮整個程式
                    import traceback
                    from .app import log_error
                    log_error(f"模組 {n} 發生錯誤：\n{traceback.format_exc()}")
                    self.settings.data["visible"][n] = False
                    self.relayout()

        # 滑鼠移上去才顯示按鈕
        self._tick_n = getattr(self, "_tick_n", 0) + 1
        pos = QCursor.pos()
        for n, fr in (self.frames.items() if self._tick_n % 3 == 0 else ()):
            if fr.isVisible():
                inside = fr.rect().contains(fr.mapFromGlobal(pos)) and \
                    (fr.window().isActiveWindow() or fr.underMouse() or True)
                fr.set_hover(bool(inside))

        # 錄音指示（只有錄音中才出現）
        if self.recorder.recording:
            sec = int(self.recorder.elapsed())
            t = f"● {sec // 60:02d}:{sec % 60:02d}"
            if self.rec_label.text() != t:
                self.rec_label.setText(t)
                self.rec_label.adjustSize()
            self.rec_label.show()
            self.rec_label.raise_()
        elif self.rec_label.isVisible():
            self.rec_label.hide()

        # 狀態列：只在有問題或剛存檔時才顯示文字
        txt = ""
        if time.time() < self._flash_until and self._flash_text:
            txt = self._flash_text
        elif eng.state == "error" or eng.message:
            txt = eng.message
        elif self.ctx.target.error:
            txt = self.ctx.target.error
        if txt != self.status.text():
            self.status.setText(txt)
        self.status.setVisible(bool(txt))
        if txt:
            self.status.raise_()

        title = "NoMeterWhat"
        if eng.device_name:
            title += " — " + eng.device_name
        if self.paused:
            title += "（暫停）"
        if title != self.windowTitle():
            self.setWindowTitle(title)
        self.settings.flush()
