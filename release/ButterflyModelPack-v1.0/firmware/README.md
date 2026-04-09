# 固件集成形式

建议把固件以 ESP-IDF component 的形式集成到小智AI 工程：

- 音频采集：I2S RX
- 播放：I2S TX
- 资源：SPIFFS 分区（包含 `voice_map.csv` 与标准音文件）

交付物：

- `device_kws/<name>/model.bin`（端侧 ASR 模型）
- `spiffs/voice_map.csv`（映射表）
- SPIFFS 内的标准音频（WAV/MP3）
