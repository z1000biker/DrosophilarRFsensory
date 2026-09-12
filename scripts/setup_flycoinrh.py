"""Fetch upstream code/data and build graph.npz without hiding attribution."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
import urllib.request


BASE = (
    "https://storage.googleapis.com/flyem-male-cns/v1.0/"
    "connectome-data/flat-connectome"
)
REVISION = "87ef3bc6094442bb405f4d8a3b9b17110900ff26"
FILES = {
    "body-annotations-male-cns-v1.0-minconf-0.5.feather": "body-annotations.feather",
    "body-neurotransmitters-male-cns-v1.0.feather": "body-neurotransmitters.feather",
    "connectome-weights-male-cns-v1.0-minconf-0.5.feather": "connectome-weights.feather",
}


def download(url: str, destination: Path) -> None:
    if destination.exists():
        print(f"exists: {destination}")
        return
    part = destination.with_suffix(destination.suffix + ".part")
    start = part.stat().st_size if part.exists() else 0
    request = urllib.request.Request(url)
    if start:
        request.add_header("Range", f"bytes={start}-")
    print(f"download: {url}\n      -> {destination}")
    response = urllib.request.urlopen(request)
    # A server that ignores Range returns 200. Appending that response would
    # silently corrupt a resumed 1.1 GB Feather file.
    mode = "ab" if start and getattr(response, "status", None) == 206 else "wb"
    with response, part.open(mode) as handle:
        while chunk := response.read(8 * 1024 * 1024):
            handle.write(chunk)
            print(f"  {handle.tell() / (1024**2):.0f} MiB", end="\r", flush=True)
    part.replace(destination)
    print()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--path", default="../flycoinrh")
    p.add_argument("--skip-install", action="store_true")
    a = p.parse_args()
    root = Path(a.path).resolve()
    created = not root.exists()
    if created:
        subprocess.run(
            ["git", "clone", "https://github.com/fruitflydev/flycoinrh.git", str(root)],
            check=True,
        )
        subprocess.run(["git", "checkout", REVISION], cwd=root, check=True)
    else:
        current = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True,
            capture_output=True, text=True,
        ).stdout.strip()
        if current != REVISION:
            print(f"warning: existing flycoinrh is {current}, tested revision is {REVISION}")
    if not a.skip_install:
        subprocess.run([
            sys.executable, "-m", "pip", "install",
            "numpy==2.4.2", "scipy==1.17.1", "pandas==3.0.1", "pyarrow==23.0.1",
        ], check=True)
    data = root / "data"
    data.mkdir(exist_ok=True)
    for remote, local in FILES.items():
        download(f"{BASE}/{remote}", data / local)
    subprocess.run([sys.executable, str(root / "build_graph.py")], cwd=root, check=True)


if __name__ == "__main__":
    main()
