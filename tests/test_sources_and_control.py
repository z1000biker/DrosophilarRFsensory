import numpy as np

from flybrain_rf.controllers import (
    MultisensoryFlyController, Observation, PeakFollowerController, SteeringActuator,
)
from flybrain_rf.dsp import RetinaRenderer, analyse_iq
from flybrain_rf.experiment import RunConfig, run_experiment
from flybrain_rf.sources import SyntheticToneSource


def test_synthetic_source_offset_changes_with_tuning():
    fs = 1_000_000
    source = SyntheticToneSource(436_100_000, fs, 32768, snr_db=40)
    first = analyse_iq(source.read(436_000_000), fs)
    second = analyse_iq(source.read(436_090_000), fs)
    assert 99_000 < first.peak_offset_hz < 101_000
    assert 9_000 < second.peak_offset_hz < 11_000


def test_actuator_deadband_and_polarity():
    a = SteeringActuator(100, 1000, deadband=0.05, smoothing=1.0, polarity=-1)
    assert a.apply(0.01) == 0
    assert a.apply(0.5) < 0
    assert a.apply(-0.5) > 0


def test_peak_baseline_closes_loop():
    source = SyntheticToneSource(436_025_000, 1_000_000, 32768, snr_db=30)
    controller = PeakFollowerController(gain=1.0, max_step_hz=50_000, tolerance_hz=500)
    rows = run_experiment(
        source, controller,
        RunConfig(centre_hz=436_000_000, sample_rate=1_000_000, steps=4),
    )
    assert abs(rows[-1]["truth_error_hz"]) < 500
    assert rows[-1]["metric_success"] == 1


def test_stereo_and_rds_are_routed_to_separate_jo_populations():
    class FakeEye:
        def look(self, *_args, **_kwargs):
            return {("optic",): 10.0}

    controller = object.__new__(MultisensoryFlyController)
    controller.eye = FakeEye()
    controller.jo_max_hz = 180.0
    controller.jo_a_left = np.array([10])
    controller.jo_a_right = np.array([11])
    controller.jo_b_left = np.array([12])
    controller.jo_b_right = np.array([13])
    observation = Observation(
        centre_hz=100e6,
        spectrum=None,
        retina=np.zeros((4, 4)),
        step=0,
        auxiliary={
            "jo_left": 0.1, "jo_right": 0.2,
            "stereo_left": 0.8, "stereo_right": 0.3,
            "rds_left": 0.4, "rds_right": 0.9,
        },
    )
    drive = controller.sensory_drive(observation)
    assert drive[(10,)] == 0.8 * 180.0
    assert drive[(11,)] == 0.3 * 180.0
    assert drive[(12,)] == 0.4 * 180.0
    assert drive[(13,)] == 0.9 * 180.0


def test_jo_laterality_uses_root_side_not_soma_side():
    source = __import__("inspect").getsource(MultisensoryFlyController.__init__)
    assert "self.root_side[i] == root_side" in source
    assert "self.soma_side[i] == soma_side" not in source
