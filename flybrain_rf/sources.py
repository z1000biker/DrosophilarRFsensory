"""IQ sources: deterministic synthetic RF, saved complex IQ and PlutoSDR."""

from __future__ import annotations

from pathlib import Path

import numpy as np


class SyntheticToneSource:
    def __init__(self, target_hz: float, sample_rate: float, block_size: int,
                 snr_db: float = 18.0, drift_hz_per_step: float = 0.0, seed: int = 1):
        self.target_hz = float(target_hz)
        self.sample_rate = float(sample_rate)
        self.block_size = int(block_size)
        self.snr_db = float(snr_db)
        self.drift_hz_per_step = float(drift_hz_per_step)
        self.rng = np.random.default_rng(seed)
        self.step_n = 0
        self._last_truth_hz = self.target_hz

    @property
    def truth_hz(self) -> float:
        return self._last_truth_hz

    def read(self, centre_hz: float) -> np.ndarray:
        target = self.target_hz + self.step_n * self.drift_hz_per_step
        self._last_truth_hz = target
        offset = target - float(centre_hz)
        t = np.arange(self.block_size, dtype=np.float64) / self.sample_rate
        signal = np.exp(2j * np.pi * offset * t)
        noise_sigma = 10.0 ** (-self.snr_db / 20.0) / np.sqrt(2.0)
        noise = noise_sigma * (
            self.rng.standard_normal(self.block_size)
            + 1j * self.rng.standard_normal(self.block_size)
        )
        self.step_n += 1
        return (signal + noise).astype(np.complex64)

    def close(self) -> None:
        pass


class NpyIQSource:
    """Replay a complex NumPy recording and emulate tuning by digital mixing."""

    def __init__(self, path: str | Path, recording_centre_hz: float,
                 sample_rate: float, block_size: int):
        raw = np.load(Path(path), mmap_mode="r")
        if not np.iscomplexobj(raw):
            raise ValueError("the .npy recording must contain complex IQ samples")
        self.raw = raw.reshape(-1)
        self.recording_centre_hz = float(recording_centre_hz)
        self.sample_rate = float(sample_rate)
        self.block_size = int(block_size)
        self.pos = 0

    def read(self, centre_hz: float) -> np.ndarray:
        end = self.pos + self.block_size
        if end <= self.raw.size:
            x = np.asarray(self.raw[self.pos:end], dtype=np.complex64)
            self.pos = end
        else:
            idx = np.arange(self.pos, end) % self.raw.size
            x = np.asarray(self.raw[idx], dtype=np.complex64)
            self.pos = int(end % self.raw.size)
        delta = float(centre_hz) - self.recording_centre_hz
        n = np.arange(self.block_size, dtype=np.float64)
        return (x * np.exp(-2j * np.pi * delta * n / self.sample_rate)).astype(np.complex64)

    def close(self) -> None:
        pass


class PlutoIQSource:
    """Receive one complex block after setting the Pluto's RX LO."""

    def __init__(self, uri: str, sample_rate: int, block_size: int,
                 bandwidth: int | None = None, gain_db: float | None = 20.0):
        try:
            import adi
        except ImportError as exc:
            raise RuntimeError("install the Pluto extra: pip install -e .[pluto]") from exc
        self.radio = adi.Pluto(uri=uri)
        self.radio.sample_rate = int(sample_rate)
        self.radio.rx_rf_bandwidth = int(bandwidth or sample_rate)
        self.radio.rx_buffer_size = int(block_size)
        self._last_centre_hz: int | None = None
        if gain_db is None:
            self.radio.gain_control_mode_chan0 = "slow_attack"
        else:
            self.radio.gain_control_mode_chan0 = "manual"
            self.radio.rx_hardwaregain_chan0 = float(gain_db)
    def read(self, centre_hz: float) -> np.ndarray:
        requested = int(round(centre_hz))
        if requested != self._last_centre_hz:
            self.radio.rx_lo = requested
            self.radio.rx()  # discard the transient buffer after an LO change
            self._last_centre_hz = requested
        return np.asarray(self.radio.rx(), dtype=np.complex64)

    def close(self) -> None:
        try:
            self.radio.rx_destroy_buffer()
        except Exception:
            pass


class RecordingIQSource:
    """Decorate any source and save exactly the IQ blocks seen by the loop."""

    def __init__(self, source, output_path: str | Path):
        self.source = source
        self.output_path = Path(output_path)
        self.blocks: list[np.ndarray] = []

    @property
    def truth_hz(self):
        return getattr(self.source, "truth_hz", None)

    def read(self, centre_hz: float) -> np.ndarray:
        block = np.asarray(self.source.read(centre_hz), dtype=np.complex64)
        self.blocks.append(block.copy())
        return block

    def close(self) -> None:
        try:
            if self.blocks:
                self.output_path.parent.mkdir(parents=True, exist_ok=True)
                np.save(self.output_path, np.concatenate(self.blocks))
        finally:
            self.source.close()
