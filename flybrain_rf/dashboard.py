"""Live, honest display of RF input, tuning motion and neural outputs."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .experiment import ExperimentSession, summarize


def run_dashboard(source, controller, config, output_csv: str | Path,
                  screenshot: str | Path | None = None) -> list[dict]:
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("install the GUI extra: pip install -e .[gui]") from exc

    session = ExperimentSession(source, controller, config)
    plt.ion()
    fig = plt.figure(figsize=(13, 7), facecolor="#071018")
    grid = fig.add_gridspec(2, 2, width_ratios=(3.3, 1.2), height_ratios=(2.2, 1.0))
    ax_rf = fig.add_subplot(grid[0, 0])
    ax_path = fig.add_subplot(grid[1, 0])
    ax_neural = fig.add_subplot(grid[:, 1])
    for ax in (ax_rf, ax_path, ax_neural):
        ax.set_facecolor("#071018")
        ax.tick_params(colors="#9db0c0")
        for spine in ax.spines.values():
            spine.set_color("#29404f")

    image = ax_rf.imshow(
        np.zeros((256, 892)), aspect="auto", origin="upper", cmap="turbo",
        vmin=0, vmax=1,
    )
    ax_rf.axvline(446, color="white", alpha=0.65, linewidth=1)
    ax_rf.set_title("RF spectrum presented to the visual system", color="white")
    ax_rf.set_xlabel("lower frequency  ←     →  higher frequency", color="#cbd7df")
    ax_rf.set_yticks([])

    path_line, = ax_path.plot([], [], color="#30d5c8", linewidth=2)
    peak_line, = ax_path.plot([], [], color="#ffbf46", linewidth=1, alpha=0.85)
    ax_path.set_title("Receiver tuning and estimated signal frequency", color="white")
    ax_path.set_xlabel("step", color="#cbd7df")
    ax_path.set_ylabel("MHz", color="#cbd7df")
    ax_path.ticklabel_format(axis="y", style="plain", useOffset=False)

    labels = ["DNa02 L", "DNa02 R", "DNa01 L", "DNa01 R", "MDN", "DNp09"]
    keys = ["steer_L", "steer_R", "fwd_L", "fwd_R", "back", "stop"]
    bars = ax_neural.barh(labels, [0] * len(labels), color="#30d5c8")
    ax_neural.set_xlim(0, 500)
    ax_neural.set_xlabel("spikes/s", color="#cbd7df")
    ax_neural.set_title("Descending neurons", color="white")
    status = fig.text(0.52, 0.012, "", ha="center", color="white", fontsize=10)
    fig.suptitle("FlyBrain RF Explorer — receive only", color="white", fontsize=16)
    fig.tight_layout(rect=(0, 0.035, 1, 0.96))

    try:
        for _ in range(config.steps):
            if not plt.fignum_exists(fig.number):
                break
            row = session.step()
            image.set_data(session.retina)
            x = [r["step"] for r in session.rows]
            centres = [r["centre_hz"] / 1e6 for r in session.rows]
            peaks = [r["peak_absolute_hz"] / 1e6 for r in session.rows]
            path_line.set_data(x, centres)
            peak_line.set_data(x, peaks)
            ax_path.relim()
            ax_path.autoscale_view()
            for bar, key in zip(bars, keys):
                bar.set_width(float(row.get(key, 0.0)))
            status.set_text(
                f"LO {row['centre_hz']/1e6:.6f} MHz   "
                f"peak {row['peak_absolute_hz']/1e6:.6f} MHz   "
                f"move {row['delta_hz']:+.0f} Hz   SNR* {row['snr_db']:.1f} dB   "
                f"controller lock {bool(row['controller_lock'])}"
            )
            fig.canvas.draw_idle()
            fig.canvas.flush_events()
            plt.pause(0.001)
    finally:
        session.close(output_csv)
        plt.ioff()
    if screenshot:
        target = Path(screenshot)
        target.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(target, dpi=160, facecolor=fig.get_facecolor())
    print(summarize(session.rows))
    if plt.fignum_exists(fig.number):
        plt.show()
    return session.rows
