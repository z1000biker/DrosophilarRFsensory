"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .controllers import (
    FlyController,
    HillClimbController,
    PeakFollowerController,
    RandomController,
    SteeringActuator,
)
from .experiment import RunConfig, run_experiment, summarize
from .sources import NpyIQSource, PlutoIQSource, RecordingIQSource, SyntheticToneSource


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="FlyBrain RF Explorer v0.4.0")
    p.add_argument("--mode", choices=("synthetic", "npy", "pluto"), default="synthetic")
    p.add_argument("--controller", choices=("fly", "random", "hill", "peak"), default="peak")
    p.add_argument("--centre-hz", type=float, default=436_000_000)
    p.add_argument("--sample-rate", type=float, default=2_400_000)
    p.add_argument("--block-size", type=int, default=32768)
    p.add_argument("--nfft", type=int, default=4096)
    p.add_argument("--target-if-hz", type=float, default=1500.0)
    p.add_argument("--steps", type=int, default=50)
    p.add_argument("--output", default="results/run.csv")
    p.add_argument("--record-iq", help="save all received complex IQ to a .npy file")
    p.add_argument("--gui", action="store_true", help="show live spectrum/neural dashboard")
    p.add_argument("--screenshot", help="save the final dashboard as an image")
    p.add_argument("--doctor", action="store_true", help="check the local connectome installation")
    p.add_argument("--calibrate", action="store_true", help="measure DNa02 RF-axis polarity")
    p.add_argument("--search-min-hz", type=float)
    p.add_argument("--search-max-hz", type=float)

    p.add_argument("--target-hz", type=float, default=436_125_000)
    p.add_argument("--snr-db", type=float, default=18.0)
    p.add_argument("--drift-hz-per-step", type=float, default=0.0)
    p.add_argument("--iq-file")
    p.add_argument("--recording-centre-hz", type=float)
    p.add_argument("--uri", default="ip:192.168.2.1")
    p.add_argument("--bandwidth", type=int)
    p.add_argument("--gain-db", type=float, default=20.0)
    p.add_argument("--capture-wav", help="after a Pluto run, capture fixed-LO 48 kHz audio")
    p.add_argument("--capture-seconds", type=float, default=16.0)
    p.add_argument("--no-align-ft8", action="store_true")

    p.add_argument("--flycoinrh-path", default="../flycoinrh")
    p.add_argument("--graph-path")
    p.add_argument("--annotations-path")
    p.add_argument("--sim-steps", type=int, default=100)
    p.add_argument("--lock-hz", type=float, default=330.0)
    p.add_argument("--polarity", choices=(-1, 1), type=int, default=1)
    p.add_argument("--deadband", type=float, default=0.025)
    p.add_argument("--min-step-hz", type=float, default=250.0)
    p.add_argument("--max-step-hz", type=float, default=8000.0)
    return p


def make_source(a: argparse.Namespace):
    if a.mode == "synthetic":
        source = SyntheticToneSource(
            a.target_hz, a.sample_rate, a.block_size, a.snr_db, a.drift_hz_per_step,
        )
    elif a.mode == "npy":
        if not a.iq_file or a.recording_centre_hz is None:
            raise SystemExit("npy mode requires --iq-file and --recording-centre-hz")
        source = NpyIQSource(a.iq_file, a.recording_centre_hz, a.sample_rate, a.block_size)
    else:
        source = PlutoIQSource(a.uri, int(a.sample_rate), a.block_size, a.bandwidth, a.gain_db)
    return RecordingIQSource(source, a.record_iq) if a.record_iq else source


def make_controller(a: argparse.Namespace):
    if a.controller == "random":
        return RandomController(a.max_step_hz)
    if a.controller == "hill":
        return HillClimbController(a.min_step_hz)
    if a.controller == "peak":
        return PeakFollowerController(max_step_hz=a.max_step_hz)

    root = Path(a.flycoinrh_path).resolve()
    graph = Path(a.graph_path).resolve() if a.graph_path else root / "build" / "graph.npz"
    annotations = (
        Path(a.annotations_path).resolve()
        if a.annotations_path else root / "data" / "body-annotations.feather"
    )
    actuator = SteeringActuator(
        a.min_step_hz, a.max_step_hz, a.deadband, polarity=a.polarity,
    )
    return FlyController(root, graph, annotations, a.sim_steps, a.lock_hz, actuator)


def main(argv: list[str] | None = None) -> None:
    a = parser().parse_args(argv)
    root = Path(a.flycoinrh_path).resolve()
    graph = Path(a.graph_path).resolve() if a.graph_path else root / "build" / "graph.npz"
    annotations = Path(a.annotations_path).resolve() if a.annotations_path else root / "data" / "body-annotations.feather"
    if a.doctor:
        from .diagnostics import run_diagnostics
        pluto = None
        if a.mode == "pluto":
            pluto = {
                "uri": a.uri,
                "sample_rate": int(a.sample_rate),
                "block_size": a.block_size,
                "bandwidth": int(a.bandwidth or a.sample_rate),
                "gain_db": a.gain_db,
                "centre_hz": a.centre_hz,
            }
        print(json.dumps(run_diagnostics(root, graph, annotations, pluto), indent=2))
        return

    controller = make_controller(a)
    if a.calibrate:
        if a.controller != "fly":
            raise SystemExit("--calibrate requires --controller fly")
        from .calibration import calibrate_polarity
        report = calibrate_polarity(
            controller, a.centre_hz, a.sample_rate, a.block_size,
            repeats=max(6, min(a.steps, 30)), nfft=a.nfft,
        )
        print(json.dumps(report, indent=2))
        return

    source = make_source(a)
    cfg = RunConfig(
        centre_hz=a.centre_hz,
        sample_rate=a.sample_rate,
        steps=a.steps,
        nfft=a.nfft,
        search_min_hz=a.search_min_hz,
        search_max_hz=a.search_max_hz,
        target_if_hz=a.target_if_hz,
    )
    if a.gui:
        from .dashboard import run_dashboard
        rows = run_dashboard(source, controller, cfg, a.output, a.screenshot)
    else:
        rows = run_experiment(source, controller, cfg, a.output)
    report = summarize(rows)
    print(json.dumps(report, indent=2))
    print(f"telemetry: {Path(a.output).resolve()}")
    if a.capture_wav:
        if a.mode != "pluto":
            raise SystemExit("--capture-wav is available only in --mode pluto")
        from .audio import capture_pluto_wav
        wav = capture_pluto_wav(
            a.uri, float(report["final_centre_hz"]), int(a.sample_rate),
            int(a.bandwidth or a.sample_rate), a.gain_db, a.capture_wav,
            a.capture_seconds, not a.no_align_ft8,
        )
        print(f"WSJT-X audio: {wav.resolve()}")


if __name__ == "__main__":
    main()
