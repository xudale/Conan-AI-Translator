import argparse
import json
from pathlib import Path
from typing import Dict, List

from wav_utils import read_wav_info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, help="prepared dataset root, e.g. training/out_wav")
    ap.add_argument("--out", required=True, help="output reports dir")
    args = ap.parse_args()

    ds = Path(args.dataset)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    report: Dict[str, object] = {
        "root": str(ds),
        "total_files": 0,
        "per_id": {},
        "durations_s": {"min": None, "max": None, "avg": None},
        "format": {"sample_rate": None, "channels": None, "bits": None},
    }

    durations: List[float] = []
    fmt_sr = None
    fmt_ch = None
    fmt_bits = None

    per_id: Dict[str, Dict[str, object]] = {}

    for id_dir in sorted([p for p in ds.iterdir() if p.is_dir()]):
        if not id_dir.name.startswith("id_"):
            continue
        wavs = sorted(id_dir.glob("*.wav"))
        per_entry = {"count": 0, "total_s": 0.0}
        for w in wavs:
            info = read_wav_info(w)
            if fmt_sr is None:
                fmt_sr, fmt_ch, fmt_bits = info.sample_rate, info.channels, info.bits_per_sample
            durations.append(info.duration_s)
            per_entry["count"] += 1
            per_entry["total_s"] += info.duration_s
        per_id[id_dir.name] = per_entry
        report["total_files"] = int(report["total_files"]) + len(wavs)

    report["per_id"] = per_id
    report["format"] = {"sample_rate": fmt_sr, "channels": fmt_ch, "bits": fmt_bits}
    if durations:
        report["durations_s"]["min"] = min(durations)
        report["durations_s"]["max"] = max(durations)
        report["durations_s"]["avg"] = sum(durations) / len(durations)

    out_json = out / "dataset_report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote: {out_json}")


if __name__ == "__main__":
    main()

