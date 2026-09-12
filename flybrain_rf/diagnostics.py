"""Read-only installation checks."""

from __future__ import annotations

from pathlib import Path
import importlib
import platform

import numpy as np


def run_diagnostics(flycoinrh_path: str | Path, graph_path: str | Path,
                    annotations_path: str | Path, pluto: dict | None = None) -> dict:
    modules = {}
    for name in ("numpy", "scipy", "pandas", "pyarrow"):
        try:
            module = importlib.import_module(name)
            modules[name] = {"ok": True, "version": getattr(module, "__version__", "unknown")}
        except Exception as exc:
            modules[name] = {"ok": False, "error": str(exc)}
    root = Path(flycoinrh_path)
    files = {
        "flycoinrh": root.exists(),
        "flysim.py": (root / "flysim.py").exists(),
        "flyeye.py": (root / "flyeye.py").exists(),
        "graph.npz": Path(graph_path).exists(),
        "body-annotations.feather": Path(annotations_path).exists(),
    }
    report = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "modules": modules,
        "files": files,
        "ready_for_connectome": all(files.values()) and all(x["ok"] for x in modules.values()),
    }
    if files["graph.npz"]:
        try:
            types = np.asarray(np.load(graph_path, allow_pickle=False)["types"]).astype(str)
            report["annotated_populations"] = {
                name: int(np.count_nonzero(types == name))
                for name in ("L1", "L2", "DNa02", "DNa01", "MDN", "DNp09")
            }
            report["annotated_populations"]["JO-A_or_JO-B"] = int(
                np.count_nonzero(
                    np.char.startswith(types, "JO-A") | np.char.startswith(types, "JO-B")
                )
            )
        except Exception as exc:
            report["annotated_populations"] = {"ok": False, "error": str(exc)}
    if pluto is not None:
        try:
            from .dsp import analyse_iq
            from .sources import PlutoIQSource
            source = PlutoIQSource(
                pluto["uri"], pluto["sample_rate"], pluto["block_size"],
                pluto["bandwidth"], pluto["gain_db"],
            )
            try:
                iq = source.read(pluto["centre_hz"])
                spectrum = analyse_iq(iq, pluto["sample_rate"])
                report["pluto_rx"] = {
                    "ok": True,
                    "uri": pluto["uri"],
                    "samples": len(iq),
                    "centre_hz": pluto["centre_hz"],
                    "sample_rate": pluto["sample_rate"],
                    "peak_offset_hz": spectrum.peak_offset_hz,
                    "spectral_contrast_db": spectrum.snr_db,
                }
            finally:
                source.close()
        except Exception as exc:
            report["pluto_rx"] = {"ok": False, "error": str(exc)}
    return report
