"""錄音與剪輯：隨時保留最近 60 秒，可存成片段，或直接開始錄音。
輸出為 32-bit float WAV（不經過任何轉換，保留原始電平，含超過 0 dBFS 的部分）。"""

import os
import struct
import sys
import threading
import time

import numpy as np

MAX_SECONDS = 60


class WavWriter:
    """串流寫入 32-bit float 立體聲 WAV；關閉時回填檔頭的長度。"""
    DATA_OFFSET = 12 + 24 + 12 + 8

    def __init__(self, path: str, rate: int, channels: int = 2):
        self.path = path
        self.rate = int(rate)
        self.ch = channels
        self.frames = 0
        self.f = open(path, "wb")
        self.f.write(self._header(0))

    def _header(self, frames: int) -> bytes:
        data_bytes = frames * self.ch * 4
        return (b"RIFF" + struct.pack("<I", self.DATA_OFFSET - 8 + data_bytes) + b"WAVE"
                + b"fmt " + struct.pack("<IHHIIHH", 16, 3, self.ch, self.rate,
                                        self.rate * self.ch * 4, self.ch * 4, 32)
                + b"fact" + struct.pack("<II", 4, frames)
                + b"data" + struct.pack("<I", data_bytes))

    def write(self, data: np.ndarray):
        """data：形狀 (n, ch) 的 float32。"""
        if self.f is None or len(data) == 0:
            return
        self.f.write(np.ascontiguousarray(data, dtype="<f4").tobytes())
        self.frames += len(data)

    def close(self):
        if self.f is None:
            return
        self.f.seek(0)
        self.f.write(self._header(self.frames))
        self.f.close()
        self.f = None


def _documents_dir() -> str:
    """「文件」資料夾的真實位置（OneDrive 重新導向時也正確）。"""
    if sys.platform == "win32":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
                return buf.value
        except Exception:
            pass
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    return docs if os.path.isdir(docs) else os.path.expanduser("~")


def default_folder() -> str:
    return os.path.join(_documents_dir(), "NMWMeter Recordings")


def _stamp() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


def _unique(path: str) -> str:
    """同名檔案已存在時加上 _2、_3…，絕不覆蓋舊檔。"""
    base, ext = os.path.splitext(path)
    n, cand = 2, path
    while os.path.exists(cand):
        cand = f"{base}_{n}{ext}"
        n += 1
    return cand


class Recorder:
    def __init__(self, rate: int = 48000):
        self.folder = default_folder()
        self.rate = 0
        self.writer = None
        self.rec_start = 0.0
        self.last_error = ""
        self.set_rate(rate)

    # ---- 取樣率變動：緩衝重建；錄音中就自動換新檔，不會中斷 ----
    def set_rate(self, rate: int):
        rate = int(rate)
        if rate == self.rate:
            return
        was_recording = self.writer is not None
        if was_recording:
            self.stop()
        self.rate = rate
        self.cap = MAX_SECONDS * rate
        self.ring = np.zeros((self.cap, 2), np.float32)
        self.w = 0                      # 下一個寫入位置
        self.filled = 0
        if was_recording:
            self.start(self.folder)

    def feed(self, left: np.ndarray, right: np.ndarray):
        n = len(left)
        if n == 0:
            return
        if n >= self.cap:
            left, right = left[-self.cap:], right[-self.cap:]
            n = self.cap
        end = self.w + n
        if end <= self.cap:
            self.ring[self.w:end, 0] = left
            self.ring[self.w:end, 1] = right
        else:
            k = self.cap - self.w
            self.ring[self.w:, 0] = left[:k]
            self.ring[self.w:, 1] = right[:k]
            self.ring[:end - self.cap, 0] = left[k:]
            self.ring[:end - self.cap, 1] = right[k:]
        self.w = end % self.cap
        self.filled = min(self.cap, self.filled + n)
        if self.writer is not None:
            try:
                self.writer.write(np.column_stack((left, right)))
            except OSError as e:
                self.last_error = f"錄音寫入失敗：{e}"
                self.stop()

    def last(self, seconds: float) -> np.ndarray:
        """取出最近 seconds 秒（不足就取現有的）。回傳 (n, 2) 的複本。"""
        n = int(min(self.filled, seconds * self.rate))
        if n <= 0:
            return np.zeros((0, 2), np.float32)
        start = (self.w - n) % self.cap
        if start + n <= self.cap:
            return self.ring[start:start + n].copy()
        return np.concatenate((self.ring[start:], self.ring[:self.w]))

    # ---- 片段 ----
    def save_clip(self, seconds: int, on_done=None):
        """存最近 seconds 秒。在背景執行緒寫檔；完成後呼叫 on_done(路徑或 None, 錯誤訊息)。"""
        data = self.last(seconds)
        if len(data) == 0:
            if on_done:
                on_done(None, "還沒有聲音可以存")
            return
        rate, folder = self.rate, self.folder
        path = _unique(os.path.join(folder, f"NMW_{_stamp()}_last{int(seconds)}s.wav"))

        def work():
            try:
                os.makedirs(folder, exist_ok=True)
                wr = WavWriter(path, rate)
                wr.write(data)
                wr.close()
                err = ""
            except OSError as e:
                path_out, err = None, f"存檔失敗：{e}"
            else:
                path_out = path
            if on_done:
                on_done(path_out, err)
        threading.Thread(target=work, daemon=True).start()

    # ---- 直接錄音 ----
    @property
    def recording(self) -> bool:
        return self.writer is not None

    def elapsed(self) -> float:
        return (self.writer.frames / self.rate) if self.writer else 0.0

    def start(self, folder: str = None) -> bool:
        if self.writer is not None:
            return True
        if folder:
            self.folder = folder
        try:
            os.makedirs(self.folder, exist_ok=True)
            path = _unique(os.path.join(self.folder, f"NMW_{_stamp()}_rec.wav"))
            self.writer = WavWriter(path, self.rate)
            self.last_error = ""
            return True
        except OSError as e:
            self.last_error = f"無法開始錄音：{e}"
            self.writer = None
            return False

    def stop(self):
        """停止錄音，回傳存好的檔案路徑（沒在錄就回傳 None）。"""
        if self.writer is None:
            return None
        w, self.writer = self.writer, None
        try:
            w.close()
        except OSError as e:
            self.last_error = f"關閉檔案失敗：{e}"
        return w.path

    def shutdown(self):
        self.stop()
