from argparse import Namespace

import numpy as np

from flybrain_rf.benchmark import aggregate, run_benchmark
from flybrain_rf.sources import RecordingIQSource, SyntheticToneSource


def test_recording_wrapper_writes_complex_iq(tmp_path):
    target = tmp_path / "capture.npy"
    wrapped = RecordingIQSource(
        SyntheticToneSource(100_000, 1_000_000, 1024, snr_db=30), target,
    )
    wrapped.read(0)
    wrapped.read(0)
    wrapped.close()
    saved = np.load(target)
    assert saved.dtype == np.complex64
    assert saved.shape == (2048,)


def test_paired_peak_benchmark_is_reproducible(tmp_path):
    args = Namespace(
        controllers="peak", trials=3, steps=30, seed=7,
        centre_hz=436_000_000, sample_rate=2_400_000, block_size=8192,
        nfft=4096, target_if_hz=1500.0, offset_min_hz=-100_000,
        offset_max_hz=100_000, snr_db=25.0, drift_hz_per_step=0.0,
        min_step_hz=1000.0, max_step_hz=12_000.0, deadband=0.025,
        polarity=1, sim_steps=10, lock_hz=330.0,
        flycoinrh_path="unused", graph_path=None, annotations_path=None,
    )
    first = run_benchmark(args)
    second = run_benchmark(args)
    assert [r["initial_target_offset_hz"] for r in first] == [
        r["initial_target_offset_hz"] for r in second
    ]
    assert aggregate(first)["peak"]["success_rate"] == 1.0
