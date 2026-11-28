"""設定視窗：音源、版面、模組、各模組選項、配色、目標曲線。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QDialog, QTabWidget, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
                               QComboBox, QCheckBox, QPushButton, QLabel, QListWidget,
                               QListWidgetItem, QFileDialog, QColorDialog, QSpinBox, QScrollArea)

from .theme import PRESETS
from .window import MODULE_CLASSES


def _set_combo(combo: QComboBox, value):
    for i in range(combo.count()):
        if combo.itemData(i) == value:
            combo.setCurrentIndex(i)
            return
        try:
            if float(combo.itemData(i)) == float(value):
                combo.setCurrentIndex(i)
                return
        except (TypeError, ValueError):
            pass


class SettingsDialog(QDialog):
    def __init__(self, win, focus_module=None):
        super().__init__(win)
        self.win = win
        self.setWindowTitle("設定")
        self.resize(520, 520)
        self.tabs = QTabWidget()
        lay = QVBoxLayout(self)
        lay.addWidget(self.tabs)
        self._tab_index = {}
        self._build_general()
        self._build_modules()
        self._build_theme()
        self._build_target()
        self._build_record()
        for name, cls in MODULE_CLASSES.items():
            self._build_module_options(name, cls)
        if focus_module:
            self.focus_module(focus_module)

    def focus_module(self, name):
        i = self._tab_index.get(name)
        if i is not None:
            self.tabs.setCurrentIndex(i)

    # ---------------------------------------------------------------- 一般
    def _build_general(self):
        w = QWidget()
        f = QFormLayout(w)
        d = self.win.settings.data

        self.src = QComboBox()
        self._fill_sources()
        self.src.currentIndexChanged.connect(self._source_changed)
        refresh = QPushButton("重新掃描")
        refresh.clicked.connect(self._refresh)
        row = QHBoxLayout()
        row.addWidget(self.src, 1)
        row.addWidget(refresh)
        f.addRow("音訊來源", row)
        note = QLabel("「預設輸出裝置」＝你聽到的聲音。ASIO 請選「DAW 插件」（需安裝 NMW Sender）。")
        note.setStyleSheet("color: gray;")
        f.addRow("", note)

        lay = QComboBox()
        lay.addItem("橫條", "bar")
        lay.addItem("四宮格 (2×2)", "quad")
        _set_combo(lay, d["layout"])
        lay.currentIndexChanged.connect(lambda _: self.win.set_layout(lay.currentData()))
        f.addRow("版面", lay)

        dock = QCheckBox("固定在螢幕上方（寬度＝螢幕寬度，其他視窗會停在它下面）")
        dock.setChecked(bool(d.get("dock")))
        dock.toggled.connect(self.win.set_dock)
        f.addRow("", dock)
        dh = QSpinBox()
        dh.setRange(60, 900)
        dh.setValue(int(d.get("dock_height", 150)))
        dh.valueChanged.connect(self.win.set_dock_height)
        f.addRow("固定高度 (像素)", dh)

        top = QCheckBox("視窗置頂並鎖定位置（不能拖動）")
        top.setChecked(bool(d.get("always_on_top")))
        top.toggled.connect(self.win.set_always_on_top)
        f.addRow("", top)
        fl = QCheckBox("無邊框（按住拖曳移動；F11 或 Esc 切換回來）")
        fl.setChecked(bool(d.get("frameless")))
        fl.toggled.connect(self.win.set_frameless)
        f.addRow("", fl)
        self.top_cb, self.fl_cb = top, fl
        self.dock_note = QLabel("已固定在螢幕上方：自動置頂、鎖定位置、無邊框，所以這兩項不能單獨更改。\n"
                                "想自由移動或使用一般視窗，請先取消「固定在螢幕上方」。")
        self.dock_note.setStyleSheet("color: gray;")
        f.addRow("", self.dock_note)
        dock.toggled.connect(lambda _=False: self._sync_dock_ui())
        self._sync_dock_ui()

        fps = QSpinBox()
        fps.setRange(15, 144)
        fps.setValue(int(d.get("fps", 60)))
        fps.valueChanged.connect(self.win.set_fps)
        f.addRow("更新率 (fps，越低越省電)", fps)
        self.tabs.addTab(w, "一般")

    def _sync_dock_ui(self):
        d = self.win.settings.data
        docked = bool(d.get("dock"))
        for cb, key in ((self.top_cb, "always_on_top"), (self.fl_cb, "frameless")):
            cb.blockSignals(True)
            cb.setChecked(True if docked else bool(d.get(key)))
            cb.blockSignals(False)
            cb.setEnabled(not docked)
        self.dock_note.setVisible(docked)

    def _fill_sources(self):
        self.src.blockSignals(True)
        self.src.clear()
        try:
            sources = self.win.engine.list_sources()
        except Exception:
            sources = []
        for s in sources:
            self.src.addItem(s.label, s.id)
        _set_combo(self.src, self.win.settings.data.get("source", "default"))
        self.src.blockSignals(False)

    def _source_changed(self, _):
        sid = self.src.currentData()
        if sid:
            self.win.change_source(sid)

    def _refresh(self):
        self.win.refresh_devices()
        self._fill_sources()

    # ---------------------------------------------------------------- 模組清單
    def _build_modules(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("勾選要顯示的模組，用右邊按鈕調整順序（橫條由左到右）。"))
        self.mlist = QListWidget()
        self._fill_modules()
        self.mlist.itemChanged.connect(self._module_checked)
        row = QHBoxLayout()
        row.addWidget(self.mlist, 1)
        col = QVBoxLayout()
        up, down = QPushButton("上移"), QPushButton("下移")
        up.clicked.connect(lambda: self._move(-1))
        down.clicked.connect(lambda: self._move(1))
        col.addWidget(up)
        col.addWidget(down)
        col.addStretch(1)
        row.addLayout(col)
        v.addLayout(row)
        self.tabs.addTab(w, "模組")

    def _fill_modules(self):
        self.mlist.blockSignals(True)
        self.mlist.clear()
        d = self.win.settings.data
        for n in d["order"]:
            it = QListWidgetItem(MODULE_CLASSES[n].TITLE)
            it.setData(Qt.UserRole, n)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if d["visible"].get(n) else Qt.Unchecked)
            it.setToolTip(MODULE_CLASSES[n].HINT)
            self.mlist.addItem(it)
        self.mlist.blockSignals(False)

    def _module_checked(self, item):
        self.win.set_visible(item.data(Qt.UserRole), item.checkState() == Qt.Checked)

    def _move(self, step):
        row = self.mlist.currentRow()
        new = row + step
        if row < 0 or not 0 <= new < self.mlist.count():
            return
        order = [self.mlist.item(i).data(Qt.UserRole) for i in range(self.mlist.count())]
        order[row], order[new] = order[new], order[row]
        self.win.set_order(order)
        self._fill_modules()
        self.mlist.setCurrentRow(new)

    # ---------------------------------------------------------------- 配色
    def _build_theme(self):
        w = QWidget()
        f = QFormLayout(w)
        d = self.win.settings.data["theme"]
        self.theme_combo = QComboBox()
        for k, p in PRESETS.items():
            self.theme_combo.addItem(p["label"], k)
        self.theme_combo.addItem("自訂", "custom")
        _set_combo(self.theme_combo, d.get("name", "inferno"))
        self.theme_combo.currentIndexChanged.connect(self._theme_changed)
        f.addRow("配色", self.theme_combo)
        f.addRow("", QLabel("自訂配色：由低（背景）到高（最強）6 個顏色，按下去選色。"))
        row = QHBoxLayout()
        self.color_btns = []
        for i in range(6):
            b = QPushButton()
            b.setFixedSize(44, 28)
            b.clicked.connect(lambda _=False, i=i: self._pick_color(i))
            self.color_btns.append(b)
            row.addWidget(b)
        f.addRow(row)
        self._refresh_color_buttons()
        self.tabs.addTab(w, "配色")

    def _current_stops(self):
        d = self.win.settings.data["theme"]
        if d.get("custom"):
            return [list(c) for c in d["custom"]]
        return [list(c) for c in self.win.theme.stops]

    def _refresh_color_buttons(self):
        for b, c in zip(self.color_btns, self.win.theme.stops):
            b.setStyleSheet(f"background: rgb({int(c[0])},{int(c[1])},{int(c[2])});")

    def _theme_changed(self, _):
        name = self.theme_combo.currentData()
        if name == "custom":
            self.win.set_theme("custom", self._current_stops())
        else:
            self.win.set_theme(name, self.win.settings.data["theme"].get("custom"))
        self._refresh_color_buttons()

    def _pick_color(self, i):
        stops = self._current_stops()
        c = QColorDialog.getColor(QColor(*[int(v) for v in stops[i]]), self, "選擇顏色")
        if not c.isValid():
            return
        stops[i] = [c.red(), c.green(), c.blue()]
        self.win.set_theme("custom", stops)
        _set_combo(self.theme_combo, "custom")
        self._refresh_color_buttons()

    # ---------------------------------------------------------------- 目標曲線
    def _build_target(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("選一首參考曲目（WAV / MP3 / FLAC），頻譜上會疊一條紅色虛線，\n"
                           "顯示那首歌的平均頻率分佈，方便比對自己的混音。\n"
                           "也可以直接把檔案拖進主視窗。"))
        self.tlabel = QLabel("")
        v.addWidget(self.tlabel)
        row = QHBoxLayout()
        pick = QPushButton("選擇檔案…")
        pick.clicked.connect(self._pick_target)
        clear = QPushButton("清除")
        clear.clicked.connect(self._clear_target)
        row.addWidget(pick)
        row.addWidget(clear)
        row.addStretch(1)
        v.addLayout(row)
        en = QCheckBox("顯示目標曲線")
        en.setChecked(bool(self.win.settings.data["target"].get("enabled", True)))
        en.toggled.connect(self._target_enabled)
        v.addWidget(en)
        v.addStretch(1)
        self._update_target_label()
        self.tabs.addTab(w, "目標曲線")

    def _update_target_label(self):
        p = self.win.settings.data["target"].get("path", "")
        self.tlabel.setText(p if p else "（尚未選擇）")

    def _pick_target(self):
        path, _ = QFileDialog.getOpenFileName(self, "選擇參考曲目", "",
                                              "音訊檔 (*.wav *.mp3 *.flac *.ogg *.aiff)")
        if path:
            self.win.load_target(path)
            self._update_target_label()

    def _clear_target(self):
        self.win.clear_target()
        self._update_target_label()

    def _target_enabled(self, on):
        self.win.settings.data["target"]["enabled"] = bool(on)
        self.win.settings.touch()

    # ---------------------------------------------------------------- 錄音
    def _build_record(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("程式會隨時保留最近 60 秒的聲音。\n"
                           "存下的檔案是 32-bit float WAV，電平原封不動（超過 0 dBFS 也會保留）。\n"
                           "快捷鍵：R＝開始/停止錄音　1＝存最近 10 秒　2＝存最近 60 秒"))
        self.rec_dir = QLabel(self.win.recorder.folder)
        self.rec_dir.setWordWrap(True)
        v.addWidget(self.rec_dir)
        row = QHBoxLayout()
        for text, fn in (("選擇資料夾…", self._pick_rec_dir), ("開啟資料夾", self.win.open_record_folder)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        row2 = QHBoxLayout()
        for text, fn in (("存最近 10 秒", lambda: self.win.save_clip(10)),
                         ("存最近 60 秒", lambda: self.win.save_clip(60)),
                         ("開始/停止錄音", self.win.toggle_record)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            row2.addWidget(b)
        v.addLayout(row2)
        v.addStretch(1)
        self.tabs.addTab(w, "錄音")

    def _pick_rec_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "選擇存檔資料夾", self.win.recorder.folder)
        if folder:
            self.win.set_record_dir(folder)
            self.rec_dir.setText(folder)

    # ---------------------------------------------------------------- 各模組選項
    def _build_module_options(self, name, cls):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.addWidget(QLabel(cls.HINT))
        f = QFormLayout()
        opts = self.win.modules[name].opts
        for o in cls.OPTIONS:
            key = o["key"]
            if o["type"] == "choice":
                cb = QComboBox()
                for a, b in o["choices"]:
                    # 字串代碼：(代碼, 說明)；數值：(說明, 數值)
                    lab, val = (b, a) if isinstance(b, str) else (a, b)
                    cb.addItem(str(lab), val)
                _set_combo(cb, opts.get(key, o["default"]))
                cb.currentIndexChanged.connect(
                    lambda _=0, cb=cb, key=key, name=name: self._opt_set(name, key, cb.currentData()))
                f.addRow(o["label"], cb)
            elif o["type"] == "bool":
                ck = QCheckBox()
                ck.setChecked(bool(opts.get(key, o["default"])))
                ck.toggled.connect(lambda v, key=key, name=name: self._opt_set(name, key, bool(v)))
                f.addRow(o["label"], ck)
        outer.addLayout(f)
        outer.addStretch(1)
        self._tab_index[name] = self.tabs.addTab(w, cls.TITLE)

    def _opt_set(self, name, key, value):
        self.win.modules[name].opts[key] = value
        self.win.module_options_changed(name)
