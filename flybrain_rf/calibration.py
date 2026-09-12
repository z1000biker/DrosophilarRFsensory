"""Measure, rather than assume, the RF-axis polarity of DNa02 steering."""

from __future__ import annotations

import numpy as np

from .controllers import Observation
from .dsp import RetinaRenderer, analyse_iq
from .sources import SyntheticToneSource


def calibrate_polarity(controller, centre_hz: float, sample_rate: float,
                       block_size: int, offset_hz: float = 100_000.0,
                       repeats: int = 12, nfft: int = 4096) -> dict:
    results: dict[str, list[float]] = {"left": [], "right": []}
    for label, sign in (("left", -1), ("right", 1)):
        source = SyntheticToneSource(
            centre_hz + sign * offset_hz, sample_rate, block_size, snr_db=30.0,
            seed=11 if sign < 0 else 22,
        )
        renderer = RetinaRenderer()
        try:
            for step in range(repeats):
                spectrum = analyse_iq(source.read(centre_hz), sample_rate, nfft)
                retina = renderer.push(spectrum.normalized)
                action = controller.act(Observation(centre_hz, spectrum, retina, step))
                results[label].append(float((action.telemetry or {}).get("turn", 0.0)))
        finally:
            source.close()

    left = float(np.median(results["left"]))
    right = float(np.median(results["right"]))
    directional = left * right < 0 and abs(right - left) >= 0.02
    polarity = 1 if right > left else -1
    return {
        "left_median_turn": left,
        "right_median_turn": right,
        "separation": right - left,
        "directional_response": directional,
        "recommended_polarity": polarity if directional else None,
        "repeats_per_side": repeats,
    }

