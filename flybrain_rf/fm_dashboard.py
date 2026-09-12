"""Panoramic FM dial with a moving fly marker and neural telemetry."""

from __future__ import annotations

from pathlib import Path

import numpy as np


def run_fm_dashboard(session, screenshot: str | Path | None = None,
                     source_label: str = "Measured", frame_delay: float = 0.08) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("install the GUI extra: pip install -e .[gui]") from exc

    p = session.panorama
    mhz = p.frequencies_hz / 1e6
    plt.ion()
    fig = plt.figure(figsize=(13, 7), facecolor="#071018")
    grid = fig.add_gridspec(2, 2, width_ratios=(3.4, 1.15))
    ax_band = fig.add_subplot(grid[0, 0])
    ax_eye = fig.add_subplot(grid[1, 0])
    ax_neural = fig.add_subplot(grid[:, 1])
    for ax in (ax_band, ax_eye, ax_neural):
        ax.set_facecolor("#071018")
        ax.tick_params(colors="#9db0c0")
        for spine in ax.spines.values():
            spine.set_color("#29404f")

    ax_band.fill_between(mhz, p.contrast_db, color="#30d5c8", alpha=0.28)
    ax_band.plot(mhz, p.contrast_db, color="#30d5c8", linewidth=1.2)
    for i in p.station_indices:
        ax_band.axvline(mhz[i], color="#ffc857", alpha=0.18, linewidth=1)
    target_mhz = p.target_hz(session.objective) / 1e6
    ax_band.axvline(
        target_mhz, color="#ff4fa3", alpha=0.75, linewidth=1.4,
        linestyle="--", label=f"evaluation target (hidden): {session.objective} + tie-break",
    )
    stereo, rds = p.service_components()
    station_mhz = p.frequencies_hz[p.station_indices] / 1e6
    station_power = p.contrast_db[p.station_indices]
    if np.any(stereo > 0):
        ax_band.scatter(
            station_mhz[stereo > 0], station_power[stereo > 0], marker="^", s=30,
            color="#8be9fd", label="19 kHz stereo pilot", zorder=4,
        )
    if np.any(rds > 0):
        ax_band.scatter(
            station_mhz[rds > 0], station_power[rds > 0], marker="s", s=24,
            facecolors="none", edgecolors="#bd93f9", label="57 kHz RDS channel", zorder=4,
        )
    ax_band.legend(facecolor="#071018", edgecolor="#29404f", labelcolor="white")
    body, = ax_band.plot([session.position_hz / 1e6], [p.contrast_db.max() * 1.12],
                         marker="o", markersize=9, color="#f7f7f2", zorder=5)
    wing_l, = ax_band.plot([], [], marker="o", markersize=10, markerfacecolor="none",
                           markeredgecolor="#8be9fd", alpha=0.8, zorder=4)
    wing_r, = ax_band.plot([], [], marker="o", markersize=10, markerfacecolor="none",
                           markeredgecolor="#8be9fd", alpha=0.8, zorder=4)
    ax_band.set_ylim(min(-1, p.contrast_db.min()), p.contrast_db.max() * 1.25)
    ax_band.set_xlim(mhz[0], mhz[-1])
    ax_band.set_ylabel("relative power / dB", color="#cbd7df")
    ax_band.set_title(
        f"{source_label} FM panorama and simulated fly position",
        color="white",
    )

    eye = ax_eye.imshow(np.zeros((256, 892)), aspect="auto", cmap="turbo", vmin=0, vmax=1)
    ax_eye.axvline(446, color="white", alpha=0.6, linewidth=1)
    ax_eye.set_yticks([])
    ax_eye.set_title("Egocentric visual stimulus presented to the connectome", color="white")
    ax_eye.set_xlabel("lower frequency  ←     →  higher frequency", color="#cbd7df")

    labels = ["DNa02 L", "DNa02 R", "DNa01 L", "DNa01 R", "MDN", "DNp09"]
    keys = ["steer_L", "steer_R", "fwd_L", "fwd_R", "back", "stop"]
    bars = ax_neural.barh(labels, [0] * 6, color="#30d5c8")
    ax_neural.set_xlim(0, 500)
    ax_neural.set_xlabel("spikes/s", color="#cbd7df")
    ax_neural.set_title("Neural output", color="white")
    status = fig.text(0.5, 0.012, "", ha="center", color="white", fontsize=9)
    fig.suptitle("FlyBrain FM Dial — RTL-SDR Blog V4", color="white", fontsize=16)
    fig.tight_layout(rect=(0, 0.065, 1, 0.96))

    for _ in range(session.steps):
        if not plt.fignum_exists(fig.number):
            break
        row = session.step()
        x = row["next_position_hz"] / 1e6
        y = p.contrast_db.max() * 1.12
        body.set_data([x], [y])
        wing_l.set_data([x - 0.055], [y + p.contrast_db.max() * 0.015])
        wing_r.set_data([x + 0.055], [y + p.contrast_db.max() * 0.015])
        eye.set_data(session.retina)
        for bar, key in zip(bars, keys):
            bar.set_width(float(row.get(key, 0.0)))
        status.set_text(
            f"position {row['position_hz']/1e6:.3f} MHz   "
            f"move {row['delta_hz']/1000:+.0f} kHz   "
            f"distance to target {abs(row['error_hz'])/1000:.0f} kHz   "
            f"DNp09 lock {bool(row.get('dnp09_lock', 0))}\n"
            f"JO shape L/R {row.get('jo_left_drive', 0):.0f}/{row.get('jo_right_drive', 0):.0f} Hz   "
            f"JO-A stereo L/R {row.get('jo_stereo_left_drive', 0):.0f}/{row.get('jo_stereo_right_drive', 0):.0f} Hz   "
            f"JO-B RDS L/R {row.get('jo_rds_left_drive', 0):.0f}/{row.get('jo_rds_right_drive', 0):.0f} Hz"
        )
        fig.canvas.draw_idle()
        fig.canvas.flush_events()
        plt.pause(max(0.001, float(frame_delay)))
        if session.stop_on_success and row["metric_success"]:
            status.set_text(
                status.get_text() + "\nEvaluation acquisition: within ±100 kHz; run stopped"
            )
            fig.canvas.draw_idle()
            fig.canvas.flush_events()
            break

    plt.ioff()
    if screenshot:
        target = Path(screenshot)
        target.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(target, dpi=160, facecolor=fig.get_facecolor())
    if plt.fignum_exists(fig.number):
        plt.show()
