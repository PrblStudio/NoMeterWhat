# NMW Sender (VST3 / AU)

Passes audio through unchanged and sends a copy to NoMeterWhat.
聲音原封不動穿過，同時把一份副本送給 NoMeterWhat。

## Use / 使用
1. Run `build_plugin.bat` (or copy the whole **`NMWSender.vst3`** folder from a release to `C:\Program Files\Common Files\VST3`), then rescan plug-ins in your DAW.
   執行 `build_plugin.bat`（或把 Releases 裡整個 **`NMWSender.vst3`** 資料夾複製到 `C:\Program Files\Common Files\VST3`），然後在 DAW 重新掃描插件。
2. Put **NMW Sender** last on the Master track. The window shows "Sending to NMW" while audio plays.
   把 **NMW Sender** 放在 Master 軌道最後面，播放時視窗會顯示 "Sending to NMW"。
3. In NoMeterWhat: right-click > Settings > General > Audio source > **DAW Plugin**.
   在 NoMeterWhat：右鍵 > 設定 > 一般 > 音訊來源 > **DAW 插件**。

Only one instance sends at a time; others show Standby. / 同時只有一個實例傳送，其他顯示 Standby。

### macOS
Copy `NMWSender.vst3` to `~/Library/Audio/Plug-Ins/VST3` and `NMWSender.component` (AU, for Logic) to `~/Library/Audio/Plug-Ins/Components`. If macOS blocks it: `xattr -dr com.apple.quarantine <plugin path>`. Both are in the `Plugins` folder of the `.dmg`. The plugin shares audio through `/tmp/NMWAudio_v1.shm`.
把 `NMWSender.vst3` 複製到 `~/Library/Audio/Plug-Ins/VST3`，`NMWSender.component`（AU，給 Logic 用）複製到 `~/Library/Audio/Plug-Ins/Components`，兩者都在 `.dmg` 的 `Plugins` 資料夾。若被 macOS 擋下，在終端機執行 `xattr -dr com.apple.quarantine <插件路徑>`。

## Build / 編譯
Install Visual Studio Build Tools ("Desktop development with C++") and CMake, then run `build_plugin.bat` (it asks for administrator permission and installs straight into `C:\Program Files\Common Files\VST3`). Build log: `build_log.txt`.
安裝 Visual Studio Build Tools（勾選「使用 C++ 的桌面開發」）與 CMake，執行 `build_plugin.bat`（會要求系統管理員權限，並直接安裝到 `C:\Program Files\Common Files\VST3`）；紀錄存在 `build_log.txt`。

License: AGPL-3.0-only (see `LICENSE`). VST is a registered trademark of Steinberg Media Technologies GmbH.
