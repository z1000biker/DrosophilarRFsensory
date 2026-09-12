"""Comparable controllers for the same RF observation stream."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np

from .dsp import SpectrumSnapshot


@dataclass(frozen=True)
class Observation:
    centre_hz: float
    spectrum: SpectrumSnapshot
    retina: np.ndarray
    step: int
    target_if_hz: float = 1500.0
    auxiliary: dict[str, float] | None = None


@dataclass(frozen=True)
class Action:
    delta_hz: float
    lock: bool = False
    telemetry: dict[str, float] | None = None


class SteeringActuator:
    """Convert signed DNa02 asymmetry into a bounded receiver tuning step."""

    def __init__(self, min_step_hz: float = 250.0, max_step_hz: float = 8000.0,
                 deadband: float = 0.025, smoothing: float = 0.35, polarity: int = 1):
        self.min_step_hz = float(min_step_hz)
        self.max_step_hz = float(max_step_hz)
        self.deadband = float(deadband)
        self.smoothing = float(smoothing)
        self.polarity = 1 if polarity >= 0 else -1
        self.filtered = 0.0

    def apply(self, turn: float) -> float:
        self.filtered = (1.0 - self.smoothing) * self.filtered + self.smoothing * float(turn)
        magnitude = abs(self.filtered)
        if magnitude <= self.deadband:
            return 0.0
        scaled = min(1.0, (magnitude - self.deadband) / max(1e-9, 1.0 - self.deadband))
        step = self.min_step_hz + scaled * (self.max_step_hz - self.min_step_hz)
        return float(self.polarity * np.sign(self.filtered) * step)


class FlyController:
    """DNa02 steers; DNp09 alone produces the fly's lock decision."""

    def __init__(self, flycoinrh_path: str | Path, graph_path: str | Path,
                 annotations_path: str | Path, sim_steps: int = 100,
                 lock_hz: float = 330.0, actuator: SteeringActuator | None = None):
        root = Path(flycoinrh_path).resolve()
        sys.path.insert(0, str(root))
        try:
            from flysim import FlyBrain
            from flyeye import FlyEye
        except ImportError as exc:
            raise RuntimeError(f"could not import flycoinrh from {root}") from exc

        self.fb = FlyBrain(Path(graph_path))
        self.eye = FlyEye(self.fb, str(annotations_path))
        self.sim_steps = int(sim_steps)
        self.lock_hz = float(lock_hz)
        self.actuator = actuator or SteeringActuator()

        import pandas as pd
        a = pd.read_feather(annotations_path).drop_duplicates("bodyId").set_index("bodyId")
        soma_side = a["somaSide"].reindex(self.fb.bodies).fillna("").to_numpy().astype(str)
        root_side = a["rootSide"].reindex(self.fb.bodies).fillna("").to_numpy().astype(str)
        self.soma_side = soma_side
        self.root_side = root_side

        def dn(cell_type: str, soma_side: str | None = None) -> np.ndarray:
            selected = self.fb.where(type_re=rf"^{cell_type}$")
            if soma_side:
                selected = np.array(
                    [i for i in selected if soma_side == self.soma_side[i]], dtype=np.int64,
                )
            return selected

        self.motor = {
            "steer_L": dn("DNa02", "L"),
            "steer_R": dn("DNa02", "R"),
            "fwd_L": dn("DNa01", "L"),
            "fwd_R": dn("DNa01", "R"),
            "back": dn("MDN"),
            "stop": dn("DNp09"),
        }
        empty = [name for name, neurons in self.motor.items() if len(neurons) == 0]
        if empty:
            raise RuntimeError(f"missing motor populations in connectome: {', '.join(empty)}")

    def sensory_drive(self, observation: Observation) -> dict:
        h, w = observation.retina.shape
        return self.eye.look(
            observation.retina, w / 2.0, h / 2.0,
            fov_w=w, fov_h=h, max_hz=180.0,
        )

    def act(self, observation: Observation) -> Action:
        drive = self.sensory_drive(observation)
        result = self.fb.run(
            drive, steps=self.sim_steps, record=self.motor, seed=observation.step,
        )
        hz = {name: float(result[name].mean()) for name in self.motor}
        turn = float(np.clip((hz["steer_R"] - hz["steer_L"]) / 450.0, -1.0, 1.0))
        delta = self.actuator.apply(turn)
        lock = hz["stop"] >= self.lock_hz
        return Action(
            delta_hz=delta,
            lock=lock,
            telemetry={**hz, "turn": turn, "dnp09_lock": float(lock)},
        )


class MultisensoryFlyController(FlyController):
    """Vision plus lateralized RF-derived channels through JO-A/JO-B.

    RF shape provides the common JO drive. The measured 19 kHz stereo-pilot
    response is added to JO-A and the measured 57 kHz RDS response to JO-B.
    These mappings are engineered; propagation after sensory injection follows
    the measured connectome.
    """

    def __init__(self, *args, jo_max_hz: float = 180.0, **kwargs):
        super().__init__(*args, **kwargs)
        jo_a = self.fb.where(type_re=r"^JO-A")
        jo_b = self.fb.where(type_re=r"^JO-B")

        # Johnston's-organ afferents have their somata outside the reconstructed
        # CNS. MaleCNS therefore leaves somaSide empty and records their
        # anatomical laterality in rootSide.
        def side(population: np.ndarray, root_side: str) -> np.ndarray:
            return np.array(
                [i for i in population if self.root_side[i] == root_side], dtype=np.int64,
            )

        self.jo_a_left = side(jo_a, "L")
        self.jo_a_right = side(jo_a, "R")
        self.jo_b_left = side(jo_b, "L")
        self.jo_b_right = side(jo_b, "R")
        self.jo_left = np.concatenate((self.jo_a_left, self.jo_b_left))
        self.jo_right = np.concatenate((self.jo_a_right, self.jo_b_right))
        if not len(self.jo_left) or not len(self.jo_right):
            raise RuntimeError(
                "male-CNS annotations contain no bilateral JO-A/JO-B populations; "
                "inspect the installed annotation release before changing the selector"
            )
        self.jo_max_hz = float(jo_max_hz)

    def sensory_drive(self, observation: Observation) -> dict:
        drive = super().sensory_drive(observation)
        auxiliary = observation.auxiliary or {}

        def value(name: str) -> float:
            return float(np.clip(float(auxiliary.get(name, 0.0)), 0.0, 1.0))

        shape_left, shape_right = value("jo_left"), value("jo_right")
        stereo_left, stereo_right = value("stereo_left"), value("stereo_right")
        rds_left, rds_right = value("rds_left"), value("rds_right")
        populations = (
            (self.jo_a_left, max(shape_left, stereo_left)),
            (self.jo_a_right, max(shape_right, stereo_right)),
            (self.jo_b_left, max(shape_left, rds_left)),
            (self.jo_b_right, max(shape_right, rds_right)),
        )
        for neurons, strength in populations:
            if len(neurons):
                drive[tuple(neurons)] = strength * self.jo_max_hz
        return drive

    def act(self, observation: Observation) -> Action:
        action = super().act(observation)
        auxiliary = observation.auxiliary or {}
        telemetry = dict(action.telemetry or {})
        telemetry.update({
            "jo_left_drive": float(auxiliary.get("jo_left", 0.0)) * self.jo_max_hz,
            "jo_right_drive": float(auxiliary.get("jo_right", 0.0)) * self.jo_max_hz,
            "jo_stereo_left_drive": float(auxiliary.get("stereo_left", 0.0)) * self.jo_max_hz,
            "jo_stereo_right_drive": float(auxiliary.get("stereo_right", 0.0)) * self.jo_max_hz,
            "jo_rds_left_drive": float(auxiliary.get("rds_left", 0.0)) * self.jo_max_hz,
            "jo_rds_right_drive": float(auxiliary.get("rds_right", 0.0)) * self.jo_max_hz,
            "jo_ambiguous": float(auxiliary.get("ambiguous", 0.0)),
            "jo_a_left_neurons": float(len(self.jo_a_left)),
            "jo_a_right_neurons": float(len(self.jo_a_right)),
            "jo_b_left_neurons": float(len(self.jo_b_left)),
            "jo_b_right_neurons": float(len(self.jo_b_right)),
            "jo_left_neurons": float(len(self.jo_left)),
            "jo_right_neurons": float(len(self.jo_right)),
        })
        return Action(action.delta_hz, action.lock, telemetry)


class RandomController:
    def __init__(self, max_step_hz: float = 8000.0, seed: int = 1):
        self.max_step_hz = float(max_step_hz)
        self.rng = np.random.default_rng(seed)

    def act(self, observation: Observation) -> Action:
        return Action(float(self.rng.uniform(-self.max_step_hz, self.max_step_hz)))


class HillClimbController:
    """Blind SNR hill climb: a fair, weak baseline with no peak location."""

    def __init__(self, step_hz: float = 2000.0, direction: int = 1):
        self.step_hz = float(step_hz)
        self.direction = 1 if direction >= 0 else -1
        self.previous_snr: float | None = None

    def act(self, observation: Observation) -> Action:
        snr = observation.spectrum.snr_db
        if self.previous_snr is not None and snr < self.previous_snr:
            self.direction *= -1
        self.previous_snr = snr
        return Action(self.direction * self.step_hz)


class PeakFollowerController:
    """Strong oracle baseline: uses the FFT peak position directly."""

    def __init__(self, gain: float = 0.8, max_step_hz: float = 50000.0,
                 tolerance_hz: float = 500.0):
        self.gain = float(gain)
        self.max_step_hz = float(max_step_hz)
        self.tolerance_hz = float(tolerance_hz)

    def act(self, observation: Observation) -> Action:
        error = observation.spectrum.peak_offset_hz - observation.target_if_hz
        delta = float(np.clip(self.gain * error, -self.max_step_hz, self.max_step_hz))
        return Action(delta_hz=delta, lock=abs(error) <= self.tolerance_hz)
