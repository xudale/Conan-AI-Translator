# ButterflyKWS-Device-56p-v1.0

这是 ESP32-S3 端侧关键词识别模型位（ESP-Skainet multinet5 训练产物）。

- 你训练完成后，把 `model.bin` 覆盖到本目录同名文件。
- 然后在小智AI 的 ESP-IDF 工程里替换对应模型文件并重新编译烧录。

说明：当前仓库提供的固件骨架默认使用 Mock ASR；切换到 multinet5 时需要替换 ASR 接口实现。
