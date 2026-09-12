# Technical manual

## 1. Scope

FlyBrain RF Explorer contains two related receive-only experiments:

1. the primary broadcast-FM panorama experiment using an RTL-SDR Blog V4;
2. an earlier narrow-carrier experiment using synthetic IQ, saved IQ or an
   Analog Devices PlutoSDR.

The FM branch is the subject of this manual. It separates measurement,
environment construction, neural control and evaluation so that the origin of
every value in the result can be audited.

## 2. Runtime architecture

### 2.1 Measurement phase

`RTLSDRFMScanner` opens the device through `pyrtlsdr`, configures sample rate,
gain and optional integer PPM correction, then tunes a sequence of overlapping
centre frequencies. At the default 2.4 MS/s rate, 72% of each capture is used;
the remaining edges are discarded because tuner and digital-filter response is
least reliable there.

For each centre frequency the scanner:

1. discards 16,384 samples after retuning so tuner/AGC transients do not enter
   the panorama;
2. reads the requested block in chunks no larger than 262,144 samples;
3. stores the complex IQ block with its centre frequency.

The chunking is operationally significant on Windows. A single 4 MiB
synchronous `libusb` read failed on the tested RTL-SDR Blog V4 installation;
several smaller reads provide the same total observation without demanding one
oversized USB transfer.

### 2.2 Segment PSD

`_segment_psd()` divides each capture into 16,384-sample frames. Every frame is
mean-centred, multiplied by a Hann window and transformed with an FFT. Power is
averaged across frames. Three bins around DC are interpolated from neighbouring
valid values so the receiver's centre spur cannot become a station.

### 2.3 Panorama construction

`build_panorama()` creates a uniform 12.5 kHz grid over the requested band.
Each segment PSD is converted from decibels to a linear power ratio relative to
its median. Values are interpolated onto the common grid and blended with a
quadratic centre-weighting function. All overlapping measurements are averaged
in linear units.

A moving average approximately 120 kHz wide forms the contrast curve used as
the visual landscape. The panorama baseline is the 20th percentile of the
smoothed linear power. Display normalization maps the 10th to 99.5th
percentiles into `[0, 1]`.

### 2.4 Candidate detection

`find_station_peaks()` accepts local maxima above 6 dB by default and enforces
150 kHz minimum separation in descending-contrast order. This is a signal
candidate detector, not a broadcast-station database lookup. Images, adjacent
channels, interference and non-broadcast emitters can become candidates if
they satisfy the spectral rule.

### 2.5 Occupied bandwidth and RF volume

`station_features()` examines ±125 kHz around each candidate. The local floor
comes from the 20th percentile of two surrounding rings, approximately
175–350 kHz from the candidate. Power less than 3 dB above this floor is
removed.

If `p_k` is linear power in bin `k`, `p_floor` is the local floor and `Δf` is
12.5 kHz, the implemented RF-volume quantity is:

```text
V = Δf · Σ max(p_k - p_floor, 0)
```

with the additional 3 dB inclusion test. It is a relative integrated-power
metric, not calibrated watts or field strength. Occupied bandwidth is the span
from 2.5% to 97.5% of cumulative retained excess power.

### 2.6 Stereo and RDS probing

After the wide scan, candidates with at least 8 dB contrast are retuned and
captured at 240 kS/s. A phase discriminator produces the composite FM
baseband:

```text
composite[n] = angle(iq[n] · conjugate(iq[n-1]))
```

The 19 kHz pilot metric compares the strongest bin from 18.9–19.1 kHz with the
95th percentile of guard regions at 17.5–18.5 and 19.5–20.5 kHz. Detection
requires 8 dB.

The 57 kHz RDS metric compares mean power from 54.5–59.5 kHz with mean power in
53.5–54.4 and 59.6–60.5 kHz guard regions. Detection requires 3 dB. It is a
subcarrier-energy test, not an RDS decoder.

### 2.7 Saved panorama schema

`FMPanorama.save()` writes a compressed NumPy archive containing:

| Array | Unit/encoding | Purpose |
|---|---|---|
| `frequencies_hz` | Hz, float | panorama grid |
| `contrast_db` | dB, float | smoothed relative spectral contrast |
| `normalized` | 0–1 | visual intensity |
| `station_indices` | integer indices | detected candidates |
| `occupied_bandwidth_hz` | Hz | 95% bandwidth by candidate |
| `rf_volume` | relative linear-power × Hz | integrated candidate metric |
| `analysis_power_linear` | relative linear power | rescoring source |
| `stereo_pilot_snr_db` | dB margin | 19 kHz probe result |
| `rds_subcarrier_snr_db` | dB margin | 57 kHz probe result |
| `metric_version` | integer | stored schema/metric revision |

Saved version-1 panoramas are redetected using the stricter 6 dB candidate
threshold. Version-2 and later archives retain the stored RF-shape features.

## 3. External target selection

`FMPanorama.target_selection()` creates a reproducible target for evaluation.
It is outside the controller.

For `volume` or `bandwidth`, candidates below 8 dB contrast cannot win unless
none clears that threshold. The first tie set contains candidates no more than
3% below the best primary metric. A second filter retains only candidates
within 0.25 dB of the strongest peak in that tie set. Stereo/RDS information is
consulted only if multiple candidates survive both tests.

For `snr`, candidates within 0.25 dB of the best peak form the primary tie set.

Service score is:

```text
detected_stereo + detected_RDS + 0.01 · (stereo_salience + RDS_salience)
```

The integer terms prioritise service count; small continuous terms resolve
equal counts. Exact RF contrast and then lowest frequency resolve remaining
ties. `target_selection()` reports tie-set sizes and whether the service
criterion was used.

## 4. Virtual embodiment

`FMDialSession` stores a one-dimensional `position_hz`. At every step it
constructs a view centred on that position, renders a retinal frame, creates
auxiliary sensory drive, asks the controller for an action and updates the
position. The updated position determines the next view. This dependency is
what makes the representation closed-loop rather than a static classification
task.

The default view span is twice the complete panorama width. This wide field
keeps the main candidates visible while their egocentric positions change with
the agent. Values outside the measured band are zero-filled.

## 5. Retinal encoding

`RetinaRenderer` resamples every normalized spectrum to 892 columns and stores
up to 256 rows. Frequency increases from left to right; time increases from top
to bottom. Older rows decay by a persistence factor of 0.985 per row. During
warm-up, the newest row is copied into a 20-row fading tail so the anatomical
eye does not receive an almost entirely black image.

The resulting image enters upstream `FlyEye.look()`, which maps it to the
anatomical optic-lobe columns and supplies external firing rates up to 180 Hz.
This preserves the upstream visual interface. It does not make the radio image
a natural retinal stimulus.

## 6. Auxiliary JO encoding

The auxiliary sensor is active only when the two highest visual peak contrasts
differ by no more than `ambiguity_db` (default 3 dB). Only candidates within
that visual window can contribute.

For each side of the current position, the sensor takes the maximum of:

```text
normalized_feature · 1 / (1 + distance / 3 MHz)
```

where `normalized_feature` is RF volume, bandwidth or peak contrast according
to the declared objective. Stereo and RDS saliences receive the same distance
weighting.

The `multisensory` controller maps:

- maximum(shape, stereo) to JO-A on each side;
- maximum(shape, RDS) to JO-B on each side.

Drive is clipped to `[0, 1]` and multiplied by `jo_max_hz` (180 Hz default).
JO laterality is taken from MaleCNS `rootSide`. `somaSide` is empty for these
afferents because their cell bodies lie outside the reconstructed CNS.

## 7. Connectome simulation

The repository does not vendor the upstream simulator. The setup script clones
`fruitflydev/flycoinrh` and checks out revision
`87ef3bc6094442bb405f4d8a3b9b17110900ff26`.

Its graph builder:

- retains bodies marked `Traced`, excluding glia;
- drops pre→post pairs with fewer than three reconstructed synapses;
- multiplies synapse count by 0.275 mV;
- treats acetylcholine as excitatory;
- treats GABA, glutamate and histamine as inhibitory;
- assigns zero fast weight to dopamine, octopamine, serotonin and
  unknown/unclear transmitters;
- stores a 165,122 × 165,122 sparse matrix with 10,228,000 non-zero edges for
  the pinned release.

`FlyBrain.run()` uses a uniform leaky integrate-and-fire model with 0.2 ms time
steps. External rates generate Poisson input events. These are simulation
assumptions inherited from the pinned upstream implementation, not values
measured for every neuron in the specimen.

## 8. Neural readout and actuation

The controller records DNa02, DNa01, MDN and DNp09 populations. DNa02
left/right rates create a bounded turn value:

```text
turn = clip((steer_R - steer_L) / 450, -1, 1)
```

`SteeringActuator` applies exponential smoothing:

```text
filtered = 0.65 · previous_filtered + 0.35 · turn
```

Values inside the deadband produce no movement. Larger magnitudes are mapped
linearly between the configured minimum and maximum frequency steps. `polarity`
is either `+1` or `-1` and declares which DNa02 sign corresponds to increasing
frequency.

DNp09 produces `controller_lock` when its mean recorded rate equals or exceeds
`lock_hz` (330 Hz default). It is telemetry only in the FM acquisition loop.
The experiment does not stop on DNp09 because initial observations found false
locks far from the evaluation target and no useful proximity correlation.

## 9. Post-action evaluation

An action is applied before acquisition is scored. The trajectory row retains
both `error_hz` (before action) and `next_error_hz` (after action). Acquisition
is true when:

```text
abs(next_error_hz) <= 100,000
```

With the default settings, the session stops on the first successful
post-action position. `--continue-after-acquisition` disables this termination
for retention studies. The evaluator knows the target; the controller does
not. Documentation and figures must call this an evaluation stop, not neural
lock.

## 10. Dashboard

The English dashboard shows:

- the measured FM panorama and hidden evaluation target;
- candidate locations, stereo detections and RDS detections;
- the current virtual position;
- the exact 256 × 892 image presented to the visual interface;
- DNa02, DNa01, MDN and DNp09 rates;
- current movement, target distance, DNp09 result and JO drives.

When acquisition occurs, the animation stops and appends
`Evaluation acquisition: within ±100 kHz; run stopped`. The figure remains open
for inspection. Closing it saves the requested screenshot, saves CSV telemetry
and prints the JSON summary.

## 11. Command-line reference

Show the authoritative option list with:

```powershell
.\.venv\Scripts\python.exe -m flybrain_rf.fm_cli --help
```

Frequently changed options:

| Option | Default | Function |
|---|---:|---|
| `--source` | `rtl` | `rtl`, `file` or `synthetic` panorama source |
| `--controller` | `multisensory` | connectome or baseline controller |
| `--objective` | `volume` | `volume`, `bandwidth` or `snr` |
| `--start-hz` | 97,750,000 | initial virtual position |
| `--sample-rate` | 2,400,000 | RTL-SDR sample rate |
| `--block-size` | 262,144 | samples per scan centre |
| `--gain-db` | automatic | tuner gain when supplied |
| `--ppm` | 0 | integer-compatible frequency correction |
| `--steps` | 100 | maximum outer actions |
| `--sim-steps` | 100 | LIF time steps per action |
| `--min-step-hz` | 50,000 | minimum non-zero FM-dial action |
| `--max-step-hz` | 750,000 | maximum FM-dial action |
| `--deadband` | 0.025 | filtered-turn deadband |
| `--polarity` | +1 | RF-axis orientation |
| `--ambiguity-db` | 3 | activates auxiliary sensor ambiguity |
| `--continue-after-acquisition` | off | run full retention budget |
| `--scan-only` | off | measure/report panorama without controller |
| `--skip-service-probe` | off | omit stereo/RDS retuning pass |

## 12. Failure diagnosis

### PowerShell refuses an unsigned script

Use a process-local policy:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

This affects only the current PowerShell process.

### `rtlsdr_set_dithering` is missing

The Python wrapper and loaded `rtlsdr.dll` do not agree. Use the project-pinned
`pyrtlsdr==0.2.93` and a V4-compatible RTL-SDR Blog driver. Do not mix DLLs from
unrelated SDR applications in the Python search path.

### `pkg_resources` is missing

The pinned wrapper still imports this compatibility API. Install the pinned
project RTL extra, which includes `setuptools==69.5.1`.

### PPM correction returns `LIBUSB_ERROR_INVALID_PARAM`

Use `--ppm 0`. The code avoids calling the driver when correction rounds to
zero. Non-zero correction requires a driver build that supports it.

### Long read returns `LIBUSB_ERROR_IO`

Use the current `fm.py`. It divides long captures into 262,144-sample reads.
Do not revert to a direct multi-megabyte `read_samples()` call.

### Connectome download returns 404

The official v1.0 flat tables are below
`connectome-data/flat-connectome/`. Use the current
`scripts/setup_flycoinrh.py`.

### JO-A/JO-B populations appear absent

Use the current `controllers.py`. MaleCNS records JO laterality in `rootSide`,
not `somaSide`.

### The figure appears to stop

If the acquisition message is visible, the run has completed and the figure is
being held open for inspection. Close the window to produce the final JSON and
files. During an individual connectome action there is no intermediate progress
because the complete simulation call must return before the next frame.

## 13. Testing

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite covers DSP, candidate selection, RF metrics, service detection,
JO routing, root-side laterality, acquisition termination, retention mode,
source/controller behaviour, benchmarking and setup URLs. Hardware reception
and a full 165,122-neuron run remain system tests and require local devices and
the downloaded graph.

