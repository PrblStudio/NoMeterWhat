# NoMeterWhat

**Meters, no matter what.** A real-time audio analyzer for Windows that sits as a thin bar at the top of your screen.
**不管聲音從哪裡來，都能量。** 固定在螢幕上方的即時音訊分析工具（Windows）。

by Prbl Studio · v1.0.0

---

## English

### Features
- **Spectrogram** (horizontal / vertical, adjustable FFT), **Spectrum** (L/R or M/S, loudest-frequency readout, target curve overlay), **Waveform** (frequency-colored), **Oscilloscope** (with pitch tracking), **Stereometer** (scaled / linear / Lissajous, balance and width bars), **VU meter**.
- **Loudness**: Momentary / Short-term / Integrated LUFS (ITU-R BS.1770), LRA, RMS, sample peak and True Peak (4x oversampled).
- Any audio source: Windows output (loopback), input devices, or a DAW via the **NMW Sender** VST3 plugin (works with ASIO).
- Docks to the top of the screen at full width (other windows stay below it), always on top; or use it as a normal / frameless window. Pop out any module into its own window, reorder or hide modules, 2×2 layout.
- Record the last 10 s / 60 s, or record directly, to 32-bit float WAV.
- Three color themes plus a custom 6-color theme.

### Run
- **Windows installer (recommended):** download `NoMeterWhat-Setup-x.y.z.exe` from Releases and run it. Click Next, then Finish. If SmartScreen warns, choose *More info -> Run anyway* (not code-signed). Keep "NMW Sender" ticked to install the DAW plugin too.
- **macOS:** download `NoMeterWhat-mac-arm64-x.y.z.dmg` (Apple Silicon) or `…-x86_64-…dmg` (Intel) from Releases. See `README_Mac.txt` (BlackHole is needed to measure system audio).
- **Portable:** download `NMWMeter-win64.zip`, unzip, run `NMWMeter.exe`.
- Plain-text instructions: [`README.txt`](README.txt). User manual: right-click the app -> 使用說明, or [`docs/NMW_Manual_zh.html`](docs/NMW_Manual_zh.html) / [`docs/NMW_Manual_en.html`](docs/NMW_Manual_en.html).
- **From source:** install Python 3.12, then double-click `run.bat` (Windows) or run `python3 main.py` after `pip install -r requirements.txt` (macOS).

### Controls
Hover a module for ◀ ⧉ ▶ ⚙ buttons. Right-click for the menu.
`Space` pause · `R` start/stop recording · `1` save last 10 s · `2` save last 60 s · `F11` frameless (when not docked).

### Use with a DAW (e.g. Ableton Live with ASIO)
Windows loopback cannot hear ASIO audio. Install **NMW Sender** (see [`plugin/README.md`](plugin/README.md)), put it last on the Master track, then choose **DAW 插件 / DAW Plugin** as the source in Settings.

### Build
`build_exe.bat` builds the Windows app. `plugin/build_plugin.bat` builds the VST3 (needs Visual Studio Build Tools with C++ and CMake). A GitHub Actions workflow builds both when you push a tag like `v1.0.0`.

### License
App: MIT (see `LICENSE`). Plugin (`plugin/`): AGPL-3.0-only (see `plugin/LICENSE`). Third-party notices: `THIRD_PARTY_NOTICES.md`.

---

## 中文

### 功能
- **頻譜圖**（橫向／直向，可調 FFT）、**頻譜**（L/R 或 M/S、最響頻率、目標曲線）、**波形**（依頻段上色）、**示波器**（含音高偵測）、**立體聲**（Scaled / Linear / Lissajous，附左右平衡與寬度條）、**VU 表**。
- **響度**：Momentary / Short-term / Integrated LUFS（ITU-R BS.1770）、LRA、RMS、峰值與 True Peak（4 倍過取樣）。
- 任意音源：Windows 輸出（loopback）、輸入裝置，或透過 **NMW Sender** VST3 插件接 DAW（支援 ASIO）。
- 可固定在螢幕最上方、寬度等於螢幕（其他視窗停在它下面）並置頂；也可當一般視窗或無邊框視窗。模組可彈出、排序、隱藏，另有 2×2 版面。
- 錄下最近 10 秒／60 秒，或直接錄音，存成 32-bit float WAV。
- 三組配色，另可自訂 6 色。

### 執行
- **Windows 安裝程式（推薦）：**從 Releases 下載 `NoMeterWhat-Setup-x.y.z.exe` 並執行，按 Next → Finish 即可。若 Windows 跳出警告，點「其他資訊 → 仍要執行」（沒有付費數位簽章）。保持勾選「NMW Sender」就會一併安裝 DAW 插件。
- **macOS：**從 Releases 下載 `NoMeterWhat-mac-arm64-x.y.z.dmg`（Apple Silicon）或 `…-x86_64-…dmg`（Intel）。詳見 `README_Mac.txt`（量系統聲音需要 BlackHole）。
- **免安裝版：**下載 `NMWMeter-win64.zip`，解壓縮後執行 `NMWMeter.exe`。
- 純文字說明：[`README.txt`](README.txt)。使用說明書：在程式上按右鍵 →「使用說明」，或 [`docs/NMW_Manual_zh.html`](docs/NMW_Manual_zh.html) / [`docs/NMW_Manual_en.html`](docs/NMW_Manual_en.html)。
- **從原始碼：**安裝 Python 3.12，Windows 連點兩下 `run.bat`；Mac 先 `pip install -r requirements.txt` 再執行 `python3 main.py`。

### 操作
滑鼠移到模組上會出現 ◀ ⧉ ▶ ⚙ 按鈕，按右鍵開選單。
`空白鍵` 暫停 · `R` 開始／停止錄音 · `1` 存最近 10 秒 · `2` 存最近 60 秒 · `F11` 無邊框（未固定時）。

### 搭配 DAW（例如使用 ASIO 的 Ableton Live）
Windows 的 loopback 聽不到 ASIO 的聲音。請安裝 **NMW Sender**（見 [`plugin/README.md`](plugin/README.md)），放在 Master 軌道最後面，然後在設定中把音訊來源選為「DAW 插件」。

### 編譯
`build_exe.bat` 打包 Windows 程式；`plugin/build_plugin.bat` 編譯 VST3（需要 Visual Studio Build Tools 的 C++ 與 CMake）。推送 `v1.0.0` 這類標籤時，GitHub Actions 會自動編譯兩者。

### 授權
主程式：MIT（見 `LICENSE`）。插件（`plugin/`）：AGPL-3.0-only（見 `plugin/LICENSE`）。第三方授權：`THIRD_PARTY_NOTICES.md`。
