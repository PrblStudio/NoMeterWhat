# DAW 插件 → NoMeterWhat 共享記憶體協定 (v1)

- 名稱：`NMWAudio_v1`（Windows 命名檔案映射，Local 命名空間）
- 大小：32 + 65536 × 2 × 4 位元組
- 標頭（小端序，32 位元組）：`<8sIIQII`
  magic `NMWAUD01`、取樣率、聲道數(=2)、write_pos (uint64，累計寫入的 frame 數)、容量(=65536)、保留
- 之後為交錯的 float32 L/R 環狀緩衝，第 n 個 frame 在 `n % capacity`。
- 寫入端：先寫資料，最後才更新 write_pos。讀取端以 write_pos 判斷新資料，落後超過容量就跳到最新。
