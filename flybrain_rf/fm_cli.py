"""RTL-SDR Blog V4 broadcast-FM experiment."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from .controllers import (
    FlyController, MultisensoryFlyController, PeakFollowerController,
    RandomController, SteeringActuator,
)
from .fm import FMDialSession, FMPanorama, RTLSDRFMScanner, synthetic_fm_panorama


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="FlyBrain FM Dial — RTL-SDR V4")
    p.add_argument("--source", choices=("rtl", "file", "synthetic"), default="rtl")
    p.add_argument(
        "--controller", choices=("fly", "multisensory", "random", "peak"),
        default="multisensory",
    )
    p.add_argument("--objective", choices=("volume", "bandwidth", "snr"), default="volume")
    p.add_argument("--ambiguity-db", type=float, default=3.0)
    p.add_argument("--start-hz", type=float, default=97_750_000)
    p.add_argument("--band-start-hz", type=float, default=87_500_000)
    p.add_argument("--band-stop-hz", type=float, default=108_000_000)
    p.add_argument("--sample-rate", type=float, default=2_400_000)
    p.add_argument("--block-size", type=int, default=262144)
    p.add_argument("--gain-db", type=float)
    p.add_argument("--ppm", type=float, default=0.0)
    p.add_argument("--device-index", type=int, default=0)
    p.add_argument("--panorama", default="results/fm_panorama.npz")
    p.add_argument("--steps", type=int, default=100)
    p.add_argument("--output", default="results/fm_fly_path.csv")
    p.add_argument("--min-step-hz", type=float, default=50_000)
    p.add_argument("--max-step-hz", type=float, default=750_000)
    p.add_argument("--deadband", type=float, default=0.025)
    p.add_argument("--polarity", choices=(-1, 1), type=int, default=1)
    p.add_argument("--flycoinrh-path", default="../flycoinrh")
    p.add_argument("--graph-path")
    p.add_argument("--annotations-path")
    p.add_argument("--sim-steps", type=int, default=100)
    p.add_argument("--lock-hz", type=float, default=330.0)
    p.add_argument("--no-gui", action="store_true")
    p.add_argument("--scan-only", action="store_true")
    p.add_argument("--screenshot", default="results/fm_fly_dashboard.png")
    p.add_argument("--frame-delay", type=float, default=0.08)
    p.add_argument(
        "--continue-after-acquisition", action="store_true",
        help="run the full step budget after the external evaluator records acquisition",
    )
    p.add_argument(
        "--skip-service-probe", action="store_true",
        help="skip the per-station 19 kHz stereo and 57 kHz RDS measurements",
    )
    return p


def load_panorama(a) -> FMPanorama:
    path = Path(a.panorama)
    if a.source == "file":
        panorama = FMPanorama.load(path)
        if not panorama.has_service_measurements:
            print(
                "Warning: this saved panorama predates stereo/RDS probing. "
                "Run .\\run_fm_rtl.ps1 -ScanOnly once with the current version.",
                file=sys.stderr, flush=True,
            )
        return panorama
    if a.source == "synthetic":
        panorama = synthetic_fm_panorama(a.band_start_hz, a.band_stop_hz)
    else:
        scanner = RTLSDRFMScanner(a.sample_rate, a.block_size, a.gain_db, a.ppm, a.device_index)

        def progress(phase: str, number: int, total: int, frequency_hz: float) -> None:
            label = "FM panorama" if phase == "panorama" else "FM stereo/RDS probe"
            print(
                f"{label} {number}/{total}: {frequency_hz / 1e6:.4f} MHz",
                file=sys.stderr, flush=True,
            )

        try:
            panorama = scanner.scan(
                a.band_start_hz, a.band_stop_hz,
                probe_services=not a.skip_service_probe,
                progress=progress,
            )
        finally:
            scanner.close()
    panorama.save(path)
    return panorama


def make_controller(a):
    if a.controller == "peak":
        return PeakFollowerController(gain=0.55, max_step_hz=a.max_step_hz, tolerance_hz=100_000)
    if a.controller == "random":
        return RandomController(a.max_step_hz)
    root = Path(a.flycoinrh_path).resolve()
    graph = Path(a.graph_path).resolve() if a.graph_path else root / "build" / "graph.npz"
    annotations = Path(a.annotations_path).resolve() if a.annotations_path else root / "data" / "body-annotations.feather"
    cls = MultisensoryFlyController if a.controller == "multisensory" else FlyController
    return cls(
        root, graph, annotations, a.sim_steps, a.lock_hz,
        SteeringActuator(a.min_step_hz, a.max_step_hz, a.deadband, polarity=a.polarity),
    )


def summary(session: FMDialSession) -> dict:
    success = next((r["step"] for r in session.rows if r["metric_success"]), None)
    controller_locks = [r["step"] for r in session.rows if r["controller_lock"]]
    return {
        "objective": session.objective,
        "target_station_hz": session.panorama.target_hz(session.objective),
        "detected_station_candidates": len(session.panorama.station_indices),
        "start_hz": session.rows[0]["position_hz"] if session.rows else None,
        "final_hz": session.position_hz,
        "minimum_error_hz": min(abs(r["next_error_hz"]) for r in session.rows) if session.rows else None,
        "first_success_step": success,
        "steps_executed": len(session.rows),
        "evaluation_acquired": success is not None,
        "evaluation_stop_reason": (
            "first_entry_within_100_kHz" if success is not None and session.stop_on_success
            else "step_budget_exhausted"
        ),
        "controller_lock_steps": controller_locks,
    }


def panorama_report(panorama: FMPanorama) -> list[dict]:
    rows = []
    stereo_db, rds_db = panorama._service_arrays()
    stereo, rds = panorama.service_components()
    for local, index in enumerate(panorama.station_indices):
        rows.append({
            "frequency_mhz": round(float(panorama.frequencies_hz[index] / 1e6), 4),
            "contrast_db": round(float(panorama.contrast_db[index]), 2),
            "eligible_for_shape_objective": bool(panorama.contrast_db[index] >= 8.0),
            "occupied_bandwidth_khz": round(float(panorama.occupied_bandwidth_hz[local] / 1e3), 1),
            "rf_volume": float(panorama.rf_volume[local]),
            "stereo_pilot_snr_db": (
                round(float(stereo_db[local]), 2) if np.isfinite(stereo_db[local]) else None
            ),
            "stereo_detected": bool(stereo[local] > 0.0),
            "rds_subcarrier_snr_db": (
                round(float(rds_db[local]), 2) if np.isfinite(rds_db[local]) else None
            ),
            "rds_detected": bool(rds[local] > 0.0),
        })
    return rows


def main(argv: list[str] | None = None) -> None:
    a = parser().parse_args(argv)
    panorama = load_panorama(a)
    if a.scan_only:
        print(json.dumps({
            "panorama": str(Path(a.panorama).resolve()),
            "candidates": panorama_report(panorama),
            "targets": {
                name: panorama.target_hz(name)
                for name in ("snr", "bandwidth", "volume")
            },
            "target_selection": {
                name: panorama.target_selection(name)
                for name in ("snr", "bandwidth", "volume")
            },
        }, indent=2))
        return
    session = FMDialSession(
        panorama, make_controller(a), a.start_hz, a.steps,
        objective=a.objective, ambiguity_db=a.ambiguity_db,
        stop_on_success=not a.continue_after_acquisition,
    )
    if a.no_gui:
        session.run()
    else:
        from .fm_dashboard import run_fm_dashboard
        label = "Measured" if a.source in ("rtl", "file") else "Synthetic test"
        run_fm_dashboard(session, a.screenshot, label, a.frame_delay)
    session.save_csv(a.output)
    print(json.dumps(summary(session), indent=2))


if __name__ == "__main__":
    main()
