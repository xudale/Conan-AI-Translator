# 路演级验收与自测

## 一分钟自测（上台前）

- SPIFFS：串口日志看到 `spiffs size/used`，且 `voice_map loaded` 条目数为 50
- 播放：把 `CONFIG_BUTTERFLY_MOCK_FIXED_ID` 设为 1，随便说一句并停顿 0.5 秒，能播出 `std_01.wav`
- 延迟：主观感受“停顿后立即播出”，若偏慢先调低音频文件大小与采样率一致性

## 关键参数建议

- `CONFIG_BUTTERFLY_VAD_THRESHOLD`：现场噪声大就调高，漏触发就调低
- `CONFIG_BUTTERFLY_VAD_SILENCE_MS`：路演节奏建议 400-600ms
- `CONFIG_BUTTERFLY_UTTER_MAX_MS`：路演短句建议 1500-2500ms

## 常见故障定位

- 不播放：检查 `voice_map.csv` 路径是否指向实际存在的文件
- 播放破音：检查 WAV 是否 PCM16 mono；检查 I2S 引脚/功放连线；确认采样率一致
- 误触发：提高阈值或增大静音窗；减少麦克风增益

