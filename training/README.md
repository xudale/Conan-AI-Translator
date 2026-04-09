# 训练声音模式（数据准备）

你已经录好 500 条语音后，建议先把数据整理成“可复现、可检查、可直接喂给 multinet5 训练脚本”的结构。

本目录提供三件事：

1. 目录规范（原始录音 / 标注 / 规范化输出）
2. 标注与校验脚本（支持可选 ffmpeg 转换为 16k/mono/16bit PCM WAV）
3. 数据统计与训练清单导出

## 目录结构

- `training/raw/`：你录好的原始文件（WAV/MP3/M4A 均可；若要转换，建议装 ffmpeg）
- `training/labels.csv`：标注文件（每条录音对应哪个短句 ID）
- `training/out_wav/`：规范化后的 WAV 输出（训练用）
- `training/reports/`：统计报告与检查结果

## 标注文件格式（labels.csv）

CSV 表头固定为：

```text
file,id
```

示例：

```text
file,id
001.wav,1
002.m4a,1
003.wav,2
```

其中 `id` 对应 `spiffs/voice_map.csv` 的第一列。

## 一键流程（推荐）

1. 把 500 条录音放到 `training/raw/`
2. 生成标注模板：

```bash
python training/scripts/gen_labels_template.py --raw training/raw --out training/labels.csv
```

3. 你把 `training/labels.csv` 里的 `id` 补齐（可以用 Excel/表格快速填）
4. 校验 + 规范化输出：

```bash
python training/scripts/prepare_dataset.py \
  --raw training/raw \
  --labels training/labels.csv \
  --out training/out_wav \
  --expected-sr 16000 \
  --expected-ch 1 \
  --expected-bits 16
```

5. 生成统计与训练清单：

```bash
python training/scripts/report_dataset.py --dataset training/out_wav --out training/reports
```

## 文件命名建议（降低标注成本）

如果你能在文件名里带上短句 ID，例如 `id01_0001.wav`、`02_0003.m4a`，后续可以用脚本自动预填 `id`。

## 重要约束（multinet5 训练常见坑）

- 训练输入建议统一：`16kHz / mono / 16-bit / PCM WAV`
- 每个关键词（短句）建议 15–20 条，包含不同语速/音量/距离
- 同一条录音不要有明显开头长静音（会拖慢 VAD/影响特征）

