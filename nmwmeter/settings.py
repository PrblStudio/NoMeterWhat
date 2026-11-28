"""設定的讀取與記憶（存成 JSON，關掉再開還在）。"""

import copy
import json
import os
import sys
import time

MODULE_ORDER = ["spectrogram", "spectrum", "stereometer", "loudness",
                "waveform", "oscilloscope", "vu"]

DEFAULTS = {
    "version": 2,
    "source": "default",          # default / loop:<名稱> / in:<名稱> / plugin
    "layout": "bar",              # bar（橫條）或 quad（四宮格）
    "always_on_top": False,
    "frameless": False,
    "record_dir": "",             # 空白＝我的文件\\NMWMeter Recordings
    "dock": True,                 # 固定在螢幕上方、寬度＝螢幕寬、佔用螢幕空間
    "dock_height": 150,
    "fps": 30,
    "order": list(MODULE_ORDER),
    "visible": {"spectrogram": True, "spectrum": True, "stereometer": True,
                "loudness": True, "waveform": False, "oscilloscope": False,
                "vu": False},
    "geometry": None,             # [x, y, 寬, 高]
    "theme": {"name": "inferno", "custom": None},
    "target": {"path": "", "enabled": True},
    "opts": {},                   # 各模組自己的選項
}


def config_dir() -> str:
    if os.environ.get("APPDATA"):
        folder = os.path.join(os.environ["APPDATA"], "NMWMeter")
    elif sys.platform == "darwin":
        folder = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "NMWMeter")
    else:
        folder = os.path.join(os.path.expanduser("~"), ".nmwmeter")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        pass
    return folder


def _merge(base: dict, new: dict):
    """把讀進來的設定合併進預設值（缺的欄位用預設，多的忽略）。"""
    for k, v in new.items():
        if k in base and isinstance(base[k], dict) and isinstance(v, dict) \
                and k not in ("opts",):
            _merge(base[k], v)
        else:
            base[k] = v


class Settings:
    def __init__(self, path: str = None):
        self.path = path or os.path.join(config_dir(), "settings.json")
        self.data = copy.deepcopy(DEFAULTS)
        self._dirty = False
        self._last_save = 0.0
        self.load()

    # ---- 讀寫 ----
    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                if int(loaded.get("version", 1)) < 2:
                    loaded["fps"] = 30            # 版本 2：預設改 30 fps 以節省資源
                    loaded["version"] = 2
                _merge(self.data, loaded)
        except (OSError, ValueError):
            pass
        self._sanitize()

    def _sanitize(self):
        """設定檔被改壞時，修回合理的值，避免程式一開就當機。"""
        d = self.data
        order = [m for m in d.get("order", []) if m in MODULE_ORDER]
        for m in MODULE_ORDER:
            if m not in order:
                order.append(m)
        d["order"] = order
        for m in MODULE_ORDER:
            d["visible"].setdefault(m, DEFAULTS["visible"][m])
        if d.get("layout") not in ("bar", "quad"):
            d["layout"] = "bar"
        try:
            d["fps"] = int(min(144, max(15, int(d.get("fps", 30)))))
        except (TypeError, ValueError):
            d["fps"] = 30
        if not isinstance(d.get("opts"), dict):
            d["opts"] = {}

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
            self._dirty = False
            self._last_save = time.time()
        except OSError:
            pass

    def touch(self):
        """標記設定有變動；實際寫檔交給 flush（避免拖滑桿時狂寫硬碟）。"""
        self._dirty = True

    def flush(self, force: bool = False):
        if self._dirty and (force or time.time() - self._last_save > 1.0):
            self.save()

    # ---- 存取 ----
    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.touch()

    def module_opts(self, name: str, option_defs: list) -> dict:
        """
        取得某個模組的選項（dict，改它就等於改設定）。
        缺的選項會補上預設值。
        """
        store = self.data["opts"].setdefault(name, {})
        for o in option_defs:
            if o["key"] not in store:
                store[o["key"]] = o["default"]
        return store
