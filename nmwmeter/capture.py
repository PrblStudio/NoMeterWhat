"""
音訊擷取與音源選擇

支援三種音源：
  1. Windows 輸出裝置（用 WASAPI loopback 抓「正在播放的聲音」）
  2. Windows 輸入裝置（麥克風、Line In、虛擬音效線…）
  3. DAW 插件（從共享記憶體讀取，不受 ASIO 限制；插件在第二批提供）

所有音源都把「左、右聲道」寫進同一組環狀暫存區，分析端只看暫存區。
"""

import mmap
import struct
import sys
import threading
import time

import numpy as np

try:
    import pyaudiowpatch as pyaudio
except Exception:                      # 沒裝或不是 Windows 時，其他功能仍可使用
    pyaudio = None

try:
    import sounddevice as sd           # macOS / Linux 的音訊輸入（PortAudio）
except Exception:
    sd = None

import os
import subprocess

from .platform_util import IS_WIN, IS_MAC, mac_version, shm_path

# 常見的虛擬音訊裝置（macOS 沒有內建的系統聲音擷取，要靠它們）
_VIRTUAL_HINTS = ("blackhole", "loopback", "soundflower", "vb-cable", "multi-output", "ishowu")

RING = 262144                          # 暫存區大小（取樣點），48 kHz 約 5.4 秒

# ---- DAW 插件的共享記憶體協定（詳見 docs/plugin_protocol.md）----
PLUGIN_NAME = "NMWAudio_v1"
PLUGIN_MAGIC = b"NMWAUD01"
PLUGIN_CAPACITY = 65536                # 插件端環狀暫存區的長度（frames）
PLUGIN_HEADER = 32
PLUGIN_SIZE = PLUGIN_HEADER + PLUGIN_CAPACITY * 2 * 4
_HEADER_FMT = "<8sIIQII"               # magic, 取樣率, 聲道數, 寫入位置, 容量, 保留


TAP_HELPER = "nmwtap"                  # macOS 14.2+: small native program that taps the system audio
TAP_MIN_MAC = (14, 2)


def _tap_helper_path():
    """Path of the nmwtap helper (next to the app resources, or NMW_TAP_HELPER), or None."""
    p = os.environ.get("NMW_TAP_HELPER")
    cands = [p] if p else []
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cands += [os.path.join(base, TAP_HELPER),
              os.path.join(os.path.dirname(sys.executable), TAP_HELPER),
              os.path.join(base, "macos", TAP_HELPER)]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def tap_supported() -> bool:
    return IS_MAC and mac_version() >= TAP_MIN_MAC and _tap_helper_path() is not None


class Source:
    def __init__(self, source_id: str, label: str, kind: str):
        self.id = source_id
        self.label = label
        self.kind = kind


class Frame:
    """每個畫面更新時，分發給各模組的「這一小段新聲音」。"""
    __slots__ = ("l", "r", "n", "dt", "rate", "engine", "now")

    def __init__(self, l, r, dt, rate, engine, now):
        self.l = l
        self.r = r
        self.n = len(l)
        self.dt = dt
        self.rate = rate
        self.engine = engine
        self.now = now


class DeviceNotFound(RuntimeError):
    pass


def _default_plugin_opener(name: str, size: int):
    if IS_WIN:
        return mmap.mmap(-1, size, tagname=name)
    # macOS / Linux: a shared file that both the plugin and this app map
    import os
    path = shm_path()
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o666)
    try:
        try:
            os.fchmod(fd, 0o666)
        except OSError:
            pass
        if os.fstat(fd).st_size < size:
            os.ftruncate(fd, size)
        return mmap.mmap(fd, size)
    finally:
        os.close(fd)


class AudioEngine:
    def __init__(self, plugin_opener=None):
        self.lock = threading.Lock()
        self.ring_l = np.zeros(RING, dtype=np.float32)
        self.ring_r = np.zeros(RING, dtype=np.float32)
        self.write_pos = 0
        self.read_pos = 0

        self.rate = 48000
        self.rate_version = 0          # 取樣率或音源改變時 +1，分析端看到就會重建濾波器
        self.state = "idle"            # idle / ok / waiting / error
        self.message = ""
        self.device_name = ""
        self.source_id = None
        self.last_data_time = 0.0
        self.overruns = 0

        self._clock = time.time()
        self._pa = None
        self._stream = None
        self._stream_ch = 2
        self._plugin_thread = None
        self._plugin_stop = threading.Event()
        self._plugin_opener = plugin_opener or _default_plugin_opener
        self._sd_stream = None
        self._tap_proc = None
        self._tap_thread = None

    # ============================================================
    # 音源清單
    # ============================================================
    def _ensure_pa(self):
        if pyaudio is None:
            raise RuntimeError("找不到 pyaudiowpatch，請確認已安裝（run.bat 會自動安裝）。")
        if self._pa is None:
            self._pa = pyaudio.PyAudio()
        return self._pa

    def list_sources(self):
        if not IS_WIN:
            return self._list_sources_sd()
        sources = [Source("default", "預設輸出裝置（跟著 Windows）", "default")]
        try:
            pa = self._ensure_pa()
            for lb in pa.get_loopback_device_info_generator():
                sources.append(Source("loop:" + lb["name"], lb["name"], "loopback"))
            wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
            for i in range(pa.get_device_count()):
                info = pa.get_device_info_by_index(i)
                if (info.get("hostApi") == wasapi["index"]
                        and int(info.get("maxInputChannels", 0)) > 0
                        and not info.get("isLoopbackDevice", False)):
                    sources.append(Source("in:" + info["name"], info["name"] + "（輸入）", "input"))
        except Exception:
            pass
        sources.append(Source("plugin", "DAW 插件（Ableton 等）", "plugin"))
        return sources

    def _list_sources_sd(self):
        """macOS / Linux: every input device. Virtual devices (BlackHole etc.) carry system audio."""
        sources = [Source("default", "自動選擇（優先使用系統聲音，其次 BlackHole）", "default")]
        if tap_supported():
            sources.append(Source("system", "系統聲音（macOS 內建，不需要 BlackHole）", "system"))
        try:
            for d in sd.query_devices():
                if int(d.get("max_input_channels", 0)) > 0:
                    sources.append(Source("in:" + d["name"], d["name"] + "（輸入）", "input"))
        except Exception:
            pass
        sources.append(Source("plugin", "DAW 插件（Ableton 等）", "plugin"))
        return sources

    def refresh_devices(self):
        """重新掃描裝置（插拔耳機、介面之後使用），並重新開啟目前的音源。"""
        current = self.source_id
        self.close()
        if self._pa is not None:
            try:
                self._pa.terminate()
            except Exception:
                pass
            self._pa = None
        if current:
            self.open(current)

    # ============================================================
    # 開啟與關閉
    # ============================================================
    def open(self, source_id: str) -> bool:
        self.close()
        self.source_id = source_id
        self.message = ""
        try:
            try:
                self._open_source(source_id)
            except DeviceNotFound as e:
                if source_id == "default":
                    raise
                self._open_source("default")
                self.message = f"找不到上次使用的音源（{e}），已改用預設輸出裝置"
        except Exception as e:
            self.state = "error"
            self.message = str(e) or e.__class__.__name__
            return False
        return True

    def _open_source(self, source_id: str):
        if source_id == "plugin":
            self._open_plugin()
        elif source_id == "system" or (source_id == "default" and not IS_WIN and tap_supported()):
            self._open_system(source_id)
        else:
            self._open_device(source_id)

    def close(self):
        if self._stream is not None:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        self._close_tap()
        if self._sd_stream is not None:
            try:
                self._sd_stream.stop()
                self._sd_stream.close()
            except Exception:
                pass
            self._sd_stream = None
        if self._plugin_thread is not None:
            self._plugin_stop.set()
            self._plugin_thread.join(timeout=1.0)
            self._plugin_thread = None
        self._plugin_stop = threading.Event()
        with self.lock:
            self.ring_l[:] = 0.0
            self.ring_r[:] = 0.0
            self.write_pos = 0
            self.read_pos = 0
        self.state = "idle"

    def shutdown(self):
        self.close()
        if self._pa is not None:
            try:
                self._pa.terminate()
            except Exception:
                pass
            self._pa = None

    def _set_rate(self, rate: int):
        self.rate = int(rate)
        self.rate_version += 1

    # ---- 裝置（WASAPI）----
    def _resolve_device(self, pa, source_id: str):
        if source_id == "default" or ":" not in source_id:
            wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
            speakers = pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
            if speakers.get("isLoopbackDevice", False):
                return speakers
            for lb in pa.get_loopback_device_info_generator():
                if speakers["name"] in lb["name"]:
                    return lb
            raise RuntimeError(
                "找不到預設輸出裝置的 loopback 裝置。\n"
                f"目前的預設輸出裝置：{speakers['name']}\n請確認 Windows 有設定預設的播放裝置。")
        kind, _, name = source_id.partition(":")
        if kind == "loop":
            for lb in pa.get_loopback_device_info_generator():
                if lb["name"] == name:
                    return lb
        elif kind == "in":
            wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
            for i in range(pa.get_device_count()):
                info = pa.get_device_info_by_index(i)
                if (info.get("hostApi") == wasapi["index"] and info["name"] == name
                        and int(info.get("maxInputChannels", 0)) > 0
                        and not info.get("isLoopbackDevice", False)):
                    return info
        raise DeviceNotFound(name)

    # ---- macOS 系統聲音（Core Audio process tap，由 nmwtap 小程式負責）----
    def _open_system(self, source_id: str):
        helper = _tap_helper_path()
        if not (IS_MAC and mac_version() >= TAP_MIN_MAC) and not os.environ.get("NMW_TAP_HELPER"):
            raise RuntimeError("「系統聲音」需要 macOS 14.2 以上。請改用 BlackHole 或 DAW 插件。")
        if helper is None:
            raise RuntimeError("找不到 nmwtap 小程式。請改用 BlackHole 或 DAW 插件。")
        try:
            os.chmod(helper, 0o755)
        except OSError:
            pass
        try:
            proc = subprocess.Popen([helper], stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        except OSError as e:
            raise RuntimeError(f"無法啟動 nmwtap：{e}")
        self._tap_proc = proc
        self.device_name = "System audio"
        self.state = "waiting"
        self.message = "等待系統聲音授權…（請在跳出的視窗按允許）"
        self._tap_thread = threading.Thread(target=self._tap_loop, args=(proc,), daemon=True)
        self._tap_thread.start()

    def _tap_loop(self, proc):
        out = proc.stdout
        try:
            header = b""
            while not header.endswith(b"\n") and len(header) < 64:
                ch = out.read(1)
                if not ch:
                    break
                header += ch
            parts = header.split()
            if len(parts) < 3 or parts[0] != b"NMWTAP1":
                if self._tap_proc is proc:
                    err = b""
                    try:
                        err = proc.stderr.read() or b""
                    except Exception:
                        pass
                    text = err.decode("utf-8", "replace").strip().replace("NMWTAP-ERROR: ", "")
                    self.state = "error"
                    self.message = ("系統聲音無法使用：" + (text or "nmwtap 沒有回應")
                                    + "\n可到 系統設定 > 隱私權與安全性 > 螢幕與系統音訊錄製，允許 NoMeterWhat；或改用 BlackHole。")
                return
            self._set_rate(int(parts[1]))
            self.state = "ok"
            self.message = ""
            leftover = b""
            while self._tap_proc is proc:
                chunk = out.read(8192)
                if not chunk:
                    break
                data = leftover + chunk
                usable = len(data) - (len(data) % 8)
                leftover = data[usable:]
                if usable:
                    a = np.frombuffer(data[:usable], dtype="<f4").reshape(-1, 2)
                    self._write(a[:, 0].copy(), a[:, 1].copy())
            if self._tap_proc is proc:
                self.state = "error"
                self.message = "系統聲音中斷（nmwtap 已結束）。可重新選擇音訊來源。"
        except Exception as e:
            if self._tap_proc is proc:
                self.state = "error"
                self.message = f"系統聲音錯誤：{e}"

    def _close_tap(self):
        proc, self._tap_proc = self._tap_proc, None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            for f in (proc.stdout, proc.stderr):
                try:
                    f.close()
                except Exception:
                    pass
        th, self._tap_thread = self._tap_thread, None
        if th is not None:
            th.join(timeout=1.0)

    def _open_device_sd(self, source_id: str):
        if sd is None:
            raise RuntimeError("找不到 sounddevice，請確認已安裝。")
        devs = [(i, d) for i, d in enumerate(sd.query_devices()) if int(d.get("max_input_channels", 0)) > 0]
        pick = None
        if source_id == "default" or ":" not in source_id:
            for i, d in devs:
                if any(h in d["name"].lower() for h in _VIRTUAL_HINTS):
                    pick = (i, d)
                    break
            if pick is None:
                try:
                    di = sd.default.device[0]
                    pick = next(((i, d) for i, d in devs if i == di), None)
                except Exception:
                    pick = None
                if pick is None and devs:
                    pick = devs[0]
                if pick is None:
                    raise RuntimeError("找不到任何輸入裝置。")
                self.message = ("沒有偵測到 BlackHole 等虛擬音訊裝置，目前使用：" + pick[1]["name"]
                                + "。要量系統聲音請先安裝 BlackHole（見使用說明）。")
        else:
            name = source_id.partition(":")[2]
            pick = next(((i, d) for i, d in devs if d["name"] == name), None)
            if pick is None:
                raise DeviceNotFound(name)
        idx, info = pick
        self.device_name = info["name"]
        channels = max(1, min(2, int(info["max_input_channels"])))
        rate = int(info["default_samplerate"])
        self._set_rate(rate)
        self._stream_ch = channels

        def cb(indata, frames, t, status):
            try:
                if channels >= 2:
                    self._write(indata[:, 0].copy(), indata[:, 1].copy())
                else:
                    c = indata[:, 0].copy()
                    self._write(c, c)
                if status:
                    self.overruns += 1
            except Exception:
                pass

        self._sd_stream = sd.InputStream(device=idx, channels=channels, samplerate=rate,
                                         dtype="float32", blocksize=1024, callback=cb)
        self._sd_stream.start()
        self.state = "ok"

    def _open_device(self, source_id: str):
        if not IS_WIN:
            return self._open_device_sd(source_id)
        pa = self._ensure_pa()
        info = self._resolve_device(pa, source_id)
        self.device_name = info["name"]
        channels = max(1, int(info["maxInputChannels"]))
        rate = int(info["defaultSampleRate"])
        self._set_rate(rate)
        self._stream_ch = channels
        self._stream = pa.open(
            format=pyaudio.paFloat32,
            channels=channels,
            rate=rate,
            input=True,
            input_device_index=int(info["index"]),
            frames_per_buffer=1024,
            stream_callback=self._callback,
        )
        self.state = "ok"

    def _callback(self, in_data, frame_count, time_info, status):
        """
        音訊執行緒：只把聲音複製進暫存區，不做任何分析、不畫圖、不寫檔。
        """
        try:
            data = np.frombuffer(in_data, dtype=np.float32)
            ch = self._stream_ch
            if ch >= 2:
                d = data.reshape(-1, ch)
                self._write(d[:, 0], d[:, 1])
            else:
                self._write(data, data)
            if status:
                self.overruns += 1
        except Exception:
            pass
        return (None, pyaudio.paContinue)

    # ---- DAW 插件 ----
    def _open_plugin(self):
        self.device_name = "DAW Plugin"
        self._set_rate(self.rate)
        self.state = "waiting"
        self.message = "等待 DAW 插件…"
        self._plugin_stop = threading.Event()
        self._plugin_thread = threading.Thread(
            target=self._plugin_loop, args=(self._plugin_stop,), daemon=True)
        self._plugin_thread.start()

    def _plugin_loop(self, stop: threading.Event):
        try:
            mm = self._plugin_opener(PLUGIN_NAME, PLUGIN_SIZE)
        except Exception as e:
            self.state = "error"
            self.message = f"無法開啟共享記憶體：{e}"
            return
        rp = None
        last_wp = -1
        last_adv = time.time()
        ring = None
        try:
            while not stop.is_set():
                try:
                    magic, rate, _ch, wp, cap, _ = struct.unpack_from(_HEADER_FMT, mm, 0)
                except Exception:
                    stop.wait(0.2)
                    continue
                if magic != PLUGIN_MAGIC or cap <= 0 or cap > PLUGIN_CAPACITY:
                    self.state = "waiting"
                    self.message = "等待 DAW 插件…"
                    rp = None
                    stop.wait(0.2)
                    continue
                if rate > 0 and rate != self.rate:
                    self._set_rate(rate)
                if wp != last_wp:
                    last_wp = wp
                    last_adv = time.time()
                if rp is None or wp < rp:          # 第一次連上，或插件重新啟動
                    rp = wp
                n = wp - rp
                if n > cap * 3 // 4:               # 落後太多：直接跳到最新
                    rp = wp - cap // 2
                    n = cap // 2
                if n > 0:
                    ring = np.frombuffer(mm, dtype=np.float32, count=cap * 2, offset=PLUGIN_HEADER)
                    start = rp % cap
                    if start + n <= cap:
                        seg = ring[start * 2:(start + n) * 2]
                    else:
                        seg = np.concatenate((ring[start * 2:], ring[:(start + n - cap) * 2]))
                    seg = seg.reshape(-1, 2)
                    self._write(seg[:, 0].copy(), seg[:, 1].copy())
                    rp = wp
                    ring = None
                if time.time() - last_adv > 1.0:
                    self.state = "waiting"
                    self.message = "已連上插件，但沒有收到聲音"
                else:
                    self.state = "ok"
                    self.message = ""
                stop.wait(0.004)
        finally:
            ring = None
            try:
                mm.close()
            except Exception:
                pass

    # ============================================================
    # 暫存區讀寫
    # ============================================================
    def _write(self, left, right, real: bool = True):
        n = len(left)
        if n == 0:
            return
        if n > RING:
            left, right = left[-RING:], right[-RING:]
            n = RING
        with self.lock:
            pos = self.write_pos % RING
            first = min(n, RING - pos)
            self.ring_l[pos:pos + first] = left[:first]
            self.ring_r[pos:pos + first] = right[:first]
            if first < n:
                self.ring_l[:n - first] = left[first:]
                self.ring_r[:n - first] = right[first:]
            self.write_pos += n
        if real:
            self.last_data_time = time.time()

    @staticmethod
    def _slice(ring, start: int, count: int):
        start %= RING
        if start + count <= RING:
            return ring[start:start + count].copy()
        return np.concatenate((ring[start:], ring[:count - (RING - start)]))

    def pull(self, now: float):
        """
        取出「上次取走之後新進來的聲音」。
        WASAPI loopback 在沒有聲音播放時完全不會送資料，所以這裡會自動補上靜音，
        讓時間軸（響度、頻譜、波形）一直和真實時間同步。
        """
        elapsed = min(max(now - self._clock, 0.0), 1.0)
        self._clock = now
        if self.state in ("ok", "waiting") and now - self.last_data_time > 0.15:
            n = int(elapsed * self.rate)
            if n > 0:
                z = np.zeros(n, dtype=np.float32)
                self._write(z, z, real=False)
        with self.lock:
            n = self.write_pos - self.read_pos
            if n > RING // 2:                       # 落後太多就捨棄最舊的
                self.read_pos = self.write_pos - RING // 2
                n = RING // 2
            if n <= 0:
                empty = np.zeros(0, dtype=np.float32)
                return empty, empty
            left = self._slice(self.ring_l, self.read_pos, n)
            right = self._slice(self.ring_r, self.read_pos, n)
            self.read_pos = self.write_pos
        return left, right

    def skip_to_now(self):
        """暫停時用：丟掉累積的聲音，恢復時才不會一口氣處理一大堆。"""
        with self.lock:
            self.read_pos = self.write_pos
        self._clock = time.time()

    def latest(self, count: int):
        """取出最新的 count 個取樣點（開頭不足的部分補 0）。回傳 (左, 右)。"""
        count = min(count, RING)
        with self.lock:
            end = self.write_pos
            avail = min(end, count)
            left = self._slice(self.ring_l, end - avail, avail) if avail else np.zeros(0, np.float32)
            right = self._slice(self.ring_r, end - avail, avail) if avail else np.zeros(0, np.float32)
        if avail < count:
            pad = np.zeros(count - avail, dtype=np.float32)
            left = np.concatenate((pad, left))
            right = np.concatenate((pad, right))
        return left, right

    def seconds_since_data(self, now: float) -> float:
        return now - self.last_data_time
