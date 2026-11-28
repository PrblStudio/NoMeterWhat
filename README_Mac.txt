==========================================================
 NoMeterWhat for Mac  -  Meters, no matter what.
 by Prbl Studio
==========================================================

[ 繁體中文 ]

安裝
  1. 把 NoMeterWhat 拖進「Applications（應用程式）」。
  2. 第一次開啟：在 Applications 裡對 NoMeterWhat 按右鍵（或 Control+點擊）
     -> 打開 -> 再按一次「打開」。
     （程式沒有 Apple 的付費簽章，所以第一次要這樣開。）
     如果還是被擋：系統設定 -> 隱私權與安全性 -> 往下找到
     「NoMeterWhat 已被阻擋」-> 按「仍要打開」。
  3. 第一次開啟會詢問「麥克風」權限，請按允許。
     （Mac 把所有音訊輸入都算作麥克風，程式不會錄你的聲音。）

量系統聲音（Mac 沒有內建功能，需要 BlackHole）
  1. 安裝免費的 BlackHole 2ch：https://existential.audio/blackhole/
  2. 開「音訊 MIDI 設定」(Audio MIDI Setup) -> 左下角 + -> 建立「多重輸出裝置」，
     同時勾選你的喇叭／耳機 和 BlackHole 2ch。
  3. 系統設定 -> 聲音 -> 輸出，選剛建立的「多重輸出裝置」。
  4. 開 NoMeterWhat，音訊來源保持「自動選擇」（會自動使用 BlackHole）。
  註：用多重輸出裝置時，Mac 的音量鍵會失效，請用播放軟體的音量調整。

搭配 DAW（Ableton / Logic 等）
  不需要 BlackHole，直接用插件：
  1. 把 Plugins 資料夾裡的檔案複製到：
       NMWSender.vst3     -> ~/Library/Audio/Plug-Ins/VST3
       NMWSender.component -> ~/Library/Audio/Plug-Ins/Components
     （Finder -> 前往 -> 前往檔案夾，貼上上面的路徑）
  2. 如果 DAW 找不到或被擋，打開「終端機」貼上：
       xattr -dr com.apple.quarantine ~/Library/Audio/Plug-Ins/VST3/NMWSender.vst3
       xattr -dr com.apple.quarantine ~/Library/Audio/Plug-Ins/Components/NMWSender.component
  3. DAW 重新掃描插件，把 NMW Sender 放在 Master 軌道最後面。
  4. NoMeterWhat 設定 -> 音訊來源 選「DAW 插件」。

說明書：同資料夾的 NMW_Manual_zh.html（中文）/ NMW_Manual_en.html（英文）。
設定檔位置：~/Library/Application Support/NMWMeter
問題回報：請附上 ~/Library/Application Support/NMWMeter/nmwmeter.log


[ English ]

Install
  1. Drag NoMeterWhat into Applications.
  2. First launch: right-click (or Control-click) NoMeterWhat -> Open -> Open.
     (The app is not signed with a paid Apple certificate, so the first launch
     needs this.) If it is still blocked: System Settings -> Privacy & Security
     -> scroll down -> "NoMeterWhat was blocked" -> Open Anyway.
  3. Allow the Microphone permission when asked. macOS treats every audio input
     as a microphone; the app does not record your voice.

Measuring system audio (macOS has no built-in way; you need BlackHole)
  1. Install the free BlackHole 2ch: https://existential.audio/blackhole/
  2. Open Audio MIDI Setup -> "+" at the bottom left -> Create Multi-Output Device,
     tick both your speakers/headphones and BlackHole 2ch.
  3. System Settings -> Sound -> Output: choose that Multi-Output Device.
  4. In NoMeterWhat keep the source on "Auto" (it picks BlackHole automatically).
  Note: with a Multi-Output Device the Mac volume keys stop working; use the
  volume control of your player instead.

With a DAW (Ableton / Logic etc.)
  No BlackHole needed, use the plugin:
  1. Copy from the Plugins folder:
       NMWSender.vst3      -> ~/Library/Audio/Plug-Ins/VST3
       NMWSender.component -> ~/Library/Audio/Plug-Ins/Components
  2. If the DAW cannot find it or macOS blocks it, run in Terminal:
       xattr -dr com.apple.quarantine ~/Library/Audio/Plug-Ins/VST3/NMWSender.vst3
       xattr -dr com.apple.quarantine ~/Library/Audio/Plug-Ins/Components/NMWSender.component
  3. Rescan plug-ins, put NMW Sender last on the Master track.
  4. In NoMeterWhat Settings -> audio source, choose "DAW Plugin".

Manuals: NMW_Manual_en.html (English) / NMW_Manual_zh.html (Chinese), same folder.
Settings: ~/Library/Application Support/NMWMeter
Bug reports: attach ~/Library/Application Support/NMWMeter/nmwmeter.log

(c) 2026 Prbl Studio. App: MIT. NMW Sender plugin: AGPL-3.0-only.
