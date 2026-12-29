"""
核心運算（完全不依賴 Qt，可以單獨測試）

  - K 加權 + LUFS（Momentary / Short-term / Integrated）+ LRA，依 ITU-R BS.1770 / EBU R128
  - True Peak（4 倍過取樣）
  - 對數頻帶映射（頻譜、聲譜圖共用）
  - 立體聲統計（聲像、寬度、相關性）與向量示波器座標
  - 音高偵測、三頻段分離、VU 緩衝
"""

import math
from collections import deque

import numpy as np
from scipy import signal

LUFS_OFFSET = -0.691          # BS.1770 定義的常數
FLOOR_DB = -200.0


# ============================================================
# 小工具
# ============================================================
def lin_to_db(x: float, floor: float = -120.0) -> float:
    """線性振幅 → dB。0 或太小就回傳 floor。"""
    if x <= 1e-12:
        return floor
    return max(floor, 20.0 * math.log10(x))


def power_to_lufs(power: float) -> float:
    """K 加權後的平均功率 → LUFS。"""
    if power <= 1e-20:
        return FLOOR_DB
    return LUFS_OFFSET + 10.0 * math.log10(power)


def format_freq(f: float) -> str:
    """頻率轉成短文字：1000 → 1k，20000 → 20k。"""
    if f >= 1000:
        return f"{f / 1000:g}k"
    return f"{f:g}"


NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(freq: float):
    """頻率 → (音名, 偏差音分)。例如 440 → ('A4', 0.0)。"""
    n = 69.0 + 12.0 * math.log2(freq / 440.0)
    k = int(round(n))
    return f"{NOTE_NAMES[k % 12]}{k // 12 - 1}", (n - k) * 100.0


# ============================================================
# K 加權與 LUFS
# ============================================================
def k_weighting_sos(fs: float) -> np.ndarray:
    """
    BS.1770 的 K 加權濾波器（兩個二階節）：
      第一節 = 高頻架式濾波（約 +4 dB），第二節 = 38 Hz 高通（RLB）。
    係數依取樣率換算，48 kHz 時等於標準給定的數值。
    """
    # 第一節：high shelf
    f0, gain_db, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = math.tan(math.pi * f0 / fs)
    vh = 10.0 ** (gain_db / 20.0)
    vb = vh ** 0.4996667741545416
    a0 = 1.0 + k / q + k * k
    b = [(vh + vb * k / q + k * k) / a0,
         2.0 * (k * k - vh) / a0,
         (vh - vb * k / q + k * k) / a0]
    a = [1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0]
    sos1 = [b[0], b[1], b[2], 1.0, a[1], a[2]]

    # 第二節：RLB 高通
    f0, q = 38.13547087602444, 0.5003270373238773
    k = math.tan(math.pi * f0 / fs)
    a0 = 1.0 + k / q + k * k
    a = [1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0]
    sos2 = [1.0, -2.0, 1.0, 1.0, a[1], a[2]]
    return np.array([sos1, sos2], dtype=np.float64)


class GatedHistogram:
    """
    用 0.1 LU 的直方圖做「絕對門檻 -70 LUFS ＋ 相對門檻」的統計。
    記憶體固定、更新很快，可以連續量測好幾個小時。
    """
    LO = -70.0
    STEP = 0.1
    N = 1201            # -70 ~ +50 LUFS

    def __init__(self, rel_gate: float):
        self.rel_gate = rel_gate
        self.cnt = np.zeros(self.N)
        self.pow = np.zeros(self.N)

    def reset(self):
        self.cnt[:] = 0.0
        self.pow[:] = 0.0

    def add(self, loudness: float, power: float):
        if loudness <= self.LO:                 # 絕對門檻
            return
        idx = int((loudness - self.LO) / self.STEP)
        idx = min(self.N - 1, max(0, idx))
        self.cnt[idx] += 1.0
        self.pow[idx] += power

    def _start_index(self):
        total = self.cnt.sum()
        if total <= 0:
            return None
        mean_pow = self.pow.sum() / total
        thr = power_to_lufs(mean_pow) + self.rel_gate
        i0 = int(math.ceil((thr - self.LO) / self.STEP))
        return min(max(i0, 0), self.N)

    def gated_loudness(self):
        """通過兩道門檻的平均響度；沒有資料就回傳 None。"""
        i0 = self._start_index()
        if i0 is None:
            return None
        c = self.cnt[i0:].sum()
        if c <= 0:
            return None
        return power_to_lufs(self.pow[i0:].sum() / c)

    def percentile_range(self, lo_pct: float = 10.0, hi_pct: float = 95.0):
        """通過門檻的分布中，第 lo_pct 與第 hi_pct 百分位的差（LRA 用）。"""
        i0 = self._start_index()
        if i0 is None:
            return None
        c = self.cnt[i0:]
        total = c.sum()
        if total <= 0:
            return None
        cum = np.cumsum(c)
        lo_i = int(np.searchsorted(cum, total * lo_pct / 100.0))
        hi_i = int(np.searchsorted(cum, total * hi_pct / 100.0))
        return max(0.0, (hi_i - lo_i) * self.STEP)


class LoudnessMeter:
    """
    Momentary（400 ms）、Short-term（3 s）、Integrated（門檻）、LRA。
    每 100 ms 結算一次（重疊 75%），和 EBU R128 / Tech 3341 的做法相同。
    """
    SUB_SEC = 0.1

    def __init__(self, fs: float):
        self.fs = float(fs)
        self.sub_len = max(1, int(round(self.fs * self.SUB_SEC)))
        self.sos = k_weighting_sos(self.fs)
        self.zi = [np.zeros((self.sos.shape[0], 2)) for _ in range(2)]
        self.blocks = deque(maxlen=30)       # 最近 3 秒的 100 ms 功率
        self.integ_hist = GatedHistogram(-10.0)
        self.lra_hist = GatedHistogram(-20.0)
        self.reset()

    def reset(self):
        """從下一個樣本重新量測，避免重設前的訊號進入新視窗。"""
        for state in self.zi:
            state.fill(0.0)
        self.blocks.clear()
        self.acc = 0.0
        self.acc_n = 0
        self.n_blocks = 0
        self.mean_square_hold = 0.0
        self.momentary = FLOOR_DB
        self.short_term = FLOOR_DB
        self.integ_hist.reset()
        self.lra_hist.reset()
        self.integrated = None
        self.lra = None

    def process(self, left: np.ndarray, right: np.ndarray):
        if len(left) == 0:
            return
        yl, self.zi[0] = signal.sosfilt(self.sos, left.astype(np.float64), zi=self.zi[0])
        yr, self.zi[1] = signal.sosfilt(self.sos, right.astype(np.float64), zi=self.zi[1])
        p = yl * yl + yr * yr                   # 兩個聲道的功率相加（兩者權重皆為 1）
        n = len(p)
        i = 0
        while i < n:
            take = min(n - i, self.sub_len - self.acc_n)
            self.acc += float(p[i:i + take].sum())
            self.acc_n += take
            i += take
            if self.acc_n >= self.sub_len:
                self._block_done(self.acc / self.sub_len)
                self.acc = 0.0
                self.acc_n = 0

    def _block_done(self, power: float):
        self.blocks.append(power)
        self.n_blocks += 1
        b = list(self.blocks)
        m_pow = sum(b[-4:]) / 4.0               # 開頭不足的部分視為靜音
        s_pow = sum(b) / 30.0
        self.momentary = power_to_lufs(m_pow)
        self.short_term = power_to_lufs(s_pow)

        if len(b) >= 4:                         # 有完整 400 ms 才列入 Integrated
            self.integ_hist.add(self.momentary, m_pow)
            self.integrated = self.integ_hist.gated_loudness()
        if len(b) >= 30:                        # 有完整 3 秒才列入 LRA
            self.lra_hist.add(self.short_term, s_pow)
            self.lra = self.lra_hist.percentile_range()


# ============================================================
# True Peak
# ============================================================
class TruePeakMeter:
    """
    4 倍過取樣偵測取樣點之間的峰值（BS.1770 Annex 2 的概念）。
    使用 128 階線性相位 FIR，分成 4 個多相位濾波器。
    """

    def __init__(self, factor: int = 4, taps_per_phase: int = 32):
        self.factor = factor
        self.taps = taps_per_phase
        h = signal.firwin(factor * taps_per_phase, 1.0 / factor, window=("kaiser", 7.0))
        h = h * factor
        self.phases = [h[p::factor].copy() for p in range(factor)]
        self.tail = [np.zeros(taps_per_phase - 1) for _ in range(2)]

    def process_channel(self, x: np.ndarray, ch: int) -> float:
        if len(x) == 0:
            return 0.0
        buf = np.concatenate((self.tail[ch], x.astype(np.float64)))
        peak = 0.0
        for ph in self.phases:
            y = np.convolve(buf, ph, mode="valid")
            peak = max(peak, float(np.max(np.abs(y))))
        self.tail[ch] = buf[-(self.taps - 1):]
        return peak

    def process(self, left: np.ndarray, right: np.ndarray) -> float:
        """回傳這一小段聲音裡，兩個聲道的 true peak（線性振幅）。"""
        return max(self.process_channel(left, 0), self.process_channel(right, 1))


# ============================================================
# 頻譜：對數頻帶映射
# ============================================================
def hann_window(n: int):
    """回傳 (Hann 窗, 正規化係數)。正規化後，滿刻度正弦波剛好顯示 0 dB。"""
    w = np.hanning(n).astype(np.float32)
    return w, 2.0 / float(np.sum(w))


class LogBandMapper:
    """把 FFT 的線性頻率點，整理成對數間隔的頻帶（低頻細、高頻粗）。"""

    def __init__(self, fs: float, fft_size: int, fmin: float, fmax: float, nbands: int):
        self.fs = float(fs)
        self.fft_size = int(fft_size)
        self.fmin = float(fmin)
        self.fmax = float(min(fmax, self.fs / 2.0 * 0.98))
        self.nbands = int(nbands)
        self.freqs = np.fft.rfftfreq(self.fft_size, 1.0 / self.fs)
        edges = np.geomspace(self.fmin, self.fmax, self.nbands + 1)
        self.edges = edges
        self.centers = np.sqrt(edges[:-1] * edges[1:])
        idx = np.searchsorted(self.freqs, edges)
        self.end = max(int(idx[-1]), 2)
        self.starts = np.minimum(idx[:-1], self.end - 1)
        self.narrow = (idx[1:] - idx[:-1]) < 2      # 一個頻帶裡不到 2 個 FFT 點（常見於低頻）

    def map(self, mag: np.ndarray) -> np.ndarray:
        """一段含多個點取最大值；點太少（低頻）用內插。"""
        wide = np.maximum.reduceat(mag[:self.end], self.starts)
        interp = np.interp(self.centers, self.freqs, mag)
        return np.where(self.narrow, interp, wide)

    def slope(self, db_per_octave: float) -> np.ndarray:
        """以 1 kHz 為基準的傾斜補償（dB）。"""
        return db_per_octave * np.log2(self.centers / 1000.0)


def spectrum_db(x: np.ndarray, window: np.ndarray, norm: float, mapper: LogBandMapper,
                slope_db: np.ndarray, floor: float, ceil: float) -> np.ndarray:
    """一段聲音 → 各頻帶的 dB（含傾斜補償，並限制在 floor~ceil）。"""
    mag = np.abs(np.fft.rfft(x * window)) * norm
    band = mapper.map(mag).astype(np.float64)
    db = 20.0 * np.log10(np.maximum(band, 1e-9)) + slope_db
    return np.clip(db, floor, ceil)


def loudest_frequency(x: np.ndarray, window: np.ndarray, norm: float, fs: float,
                      fmin: float = 20.0, threshold_db: float = -75.0):
    """找出最響的頻率（含拋物線內插，比單純取格點準）。太小聲就回傳 None。"""
    mag = np.abs(np.fft.rfft(x * window)) * norm
    n = len(x)
    lo = max(2, int(fmin * n / fs))
    hi = int(min(fs / 2 * 0.98, 20000.0) * n / fs)
    if hi - lo < 3:
        return None
    seg = mag[lo:hi]
    k = int(np.argmax(seg)) + lo
    if mag[k] <= 10.0 ** (threshold_db / 20.0):
        return None
    if 1 <= k < len(mag) - 1:
        a, b, c = (math.log(max(mag[k - 1], 1e-12)),
                   math.log(max(mag[k], 1e-12)),
                   math.log(max(mag[k + 1], 1e-12)))
        denom = a - 2.0 * b + c
        delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
        delta = max(-0.5, min(0.5, delta))
    else:
        delta = 0.0
    return (k + delta) * fs / n


# ============================================================
# 立體聲統計與向量示波器
# ============================================================
class StereoStats:
    """
    以指數衰減累計 ΣL²、ΣR²、ΣLR，算出：
      相關性 -1~+1、聲像（左右誰大聲）、寬度（0 = 單聲道，1 = 完全反相）。
    """
    SILENCE_POWER = 1e-9            # 平均功率低於這個值，視為沒有聲音（約 -90 dBFS）

    def __init__(self, tau: float = 0.3):
        self.tau = tau
        self.ll = self.rr = self.lr = self.w = 0.0

    def update(self, left: np.ndarray, right: np.ndarray, dt: float):
        d = math.exp(-dt / self.tau)
        self.ll *= d
        self.rr *= d
        self.lr *= d
        self.w *= d
        n = len(left)
        if n:
            l64 = left.astype(np.float64)
            r64 = right.astype(np.float64)
            self.ll += float(np.dot(l64, l64))
            self.rr += float(np.dot(r64, r64))
            self.lr += float(np.dot(l64, r64))
            self.w += n

    def results(self):
        """回傳 dict（corr, balance, balance_db, width），沒有聲音時回傳 None。"""
        ll, rr, lr, w = self.ll, self.rr, self.lr, self.w
        if w < 1.0 or max(ll, rr) / w < self.SILENCE_POWER:
            return None
        if min(ll, rr) / w < 1e-12:
            corr = 0.0                   # 只有單邊有聲音
        else:
            corr = max(-1.0, min(1.0, lr / math.sqrt(ll * rr)))
        a_l, a_r = math.sqrt(ll), math.sqrt(rr)
        balance = (a_r - a_l) / (a_r + a_l)
        bal_db = 10.0 * math.log10(max(rr, 1e-30) / max(ll, 1e-30))
        total = ll + rr
        width = max(0.0, min(1.0, (total - 2.0 * lr) / (2.0 * total)))
        return {"corr": corr, "balance": balance,
                "balance_db": max(-60.0, min(60.0, bal_db)), "width": width}


# 寬度條的分段：(寬度下限, 上限, 在條上的位置下限, 上限, 說明代碼)
WIDTH_ZONES = [
    (0.00, 0.03, 0.00, 0.10, "mono"),
    (0.03, 0.35, 0.10, 0.62, "stereo"),
    (0.35, 0.55, 0.62, 0.82, "wide"),
    (0.55, 1.00, 0.82, 1.00, "phase"),
]


def width_zone_index(width: float) -> int:
    for i, z in enumerate(WIDTH_ZONES):
        if width <= z[1]:
            return i
    return len(WIDTH_ZONES) - 1


def width_to_pos(width: float) -> float:
    """寬度數值 → 在寬度條上的位置（0~1）。"""
    width = min(1.0, max(0.0, width))
    lo, hi, plo, phi, _ = WIDTH_ZONES[width_zone_index(width)]
    return plo + (width - lo) / (hi - lo) * (phi - plo)


def scope_xy(left: np.ndarray, right: np.ndarray, mode: str, gain: float = 1.0,
             scaled_range_db: float = 50.0):
    """
    向量示波器座標（-1~1）。
      lissajous：x = 左、y = 右（單聲道是 45° 斜線）
      linear   ：x = (右-左)/2、y = (左+右)/2（單聲道是垂直線）
      scaled   ：同 linear，但半徑改成 dB 刻度，小聲的訊號也看得到
    """
    if mode == "lissajous":
        return left * gain, right * gain
    x = (right - left) * 0.5 * gain
    y = (left + right) * 0.5 * gain
    if mode == "scaled":
        rad = np.hypot(x, y)
        rdb = 20.0 * np.log10(rad + 1e-12)
        rs = np.clip(1.0 + rdb / scaled_range_db, 0.0, 1.0)
        k = np.where(rad > 1e-9, rs / np.maximum(rad, 1e-9), 0.0)
        x = x * k
        y = y * k
    return x, y


def splat(img: np.ndarray, x: np.ndarray, y: np.ndarray, weight: float):
    """把一堆 (x, y) 點累加到正方形亮度圖上（y 軸向上）。"""
    res = img.shape[0]
    valid = (x >= -1.0) & (x <= 1.0) & (y >= -1.0) & (y <= 1.0)
    if not np.any(valid):
        return
    ix = ((x[valid] + 1.0) * 0.5 * (res - 1) + 0.5).astype(np.int32)
    iy = ((1.0 - y[valid]) * 0.5 * (res - 1) + 0.5).astype(np.int32)
    counts = np.bincount(iy * res + ix, minlength=res * res)
    img += counts.reshape(res, res).astype(np.float32) * weight


# ============================================================
# 三頻段分離（波形、示波器的彩色模式用）
# ============================================================
class BandSplitter:
    """把訊號分成低（< f1）、中（f1~f2）、高（> f2）三段，可連續串流處理。"""

    def __init__(self, fs: float, f1: float = 250.0, f2: float = 4000.0, nch: int = 1):
        f2 = min(f2, fs * 0.45)
        self.sos = [
            signal.butter(2, f1, "lowpass", fs=fs, output="sos"),
            signal.butter(2, [f1, f2], "bandpass", fs=fs, output="sos"),
            signal.butter(2, f2, "highpass", fs=fs, output="sos"),
        ]
        self.zi = [[np.zeros((s.shape[0], 2)) for _ in range(nch)] for s in self.sos]

    def process(self, x: np.ndarray, ch: int = 0):
        out = []
        xx = x.astype(np.float64)
        for b, s in enumerate(self.sos):
            y, self.zi[b][ch] = signal.sosfilt(s, xx, zi=self.zi[b][ch])
            out.append(y)
        return out[0], out[1], out[2]


# ============================================================
# 音高偵測（示波器的 Pitch 模式）
# ============================================================
def detect_pitch(x: np.ndarray, fs: float, fmin: float = 50.0, fmax: float = 2000.0,
                 threshold: float = 0.6):
    """
    用自相關偵測基頻。回傳 (頻率 Hz, 信心 0~1)；找不到明確音高就回傳 (None, 0)。
    會避開「抓到低八度」的常見錯誤：取第一個夠高的峰，而不是最高的。
    """
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    x = x - x.mean()
    if n < 64 or float(np.dot(x, x)) / n < 1e-10:
        return None, 0.0
    nfft = 1 << int(math.ceil(math.log2(2 * n)))
    spec = np.fft.rfft(x, nfft)
    ac = np.fft.irfft(spec * np.conj(spec))[:n]
    lags = np.arange(n)
    # 補償「越大的延遲，重疊的點越少」，再用 lag 0 正規化
    r = ac / np.maximum(n - lags, 1) / (ac[0] / n + 1e-30)
    lmin = max(2, int(fs / fmax))
    lmax = min(int(fs / fmin), n // 2)
    if lmax <= lmin + 2:
        return None, 0.0
    seg = r[lmin - 1:lmax + 2]
    peaks = [i + lmin - 1 for i in range(1, len(seg) - 1)
             if seg[i] > seg[i - 1] and seg[i] >= seg[i + 1] and seg[i] > 0]
    if not peaks:
        return None, 0.0
    rmax = max(r[p] for p in peaks)
    if rmax < threshold:
        return None, 0.0
    pk = next(p for p in peaks if r[p] >= 0.9 * rmax)
    a, b, c = r[pk - 1], r[pk], r[pk + 1]
    denom = a - 2.0 * b + c
    delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
    delta = max(-1.0, min(1.0, delta))
    return fs / (pk + delta), float(min(1.0, rmax))


def find_trigger(x: np.ndarray, search_len: int) -> int:
    """在前 search_len 個點裡找第一個「由負轉正」的過零點；找不到回傳 0。"""
    seg = x[:search_len + 1]
    idx = np.nonzero((seg[:-1] <= 0.0) & (seg[1:] > 0.0))[0]
    return int(idx[0]) + 1 if len(idx) else 0


# ============================================================
# VU 表
# ============================================================
class VuBallistics:
    """
    VU 的標準動態：整流後取平均，約 300 ms 到達 99%。
    0 VU 對應「正弦波的 RMS = ref_dbfs」。
    """
    TAU = 0.065

    def __init__(self):
        self.y = [0.0, 0.0]

    def update(self, left: np.ndarray, right: np.ndarray, fs: float, dt: float):
        for ch, x in enumerate((left, right)):
            if len(x) == 0:
                avg = 0.0
            else:
                avg = float(np.mean(np.abs(x)))
            a = 1.0 - math.exp(-max(dt, 1e-4) / self.TAU)
            self.y[ch] += a * (avg - self.y[ch])

    def vu(self, ch: int, ref_dbfs: float) -> float:
        """目前的 VU 數值（以 ref 為 0 VU）。"""
        v = self.y[ch] * 1.1107          # 正弦波：平均值 × 1.1107 = RMS
        if v <= 1e-9:
            return -60.0
        return 20.0 * math.log10(v) - ref_dbfs


# ============================================================
# 目標曲線（參考曲目的長時間平均頻譜）
# ============================================================
TARGET_FS = 48000
TARGET_FFT = 8192
TARGET_BANDS = 192


def compute_target_curve(mono: np.ndarray, fs: float, max_seconds: float = 600.0):
    """
    參考曲目 → 平均頻譜曲線。流程和即時頻譜相同（同一種頻帶映射），所以兩條曲線可以直接對照。
    回傳 (頻帶中心 Hz, dB)，dB 為「沒有傾斜補償」的數值。
    """
    mono = np.asarray(mono, dtype=np.float32)
    mono = mono[: int(max_seconds * fs)]
    if int(fs) != TARGET_FS:
        from math import gcd
        g = gcd(int(fs), TARGET_FS)
        mono = signal.resample_poly(mono, TARGET_FS // g, int(fs) // g).astype(np.float32)
    mapper = LogBandMapper(TARGET_FS, TARGET_FFT, 20.0, 20000.0, TARGET_BANDS)
    win, norm = hann_window(TARGET_FFT)
    hop = TARGET_FFT // 2
    n_frames = (len(mono) - TARGET_FFT) // hop + 1
    if n_frames < 1:
        return None
    acc = np.zeros(TARGET_BANDS)
    used = 0
    for i in range(n_frames):
        seg = mono[i * hop:i * hop + TARGET_FFT]
        if float(np.max(np.abs(seg))) < 1e-4:          # 跳過靜音段
            continue
        mag = np.abs(np.fft.rfft(seg * win)) * norm
        band = mapper.map(mag).astype(np.float64)
        acc += band * band
        used += 1
    if used == 0:
        return None
    db = 10.0 * np.log10(np.maximum(acc / used, 1e-18))
    return mapper.centers.copy(), db
