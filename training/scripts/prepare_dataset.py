import argparse
import csv
import shutil
import subprocess
import wave
import audioop
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

from wav_utils import read_wav_info


@dataclass(frozen=True)
class ExpectedFormat:
    sample_rate: int
    channels: int
    bits: int


def load_labels(labels_csv: Path) -> List[Tuple[str, int]]:
    rows: List[Tuple[str, int]] = []
    with labels_csv.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if r.fieldnames != ["file", "id"]:
            raise SystemExit("labels.csv must have header: file,id")
        for i, row in enumerate(r, start=2):
            file_ = (row.get("file") or "").strip()
            id_ = (row.get("id") or "").strip()
            if not file_:
                continue
            if not id_:
                raise SystemExit(f"labels.csv line {i}: missing id for file={file_}")
            try:
                kid = int(id_)
            except ValueError:
                raise SystemExit(f"labels.csv line {i}: invalid id={id_}")
            if kid <= 0:
                raise SystemExit(f"labels.csv line {i}: id must be > 0")
            rows.append((file_, kid))
    if not rows:
        raise SystemExit("labels.csv contains no labeled rows")
    return rows


def which(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)


def find_raw_file(raw_dir: Path, name: str) -> Path:
    direct = raw_dir / name
    if direct.exists():
        return direct
    matches = list(raw_dir.rglob(name))
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise SystemExit(f"Ambiguous raw file name: {name} ({len(matches)} matches)")
    raise SystemExit(f"Raw file not found: {name}")


def convert_with_ffmpeg(src: Path, dst_wav: Path, fmt: ExpectedFormat):
    if not which("ffmpeg"):
        raise SystemExit(
            "Need ffmpeg to convert non-conforming audio. Install ffmpeg or provide WAV 16k/mono/16bit PCM."
        )
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-ac",
        str(fmt.channels),
        "-ar",
        str(fmt.sample_rate),
        "-sample_fmt",
        "s16",
        str(dst_wav),
    ]
    subprocess.check_call(cmd)


def convert_wav_with_audioop(src_wav: Path, dst_wav: Path, fmt: ExpectedFormat):
    with wave.open(str(src_wav), "rb") as wf:
        src_channels = wf.getnchannels()
        src_rate = wf.getframerate()
        src_width = wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())

    if src_channels != 1:
        frames = audioop.tomono(frames, src_width, 1.0, 1.0)
        src_channels = 1

    if src_width != 2:
        frames = audioop.lin2lin(frames, src_width, 2)
        src_width = 2

    if src_rate != fmt.sample_rate:
        frames, _ = audioop.ratecv(frames, src_width, src_channels, src_rate, fmt.sample_rate, None)
        src_rate = fmt.sample_rate

    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dst_wav), "wb") as out:
        out.setnchannels(fmt.channels)
        out.setsampwidth(2)
        out.setframerate(fmt.sample_rate)
        out.writeframes(frames)


def prepare_one(src: Path, dst_wav: Path, fmt: ExpectedFormat):
    if src.suffix.lower() == ".wav":
        info = read_wav_info(src)
        if (
            info.sample_rate == fmt.sample_rate
            and info.channels == fmt.channels
            and info.bits_per_sample == fmt.bits
        ):
            dst_wav.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst_wav)
            return "copied"
        convert_wav_with_audioop(src, dst_wav, fmt)
        return "converted_wav"

    convert_with_ffmpeg(src, dst_wav, fmt)
    return "converted"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--expected-sr", type=int, default=16000)
    ap.add_argument("--expected-ch", type=int, default=1)
    ap.add_argument("--expected-bits", type=int, default=16)
    args = ap.parse_args()

    raw_dir = Path(args.raw)
    labels_csv = Path(args.labels)
    out_dir = Path(args.out)

    fmt = ExpectedFormat(args.expected_sr, args.expected_ch, args.expected_bits)
    ensure_dir(out_dir)

    labels = load_labels(labels_csv)

    stats: Dict[int, int] = {}
    actions: Dict[str, int] = {"copied": 0, "converted": 0}

    for file_name, kid in labels:
        src = find_raw_file(raw_dir, file_name)
        kw_dir = out_dir / f"id_{kid:02d}"
        dst = kw_dir / (src.stem + ".wav")
        action = prepare_one(src, dst, fmt)
        if action not in actions:
            actions[action] = 0
        actions[action] += 1
        stats[kid] = stats.get(kid, 0) + 1

    print("Done")
    print("Actions:", actions)
    print("Per-id counts:")
    for kid in sorted(stats.keys()):
        print(f"  id={kid}: {stats[kid]}")


if __name__ == "__main__":
    main()
