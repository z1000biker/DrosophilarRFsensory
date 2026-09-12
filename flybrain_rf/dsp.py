"""Small, deterministic DSP stages used by every controller."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class SpectrumSnapshot:
    offsets_hz: np.ndarray
    power_db: np.ndarray
    normalized: np.ndarray
    peak_offset_hz: float
    noise_floor_db: float
    peak_db: float
    snr_db: float


def analyse_iq(iq: np.ndarray, sample_rate: float, nfft: int = 4096) -> SpectrumSnapshot:
    """Return an FFT spectrum and robust display normalization.

    DC is removed before windowing because an SDR's centre spur must not become
    the target by accident. `snr_db` is a peak-to-median spectral contrast; it
    is an experiment metric, not a calibrated RF SNR measurement.
    """
    x = np.asarray(iq, dtype=np.complex64).reshape(-1)
    if x.size < 16:
        raise ValueError("at least 16 IQ samples are required")
    n = min(int(nfft), x.size)
    if n < 16:
        raise ValueError("nfft must be at least 16")
    x = x[:n] - np.mean(x[:n])
    window = np.hanning(n).astype(np.float32)
    spec = np.fft.fftshift(np.fft.fft(x * window, n=n))
    power = np.maximum(np.abs(spec) ** 2, np.finfo(np.float32).tiny)
    power_db = (10.0 * np.log10(power)).astype(np.float32)
    offsets = np.fft.fftshift(np.fft.fftfreq(n, d=1.0 / sample_rate))

    # Ignore a few bins around DC when selecting the peak. Mean subtraction
    # suppresses DC, while this guard handles residual Pluto centre energy.
    centre = n // 2
    # Exclude only the exact centre neighbourhood. Acquisition deliberately
    # uses a non-zero IF (default +1.5 kHz), so a valid locked carrier remains
    # selectable instead of disappearing into this guard.
    guard = max(1, n // 4096)
    selectable = power_db.copy()
    selectable[max(0, centre - guard): min(n, centre + guard + 1)] = -np.inf
    peak_i = int(np.argmax(selectable))
    finite_peak = float(power_db[peak_i])
    floor = float(np.median(power_db))

    lo, hi = np.percentile(power_db, [20.0, 99.7])
    if hi <= lo + 1e-9:
        normalized = np.zeros_like(power_db, dtype=np.float32)
    else:
        normalized = np.clip((power_db - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)

    return SpectrumSnapshot(
        offsets_hz=offsets.astype(np.float64),
        power_db=power_db,
        normalized=normalized,
        peak_offset_hz=float(offsets[peak_i]),
        noise_floor_db=floor,
        peak_db=finite_peak,
        snr_db=finite_peak - floor,
    )


class RetinaRenderer:
    """Turn consecutive 1-D spectra into the 2-D image seen by FlyEye.

    Frequency runs left-to-right. Time runs top-to-bottom. The newest spectrum
    is the bottom row. Width 892 deliberately matches the number of optic-lobe
    hex columns reported by flycoinrh; FlyEye still performs the anatomical
    hex-column sampling, so this is not a one-bin-to-one-neuron shortcut.
    """

    def __init__(self, width: int = 892, height: int = 256, persistence: float = 0.985):
        if width < 32 or height < 16:
            raise ValueError("retinal frame is too small")
        self.width = int(width)
        self.height = int(height)
        self.persistence = float(persistence)
        self._rows: deque[np.ndarray] = deque(maxlen=self.height)

    def push(self, spectrum: np.ndarray) -> np.ndarray:
        src = np.asarray(spectrum, dtype=np.float32).reshape(-1)
        old_x = np.linspace(0.0, 1.0, src.size)
        new_x = np.linspace(0.0, 1.0, self.width)
        row = np.interp(new_x, old_x, np.clip(src, 0.0, 1.0)).astype(np.float32)
        self._rows.append(row)

        frame = np.zeros((self.height, self.width), dtype=np.float32)
        rows = list(self._rows)
        start = self.height - len(rows)
        for i, saved in enumerate(rows):
            age = len(rows) - 1 - i
            frame[start + i] = saved * (self.persistence ** age)

        # Give the current spectrum a short visible tail from the first frame;
        # otherwise most of the anatomical eye sees black during warm-up.
        newest = rows[-1]
        tail = min(20, self.height)
        for j in range(tail):
            frame[-1 - j] = np.maximum(frame[-1 - j], newest * (0.94 ** j))
        return frame
