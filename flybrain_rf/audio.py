"""Fixed-LO complex-IQ capture exported as WSJT-X-compatible mono WAV."""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import time
import wave

import numpy as np

from .sources import PlutoIQSource


def capture_pluto_wav(uri: str, centre_hz: float, sample_rate: int,
                      bandwidth: int, gain_db: float | None, output: str | Path,
                      seconds: float = 16.0, align_15s: bool = True,
                      block_size: int = 262144) -> Path:
    """Capture at a fixed LO and write 48 kHz, mono, signed 16-bit audio.

    Positive complex-baseband frequencies become ordinary audio frequencies;
    the loop's target IF therefore remains audible to WSJT-X. This function is
    deliberately separate from the neural loop so retuning cannot introduce
    phase discontinuities into the saved FT8 interval.
    """
    try:
        from scipy.signal import resample_poly
    except ImportError as exc:
        raise RuntimeError("install the audio extra: pip install -e .[audio]") from exc

    if align_15s:
        now = time.time()
        delay = (15.0 - (now % 15.0)) % 15.0
        if delay < 0.05:
            delay += 15.0
        time.sleep(delay)

    source = PlutoIQSource(uri, sample_rate, block_size, bandwidth, gain_db)
    wanted = int(np.ceil(seconds * sample_rate))
    blocks: list[np.ndarray] = []
    have = 0
    try:
        while have < wanted:
            block = source.read(centre_hz)
            blocks.append(block)
            have += len(block)
    finally:
        source.close()

    iq = np.concatenate(blocks)[:wanted]
    ratio = Fraction(48_000, int(sample_rate)).limit_denominator(4096)
    audio = resample_poly(np.real(iq).astype(np.float32), ratio.numerator, ratio.denominator)
    audio -= np.mean(audio)
    scale = float(np.percentile(np.abs(audio), 99.9))
    if scale > 0:
        audio = np.clip(audio / (scale * 1.05), -1.0, 1.0)
    pcm = np.round(audio * 32767.0).astype("<i2")

    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(48_000)
        handle.writeframes(pcm.tobytes())
    return path
