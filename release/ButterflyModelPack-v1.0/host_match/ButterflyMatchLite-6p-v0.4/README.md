# ButterflyMatchLite-6p-v0.4

这是 ButterflyMatchLite 的离线模板匹配包（用于盲测/数据验收）。

## 内容

- `model/templates/`：按 `id_XX/` 组织的 WAV 模板
- `model/voice_map.csv`：本包涉及的 id 与文本
- `tools/match_query.py`：本地匹配脚本
- `MANIFEST.json`：文件校验与统计

## 使用

```bash
python tools/match_query.py --dataset model/templates --voice-map model/voice_map.csv --query YOUR.wav --topk 3
```
