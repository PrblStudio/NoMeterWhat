# NoMeterWhat

**不管怎樣，先推爆。** 固定在螢幕上方的即時音訊分析工具（Windows ／ macOS）。
**Meters, no matter what.** A real-time audio analyzer for **Windows and macOS** that sits as a thin bar at the top of your screen.

by Prbl Studio · v1.2.0 · [下載 / Releases](../../releases/latest)

---

## 中文

### 下載
到 [**Releases**](../../releases/latest) 下載最新版。

| 你的系統 | 下載 | 說明 |
|---|---|---|
| Windows 10 / 11 | `NoMeterWhat-Setup-x.y.z.exe` | 一路 Next → Finish，會一併安裝 DAW 插件。若 Windows 警告，點「其他資訊 → 仍要執行」（沒有付費數位簽章）。 |
| Windows 免安裝 | `NMWMeter-win64.zip` | 解壓縮後執行 `NMWMeter.exe`。 |
| Mac（Apple Silicon，M1 以後） | `NoMeterWhat-mac-arm64-x.y.z.dmg` | 拖進 Applications。第一次開啟：右鍵 → 打開。 |
| Mac（Intel） | `NoMeterWhat-mac-x86_64-x.y.z.dmg` | 同上。 |
| 只要 DAW 插件（Windows） | `NMWSender-vst3-win64.zip` | 把整個 `NMWSender.vst3` 資料夾複製到 `C:\Program Files\Common Files\VST3`。 |

說明文件：[`README.txt`](README.txt)（Windows）、[`README_Mac.txt`](README_Mac.txt)（macOS）、使用說明書 [中文](docs/NMW_Manual_zh.html) / [English](docs/NMW_Manual_en.html)（程式內按右鍵也能開）。

### 更新到新版
**不需要先刪除舊版，直接用新版蓋過去就好，設定和錄音都會保留。**
- **Windows 安裝程式：**先關閉 NoMeterWhat，下載新的 `NoMeterWhat-Setup-x.y.z.exe` 執行，一路 Next 就會覆蓋更新。
- **Windows 免安裝版：**關閉程式，刪掉舊資料夾，解壓縮新的 zip。
- **Mac：**先結束 NoMeterWhat（選單列 → 結束），開啟新的 `.dmg`，把 NoMeterWhat 拖進 Applications，出現提示時選「取代」。第一次開啟新版可能要再「右鍵 → 打開」，系統音訊權限也可能要重新允許一次。
- **DAW 插件：**更新時一併覆蓋；Windows 安裝程式會自動處理。Mac 請把 `Plugins` 資料夾的新檔案複製過去取代舊的，DAW 重新掃描。
- 你的設定檔不會被動到（Windows：`%APPDATA%\NMWMeter`，Mac：`~/Library/Application Support/NMWMeter`）。

### 功能
- **頻譜圖**（橫向／直向，可調 FFT）、**頻譜**（L/R 或 M/S、最響頻率、目標曲線）、**波形**（依頻段上色）、**示波器**（含音高偵測）、**立體聲**（Scaled / Linear / Lissajous，附左右平衡與寬度條）、**VU 表**。
- **響度**：Momentary / Short-term / Integrated LUFS（ITU-R BS.1770）、LRA、RMS、峰值與 True Peak（4 倍過取樣）。
- 任意音源：系統輸出（Windows loopback）、輸入裝置，或透過 **NMW Sender** 插件接 DAW（Windows 與 Mac 的 VST3、Mac 的 AU，支援 ASIO）。
- 可固定在螢幕最上方、寬度等於螢幕並置頂；也可當一般視窗或無邊框視窗。模組可彈出、排序、隱藏，另有 2×2 版面。
- 錄下最近 10 秒／60 秒，或直接錄音，存成 32-bit float WAV。
- 三組配色，另可自訂 6 色。

### 操作
滑鼠移到模組上會出現 ◀ ⧉ ▶ ⚙ 按鈕，按右鍵開選單。
`空白鍵` 暫停 · `R` 開始／停止錄音 · `1` 存最近 10 秒 · `2` 存最近 60 秒 · `F11` 無邊框（未固定時）。

### Windows 與 macOS 的差別
- **Windows**：播放什麼就量什麼，不需要額外設定。固定在上方時會保留螢幕空間，其他視窗停在它下面。
- **macOS 14.2 以上**：內建 Core Audio 擷取，直接量系統聲音，不需要 BlackHole（第一次允許權限即可）。較舊的 macOS 請用免費的 [BlackHole 2ch](https://existential.audio/blackhole/)（見 `README_Mac.txt`），或改用 DAW 插件（不需要額外安裝）。固定在上方時會停在選單列下方，但 macOS 不會把其他視窗往下推。
- Mac 版沒有 Apple 付費簽章，第一次開啟要「右鍵 → 打開」。

### 搭配 DAW（例如使用 ASIO 的 Ableton Live）
loopback 聽不到 ASIO 的聲音。請安裝 **NMW Sender**（見 [`plugin/README.md`](plugin/README.md)），放在 Master 軌道最後面，然後在設定中把音訊來源選為「DAW 插件」。

### 從原始碼執行
Python 3.12，`pip install -r requirements.txt` 之後執行 `python main.py`（Windows 可連點兩下 `run.bat`）。

### 編譯
- Windows：`build_all.bat`（程式＋插件），或分別執行 `build_exe.bat`、`plugin\build_plugin.bat`。
- macOS：`bash build_mac.sh`（程式、插件、`.dmg`；需要 Xcode 命令列工具與 CMake）。
- 推送 `v1.2.0` 這類標籤時，GitHub Actions 會自動編譯全部（Windows 安裝程式、zip、Mac dmg）。

### 授權
主程式：MIT（見 `LICENSE`）。插件（`plugin/`）：AGPL-3.0-only（見 `plugin/LICENSE`）。第三方授權：`THIRD_PARTY_NOTICES.md`。VST 是 Steinberg Media Technologies GmbH 的註冊商標。

---

## English

### Download
Get the latest files from [**Releases**](../../releases/latest).

| Your system | Download | Notes |
|---|---|---|
| Windows 10 / 11 | `NoMeterWhat-Setup-x.y.z.exe` | Next → Finish. Also installs the DAW plugin (VST3). SmartScreen may warn: *More info → Run anyway* (not code-signed). |
| Windows, no install | `NMWMeter-win64.zip` | Unzip, run `NMWMeter.exe`. |
| Mac, Apple Silicon (M1 and later) | `NoMeterWhat-mac-arm64-x.y.z.dmg` | Drag to Applications. First launch: right-click → Open. |
| Mac, Intel | `NoMeterWhat-mac-x86_64-x.y.z.dmg` | Same as above. |
| DAW plugin only (Windows) | `NMWSender-vst3-win64.zip` | Copy the whole `NMWSender.vst3` folder to `C:\Program Files\Common Files\VST3`. |

Instructions: [`README.txt`](README.txt) (Windows), [`README_Mac.txt`](README_Mac.txt) (macOS), user manual [English](docs/NMW_Manual_en.html) / [中文](docs/NMW_Manual_zh.html) (also in the app: right-click → manual).

### Updating
**No need to uninstall first: install the new version over the old one. Your settings and recordings are kept.**
- **Windows installer:** quit NoMeterWhat, run the new `NoMeterWhat-Setup-x.y.z.exe`, and click Next all the way; it updates in place.
- **Windows portable:** quit the app, delete the old folder, unzip the new zip.
- **Mac:** quit NoMeterWhat (menu bar → Quit), open the new `.dmg`, drag NoMeterWhat into Applications and choose Replace. You may need *right-click → Open* again on first launch and allow the system-audio permission again.
- **DAW plugin:** overwrite it too (the Windows installer does this for you). On Mac copy the new files from the `Plugins` folder over the old ones, then rescan in your DAW.
- Your settings are untouched (Windows: `%APPDATA%\NMWMeter`, Mac: `~/Library/Application Support/NMWMeter`).

### Features
- **Spectrogram** (horizontal / vertical, adjustable FFT), **Spectrum** (L/R or M/S, loudest-frequency readout, target curve overlay), **Waveform** (frequency-colored), **Oscilloscope** (with pitch tracking), **Stereometer** (scaled / linear / Lissajous, balance and width bars), **VU meter**.
- **Loudness**: Momentary / Short-term / Integrated LUFS (ITU-R BS.1770), LRA, RMS, sample peak and True Peak (4x oversampled).
- Any audio source: system output (Windows loopback), input devices, or a DAW via the **NMW Sender** plugin (VST3 on Windows and Mac, AU on Mac; works with ASIO).
- Docks to the top of the screen at full width, always on top; or use it as a normal / frameless window. Pop out any module into its own window, reorder or hide modules, 2×2 layout.
- Record the last 10 s / 60 s, or record directly, to 32-bit float WAV.
- Three color themes plus a custom 6-color theme.

### Controls
Hover a module for ◀ ⧉ ▶ ⚙ buttons. Right-click for the menu.
`Space` pause · `R` start/stop recording · `1` save last 10 s · `2` save last 60 s · `F11` frameless (when not docked).

### Windows vs macOS
- **Windows** measures whatever your speakers/headphones play, no setup needed. Docking reserves screen space, so other windows stay below the bar.
- **macOS 14.2+** measures the system audio directly through a built-in Core Audio tap, with no BlackHole (allow the permission prompt once). On older macOS, use the free [BlackHole 2ch](https://existential.audio/blackhole/) (see `README_Mac.txt`), or the DAW plugin, which needs nothing extra. Docking pins the bar below the menu bar, but macOS does not push other windows down.
- The macOS build is not signed with a paid Apple certificate, so the first launch needs *right-click → Open*.

### Use with a DAW (e.g. Ableton Live with ASIO)
Loopback cannot hear ASIO audio. Install **NMW Sender** (see [`plugin/README.md`](plugin/README.md)), put it last on the Master track, then choose **DAW Plugin** as the source in Settings.

### Run from source
Python 3.12 and `pip install -r requirements.txt`, then `python main.py` (Windows: double-click `run.bat`).

### Build
- Windows: `build_all.bat` (app + plugin) or `build_exe.bat` / `plugin\build_plugin.bat` separately.
- macOS: `bash build_mac.sh` (app, plugin and `.dmg`; needs Xcode command line tools and CMake).
- GitHub Actions builds everything (Windows installer, zips, Mac dmgs) when you push a tag like `v1.2.0`.

### License
App: MIT (see `LICENSE`). Plugin (`plugin/`): AGPL-3.0-only (see `plugin/LICENSE`). Third-party notices: `THIRD_PARTY_NOTICES.md`. VST is a registered trademark of Steinberg Media Technologies GmbH.
