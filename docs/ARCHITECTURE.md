# 技术架构（Firmware）

## 状态机

- `LISTENING`：I2S 采集 + VAD
- `PROCESSING`：ASR 推理得到 `id/conf`，再查表得到音频路径
- `PLAYING`：从 SPIFFS 读取音频并经 I2S 播放

## 数据流

1. PCM 采集：I2S 麦克风输出 16kHz/16bit/mono
2. VAD 分句：能量阈值 + 连续静音窗（默认 500ms）
3. 推理输出：ASR 返回 `id` 与 `conf`
4. 映射查表：`voice_map.csv` 根据 `id` 找到 `/spiffs/std_xx.wav`
5. 播放输出：解析 WAV 数据块并向 I2S 写入

## SPIFFS 资源约定

- 映射表：`/spiffs/voice_map.csv`，三列 `id,path,text`
- 音频文件：建议先使用 `WAV PCM16 mono`，与采样率一致（默认 16kHz）

## ASR 模块替换策略

- 当前默认：Mock ASR（固定返回一个 ID，用于跑通链路与路演节奏）
- 目标替换：ESP-Skainet multinet5（离线关键词识别）
- 接口：`asr_engine_init()` / `asr_engine_infer()`

