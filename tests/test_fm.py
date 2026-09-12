import sys
import types

import numpy as np

from flybrain_rf.controllers import PeakFollowerController
from flybrain_rf.fm import (
    FMDialSession, FMPanorama, RTLSDRFMScanner, detect_fm_services, find_station_peaks,
    station_features, synthetic_fm_panorama,
)


def test_station_peak_separation():
    curve = np.zeros(100)
    curve[[10, 12, 50]] = [10, 8, 7]
    peaks = find_station_peaks(curve, grid_hz=10_000, minimum_db=4, separation_hz=50_000)
    assert peaks.tolist() == [10, 50]


def test_peak_controller_approaches_strongest_fm_station():
    panorama = synthetic_fm_panorama()
    session = FMDialSession(
        panorama,
        PeakFollowerController(gain=0.7, max_step_hz=1_000_000, tolerance_hz=100_000),
        start_hz=90_000_000,
        steps=30,
        objective="volume",
    )
    rows = session.run()
    assert min(abs(r["next_error_hz"]) for r in rows) <= 100_000


def test_acquisition_stops_the_evaluation_on_first_successful_move():
    panorama = synthetic_fm_panorama()
    session = FMDialSession(
        panorama,
        PeakFollowerController(gain=1.0, max_step_hz=1_000_000, tolerance_hz=100_000),
        start_hz=panorama.target_hz("volume") - 150_000,
        steps=20,
        objective="volume",
    )
    rows = session.run()
    assert len(rows) == 1
    assert rows[-1]["metric_success"] == 1
    assert abs(rows[-1]["next_error_hz"]) <= 100_000


def test_retention_mode_uses_the_full_step_budget():
    panorama = synthetic_fm_panorama()
    session = FMDialSession(
        panorama,
        PeakFollowerController(gain=1.0, max_step_hz=1_000_000, tolerance_hz=100_000),
        start_hz=panorama.target_hz("volume") - 150_000,
        steps=4,
        objective="volume",
        stop_on_success=False,
    )
    assert len(session.run()) == 4


def test_volume_objective_can_differ_from_peak_snr():
    panorama = synthetic_fm_panorama()
    assert panorama.target_hz("volume") != panorama.target_hz("snr")
    assert panorama.target_hz("bandwidth") == panorama.target_hz("volume")


def test_secondary_sensor_activates_only_for_visual_ambiguity():
    panorama = synthetic_fm_panorama()
    session = FMDialSession(
        panorama, PeakFollowerController(), start_hz=97_750_000,
        objective="volume", ambiguity_db=3.0,
    )
    secondary = session._secondary_sensor()
    assert secondary["ambiguous"] == 1.0
    assert max(secondary["jo_left"], secondary["jo_right"]) > 0


def test_station_features_reward_width_and_integrated_power():
    narrow = np.zeros(81)
    narrow[20:23] = 10
    narrow[50:61] = 8
    bandwidth, volume = station_features(narrow, np.array([21, 55]), 10_000)
    assert bandwidth[1] > bandwidth[0]
    assert volume[1] > volume[0]


def test_weak_broad_peak_cannot_win_bandwidth_objective():
    frequencies = np.arange(50) * 12_500.0
    curve = np.zeros(50, dtype=np.float32)
    curve[10] = 12.0
    curve[30:35] = 5.0
    stations = np.array([10, 32])
    panorama = FMPanorama(
        frequencies, curve, np.clip(curve / 12.0, 0, 1), stations,
        np.array([75_000.0, 125_000.0]), np.array([100.0, 200.0]),
    )
    assert panorama.target_hz("bandwidth") == frequencies[10]
    assert panorama.target_hz("volume") == frequencies[10]


def test_legacy_panorama_is_redetected_and_rescored(tmp_path):
    path = tmp_path / "legacy.npz"
    frequencies = np.arange(80) * 12_500.0
    curve = np.zeros(80, dtype=np.float32)
    curve[20] = 12.0
    curve[50] = 5.0
    np.savez_compressed(
        path, frequencies_hz=frequencies, contrast_db=curve,
        normalized=np.clip(curve / 12.0, 0, 1),
        station_indices=np.array([20, 50]),
        occupied_bandwidth_hz=np.array([25_000.0, 125_000.0]),
        rf_volume=np.array([100.0, 1000.0]),
    )
    loaded = FMPanorama.load(path)
    assert loaded.station_indices.tolist() == [20]
    assert loaded.target_hz("volume") == frequencies[20]


def test_zero_ppm_does_not_call_incompatible_driver(monkeypatch):
    class FakeRtlSdr:
        def __init__(self, _index):
            self.closed = False

        @property
        def freq_correction(self):
            return 0

        @freq_correction.setter
        def freq_correction(self, _value):
            raise AssertionError("zero PPM must not call the driver")

        def close(self):
            self.closed = True

    monkeypatch.setitem(sys.modules, "rtlsdr", types.SimpleNamespace(RtlSdr=FakeRtlSdr))
    scanner = RTLSDRFMScanner(ppm=0)
    scanner.close()


def test_fm_service_detector_separates_stereo_and_rds_from_plain_mono():
    sample_rate = 240_000.0
    count = 65_536
    time = np.arange(count) / sample_rate
    rng = np.random.default_rng(4)

    def modulate(composite):
        return np.exp(1j * np.cumsum(composite)).astype(np.complex64)

    noise = 0.005 * rng.standard_normal(count)
    mono = 0.2 * np.sin(2 * np.pi * 1000 * time) + noise
    services = (
        mono
        + 0.1 * np.sin(2 * np.pi * 19_000 * time)
        + 0.05 * np.sin(2 * np.pi * 57_000 * time)
    )
    mono_pilot, mono_rds = detect_fm_services(modulate(mono), sample_rate)
    service_pilot, service_rds = detect_fm_services(modulate(services), sample_rate)
    assert mono_pilot < FMPanorama.STEREO_DETECTION_DB
    assert mono_rds < FMPanorama.RDS_DETECTION_DB
    assert service_pilot > FMPanorama.STEREO_DETECTION_DB
    assert service_rds > FMPanorama.RDS_DETECTION_DB


def test_services_break_a_practical_primary_metric_tie():
    frequencies = np.array([90e6, 91e6, 92e6])
    stations = np.array([0, 1, 2])
    panorama = FMPanorama(
        frequencies,
        np.array([12.0, 12.0, 12.0]),
        np.ones(3),
        stations,
        np.array([180_000.0, 180_000.0, 180_000.0]),
        np.array([1_000.0, 1_000.0, 1_000.0]),
        stereo_pilot_snr_db=np.array([0.0, 14.0, 14.0]),
        rds_subcarrier_snr_db=np.array([0.0, 0.0, 7.0]),
    )
    selection = panorama.target_selection("volume")
    assert selection["frequency_hz"] == 92e6
    assert selection["primary_tie_count"] == 3
    assert selection["service_tie_break_used"] is True


def test_services_do_not_override_a_clear_rf_volume_winner():
    frequencies = np.array([90e6, 91e6])
    panorama = FMPanorama(
        frequencies,
        np.array([12.0, 12.0]),
        np.ones(2),
        np.array([0, 1]),
        np.array([180_000.0, 180_000.0]),
        np.array([2_000.0, 1_000.0]),
        stereo_pilot_snr_db=np.array([0.0, 20.0]),
        rds_subcarrier_snr_db=np.array([0.0, 10.0]),
    )
    assert panorama.target_hz("volume") == 90e6


def test_services_do_not_override_distinguishable_peak_contrast_inside_shape_tie():
    frequencies = np.array([90e6, 91e6])
    panorama = FMPanorama(
        frequencies,
        np.array([12.0, 11.0]),
        np.ones(2),
        np.array([0, 1]),
        np.array([180_000.0, 180_000.0]),
        np.array([1_000.0, 1_000.0]),
        stereo_pilot_snr_db=np.array([0.0, 20.0]),
        rds_subcarrier_snr_db=np.array([0.0, 10.0]),
    )
    selection = panorama.target_selection("volume")
    assert selection["frequency_hz"] == 90e6
    assert selection["rf_signature_tie_count"] == 1
    assert selection["service_tie_break_used"] is False


def test_service_measurements_survive_panorama_round_trip(tmp_path):
    panorama = synthetic_fm_panorama()
    path = tmp_path / "services.npz"
    panorama.save(path)
    loaded = FMPanorama.load(path)
    assert np.array_equal(
        loaded.stereo_pilot_snr_db, panorama.stereo_pilot_snr_db,
    )
    assert np.array_equal(
        loaded.rds_subcarrier_snr_db, panorama.rds_subcarrier_snr_db,
    )


def test_rtl_service_probe_restores_panorama_sample_rate():
    class FakeSdr:
        def __init__(self):
            self.sample_rate = 2_400_000.0
            self.center_freq = 0.0

        def read_samples(self, count):
            if count == 8192:
                return np.ones(count, dtype=np.complex64)
            time = np.arange(count) / self.sample_rate
            composite = (
                0.1 * np.sin(2 * np.pi * 19_000 * time)
                + 0.05 * np.sin(2 * np.pi * 57_000 * time)
            )
            return np.exp(1j * np.cumsum(composite)).astype(np.complex64)

    scanner = object.__new__(RTLSDRFMScanner)
    scanner.sample_rate = 2_400_000.0
    scanner.sdr = FakeSdr()
    panorama = FMPanorama(
        np.array([100e6]), np.array([15.0]), np.array([1.0]), np.array([0]),
        np.array([180_000.0]), np.array([1_000.0]),
    )
    probed = scanner.probe_services(panorama)
    assert scanner.sdr.sample_rate == 2_400_000.0
    assert probed.stereo_pilot_snr_db[0] > FMPanorama.STEREO_DETECTION_DB
    assert probed.rds_subcarrier_snr_db[0] > FMPanorama.RDS_DETECTION_DB


def test_long_rtl_capture_is_split_into_windows_safe_usb_reads():
    class SizeLimitedSdr:
        def __init__(self):
            self.calls = []

        def read_samples(self, count):
            assert count <= 262_144
            self.calls.append(count)
            return np.zeros(count, dtype=np.complex64)

    scanner = object.__new__(RTLSDRFMScanner)
    scanner.sdr = SizeLimitedSdr()
    samples = scanner._read_samples_chunked(2_097_152)
    assert len(samples) == 2_097_152
    assert scanner.sdr.calls == [262_144] * 8
