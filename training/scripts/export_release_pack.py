import argparse
import shutil
from pathlib import Path


def ensure_clean_dir(path: Path):
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def copytree(src: Path, dst: Path):
    if not src.exists():
        return
    shutil.copytree(src, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="release", help="release root")
    ap.add_argument("--pack", default="ButterflyModelPack-v1.0", help="top-level pack folder")
    ap.add_argument("--host-name", default="ButterflyMatchLite-Host-6p-v0.4")
    ap.add_argument("--device-name", default="ButterflyKWS-Device-56p-v1.0")
    args = ap.parse_args()

    out_root = Path(args.out)
    pack_root = out_root / args.pack
    ensure_clean_dir(pack_root)

    (pack_root / "host_match").mkdir(parents=True, exist_ok=True)
    (pack_root / "device_kws").mkdir(parents=True, exist_ok=True)
    (pack_root / "spiffs").mkdir(parents=True, exist_ok=True)
    (pack_root / "firmware").mkdir(parents=True, exist_ok=True)

    voice_map = Path("spiffs") / "voice_map.csv"
    if voice_map.exists():
        shutil.copyfile(voice_map, pack_root / "spiffs" / "voice_map.csv")

    host_bundle = out_root / args.host_name
    if host_bundle.exists():
        copytree(host_bundle, pack_root / "host_match" / args.host_name)

    (pack_root / "device_kws" / args.device_name).mkdir(parents=True, exist_ok=True)
    (pack_root / "device_kws" / args.device_name / "model.bin").write_bytes(b"")

    (pack_root / "README.md").write_text(
        "# Butterfly Model Pack\n\n"
        "本目录用于对外分发/开源，按用途拆成两类：\n\n"
        "- `device_kws/`：ESP32-S3 端侧关键词识别模型（最终会是 `model.bin`）\n"
        "- `host_match/`：PC 侧盲测/验收匹配模型（模板音频 + 匹配脚本）\n\n"
        "另外：\n\n"
        "- `spiffs/voice_map.csv`：id 与短句文本映射（可与设备端/资源端共用）\n"
        "- `firmware/`：固件集成说明（不含完整小智AI 工程）\n",
        encoding="utf-8",
    )

    (pack_root / "device_kws" / args.device_name / "README.md").write_text(
        f"# {args.device_name}\n\n"
        "这是 ESP32-S3 端侧关键词识别模型位（ESP-Skainet multinet5 训练产物）。\n\n"
        "- 你训练完成后，把 `model.bin` 覆盖到本目录同名文件。\n"
        "- 然后在小智AI 的 ESP-IDF 工程里替换对应模型文件并重新编译烧录。\n\n"
        "说明：当前仓库提供的固件骨架默认使用 Mock ASR；切换到 multinet5 时需要替换 ASR 接口实现。\n",
        encoding="utf-8",
    )

    (pack_root / "firmware" / "README.md").write_text(
        "# 固件集成形式\n\n"
        "建议把固件以 ESP-IDF component 的形式集成到小智AI 工程：\n\n"
        "- 音频采集：I2S RX\n"
        "- 播放：I2S TX\n"
        "- 资源：SPIFFS 分区（包含 `voice_map.csv` 与标准音文件）\n\n"
        "交付物：\n\n"
        "- `device_kws/<name>/model.bin`（端侧 ASR 模型）\n"
        "- `spiffs/voice_map.csv`（映射表）\n"
        "- SPIFFS 内的标准音频（WAV/MP3）\n",
        encoding="utf-8",
    )

    print(str(pack_root))


if __name__ == "__main__":
    main()

