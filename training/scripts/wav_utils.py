import contextlib
import wave
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WavInfo:
    sample_rate: int
    channels: int
    sampwidth_bytes: int
    frames: int

    @property
    def bits_per_sample(self) -> int:
        return self.sampwidth_bytes * 8

    @property
    def duration_s(self) -> float:
        if self.sample_rate <= 0:
            return 0.0
        return self.frames / float(self.sample_rate)


def read_wav_info(path: Path) -> WavInfo:
    with contextlib.closing(wave.open(str(path), "rb")) as wf:
        return WavInfo(
            sample_rate=wf.getframerate(),
            channels=wf.getnchannels(),
            sampwidth_bytes=wf.getsampwidth(),
            frames=wf.getnframes(),
        )

