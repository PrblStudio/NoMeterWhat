==========================================================
 NoMeterWhat v1.2.0  -  Meters, no matter what.
 by Prbl Studio
==========================================================

(Mac users: see README_Mac.txt in the .dmg / Mac 使用者請看 .dmg 裡的 README_Mac.txt)

[ 繁體中文 ]

安裝（最簡單）
  1. 執行 NoMeterWhat-Setup-版本號.exe
  2. 若 Windows 顯示「已保護您的電腦」：
     點「其他資訊」→「仍要執行」（因為沒有付費數位簽章，不是病毒）
  3. 一路按 Next，最後按 Finish。
     要搭配 Ableton / Cubase 等 DAW 時，保持勾選 NMW Sender 插件。
  4. 從開始功能表或桌面捷徑開啟 NoMeterWhat。

不想安裝（免安裝版）
  解壓縮 NMWMeter-win64.zip，執行 NMWMeter.exe。
  使用說明書：同資料夾的 NMW_Manual_zh.html（中文）/ NMW_Manual_en.html（英文），雙擊用瀏覽器開啟。
  （整個資料夾要保持完整，不要只拿出 exe）

使用
  - 播放任何聲音，畫面就會動。
  - 在視窗上按右鍵 -> 設定，可更換音訊來源、版面、配色。
  - 在視窗上按右鍵 -> 使用說明，可開啟完整使用說明書。
    （也可從開始功能表 -> NoMeterWhat -> User Manual 開啟）
  - 快捷鍵：空白鍵 暫停 / R 錄音 / 1 存最近10秒 / 2 存最近60秒

搭配 DAW（Ableton 等，使用 ASIO 時）
  1. 安裝時勾選 NMW Sender 插件，DAW 重新掃描插件。
  2. 把 NMW Sender 放在 Master 軌道的最後面。
  3. NoMeterWhat 設定 -> 音訊來源 選「DAW 插件」。

更新到新版
  不需要先刪除舊版：先關閉 NoMeterWhat，執行新的 Setup.exe 一路 Next 就會覆蓋更新，
  設定和錄音都會保留。免安裝版：刪掉舊資料夾，解壓縮新的 zip。

解除安裝
  設定 -> 應用程式 -> NoMeterWhat -> 解除安裝。

問題回報
  請附上 %APPDATA%\NMWMeter\nmwmeter.log


[ English ]

Install (easiest)
  1. Run NoMeterWhat-Setup-<version>.exe
  2. If Windows says "protected your PC":
     click "More info" -> "Run anyway" (the installer is not code-signed;
     it is not a virus).
  3. Click Next all the way, then Finish.
     Keep "NMW Sender" ticked if you use a DAW such as Ableton or Cubase.
  4. Start NoMeterWhat from the Start menu or desktop shortcut.

No install (portable)
  Unzip NMWMeter-win64.zip and run NMWMeter.exe.
  User manual: NMW_Manual_en.html (English) / NMW_Manual_zh.html (Chinese) in the same folder (double-click).
  (Keep the whole folder together.)

Use
  - Play any sound and the meters move.
  - Right-click the window -> Settings to change source, layout, colors.
  - Right-click the window -> "使用說明" opens the full user manual
    (Traditional Chinese). Also in Start menu -> NoMeterWhat -> User Manual.
  - Keys: Space pause / R record / 1 save last 10 s / 2 save last 60 s

With a DAW (Ableton etc. using ASIO)
  1. Tick NMW Sender during setup, then rescan plug-ins in the DAW.
  2. Put NMW Sender last on the Master track.
  3. In NoMeterWhat Settings -> audio source, choose "DAW Plugin".

Updating
  No need to uninstall first: quit NoMeterWhat and run the new Setup.exe; it
  updates in place and keeps your settings and recordings. Portable: delete the
  old folder and unzip the new zip.

Uninstall
  Settings -> Apps -> NoMeterWhat -> Uninstall.

Bug reports
  Please attach %APPDATA%\NMWMeter\nmwmeter.log

(c) 2026 Prbl Studio. App: MIT. NMW Sender plugin: AGPL-3.0-only.
