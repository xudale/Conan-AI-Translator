import argparse
import csv
from pathlib import Path


def iter_audio_files(raw_dir: Path):
    exts = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}
    for p in sorted(raw_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in exts:
            yield p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, help="raw recordings directory")
    ap.add_argument("--out", required=True, help="output labels.csv path")
    args = ap.parse_args()

    raw_dir = Path(args.raw)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    files = list(iter_audio_files(raw_dir))
    if not files:
        raise SystemExit(f"No audio files found under: {raw_dir}")

    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "id"])
        for p in files:
            w.writerow([p.name, ""])  # user fills id

    print(f"Wrote template: {out_path} ({len(files)} rows)")


if __name__ == "__main__":
    main()

