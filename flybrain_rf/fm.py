"""Broadcast-FM panorama scanning and the virtual dial traversed by the fly."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import csv

import numpy as np

from .controllers import Observation
from .dsp import RetinaRenderer, SpectrumSnapshot


@dataclass(frozen=True)
class FMPanorama:
    frequencies_hz: np.ndarray
    contrast_db: np.ndarray
    normalized: np.ndarray
    station_indices: np.ndarray
    occupied_bandwidth_hz: np.ndarray
    rf_volume: np.ndarray
    analysis_power_linear: np.ndarray | None = None
    stereo_pilot_snr_db: np.ndarray | None = None
    rds_subcarrier_snr_db: np.ndarray | None = None

    STEREO_DETECTION_DB = 8.0
    RDS_DETECTION_DB = 3.0

    @property
    def strongest_hz(self) -> float:
        return self.target_hz("snr")

    @property
    def has_service_measurements(self) -> bool:
        stereo, rds = self._service_arrays()
        return bool(np.any(np.isfinite(stereo)) or np.any(np.isfinite(rds)))

    def _service_arrays(self) -> tuple[np.ndarray, np.ndarray]:
        count = len(self.station_indices)

        def values(array: np.ndarray | None) -> np.ndarray:
            if array is None:
                return np.full(count, np.nan, dtype=np.float64)
            result = np.asarray(array, dtype=np.float64)
            if result.shape != (count,):
                raise ValueError("FM service arrays must match the station-candidate count")
            return result

        return values(self.stereo_pilot_snr_db), values(self.rds_subcarrier_snr_db)

    def service_components(self) -> tuple[np.ndarray, np.ndarray]:
        """Return bounded stereo and RDS salience for every candidate."""
        stereo_db, rds_db = self._service_arrays()
        stereo = np.where(
            stereo_db >= self.STEREO_DETECTION_DB,
            0.5 + 0.5 * np.clip((stereo_db - self.STEREO_DETECTION_DB) / 12.0, 0.0, 1.0),
            0.0,
        )
        rds = np.where(
            rds_db >= self.RDS_DETECTION_DB,
            0.5 + 0.5 * np.clip((rds_db - self.RDS_DETECTION_DB) / 9.0, 0.0, 1.0),
            0.0,
        )
        return stereo.astype(np.float64), rds.astype(np.float64)

    def service_score(self) -> np.ndarray:
        """Rank service signatures without letting them override RF shape.

        A candidate first receives one point for each detected service. Small
        fractional terms break ties between stations with the same number of
        services. This score is consulted only inside the primary metric's tie
        window.
        """
        stereo, rds = self.service_components()
        return (
            (stereo > 0).astype(np.float64)
            + (rds > 0).astype(np.float64)
            + 0.01 * (stereo + rds)
        )

    def target_selection(self, objective: str = "volume") -> dict[str, float | int | bool | str]:
        """Select a station with service-aware, deterministic tie-breaking."""
        if not len(self.station_indices):
            index = int(np.argmax(self.contrast_db))
            return {
                "frequency_hz": float(self.frequencies_hz[index]),
                "candidate_index": -1,
                "primary_tie_count": 1,
                "rf_signature_tie_count": 1,
                "service_tie_break_used": False,
                "final_tie_break": "spectrum maximum",
            }

        contrast = self.contrast_db[self.station_indices].astype(np.float64)
        qualified = contrast >= 8.0
        if not np.any(qualified):
            qualified = np.ones(len(self.station_indices), dtype=bool)

        if objective == "bandwidth":
            metric = self.occupied_bandwidth_hz.astype(np.float64)
            allowed = qualified
            relative_tolerance = 0.03
            absolute_tolerance = 0.0
        elif objective == "volume":
            metric = self.rf_volume.astype(np.float64)
            allowed = qualified
            relative_tolerance = 0.03
            absolute_tolerance = 0.0
        elif objective == "snr":
            metric = contrast
            allowed = np.ones(len(self.station_indices), dtype=bool)
            relative_tolerance = 0.0
            absolute_tolerance = 0.25
        else:
            raise ValueError(f"unknown FM objective: {objective}")

        best = float(np.max(metric[allowed]))
        tolerance = max(absolute_tolerance, abs(best) * relative_tolerance)
        tied = np.flatnonzero(allowed & (metric >= best - tolerance))
        primary_tie_count = int(len(tied))

        # A shape tie is not an RF-perception tie if peak contrast still
        # separates the candidates. Require practical equality in both before
        # consulting the artificial Johnston's-organ service channels.
        if len(tied) > 1 and objective != "snr":
            best_contrast = float(np.max(contrast[tied]))
            tied = tied[contrast[tied] >= best_contrast - 0.25]
        rf_signature_tie_count = int(len(tied))

        service_used = False
        service = self.service_score()
        if len(tied) > 1 and np.max(service[tied]) > 0.0:
            best_service = float(np.max(service[tied]))
            tied = tied[np.isclose(service[tied], best_service, rtol=0.0, atol=1e-12)]
            service_used = True

        # If service signatures are also equal, prefer higher RF contrast. A
        # final lowest-frequency rule makes the outcome deterministic even for
        # mathematically identical synthetic candidates.
        if len(tied) > 1:
            best_contrast = float(np.max(contrast[tied]))
            tied = tied[np.isclose(contrast[tied], best_contrast, rtol=0.0, atol=1e-9)]
        local = int(np.min(tied))
        return {
            "frequency_hz": float(self.frequencies_hz[self.station_indices[local]]),
            "candidate_index": local,
            "primary_tie_count": primary_tie_count,
            "rf_signature_tie_count": rf_signature_tie_count,
            "service_tie_break_used": service_used,
            "final_tie_break": "lowest frequency" if len(tied) > 1 else "none",
        }

    def target_hz(self, objective: str = "volume") -> float:
        return float(self.target_selection(objective)["frequency_hz"])

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            target,
            frequencies_hz=self.frequencies_hz,
            contrast_db=self.contrast_db,
            normalized=self.normalized,
            station_indices=self.station_indices,
            occupied_bandwidth_hz=self.occupied_bandwidth_hz,
            rf_volume=self.rf_volume,
            analysis_power_linear=(
                self.analysis_power_linear
                if self.analysis_power_linear is not None
                else 10.0 ** (self.contrast_db / 10.0)
            ),
            stereo_pilot_snr_db=self._service_arrays()[0],
            rds_subcarrier_snr_db=self._service_arrays()[1],
            metric_version=np.asarray(3, dtype=np.int16),
        )

    @classmethod
    def load(cls, path: str | Path) -> "FMPanorama":
        z = np.load(path, allow_pickle=False)
        indices = z["station_indices"]
        power = (
            z["analysis_power_linear"]
            if "analysis_power_linear" in z
            else 10.0 ** (z["contrast_db"].astype(np.float64) / 10.0)
        )
        metric_version = int(z["metric_version"]) if "metric_version" in z else 1
        if metric_version < 2:
            # Old scans used a permissive 4 dB detector. Re-detect from the
            # stored panorama so weak noise shoulders are not carried into a
            # new experiment as stations.
            step = float(np.median(np.diff(z["frequencies_hz"])))
            indices = find_station_peaks(z["contrast_db"], step, minimum_db=6.0)
        if metric_version >= 2 and "occupied_bandwidth_hz" in z and "rf_volume" in z:
            bandwidth, volume = z["occupied_bandwidth_hz"], z["rf_volume"]
        else:
            step = float(np.median(np.diff(z["frequencies_hz"])))
            bandwidth, volume = station_features(
                z["contrast_db"], indices, step, power_linear=power,
            )
        return cls(
            z["frequencies_hz"], z["contrast_db"], z["normalized"],
            indices, bandwidth, volume, power,
            z["stereo_pilot_snr_db"] if "stereo_pilot_snr_db" in z else None,
            z["rds_subcarrier_snr_db"] if "rds_subcarrier_snr_db" in z else None,
        )


def _segment_psd(iq: np.ndarray, sample_rate: float, nfft: int = 16384) -> tuple[np.ndarray, np.ndarray]:
    x = np.asarray(iq, dtype=np.complex64).reshape(-1)
    frames = len(x) // nfft
    if frames < 1:
        raise ValueError("not enough IQ samples for one FM scan segment")
    x = x[:frames * nfft].reshape(frames, nfft)
    x = x - x.mean(axis=1, keepdims=True)
    window = np.hanning(nfft).astype(np.float32)
    spectra = np.fft.fftshift(np.fft.fft(x * window, axis=1), axes=1)
    power = np.mean(np.abs(spectra) ** 2, axis=0)
    power_db = 10 * np.log10(np.maximum(power, np.finfo(np.float32).tiny))
    offsets = np.fft.fftshift(np.fft.fftfreq(nfft, 1.0 / sample_rate))
    centre = nfft // 2
    power_db[centre - 1:centre + 2] = np.nan
    good = np.isfinite(power_db)
    power_db = np.interp(np.arange(nfft), np.flatnonzero(good), power_db[good])
    return offsets, power_db.astype(np.float32)


def build_panorama(segments: list[tuple[float, np.ndarray]], sample_rate: float,
                   start_hz: float = 87_500_000, stop_hz: float = 108_000_000,
                   grid_hz: float = 12_500, edge_fraction: float = 0.12,
                   min_station_contrast_db: float = 4.0) -> FMPanorama:
    grid = np.arange(start_hz, stop_hz + grid_hz / 2, grid_hz, dtype=np.float64)
    total = np.zeros(len(grid), dtype=np.float64)
    weight = np.zeros(len(grid), dtype=np.float64)
    usable_half = sample_rate * (0.5 - edge_fraction)

    for centre_hz, iq in segments:
        offsets, power_db = _segment_psd(iq, sample_rate)
        floor = float(np.median(power_db))
        # Work in linear power. Averaging decibels would bias overlapping scan
        # segments and would make the later integral physically meaningless.
        power_ratio = 10.0 ** ((power_db.astype(np.float64) - floor) / 10.0)
        absolute = centre_hz + offsets
        inside = (grid >= centre_hz - usable_half) & (grid <= centre_hz + usable_half)
        if not inside.any():
            continue
        values = np.interp(grid[inside], absolute, power_ratio)
        distance = np.abs(grid[inside] - centre_hz) / usable_half
        local_weight = np.clip(1.0 - distance**2, 0.05, 1.0)
        total[inside] += values * local_weight
        weight[inside] += local_weight

    if np.any(weight == 0):
        raise RuntimeError("FM scan did not cover the requested band")
    power_linear = total / weight
    smooth_n = max(3, int(round(120_000 / grid_hz)))
    kernel = np.ones(smooth_n, dtype=np.float64) / smooth_n
    smooth_power = np.convolve(power_linear, kernel, mode="same")
    baseline = max(float(np.percentile(smooth_power, 20)), np.finfo(float).tiny)
    smooth = 10.0 * np.log10(np.maximum(smooth_power / baseline, np.finfo(float).tiny))

    lo, hi = np.percentile(smooth, [10, 99.5])
    normalized = np.clip((smooth - lo) / max(1e-9, hi - lo), 0, 1).astype(np.float32)
    stations = find_station_peaks(smooth, grid_hz, max(6.0, min_station_contrast_db))
    bandwidth, volume = station_features(
        smooth, stations, grid_hz, power_linear=power_linear,
    )
    return FMPanorama(
        grid, smooth.astype(np.float32), normalized, stations, bandwidth, volume,
        power_linear.astype(np.float32),
    )


def find_station_peaks(contrast_db: np.ndarray, grid_hz: float,
                       minimum_db: float = 4.0, separation_hz: float = 150_000) -> np.ndarray:
    y = np.asarray(contrast_db)
    local = np.flatnonzero((y[1:-1] > y[:-2]) & (y[1:-1] >= y[2:])) + 1
    local = local[y[local] >= minimum_db]
    chosen: list[int] = []
    separation_bins = max(1, int(round(separation_hz / grid_hz)))
    for index in local[np.argsort(y[local])[::-1]]:
        if all(abs(int(index) - old) >= separation_bins for old in chosen):
            chosen.append(int(index))
    return np.array(sorted(chosen), dtype=np.int64)


def station_features(contrast_db: np.ndarray, stations: np.ndarray, grid_hz: float,
                     threshold_db: float = 3.0, half_window_hz: float = 125_000,
                     power_linear: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Estimate 95% occupied bandwidth and integrated excess RF power.

    Power is baseline-subtracted in linear units inside a fixed FM-channel
    window. The 95% interval resists isolated noisy bins and prevents a weak,
    broad noise plateau from winning the bandwidth objective.
    """
    curve = np.asarray(contrast_db, dtype=np.float64)
    power = (
        np.asarray(power_linear, dtype=np.float64)
        if power_linear is not None
        else 10.0 ** (curve / 10.0)
    )
    half = max(1, int(round(half_window_hz / grid_hz)))
    ring_inner = max(half + 1, int(round(175_000 / grid_hz)))
    ring_outer = max(ring_inner + 1, int(round(350_000 / grid_hz)))
    bandwidths, volumes = [], []
    for peak in stations:
        lo, hi = max(0, int(peak) - half), min(len(curve), int(peak) + half + 1)
        left_ring = power[max(0, int(peak) - ring_outer):max(0, int(peak) - ring_inner)]
        right_ring = power[min(len(power), int(peak) + ring_inner + 1):min(len(power), int(peak) + ring_outer + 1)]
        ring = np.concatenate((left_ring, right_ring))
        floor = float(np.percentile(ring, 20)) if len(ring) else float(np.percentile(power, 20))
        local = power[lo:hi]
        excess = np.maximum(local - floor, 0.0)
        # Ignore excess that does not clear the requested dB margin over the
        # local floor. It contributes neither width nor volume.
        excess[local < floor * (10.0 ** (threshold_db / 10.0))] = 0.0
        total_excess = float(excess.sum())
        if total_excess <= 0.0:
            bandwidths.append(0.0)
            volumes.append(0.0)
            continue
        cumulative = np.cumsum(excess) / total_excess
        left = int(np.searchsorted(cumulative, 0.025, side="left"))
        right = int(np.searchsorted(cumulative, 0.975, side="left"))
        bandwidths.append((right - left + 1) * grid_hz)
        volumes.append(total_excess * grid_hz)
    return np.asarray(bandwidths, dtype=np.float64), np.asarray(volumes, dtype=np.float64)


def detect_fm_services(iq: np.ndarray, sample_rate: float) -> tuple[float, float]:
    """Measure the 19 kHz stereo pilot and 57 kHz RDS subcarrier.

    The input must contain one isolated broadcast-FM channel, sampled quickly
    enough to retain the 57 kHz RDS band. The result is a pair of local
    spectral contrasts in dB. RDS contrast indicates that the data subcarrier
    is present; it does not claim that RadioText has been decoded.
    """
    samples = np.asarray(iq, dtype=np.complex64).reshape(-1)
    if sample_rate < 140_000:
        raise ValueError("FM service detection requires a sample rate of at least 140 kHz")
    if len(samples) < 16_384:
        raise ValueError("FM service detection requires at least 16,384 IQ samples")

    # The phase discriminator recovers the composite FM baseband. At the
    # 240 kS/s probe rate, the ±75 kHz broadcast deviation remains below the
    # phase-wrapping limit.
    composite = np.angle(samples[1:] * np.conj(samples[:-1])).astype(np.float64)
    nfft = 32_768
    frames = len(composite) // nfft
    composite = composite[:frames * nfft].reshape(frames, nfft)
    composite -= composite.mean(axis=1, keepdims=True)
    window = np.hanning(nfft)
    scale = max(float(np.sum(window**2)), np.finfo(float).tiny)
    spectra = np.fft.rfft(composite * window, axis=1)
    power = np.mean(np.abs(spectra) ** 2 / scale, axis=0)
    frequencies = np.fft.rfftfreq(nfft, 1.0 / float(sample_rate))
    tiny = np.finfo(float).tiny

    def band(lo: float, hi: float) -> np.ndarray:
        values = power[(frequencies >= lo) & (frequencies <= hi)]
        if not len(values):
            raise ValueError("sample rate is too low for an FM service-analysis band")
        return values

    # The pilot is a narrow coherent line, so compare its peak with a robust
    # high percentile of nearby bins. Programme audio is nominally below
    # 15 kHz and therefore does not overlap this test.
    pilot_signal = float(np.max(band(18_900, 19_100)))
    pilot_noise = float(np.percentile(np.concatenate((
        band(17_500, 18_500), band(19_500, 20_500),
    )), 95))
    pilot_db = 10.0 * np.log10(max(pilot_signal, tiny) / max(pilot_noise, tiny))

    # RDS is a modulated, suppressed-carrier channel rather than a single
    # spectral line. Compare mean power across its occupied region with equal
    # nearby guard regions beyond the stereo difference channel.
    rds_signal = float(np.mean(band(54_500, 59_500)))
    rds_noise = float(np.mean(np.concatenate((
        band(53_500, 54_400), band(59_600, 60_500),
    ))))
    rds_db = 10.0 * np.log10(max(rds_signal, tiny) / max(rds_noise, tiny))
    return float(pilot_db), float(rds_db)


class RTLSDRFMScanner:
    def __init__(self, sample_rate: float = 2_400_000, block_size: int = 262144,
                 gain_db: float | None = None, ppm: float = 0.0, device_index: int = 0):
        try:
            from rtlsdr import RtlSdr
        except ImportError as exc:
            raise RuntimeError("install RTL support: pip install -e .[rtl]") from exc
        self.sdr = RtlSdr(device_index)
        self.sample_rate = float(sample_rate)
        self.block_size = int(block_size)
        self.sdr.sample_rate = self.sample_rate
        correction = int(round(ppm))
        if correction:
            try:
                self.sdr.freq_correction = correction
            except Exception as exc:
                self.sdr.close()
                raise RuntimeError(
                    "the installed RTL-SDR driver rejected PPM correction; "
                    "use --ppm 0 or install a driver that supports it"
                ) from exc
        self.sdr.gain = "auto" if gain_db is None else float(gain_db)

    def _read_samples_chunked(self, total_samples: int,
                              chunk_samples: int = 262_144) -> np.ndarray:
        """Read a long capture without issuing an oversized libusb request.

        pyrtlsdr 0.2.93 is required by the RTL-SDR Blog V4 driver used by this
        project, but a multi-megabyte synchronous read may fail on Windows.
        Several known-good transfers are therefore joined in memory.
        """
        remaining = int(total_samples)
        if remaining <= 0:
            raise ValueError("sample count must be positive")
        chunk_samples = max(512, int(chunk_samples))
        parts: list[np.ndarray] = []
        while remaining:
            count = min(remaining, chunk_samples)
            parts.append(np.asarray(self.sdr.read_samples(count)))
            remaining -= count
        return parts[0] if len(parts) == 1 else np.concatenate(parts)

    def scan(self, start_hz: float = 87_500_000, stop_hz: float = 108_000_000,
             probe_services: bool = True, progress=None) -> FMPanorama:
        usable = self.sample_rate * 0.72
        centres = np.arange(start_hz + usable / 2, stop_hz, usable)
        if centres[-1] + usable / 2 < stop_hz:
            centres = np.append(centres, stop_hz - usable / 2)
        segments = []
        for number, centre in enumerate(centres, start=1):
            if progress:
                progress("panorama", number, len(centres), float(centre))
            self.sdr.center_freq = float(centre)
            self.sdr.read_samples(16384)  # tuner/AGC settling buffer
            segments.append((float(centre), self._read_samples_chunked(self.block_size)))
        panorama = build_panorama(segments, self.sample_rate, start_hz, stop_hz)
        if probe_services:
            panorama = self.probe_services(panorama, progress=progress)
        return panorama

    def probe_services(self, panorama: FMPanorama, sample_rate: float = 240_000,
                       block_size: int = 65_536, progress=None) -> FMPanorama:
        """Retune to each plausible station and inspect its FM multiplex."""
        stereo = np.full(len(panorama.station_indices), np.nan, dtype=np.float64)
        rds = np.full(len(panorama.station_indices), np.nan, dtype=np.float64)
        contrast = panorama.contrast_db[panorama.station_indices]
        candidates = np.flatnonzero(contrast >= 8.0)
        original_sample_rate = self.sample_rate
        try:
            self.sdr.sample_rate = float(sample_rate)
            for number, local in enumerate(candidates, start=1):
                frequency = float(panorama.frequencies_hz[panorama.station_indices[local]])
                if progress:
                    progress("services", number, len(candidates), frequency)
                self.sdr.center_freq = frequency
                self.sdr.read_samples(8192)  # discard tuner and AGC transient
                iq = np.asarray(self.sdr.read_samples(int(block_size)))
                stereo[local], rds[local] = detect_fm_services(iq, sample_rate)
        finally:
            # Keep the scanner in its configured panorama mode if callers use
            # it again. Closing immediately after a CLI scan still follows the
            # same safe path.
            self.sdr.sample_rate = original_sample_rate
        return replace(
            panorama,
            stereo_pilot_snr_db=stereo,
            rds_subcarrier_snr_db=rds,
        )

    def close(self) -> None:
        self.sdr.close()


def synthetic_fm_panorama(start_hz: float = 87_500_000,
                          stop_hz: float = 108_000_000) -> FMPanorama:
    frequencies = np.arange(start_hz, stop_hz + 12_500 / 2, 12_500)
    curve = np.zeros_like(frequencies, dtype=np.float64)
    stations = [
        (88_600_000, 7.0, 55_000), (91_400_000, 12.0, 70_000),
        (95_200_000, 9.0, 80_000), (99_700_000, 14.0, 120_000),
        (103_300_000, 16.0, 50_000), (107_100_000, 8.0, 60_000),
    ]
    for frequency, strength, width in stations:
        curve += strength * np.exp(-0.5 * ((frequencies - frequency) / width) ** 2)
    curve += 0.15 * np.sin(np.linspace(0, 22, len(curve)))
    normalized = np.clip(curve / curve.max(), 0, 1).astype(np.float32)
    indices = np.array([int(np.argmin(abs(frequencies - f))) for f, _, _ in stations])
    power = 10.0 ** (curve / 10.0)
    bandwidth, volume = station_features(
        curve, indices, 12_500, power_linear=power,
    )
    return FMPanorama(
        frequencies, curve.astype(np.float32), normalized, indices, bandwidth, volume,
        power.astype(np.float32),
        np.asarray([14.0, 0.0, 11.0, 16.0, 18.0, 0.0]),
        np.asarray([5.0, 0.0, 0.0, 7.0, 6.0, 0.0]),
    )


class FMDialSession:
    """Move a virtual receiver/fly position over a measured FM panorama."""

    def __init__(self, panorama: FMPanorama, controller, start_hz: float,
                 steps: int = 100, view_span_hz: float | None = None,
                 success_tolerance_hz: float = 100_000,
                 objective: str = "volume", ambiguity_db: float = 3.0,
                 stop_on_success: bool = True):
        self.panorama = panorama
        self.controller = controller
        self.position_hz = float(start_hz)
        self.steps = int(steps)
        self.view_span_hz = float(view_span_hz or 2 * (
            panorama.frequencies_hz[-1] - panorama.frequencies_hz[0]
        ))
        self.success_tolerance_hz = float(success_tolerance_hz)
        self.objective = objective
        self.ambiguity_db = float(ambiguity_db)
        self.stop_on_success = bool(stop_on_success)
        self.renderer = RetinaRenderer()
        self.rows: list[dict] = []
        self.retina: np.ndarray | None = None

    def step(self) -> dict:
        n = len(self.rows)
        offsets = np.linspace(-self.view_span_hz / 2, self.view_span_hz / 2, 4096)
        absolute = self.position_hz + offsets
        visible = np.interp(
            absolute, self.panorama.frequencies_hz, self.panorama.normalized,
            left=0.0, right=0.0,
        ).astype(np.float32)
        visible_db = np.interp(
            absolute, self.panorama.frequencies_hz, self.panorama.contrast_db,
            left=0.0, right=0.0,
        ).astype(np.float32)
        peak_i = int(np.argmax(visible_db))
        target = self.panorama.target_hz(self.objective)
        snapshot = SpectrumSnapshot(
            offsets, visible_db, visible, float(target - self.position_hz), 0.0,
            float(visible_db[peak_i]), float(visible_db[peak_i]),
        )
        self.retina = self.renderer.push(visible)
        auxiliary = self._secondary_sensor()
        action = self.controller.act(
            Observation(self.position_hz, snapshot, self.retina, n, 0.0, auxiliary),
        )
        next_position = float(np.clip(
            self.position_hz + action.delta_hz,
            self.panorama.frequencies_hz[0], self.panorama.frequencies_hz[-1],
        ))
        next_error = target - next_position
        row = {
            "step": n,
            "position_hz": self.position_hz,
            "objective": self.objective,
            "target_station_hz": target,
            "error_hz": target - self.position_hz,
            "delta_hz": action.delta_hz,
            "controller_lock": int(action.lock),
            # This is an external evaluation result. It is deliberately kept
            # separate from the connectome's DNp09/controller_lock decision.
            "metric_success": int(abs(next_error) <= self.success_tolerance_hz),
            "next_error_hz": next_error,
        }
        if action.telemetry:
            row.update(action.telemetry)
        self.position_hz = next_position
        row["next_position_hz"] = self.position_hz
        self.rows.append(row)
        return row

    def _secondary_sensor(self) -> dict[str, float]:
        indices = self.panorama.station_indices
        empty = {
            "jo_left": 0.0, "jo_right": 0.0,
            "stereo_left": 0.0, "stereo_right": 0.0,
            "rds_left": 0.0, "rds_right": 0.0,
            "ambiguous": 0.0,
        }
        if not len(indices):
            return empty
        peak_values = self.panorama.contrast_db[indices]
        order = np.argsort(peak_values)[::-1]
        ambiguous = len(order) > 1 and peak_values[order[0]] - peak_values[order[1]] <= self.ambiguity_db
        if not ambiguous:
            return empty

        if self.objective == "bandwidth":
            feature = self.panorama.occupied_bandwidth_hz.astype(np.float64)
        elif self.objective == "volume":
            feature = self.panorama.rf_volume.astype(np.float64)
        else:
            feature = peak_values.astype(np.float64)

        # Only stations that caused the visual ambiguity may contribute to the
        # secondary channel. This prevents JO from becoming a hidden global
        # station selector.
        plausible = peak_values >= float(peak_values[order[0]] - self.ambiguity_db)
        feature = np.where(plausible, feature, 0.0)
        feature = feature / max(float(np.max(feature)), 1e-9)
        stereo, rds = self.panorama.service_components()
        stereo = np.where(plausible, stereo, 0.0)
        rds = np.where(plausible, rds, 0.0)
        station_hz = self.panorama.frequencies_hz[indices]
        distance_weight = 1.0 / (1.0 + np.abs(station_hz - self.position_hz) / 3_000_000.0)
        salience = feature * distance_weight
        stereo_salience = stereo * distance_weight
        rds_salience = rds * distance_weight
        on_left = station_hz < self.position_hz
        on_right = station_hz > self.position_hz

        def side_max(values: np.ndarray, mask: np.ndarray) -> float:
            selected = values[mask]
            return float(selected.max()) if len(selected) else 0.0

        return {
            "jo_left": side_max(salience, on_left),
            "jo_right": side_max(salience, on_right),
            "stereo_left": side_max(stereo_salience, on_left),
            "stereo_right": side_max(stereo_salience, on_right),
            "rds_left": side_max(rds_salience, on_left),
            "rds_right": side_max(rds_salience, on_right),
            "ambiguous": 1.0,
        }

    def run(self) -> list[dict]:
        for _ in range(self.steps):
            row = self.step()
            if self.stop_on_success and row["metric_success"]:
                break
        return self.rows

    def save_csv(self, path: str | Path) -> None:
        if not self.rows:
            return
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        fields = []
        for row in self.rows:
            for key in row:
                if key not in fields:
                    fields.append(key)
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(self.rows)
