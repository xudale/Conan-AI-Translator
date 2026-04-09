# 蝴蝶结 AI 变声器（Butterfly AI Voice Transformer）

硬件平台：ESP32-S3（小智 AI）

本仓库提供一个 ESP-IDF 固件骨架：

- I2S 麦克风采集（16kHz/16bit/mono）
- 简单 VAD（能量阈值 + 静音窗）切分语句
- ASR 接口封装（默认使用 Mock ASR，后续可替换 ESP-Skainet multinet5）
- 语句 ID -> SPIFFS 音频文件查表映射
- WAV（PCM16）文件解码并通过 I2S 播放

## 目录

- `main/`：固件主逻辑
- `spiffs/`：SPIFFS 资源（映射表 + 标准音文件）
- `docs/`：产品文档与验收自测

## 构建前提

- ESP-IDF（建议 v5.x）
- 已正确设置 `IDF_PATH` 并能执行 `idf.py`

## 快速开始

1. 准备 `spiffs/voice_map.csv`（已提供模板），并把对应音频文件放到 `spiffs/` 下
2. 配置 I2S 引脚与参数

```bash
idf.py menuconfig
```

3. 构建与烧录

```bash
idf.py build flash monitor
```

默认启用 Mock ASR：当 VAD 检测到一句话结束时，会返回固定 ID（可在 menuconfig 配置），用于快速跑通“说话→停顿→播音”的路演闭环。

