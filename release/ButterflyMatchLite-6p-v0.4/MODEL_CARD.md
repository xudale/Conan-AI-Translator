# Model Card

## 名称

- ButterflyMatchLite-6p-v0.4

## 类型

- 端侧关键词识别的离线数据验收/盲测匹配（模板匹配 + DTW）

## 输入/输出

- 输入：WAV（任意采样率/声道，脚本会自动转为 16k/mono/PCM16）
- 输出：Top-k 候选（id + 文本 + score，score 越小越像）

## 覆盖短句

- 见 `model/voice_map.csv`

## 限制

- 这是模板匹配器，不等同于最终 multinet5 的 `model.bin`
- 模板数量越多越稳；建议每个 id 至少 15 条
