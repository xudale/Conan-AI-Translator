import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Dict, List, Tuple


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_wavs(dataset_root: Path) -> List[Tuple[int, Path]]:
    out: List[Tuple[int, Path]] = []
    for d in sorted([p for p in dataset_root.iterdir() if p.is_dir()]):
        if not d.name.startswith("id_"):
            continue
        try:
            kid = int(d.name.split("_")[1])
        except Exception:
            continue
        for w in sorted(d.glob("*.wav")):
            out.append((kid, w))
    return out


def read_voice_map_subset(voice_map_csv: Path, ids: List[int]) -> str:
    wanted = set(ids)
    lines = voice_map_csv.read_text(encoding="utf-8").splitlines()
    out = ["# id,path,text"]
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = [p.strip() for p in s.split(",")]
        if len(parts) < 3:
            continue
        try:
            kid = int(parts[0])
        except ValueError:
            continue
        if kid in wanted:
            out.append(f"{kid},{parts[1]},{parts[2]}")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="bundle folder name")
    ap.add_argument("--dataset", default="training/out_wav", help="prepared dataset root")
    ap.add_argument("--voice-map", default="spiffs/voice_map.csv", help="voice map csv")
    ap.add_argument("--out", default="release", help="release root dir")
    args = ap.parse_args()

    dataset_root = Path(args.dataset)
    voice_map_csv = Path(args.voice_map)
    out_root = Path(args.out)
    bundle_root = out_root / args.name

    if not dataset_root.exists():
        raise SystemExit(f"dataset not found: {dataset_root}")
    if not voice_map_csv.exists():
        raise SystemExit(f"voice map not found: {voice_map_csv}")

    if bundle_root.exists():
        shutil.rmtree(bundle_root)
    (bundle_root / "model" / "templates").mkdir(parents=True, exist_ok=True)
    (bundle_root / "tools").mkdir(parents=True, exist_ok=True)

    wavs = iter_wavs(dataset_root)
    if not wavs:
        raise SystemExit(f"no wavs under: {dataset_root}")

    ids = sorted({kid for kid, _ in wavs})

    for kid, src in wavs:
        dst_dir = bundle_root / "model" / "templates" / f"id_{kid:02d}"
        dst_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst_dir / src.name)

    shutil.copyfile(Path("training") / "scripts" / "match_query.py", bundle_root / "tools" / "match_query.py")

    (bundle_root / "model" / "voice_map.csv").write_text(
        read_voice_map_subset(voice_map_csv, ids), encoding="utf-8"
    )

    manifest: Dict[str, object] = {
        "name": args.name,
        "template_ids": ids,
        "template_count": len(wavs),
        "files": [],
    }

    for kid, src in wavs:
        dst = bundle_root / "model" / "templates" / f"id_{kid:02d}" / src.name
        manifest["files"].append(
            {
                "id": kid,
                "path": str(dst.relative_to(bundle_root)).replace("\\", "/"),
                "sha256": sha256_file(dst),
                "bytes": dst.stat().st_size,
            }
        )

    (bundle_root / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    readme = (
        f"# {args.name}\n\n"
        "这是 ButterflyMatchLite 的离线模板匹配包（用于盲测/数据验收）。\n\n"
        "## 内容\n\n"
        "- `model/templates/`：按 `id_XX/` 组织的 WAV 模板\n"
        "- `model/voice_map.csv`：本包涉及的 id 与文本\n"
        "- `tools/match_query.py`：本地匹配脚本\n"
        "- `MANIFEST.json`：文件校验与统计\n\n"
        "## 使用\n\n"
        "```bash\n"
        "python tools/match_query.py --dataset model/templates --voice-map model/voice_map.csv --query YOUR.wav --topk 3\n"
        "```\n"
    )
    (bundle_root / "README.md").write_text(readme, encoding="utf-8")

    model_card = (
        "# Model Card\n\n"
        "## 名称\n\n"
        f"- {args.name}\n\n"
        "## 类型\n\n"
        "- 端侧关键词识别的离线数据验收/盲测匹配（模板匹配 + DTW）\n\n"
        "## 输入/输出\n\n"
        "- 输入：WAV（任意采样率/声道，脚本会自动转为 16k/mono/PCM16）\n"
        "- 输出：Top-k 候选（id + 文本 + score，score 越小越像）\n\n"
        "## 覆盖短句\n\n"
        "- 见 `model/voice_map.csv`\n\n"
        "## 限制\n\n"
        "- 这是模板匹配器，不等同于最终 multinet5 的 `model.bin`\n"
        "- 模板数量越多越稳；建议每个 id 至少 15 条\n"
    )
    (bundle_root / "MODEL_CARD.md").write_text(model_card, encoding="utf-8")

    print(str(bundle_root))


if __name__ == "__main__":
    main()

