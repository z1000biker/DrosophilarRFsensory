import numpy as np

from flybrain_rf.dsp import RetinaRenderer, analyse_iq


def test_fft_finds_tone_offset():
    fs = 1_000_000
    n = 32768
    offset = 123_000
    t = np.arange(n) / fs
    iq = np.exp(2j * np.pi * offset * t).astype(np.complex64)
    result = analyse_iq(iq, fs, nfft=4096)
    assert abs(result.peak_offset_hz - offset) <= fs / 4096
    assert result.snr_db > 30


def test_retina_shape_and_range():
    renderer = RetinaRenderer(width=892, height=256)
    frame = renderer.push(np.linspace(0, 1, 4096, dtype=np.float32))
    assert frame.shape == (256, 892)
    assert 0.0 <= float(frame.min()) <= float(frame.max()) <= 1.0
    assert frame[-1, -1] > frame[-1, 0]

