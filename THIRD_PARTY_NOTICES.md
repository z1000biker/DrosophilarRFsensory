# Third-party data and software

This repository contains original integration, RF-processing, controller,
visualisation and experiment code. It depends on separately distributed
software and data whose licences remain independent of this repository's MIT
License.

## flycoinrh

The connectome adapter imports the `FlyBrain` and `FlyEye` implementation from
[`fruitflydev/flycoinrh`](https://github.com/fruitflydev/flycoinrh). The setup
script may clone that project next to this repository, but its source is not
vendored here. Consult the upstream repository for its current licence,
authorship, installation requirements and scientific assumptions.

## MaleCNS connectome

The adult male *Drosophila melanogaster* central nervous system data are
downloaded separately from the
[`flyem-male-cns` public dataset](https://male-cns.janelia.org/download/).
The dataset is CC BY 4.0 and is credited by its publishers to the relevant
HHMI Janelia FlyEM, Cambridge Connectomics Group, Google Research and wider
MaleCNS collaboration. The generated `graph.npz` is a transformed local build
artifact and is deliberately excluded from this repository.

When publishing figures, recordings, results or derivative data, retain the
dataset attribution and cite the primary MaleCNS publication:

> *Sexual dimorphism in the complete Drosophila male central nervous system
> connectome*. Cell (2026). <https://doi.org/10.1016/j.cell.2026.08.015>

## RTL-SDR and Python dependencies

RTL-SDR hardware access uses `pyrtlsdr` and a compatible native `rtlsdr.dll`.
RTL-SDR Blog V4 requires an updated V4-capable driver; see the
[`RTL-SDR Blog V4 users guide`](https://www.rtl-sdr.com/V4/). Python packages
listed in `pyproject.toml` retain their respective licences. This notice is an
attribution summary, not a replacement for those licence texts.
