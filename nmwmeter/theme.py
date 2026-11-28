"""配色。所有模組共用同一套色階，看起來才像同一個軟體。"""

import numpy as np

# stops：由低到高的 6 個色階（背景 → 最強）
PRESETS = {
    "inferno": {
        "label": "Inferno（預設）",
        "stops": [(12, 7, 22), (66, 10, 104), (147, 38, 103), (221, 81, 58),
                  (252, 165, 10), (252, 255, 164)],
        "accent": (77, 163, 255),
        "text": (244, 240, 250),
        "subtext": (186, 178, 206),
        "grid": (44, 34, 60),
    },
    "ice": {
        "label": "Ice（冷色）",
        "stops": [(6, 12, 24), (12, 42, 96), (20, 100, 170), (60, 170, 220),
                  (150, 225, 245), (245, 252, 255)],
        "accent": (255, 170, 60),
        "text": (240, 246, 252),
        "subtext": (170, 188, 208),
        "grid": (30, 44, 62),
    },
    "mono": {
        "label": "Mono（黑白）",
        "stops": [(10, 10, 12), (44, 44, 50), (96, 96, 104), (160, 160, 168),
                  (214, 214, 220), (255, 255, 255)],
        "accent": (120, 200, 255),
        "text": (245, 245, 248),
        "subtext": (184, 184, 194),
        "grid": (40, 40, 46),
    },
}

WARN = (255, 72, 72)          # 削波、反相等警示色


def _lut_from_stops(stops):
    """把 6 個色階插值成 256 階的對照表。"""
    stops = np.array(stops, dtype=np.float64)
    xs = np.linspace(0.0, 1.0, len(stops))
    t = np.linspace(0.0, 1.0, 256)
    lut = np.empty((256, 3), dtype=np.uint8)
    for c in range(3):
        lut[:, c] = np.clip(np.interp(t, xs, stops[:, c]), 0, 255).astype(np.uint8)
    return lut


class Theme:
    def __init__(self, name: str = "inferno", custom_stops=None):
        self.set(name, custom_stops)

    def set(self, name: str, custom_stops=None):
        if name == "custom" and custom_stops and len(custom_stops) == 6:
            base = PRESETS["inferno"]
            self.stops = [tuple(int(v) for v in s) for s in custom_stops]
            self.accent, self.text = base["accent"], base["text"]
            self.subtext, self.grid = base["subtext"], base["grid"]
            self.name = "custom"
        else:
            if name not in PRESETS:
                name = "inferno"
            p = PRESETS[name]
            self.stops = list(p["stops"])
            self.accent, self.text = p["accent"], p["text"]
            self.subtext, self.grid = p["subtext"], p["grid"]
            self.name = name
        self.bg = self.stops[0]
        self.warn = WARN
        self.lut = _lut_from_stops(self.stops)

    def rgb(self, t: float):
        """色階上 t（0~1）的顏色，回傳 (r, g, b) 整數。"""
        i = int(min(255, max(0, round(t * 255))))
        r, g, b = self.lut[i]
        return int(r), int(g), int(b)
