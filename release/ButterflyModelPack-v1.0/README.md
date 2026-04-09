# Butterfly Model Pack

本目录用于对外分发/开源，按用途拆成两类：

- `device_kws/`：ESP32-S3 端侧关键词识别模型（最终会是 `model.bin`）
- `host_match/`：PC 侧盲测/验收匹配模型（模板音频 + 匹配脚本）

另外：

- `spiffs/voice_map.csv`：id 与短句文本映射（可与设备端/资源端共用）
- `firmware/`：固件集成说明（不含完整小智AI 工程）
