"""Closed-loop experiment runner and machine-readable telemetry."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .controllers import Observation
from .dsp import RetinaRenderer, analyse_iq


@dataclass
class RunConfig:
    centre_hz: float
    sample_rate: float
    steps: int = 50
    nfft: int = 4096
    search_min_hz: float | None = None
    search_max_hz: float | None = None
    success_tolerance_hz: float = 750.0
    success_snr_db: float = 8.0
    target_if_hz: float = 1500.0


class ExperimentSession:
    """One step at a time, shared by headless runs and the live dashboard."""

    def __init__(self, source: Any, controller: Any, config: RunConfig):
        self.source = source
        self.controller = controller
        self.config = config
        self.renderer = RetinaRenderer()
        self.centre = float(config.centre_hz)
        self.rows: list[dict[str, Any]] = []
        self.retina: np.ndarray | None = None
        self.closed = False

    def step(self) -> dict[str, Any]:
        if self.closed:
            raise RuntimeError("experiment session is closed")
        step = len(self.rows)
        iq = self.source.read(self.centre)
        spectrum = analyse_iq(iq, self.config.sample_rate, self.config.nfft)
        self.retina = self.renderer.push(spectrum.normalized)
        observation = Observation(
            self.centre, spectrum, self.retina, step, self.config.target_if_hz,
        )
        action = self.controller.act(observation)

        truth = getattr(self.source, "truth_hz", None)
        truth_error = None if truth is None else float(
            truth - (self.centre + self.config.target_if_hz)
        )
        if_error = spectrum.peak_offset_hz - self.config.target_if_hz
        metric_success = (
            spectrum.snr_db >= self.config.success_snr_db
            and abs(if_error) <= self.config.success_tolerance_hz
        )
        row: dict[str, Any] = {
            "step": step,
            "centre_hz": self.centre,
            "peak_offset_hz": spectrum.peak_offset_hz,
            "peak_absolute_hz": self.centre + spectrum.peak_offset_hz,
            "target_if_hz": self.config.target_if_hz,
            "if_error_hz": if_error,
            "snr_db": spectrum.snr_db,
            "delta_hz": action.delta_hz,
            "controller_lock": int(action.lock),
            "metric_success": int(metric_success),
            "truth_hz": truth,
            "truth_error_hz": truth_error,
        }
        if action.telemetry:
            row.update(action.telemetry)
        self.rows.append(row)

        self.centre += action.delta_hz
        if self.config.search_min_hz is not None:
            self.centre = max(self.centre, self.config.search_min_hz)
        if self.config.search_max_hz is not None:
            self.centre = min(self.centre, self.config.search_max_hz)
        row["next_centre_hz"] = self.centre
        return row

    def close(self, output_csv: str | Path | None = None) -> None:
        if self.closed:
            return
        self.source.close()
        self.closed = True
        if output_csv:
            write_csv(self.rows, output_csv)


def run_experiment(source: Any, controller: Any, config: RunConfig,
                   output_csv: str | Path | None = None) -> list[dict[str, Any]]:
    session = ExperimentSession(source, controller, config)
    try:
        for _ in range(config.steps):
            session.step()
    finally:
        session.close(output_csv)
    return session.rows


def write_csv(rows: list[dict[str, Any]], path: str | Path) -> None:
    if not rows:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict[str, Any]]) -> dict[str, float | int | None]:
    successes = [r for r in rows if r["metric_success"]]
    first = successes[0]["step"] if successes else None
    truth_errors = [abs(r["truth_error_hz"]) for r in rows if r["truth_error_hz"] is not None]
    return {
        "steps": len(rows),
        "first_metric_success_step": first,
        "success_count": len(successes),
        "final_centre_hz": rows[-1].get("next_centre_hz", rows[-1]["centre_hz"]) if rows else None,
        "final_snr_db": rows[-1]["snr_db"] if rows else None,
        "minimum_truth_error_hz": min(truth_errors) if truth_errors else None,
    }
