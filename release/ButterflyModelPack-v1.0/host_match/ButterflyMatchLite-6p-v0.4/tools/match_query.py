import argparse
import audioop
import math
import sys
import wave
from pathlib import Path
from typing import Dict, List, Tuple


def read_wav_as_pcm16_mono(path: Path, target_sr: int = 16000) -> Tuple[int, List[float]]:
    with wave.open(str(path), "rb") as wf:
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

    if src_rate != target_sr:
        frames, _ = audioop.ratecv(frames, src_width, src_channels, src_rate, target_sr, None)
        src_rate = target_sr

    samples: List[float] = []
    for i in range(0, len(frames), 2):
        v = int.from_bytes(frames[i : i + 2], byteorder="little", signed=True)
        samples.append(v / 32768.0)
    return src_rate, samples


def normalize_peak(x: List[float]) -> List[float]:
    if not x:
        return x
    peak = max(abs(v) for v in x)
    if peak < 1e-6:
        return x
    s = 1.0 / peak
    return [v * s for v in x]


def trim_silence(x: List[float], threshold: float = 0.02, pad_ms: int = 60, sr: int = 16000) -> List[float]:
    if not x:
        return x
    n = len(x)
    thr = threshold
    left = 0
    while left < n and abs(x[left]) < thr:
        left += 1
    right = n - 1
    while right >= 0 and abs(x[right]) < thr:
        right -= 1
    if right <= left:
        return x
    pad = int(sr * pad_ms / 1000)
    left = max(0, left - pad)
    right = min(n - 1, right + pad)
    return x[left : right + 1]


def load_voice_text_map(csv_path: Path) -> Dict[int, str]:
    if not csv_path.exists():
        return {}
    out: Dict[int, str] = {}
    for line in csv_path.read_text(encoding="utf-8").splitlines():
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
        out[kid] = parts[2]
    return out


def pre_emphasis(x: List[float], coef: float = 0.97) -> List[float]:
    if not x:
        return []
    y = [x[0]]
    for i in range(1, len(x)):
        y.append(x[i] - coef * x[i - 1])
    return y


def hann(n: int) -> List[float]:
    if n <= 1:
        return [1.0] * n
    return [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (n - 1)) for i in range(n)]


def fft_pow2_real(x: List[float]) -> List[complex]:
    n = len(x)
    a = [complex(v, 0.0) for v in x]
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]

    length = 2
    while length <= n:
        ang = -2.0 * math.pi / length
        wlen = complex(math.cos(ang), math.sin(ang))
        for i in range(0, n, length):
            w = complex(1.0, 0.0)
            half = length // 2
            for j in range(half):
                u = a[i + j]
                v = a[i + j + half] * w
                a[i + j] = u + v
                a[i + j + half] = u - v
                w *= wlen
        length <<= 1
    return a


def frame_features(sr: int, x: List[float]) -> List[List[float]]:
    x = pre_emphasis(x)
    win_ms = 25
    hop_ms = 10
    win = int(sr * win_ms / 1000)
    hop = int(sr * hop_ms / 1000)
    nfft = 512
    if win > nfft:
        nfft = 1024

    w = hann(win)
    feats: List[List[float]] = []

    def zcr(frame: List[float]) -> float:
        if not frame:
            return 0.0
        c = 0
        last = frame[0]
        for v in frame[1:]:
            if (v >= 0) != (last >= 0):
                c += 1
            last = v
        return c / float(len(frame))

    def log_energy(frame: List[float]) -> float:
        e = 1e-9
        for v in frame:
            e += v * v
        return math.log(e)

    band_edges_hz = [
        (200, 500),
        (500, 1000),
        (1000, 1500),
        (1500, 2000),
        (2000, 3000),
        (3000, 4000),
        (4000, 6000),
        (6000, 7800),
    ]

    def band_energies(mag2: List[float]) -> List[float]:
        out = []
        for lo, hi in band_edges_hz:
            lo_bin = int(lo * nfft / sr)
            hi_bin = int(hi * nfft / sr)
            lo_bin = max(0, min(lo_bin, len(mag2) - 1))
            hi_bin = max(lo_bin + 1, min(hi_bin, len(mag2)))
            s = 1e-9
            for k in range(lo_bin, hi_bin):
                s += mag2[k]
            out.append(math.log(s))
        return out

    if len(x) < win:
        x = x + [0.0] * (win - len(x))

    for start in range(0, max(1, len(x) - win + 1), hop):
        frame = x[start : start + win]
        framed = [frame[i] * w[i] for i in range(win)]
        if win < nfft:
            framed.extend([0.0] * (nfft - win))

        spec = fft_pow2_real(framed)
        half = nfft // 2
        mag2 = [(spec[k].real * spec[k].real + spec[k].imag * spec[k].imag) for k in range(half)]

        f = [log_energy(frame), zcr(frame)]
        f.extend(band_energies(mag2))
        feats.append(f)

    return feats


def normalize_seq(seq: List[List[float]]) -> List[List[float]]:
    if not seq:
        return seq
    dim = len(seq[0])
    mean = [0.0] * dim
    for v in seq:
        for d in range(dim):
            mean[d] += v[d]
    mean = [m / len(seq) for m in mean]

    var = [1e-9] * dim
    for v in seq:
        for d in range(dim):
            dv = v[d] - mean[d]
            var[d] += dv * dv
    std = [math.sqrt(v / len(seq)) for v in var]

    out = []
    for v in seq:
        out.append([(v[d] - mean[d]) / std[d] for d in range(dim)])
    return out


def dtw_distance(a: List[List[float]], b: List[List[float]], band: int = 30) -> float:
    if not a or not b:
        return float("inf")
    na = len(a)
    nb = len(b)
    dim = len(a[0])

    band = max(band, abs(na - nb) + 5)

    def dist(i: int, j: int) -> float:
        s = 0.0
        va = a[i]
        vb = b[j]
        for d in range(dim):
            dv = va[d] - vb[d]
            s += dv * dv
        return s

    inf = float("inf")
    prev = [inf] * (nb + 1)
    cur = [inf] * (nb + 1)
    prev[0] = 0.0

    for i in range(1, na + 1):
        cur[0] = inf
        j_start = max(1, i - band)
        j_end = min(nb, i + band)
        for j in range(j_start, j_end + 1):
            cost = dist(i - 1, j - 1)
            cur[j] = cost + min(cur[j - 1], prev[j], prev[j - 1])
        prev, cur = cur, prev

    return prev[nb] / float(na + nb)


def load_templates(dataset_root: Path) -> Dict[int, List[Path]]:
    templates: Dict[int, List[Path]] = {}
    for d in sorted([p for p in dataset_root.iterdir() if p.is_dir()]):
        if not d.name.startswith("id_"):
            continue
        try:
            kid = int(d.name.split("_")[1])
        except Exception:
            continue
        wavs = sorted(d.glob("*.wav"))
        if wavs:
            templates[kid] = wavs
    return templates


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, help="prepared wav dataset root, e.g. training/out_wav")
    ap.add_argument("--query", required=True, help="query wav path (PCM16 mono)")
    ap.add_argument("--topk", type=int, default=3)
    ap.add_argument("--target-sr", type=int, default=16000)
    ap.add_argument("--voice-map", default=str(Path("spiffs") / "voice_map.csv"))
    args = ap.parse_args()

    ds = Path(args.dataset)
    query = Path(args.query)
    templates = load_templates(ds)
    if not templates:
        raise SystemExit(f"No templates found under: {ds}")

    voice_text = load_voice_text_map(Path(args.voice_map))

    q_sr, q_pcm = read_wav_as_pcm16_mono(query, target_sr=args.target_sr)
    q_pcm = normalize_peak(q_pcm)
    q_pcm = trim_silence(q_pcm, sr=q_sr)
    q_feat = normalize_seq(frame_features(q_sr, q_pcm))

    scores: List[Tuple[int, float]] = []
    for kid, wavs in templates.items():
        best = float("inf")
        for w in wavs:
            sr, pcm = read_wav_as_pcm16_mono(w, target_sr=args.target_sr)
            pcm = normalize_peak(pcm)
            pcm = trim_silence(pcm, sr=sr)
            feat = normalize_seq(frame_features(sr, pcm))
            d = dtw_distance(q_feat, feat)
            if d < best:
                best = d
        scores.append((kid, best))

    scores.sort(key=lambda x: x[1])
    topk = max(1, min(args.topk, len(scores)))
    print(f"query={query}")
    for i in range(topk):
        kid, d = scores[i]
        text = voice_text.get(kid, "")
        if text:
            print(f"rank{i+1}: id={kid} text={text} score={d:.6f}")
        else:
            print(f"rank{i+1}: id={kid} score={d:.6f}")


if __name__ == "__main__":
    main()

