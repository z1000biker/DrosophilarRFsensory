"""Repeated, paired controller trials with reproducible target positions."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .controllers import (
    FlyController,
    HillClimbController,
    PeakFollowerController,
    RandomController,
    SteeringActuator,
)
from .experiment import RunConfig, run_experiment
from .sources import SyntheticToneSource


def _controller(name: str, args):
    if name == "random":
        return RandomController(args.max_step_hz, seed=args.seed)
    if name == "hill":
        return HillClimbController(args.min_step_hz)
    if name == "peak":
        return PeakFollowerController(max_step_hz=args.max_step_hz)
    root = Path(args.flycoinrh_path).resolve()
    graph = Path(args.graph_path).resolve() if args.graph_path else root / "build" / "graph.npz"
    annotations = Path(args.annotations_path).resolve() if args.annotations_path else root / "data" / "body-annotations.feather"
    actuator = SteeringActuator(
        args.min_step_hz, args.max_step_hz, args.deadband, polarity=args.polarity,
    )
    return FlyController(root, graph, annotations, args.sim_steps, args.lock_hz, actuator)


def _reset(controller, trial: int, seed: int) -> None:
    if hasattr(controller, "actuator"):
        controller.actuator.filtered = 0.0
    if isinstance(controller, RandomController):
        controller.rng = np.random.default_rng(seed + trial)
    if isinstance(controller, HillClimbController):
        controller.previous_snr = None
        controller.direction = 1 if trial % 2 == 0 else -1


def run_benchmark(args) -> list[dict]:
    names = [x.strip() for x in args.controllers.split(",") if x.strip()]
    unknown = set(names) - {"fly", "random", "hill", "peak"}
    if unknown:
        raise ValueError(f"unknown controllers: {', '.join(sorted(unknown))}")
    rng = np.random.default_rng(args.seed)
    offsets = rng.uniform(args.offset_min_hz, args.offset_max_hz, args.trials)
    rows: list[dict] = []
    for name in names:
        controller = _controller(name, args)
        for trial, offset in enumerate(offsets):
            _reset(controller, trial, args.seed)
            target = args.centre_hz + float(offset)
            source = SyntheticToneSource(
                target, args.sample_rate, args.block_size, args.snr_db,
                args.drift_hz_per_step, seed=args.seed + trial,
            )
            trace = run_experiment(
                source,
                controller,
                RunConfig(
                    centre_hz=args.centre_hz,
                    sample_rate=args.sample_rate,
                    steps=args.steps,
                    nfft=args.nfft,
                    search_min_hz=args.centre_hz + args.offset_min_hz,
                    search_max_hz=args.centre_hz + args.offset_max_hz,
                    target_if_hz=args.target_if_hz,
                ),
            )
            acquired = next((r["step"] for r in trace if r["metric_success"]), None)
            errors = [abs(float(r["truth_error_hz"])) for r in trace]
            rows.append({
                "controller": name,
                "trial": trial,
                "initial_target_offset_hz": float(offset),
                "acquired": int(acquired is not None),
                "acquisition_step": acquired,
                "minimum_error_hz": min(errors),
                "final_error_hz": errors[-1],
                "mean_absolute_error_hz": float(np.mean(errors)),
                "final_snr_db": float(trace[-1]["snr_db"]),
                "controller_lock_count": sum(int(r["controller_lock"]) for r in trace),
            })
    return rows


def aggregate(rows: list[dict]) -> dict:
    result = {}
    for name in sorted({r["controller"] for r in rows}):
        group = [r for r in rows if r["controller"] == name]
        acquired = [r for r in group if r["acquired"]]
        result[name] = {
            "trials": len(group),
            "success_rate": len(acquired) / len(group),
            "median_acquisition_step": (
                float(np.median([r["acquisition_step"] for r in acquired]))
                if acquired else None
            ),
            "median_minimum_error_hz": float(np.median([r["minimum_error_hz"] for r in group])),
            "median_final_error_hz": float(np.median([r["final_error_hz"] for r in group])),
            "median_mean_absolute_error_hz": float(
                np.median([r["mean_absolute_error_hz"] for r in group])
            ),
        }
    return result


def write_rows(rows: list[dict], path: str | Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Paired FlyBrain RF controller benchmark")
    p.add_argument("--controllers", default="fly,random,hill,peak")
    p.add_argument("--trials", type=int, default=20)
    p.add_argument("--steps", type=int, default=100)
    p.add_argument("--seed", type=int, default=20260911)
    p.add_argument("--centre-hz", type=float, default=436_000_000)
    p.add_argument("--sample-rate", type=float, default=2_400_000)
    p.add_argument("--block-size", type=int, default=32768)
    p.add_argument("--nfft", type=int, default=4096)
    p.add_argument("--target-if-hz", type=float, default=1500.0)
    p.add_argument("--offset-min-hz", type=float, default=-250_000)
    p.add_argument("--offset-max-hz", type=float, default=250_000)
    p.add_argument("--snr-db", type=float, default=18.0)
    p.add_argument("--drift-hz-per-step", type=float, default=0.0)
    p.add_argument("--min-step-hz", type=float, default=1000.0)
    p.add_argument("--max-step-hz", type=float, default=12_000.0)
    p.add_argument("--deadband", type=float, default=0.025)
    p.add_argument("--polarity", choices=(-1, 1), type=int, default=1)
    p.add_argument("--sim-steps", type=int, default=100)
    p.add_argument("--lock-hz", type=float, default=330.0)
    p.add_argument("--flycoinrh-path", default="../flycoinrh")
    p.add_argument("--graph-path")
    p.add_argument("--annotations-path")
    p.add_argument("--output", default="results/benchmark_trials.csv")
    p.add_argument("--summary", default="results/benchmark_summary.json")
    return p


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(argv)
    rows = run_benchmark(args)
    write_rows(rows, args.output)
    summary = aggregate(rows)
    target = Path(args.summary)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

