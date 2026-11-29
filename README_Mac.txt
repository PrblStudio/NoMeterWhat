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
  3. 第一次開啟可能會詢問權限（系統音訊或麥克風），請按允許。
     （程式只用來畫表，不會錄音，除非你按錄音。）

量系統聲音（macOS 14.2 以上，不需要 BlackHole）
  1. 開 NoMeterWhat，音訊來源保持「自動選擇」（或選「系統聲音」）。
  2. 第一次會跳出權限視窗，請按「允許」。
     若沒有跳出、或畫面一直不動：系統設定 -> 隱私權與安全性 ->
     「螢幕與系統音訊錄製」-> 在「僅系統音訊錄製」區把 NoMeterWhat 打開，
     然後重新開啟 NoMeterWhat。
  3. 播放音樂，畫面就會動。不需要改任何輸出裝置，音量鍵也照常使用。

量系統聲音（macOS 14.1 以下，或上面的方式無法使用時：用 BlackHole）
  1. 安裝免費的 BlackHole 2ch：https://existential.audio/blackhole/
  2. 開「音訊 MIDI 設定」(Audio MIDI Setup) -> 左下角 + -> 建立「多重輸出裝置」，
     同時勾選你的喇叭／耳機 和 BlackHole 2ch。
  3. 系統設定 -> 聲音 -> 輸出，選剛建立的「多重輸出裝置」。
  4. 開 NoMeterWhat，音訊來源選 BlackHole 2ch（輸入）。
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

更新到新版
  不需要先刪除舊版：先結束 NoMeterWhat（選單列 -> 結束），開啟新的 .dmg，
  把 NoMeterWhat 拖進 Applications，出現提示時選「取代」。設定會保留。
  第一次開啟新版可能要再「右鍵 -> 打開」，系統音訊權限也可能要重新允許一次。
  DAW 插件：把 Plugins 資料夾的新檔案複製過去取代舊的，DAW 重新掃描。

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
  3. Allow the permission (system audio or microphone) when asked. The app only
     draws the meters and records nothing unless you press record.

Measuring system audio (macOS 14.2 or later, no BlackHole needed)
  1. Open NoMeterWhat and keep the source on "Auto" (or choose "System audio").
  2. Allow the permission prompt the first time. If it does not appear, or the
     meters stay still: System Settings -> Privacy & Security ->
     "Screen & System Audio Recording" -> under "System Audio Recording Only"
     switch NoMeterWhat on, then restart NoMeterWhat.
  3. Play music and the meters move. Your output device and volume keys are untouched.

Measuring system audio (macOS 14.1 or older, or if the above does not work: BlackHole)
  1. Install the free BlackHole 2ch: https://existential.audio/blackhole/
  2. Open Audio MIDI Setup -> "+" at the bottom left -> Create Multi-Output Device,
     tick both your speakers/headphones and BlackHole 2ch.
  3. System Settings -> Sound -> Output: choose that Multi-Output Device.
  4. In NoMeterWhat choose BlackHole 2ch (input) as the source.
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

Updating
  No need to delete the old version: quit NoMeterWhat (menu bar -> Quit), open the
  new .dmg, drag NoMeterWhat into Applications and choose Replace. Settings are kept.
  You may need right-click -> Open again on first launch, and to allow the
  system-audio permission again.
  DAW plugin: copy the new files from the Plugins folder over the old ones, rescan.

Manuals: NMW_Manual_en.html (English) / NMW_Manual_zh.html (Chinese), same folder.
Settings: ~/Library/Application Support/NMWMeter
Bug reports: attach ~/Library/Application Support/NMWMeter/nmwmeter.log

(c) 2026 Prbl Studio. App: MIT. NMW Sender plugin: AGPL-3.0-only.
