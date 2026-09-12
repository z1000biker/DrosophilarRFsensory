# FlyBrain RF Explorer

**A connectome-driven virtual embodied agent that navigates a real radio-frequency environment.**

FlyBrain RF Explorer connects a reconstructed adult male *Drosophila
melanogaster* central nervous system to radio spectrum measurements. An
RTL-SDR Blog V4 scans the 87.5–108 MHz broadcast-FM band. The resulting RF
panorama is rendered as a visual scene and presented through the 892
retinotopic optic-lobe columns used by
[`fruitflydev/flycoinrh`](https://github.com/fruitflydev/flycoinrh). Activity
in anatomically annotated descending neurons moves a virtual receiver across
the dial. When visually similar stations remain ambiguous, RF-derived
bandwidth, integrated power, stereo-pilot and RDS measurements are injected
through left/right Johnston's-organ populations.

The experiment asks a deliberately unusual but testable question:

> Can a nervous-system graph reconstructed from a fruit fly acquire a radio
> station when radio spectrum is substituted for the sensory world in which
> that graph normally acts?

This is not a trained radio classifier and it is not a conventional optimiser
hidden behind a fly animation. The `multisensory` controller obtains its tuning
direction from the simulated connectome's DNa02 left/right activity. The
station used for evaluation is withheld from the controller. Every run writes
the sensory inputs, neural outputs, actions and external evaluation result to
CSV so the biological claim can be separated from the engineered interface.

![Measured FM panorama, connectome stimulus and neural output at successful evaluation acquisition](docs/assets/fm_multisensory_acquisition.png)

The dashboard above records a measured-panorama run that entered the declared
±100 kHz acquisition region around the hidden 95.2 MHz target after 33 actions.
It is a preliminary single-run observation, not yet a comparative benchmark.

## What kind of entity is this?

The most accurate short description is **a connectome-driven virtual embodied
agent operating in an RF-derived sensory environment**. It is also reasonable
to call it a **biomimetic connectome-based artificial agent**, provided that
“biomimetic” is not mistaken for “biologically complete”.

The agent is *embodied* in the operational sense used in embodied cognition
and autonomous-agent research: it has a position, receives observations from
an environment relative to that position, produces actions that alter the
position, and receives a new observation as a consequence. Its body is a
virtual radio dial rather than a mechanical animal. Its environment is a
measured RF panorama rather than air, light and odour. Its controller is
constrained by an anatomical connectivity graph derived from one real male
fly CNS.

It is **not**:

- a living organism, biological robot, chimera or cyborg;
- a digital twin of an individual fly;
- a complete physiological simulation of a fly brain;
- evidence that the simulation has awareness, intention or subjective
  experience;
- a machine-learning model trained to recognise FM stations;
- proof that a biological fly can sense radio frequency energy.

Electron microscopy supplies morphology and synaptic connectivity, not the
complete time-varying physiological state of the animal. The simulation uses
simplified leaky integrate-and-fire dynamics, predicted neurotransmitter signs
and engineered sensory transduction. Terms such as “the fly sees”, “moves” or
“chooses” are convenient descriptions of the closed loop; they are not claims
that the software recreates the animal as an organism. A fuller treatment is
in [`docs/ENTITY_AND_ETHICS.md`](docs/ENTITY_AND_ETHICS.md).

## Why build it?

Most connectome demonstrations preserve the original sensory modality: images
are shown to visual circuits and motor outputs move a cursor or a robot. This
project deliberately changes the modality while preserving the closed-loop
structure. Frequency becomes horizontal visual position, recent spectra become
an egocentric scene, neural left/right asymmetry becomes tuning direction, and
the next spectrum depends on the resulting action.

That makes the project useful for three kinds of investigation:

1. **Cross-modal embodiment.** It tests what happens when measured biological
   wiring is placed in an environment its animal never evolved to encounter.
2. **Connectome-based control.** It measures whether anatomical pathways can
   produce useful closed-loop behaviour without training a task-specific
   neural network.
3. **Scientific claim discipline.** It records which parts come from biology,
   which parts were engineered, and which outcomes are judged externally.

The work began from the public `flycoinrh` implementation and its invitation to
fork the connectome, give it another environment and try another readout. This
repository replaces the web page with an RF world and the browser cursor with
a receiver position. It does not reproduce the cryptocurrency, wallet or web
automation components of the upstream project.

## System at a glance

```text
RTL-SDR Blog V4
        │ complex IQ samples
        ▼
FM panorama: contrast, occupied bandwidth, RF volume,
             19 kHz stereo pilot, 57 kHz RDS channel
        │
        ├──────────────► external evaluator (target remains hidden)
        │
        ▼
892-column egocentric retinal image + bilateral JO drive
        │
        ▼
165,122-neuron MaleCNS-derived LIF simulation
        │
        ▼
DNa02 L/R ──► signed tuning action ──► new virtual dial position
DNp09      ──► separately reported neural lock hypothesis
```

The main FM experiment replays a saved panorama after scanning. This matters:
all controllers can receive the same measured environment, and repeated
connectome runs do not require repeated hardware scans.

## The biological substrate

The upstream simulation builds a sparse graph from the MaleCNS v1.0 dataset.
The graph used here contains **165,122 traced neurons** and **10,228,000
non-zero signed edges** after the upstream filtering and neurotransmitter-sign
procedure. The public MaleCNS resource is a synaptic-resolution reconstruction
of an adult male fruit fly central nervous system, including central brain,
optic lobes and ventral nerve cord. The broader published dataset reports more
than 166,000 neurons; the 165,122 figure is the traced-neuron subset retained by
the pinned `flycoinrh` graph builder, not a competing estimate.

The principal populations used by this project are:

| Population | Biological annotation | Use in this experiment |
|---|---|---|
| L1/L2 via `FlyEye` | early visual pathway | receives the RF-derived retinal image |
| DNa02 L/R | descending steering-related population | signed frequency movement |
| DNa01 L/R | forward-walking-related population | recorded as telemetry |
| MDN | Moonwalker descending neurons | recorded as backward-drive telemetry |
| DNp09 | stopping-related descending population | experimental neural-lock readout; not trusted as acquisition ground truth |
| JO-A L/R | Johnston's-organ afferents, largely auditory | RF shape and stereo-pilot salience |
| JO-B L/R | Johnston's-organ afferents, auditory/wind/gravity annotations | RF shape and RDS-channel salience |

MaleCNS sensory afferents have their cell bodies outside the reconstructed CNS.
Their side is therefore read from `rootSide`, not the empty `somaSide` field.
In the pinned annotation release the traced JO populations used by the selector
contain 50 JO-A and 89 JO-B neurons distributed bilaterally.

## The radio front end

The **RTL-SDR Blog V4** is a receive-only software-defined radio based on the
RTL2832U demodulator and an R828D tuner. “Software-defined” means that the
hardware converts a selected RF band into digital in-phase and quadrature
samples; filtering, spectral analysis and FM-baseband inspection are then
performed in software. This project does not transmit and does not modify the
receiver firmware.

The V4 requires a compatible `rtlsdr.dll` on Windows. An older generic driver
may detect the USB device while returning corrupted signals or missing V4
functions. Follow the manufacturer-maintained
[RTL-SDR Blog V4 guide](https://www.rtl-sdr.com/V4/) when installing the
driver. The Python interface is pinned to `pyrtlsdr==0.2.93`; long captures are
split into 262,144-sample USB reads to avoid oversized synchronous transfers on
Windows.

## What the receiver measures

The scanner covers 87.5–108 MHz with overlapping 2.4 MS/s captures and stitches
them onto a 12.5 kHz frequency grid. It removes DC per FFT frame, applies a Hann
window, averages power spectra in linear units and downweights the edges of
each tuner segment. A 120 kHz moving average produces the visual panorama.

Candidate stations are local maxima at least 6 dB above the panorama baseline
and separated by at least 150 kHz. For each candidate:

- **contrast** is peak spectral contrast relative to the panorama baseline;
- **occupied bandwidth** is the interval containing 95% of baseline-subtracted
  power inside a ±125 kHz analysis window, after a 3 dB local threshold;
- **RF volume** is the integral of that excess linear power over frequency;
- **stereo-pilot margin** compares the 19 kHz line with neighbouring
  composite-baseband bins;
- **RDS margin** compares mean power around 57 kHz with adjacent guard bands.

The program detects the presence of the 57 kHz RDS subcarrier. It does **not**
decode RDS groups, station names, programme identifiers or RadioText.
Likewise, the 19 kHz result indicates a stereo pilot; it is not an audio-quality
assessment.

## How a target station is defined

The experiment supports three external objectives:

| Objective | Primary ranking |
|---|---|
| `snr` | highest peak contrast |
| `bandwidth` | largest 95% occupied bandwidth among candidates with at least 8 dB contrast |
| `volume` | largest integrated excess linear RF power among candidates with at least 8 dB contrast |

For `volume` and `bandwidth`, candidates within 3% of the best primary value
enter the first tie window. They must also be within 0.25 dB of the best peak
contrast among that set before stereo/RDS information may break the tie. For
`snr`, the primary tie window is 0.25 dB. A station with both detected services
ranks above one with one service; measured service margins break equal service
counts. Remaining equality falls back to exact RF contrast and finally the
lowest frequency, making synthetic equality deterministic.

This selection produces the **evaluation target**. The target frequency is not
passed to the connectome controller. It is used to measure acquisition after
each action. The default acquisition run stops when the resulting position
first enters ±100 kHz of the evaluation target. This is reported as
`evaluation_acquired`; it must not be described as a DNp09 decision. Use
`--continue-after-acquisition` for a retention experiment that consumes the
entire step budget.

## Sensory substitution

### Visual channel

At each virtual position the panorama is sampled egocentrically: lower
frequencies lie to the left and higher frequencies to the right. The 1-D curve
is resampled to 892 columns and accumulated into a 256-row time-persistent
image. `FlyEye` then performs the anatomical hex-column sampling and injects
activity through the fly visual pathway. The 892-pixel width is an interface
alignment, not a claim that one RF bin equals one neuron.

### Johnston's-organ channel

When the strongest-looking candidates are visually ambiguous, the software
constructs bilateral auxiliary salience from RF shape and service features.
Stations below the visual ambiguity window cannot enter this channel. Relative
station position determines left/right drive. Stereo salience is supplied to
JO-A and RDS salience to JO-B, up to 180 Hz external drive.

This mapping is an **engineered sensory substitution**. Johnston's organ is a
mechanosensory structure in a real fly; it is not an RF detector. The project
does not claim biological homology between a 19 kHz FM pilot and JO-A, or
between RDS and JO-B. These populations provide anatomically real input routes
for two distinguishable synthetic sensory qualities.

## Action and acquisition

DNa02 steering is calculated as:

```text
turn = clip((DNa02_R - DNa02_L) / 450, -1, 1)
```

The actuator applies exponential smoothing, a deadband and bounded minimum and
maximum tuning steps. `polarity` defines which anatomical side corresponds to
increasing RF frequency because the radio axis has no biological left/right
orientation. Polarity must be calibrated or declared before comparative runs.

The external evaluator and neural lock are intentionally distinct:

- `metric_success` / `evaluation_acquired`: the post-action receiver position
  lies within ±100 kHz of the hidden evaluation target;
- `controller_lock` / `dnp09_lock`: DNp09 exceeded the configured firing-rate
  threshold.

Initial measurements showed that DNp09 did not reliably indicate FM
acquisition. The software therefore records it but does not relabel it as
success. This negative result is part of the experiment, not an installation
failure.

## Quick start on Windows

Requirements:

- Windows 10 or 11, 64-bit;
- Python 3.12;
- Git;
- RTL-SDR Blog V4 with a V4-compatible WinUSB/`rtlsdr.dll` installation;
- at least 5 GB of free disk space for source data, the built graph and
  temporary files;
- sufficient RAM to load the sparse 165,122-neuron graph.

PowerShell may block unsigned local scripts. Permit only the current process:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Install the project and run the tests:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[rtl,gui,test,connectome]"
.\.venv\Scripts\python.exe -m pytest -q
```

### 1. Prove the software path without radio hardware

```powershell
.\run_fm_synthetic.ps1
```

This exercises panorama generation, target selection, plotting and CSV output.
It does not validate the RTL-SDR or connectome.

### 2. Scan the real FM band

```powershell
.\run_fm_rtl.ps1 -ScanOnly
```

The command creates `results\fm_panorama.npz`, lists all candidates and probes
qualified stations for stereo and RDS. It does not load the connectome.

For a longer panorama capture while retaining safe USB transfer sizes:

```powershell
.\.venv\Scripts\python.exe -m flybrain_rf.fm_cli --source rtl --scan-only `
  --sample-rate 2400000 --block-size 2097152 `
  --panorama results\fm_panorama_long.npz
```

### 3. Download and build the connectome

The next command downloads approximately 1.16 GB from the official MaleCNS
bucket. Partial downloads use `.part` files and resume when the server honours
byte ranges.

```powershell
.\.venv\Scripts\python.exe .\scripts\setup_flycoinrh.py `
  --path ..\flycoinrh --skip-install
```

Expected final line:

```text
wrote ...\flycoinrh\build\graph.npz
```

The setup script pins upstream revision
`87ef3bc6094442bb405f4d8a3b9b17110900ff26` and downloads data from the official
MaleCNS v1.0 `connectome-data/flat-connectome/` directory.

### 4. Run the connectome acquisition experiment

```powershell
.\.venv\Scripts\python.exe -m flybrain_rf.fm_cli `
  --source file --controller multisensory --objective volume `
  --panorama results\fm_panorama_long.npz --flycoinrh-path ..\flycoinrh `
  --steps 100 --sim-steps 100 `
  --output results\fm_multisensory_acquisition.csv `
  --screenshot results\fm_multisensory_acquisition.png
```

For the normal scan, replace the panorama argument with
`results\fm_panorama.npz`.

The plot remains open after acquisition so the final state can be inspected.
Close the figure window to save the screenshot and print the JSON summary.

### 5. Run a retention experiment

```powershell
.\.venv\Scripts\python.exe -m flybrain_rf.fm_cli `
  --source file --controller multisensory --objective volume `
  --panorama results\fm_panorama_long.npz --flycoinrh-path ..\flycoinrh `
  --steps 100 --sim-steps 100 --continue-after-acquisition `
  --no-gui --output results\fm_multisensory_retention.csv
```

Retention and acquisition answer different questions. A run may acquire the
target once and subsequently drift away.

## Output files

### Panorama (`.npz`)

The saved panorama contains the frequency grid, contrast curve, normalized
visual input, candidate indices, occupied bandwidth, RF volume, linear power,
stereo-pilot margins, RDS margins and a metric-schema version.

### Trajectory (`.csv`)

Each row contains one observation-action transition. Important fields include:

| Field | Meaning |
|---|---|
| `position_hz` | receiver position before the action |
| `next_position_hz` | position after the action |
| `error_hz` | evaluation-target error before the action |
| `next_error_hz` | evaluation-target error after the action |
| `delta_hz` | connectome-derived tuning action |
| `metric_success` | external post-action acquisition test |
| `steer_L`, `steer_R` | DNa02 firing-rate outputs |
| `stop`, `dnp09_lock` | DNp09 activity and threshold result |
| `jo_*_drive` | engineered JO sensory inputs |
| `jo_*_neurons` | selected anatomical population sizes |

### Summary (`stdout` JSON)

The summary reports the target, initial and final frequency, post-action
minimum error, first success step, executed steps, acquisition state, stop
reason and any DNp09 lock steps.

## Baselines and claims

Available controllers are:

- `multisensory`: visual connectome plus JO-A/JO-B RF-derived inputs;
- `fly`: visual connectome only;
- `random`: bounded random walk;
- `peak`: direct spectral peak follower and explicit oracle baseline;
- `hill`: available in the narrow-carrier branch as a blind SNR hill climber.

A single successful run is a demonstration, not evidence of general
performance. Report repeated trials with fixed panoramas, declared starting
positions, identical budgets and fixed seeds. At minimum report acquisition
rate, time to first acquisition, minimum error, false DNp09 locks and retention
time. The direct `peak` controller may verify the environment but must not be
presented as a fair biological baseline.

See [`docs/EXPERIMENTAL_PROTOCOL.md`](docs/EXPERIMENTAL_PROTOCOL.md) for the
recommended evaluation design and [`docs/TECHNICAL_MANUAL.md`](docs/TECHNICAL_MANUAL.md)
for implementation details.

## Optional PlutoSDR branch

The repository retains an earlier narrow-carrier experiment for synthetic IQ,
saved IQ and Analog Devices PlutoSDR receive mode. It is separate from the
broadcast-FM panorama controller.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[pluto,gui,audio]"

flybrain-rf --mode pluto --controller fly --gui `
  --uri ip:192.168.2.1 --centre-hz 436000000 `
  --sample-rate 2400000 --bandwidth 2400000 --gain-db 20 `
  --search-min-hz 435500000 --search-max-hz 436500000 `
  --flycoinrh-path ..\flycoinrh --steps 100 `
  --output results\fly-pluto.csv
```

The Pluto branch is receive-only. Optional fixed-LO audio export produces a
48 kHz mono WAV for external WSJT-X testing. A successful FT8 decode is an
external outcome and is never supplied as a hidden steering command.

## Repository map

```text
flybrain_rf/
  fm.py                 FM scanning, metrics, target selection and dial session
  fm_cli.py             broadcast-FM command-line interface
  fm_dashboard.py       English live dashboard
  controllers.py        connectome and baseline controllers
  dsp.py                FFT and 892-column retinal renderer
  sources.py            synthetic, saved-IQ and Pluto sources
  experiment.py         narrow-carrier runner and telemetry
  benchmark.py          paired synthetic benchmarks
  diagnostics.py        read-only environment checks
scripts/
  setup_flycoinrh.py    pinned upstream/data setup and graph build
docs/
  TECHNICAL_MANUAL.md
  EXPERIMENTAL_PROTOCOL.md
  ENTITY_AND_ETHICS.md
  WINDOWS_SETUP.md
tests/                   deterministic unit and integration-level tests
```

## Reproducibility and limitations

- The panorama is a receiver measurement, not a calibrated field-strength
  survey. Antenna response, tuner gain, local interference and scan time affect
  it.
- `contrast_db` is spectral contrast, not a calibrated RF SNR in a specified
  measurement bandwidth.
- The connectome is structural. Synaptic dynamics, neuromodulation, sensory
  receptor physics and individual physiological state are simplified or absent.
- Stereo and RDS are synthetic qualities at the neural interface, not natural
  Johnston's-organ stimuli.
- The evaluation target is algorithmically defined from the saved panorama.
  “Best station” therefore always means best under the declared objective.
- DNp09 is an experimental readout. Current observations do not support using
  it as a reliable FM-lock detector.
- No result from one local FM scan establishes a general property of
  *Drosophila* neural computation.

## Sources, attribution and licences

- `flycoinrh` code and interface design:
  [fruitflydev/flycoinrh](https://github.com/fruitflydev/flycoinrh), MIT.
- MaleCNS v1.0 data and official downloads:
  [MaleCNS project](https://male-cns.janelia.org/) and
  [download page](https://male-cns.janelia.org/download/), CC BY.
- MaleCNS paper: *Sexual dimorphism in the complete Drosophila male central
  nervous system connectome*, *Cell* (2026),
  [doi:10.1016/j.cell.2026.08.015](https://doi.org/10.1016/j.cell.2026.08.015).
- LIF connectome modelling background: Shiu et al., *A leaky
  integrate-and-fire computational model based on the connectome of the entire
  adult Drosophila brain reveals insights into sensorimotor processing*,
  [bioRxiv 2023.05.02.539087](https://doi.org/10.1101/2023.05.02.539087), and
  Lappalainen et al., *Connectome-constrained networks predict neural activity
  across the fly visual system*, *Nature* (2024),
  [doi:10.1038/s41586-024-07939-3](https://doi.org/10.1038/s41586-024-07939-3).
- RTL-SDR Blog V4 driver guidance:
  [official V4 users guide](https://www.rtl-sdr.com/V4/).

The project code is released under the MIT licence. The MaleCNS dataset is not
relicensed by this repository. See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)
before publishing derived figures or data.

## Author

**Nikiforos Kontopoulos — SV1EEX**

Computer scientist, educator and radio amateur working at the intersection of
software-defined radio, autonomous systems and connectome-based computation.
