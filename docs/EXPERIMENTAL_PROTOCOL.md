# Experimental protocol

## 1. Research question

The primary question is whether a controller constrained by the MaleCNS-derived
connectome can acquire a station selected by a declared RF objective when the
measured FM panorama is encoded as its sensory environment.

The protocol separates four outcomes:

1. **detection:** the scanner identifies a spectral candidate;
2. **selection:** the evaluator chooses the candidate that wins a declared
   metric and deterministic tie-break;
3. **acquisition:** the controller moves within ±100 kHz of that hidden target;
4. **retention or neural lock:** the controller remains there or emits a
   predeclared neural stopping signal.

Success at one stage does not imply success at the next.

## 2. Hypotheses

Suggested preregistered hypotheses:

- H1: the multisensory connectome controller has a higher acquisition rate
  than a bounded random walk under identical starting positions and budgets;
- H2: the multisensory controller has a lower median time to acquisition than
  the visual-only connectome controller when RF-visual ambiguity is present;
- H3: JO-A/JO-B service substitution changes acquisition behaviour only within
  the declared ambiguity condition;
- H4: DNp09 activity predicts acquisition better than chance.

H4 is currently unsupported by the preliminary run and should be treated as a
genuine test, not an expected positive result.

## 3. Independent variables

- controller: `multisensory`, `fly`, `random`, `peak`, and where applicable
  `hill`;
- objective: `snr`, `bandwidth`, `volume`;
- starting frequency;
- RF-axis polarity;
- connectome simulation seed, currently derived from outer step number;
- visual ambiguity threshold;
- sensory ablation: vision only, JO shape only, stereo removed, RDS removed;
- panorama identity and scan time;
- acquisition versus retention mode.

## 4. Dependent variables

- acquisition within the maximum step budget;
- first acquisition step;
- minimum post-action absolute frequency error;
- path length in Hz;
- fraction of actions that reduce absolute error;
- number of target crossings;
- retention steps inside ±100 kHz after first acquisition;
- DNa02 left/right rates and asymmetry;
- DNp09 rate, lock events, false-lock rate and missed-lock rate;
- JO-A/JO-B drive by side;
- wall-clock runtime per action.

## 5. Controlled variables

Controllers compared in one experiment must use the same saved panorama,
candidate list, target-selection rule, start positions, maximum actions and
frequency limits. Report receiver model, antenna, gain mode, sample rate, block
size, PPM setting, scan date/time, approximate reception environment and
software commit.

Do not rescan the band separately for each controller. FM signals and propagation
conditions change; separate scans would confound controller performance with
the environment.

## 6. Acquisition trial

1. Load a fixed panorama.
2. Calculate the evaluation target from the declared objective.
3. Initialise the virtual position at a preregistered frequency.
4. Present the egocentric retinal and permitted JO inputs.
5. Run the connectome for the declared `sim_steps`.
6. Apply the DNa02-derived action.
7. Calculate post-action error without exposing it to the controller.
8. Stop if absolute error is at most 100 kHz; otherwise continue until the
   action budget is exhausted.

The stopping event is `evaluation_acquired`. DNp09 is logged but does not stop
the acquisition trial.

## 7. Retention trial

Use `--continue-after-acquisition` and consume the full action budget. Report
the first acquisition step, subsequent time inside tolerance, number of exits,
longest uninterrupted retention interval and final error. Do not substitute
final error for retention; a controller may leave and later return.

The current actuator was designed for search rather than station keeping.
Retention failure should be reported before introducing adaptive step sizes or
additional feedback. Any such modification defines a new controller version.

## 8. Neural-lock trial

Define a DNp09 threshold before examining the test runs. For every step classify:

| State | DNp09 lock | Within tolerance |
|---|---:|---:|
| true positive | 1 | 1 |
| false positive | 1 | 0 |
| false negative | 0 | 1 |
| true negative | 0 | 0 |

Report precision, recall, false-positive rate and the correlation between
DNp09 rate and absolute error. Do not tune the threshold and evaluate it on the
same trajectories. Use separate calibration and test panoramas or nested
cross-validation across runs.

The preliminary 100-step trace produced DNp09 locks far from the target and no
useful proximity correlation. That observation motivated the separation of
neural lock from external acquisition.

### Preliminary acquisition observation

One measured-panorama run using the multisensory controller and the `volume`
objective started at 97.750 MHz and selected 95.200 MHz as the hidden evaluation
target. The evaluator first entered the ±100 kHz tolerance after 33 executed
actions and stopped at 95.126973 MHz, an absolute error of 73.027 kHz.

```json
{
  "target_station_hz": 95200000.0,
  "start_hz": 97750000.0,
  "final_hz": 95126973.35251628,
  "minimum_error_hz": 73026.64748372138,
  "first_success_step": 32,
  "steps_executed": 33,
  "evaluation_acquired": true,
  "evaluation_stop_reason": "first_entry_within_100_kHz",
  "controller_lock_steps": [5]
}
```

`first_success_step` is zero-based, so value 32 corresponds to the 33rd
executed action. The DNp09 event at step 5 is separate from the acquisition
event and must not be described as a neural lock onto the station. This is one
preliminary observation, not evidence of superiority over any baseline.

## 9. Baselines

### Random walk

The random controller tests whether the search interval and tolerance make
success likely without sensory guidance. Use a reproducible seed per trial.

### Visual-only connectome

The `fly` controller isolates the contribution of JO sensory substitution by
retaining the same visual pathway and DNa02 actuator.

### Direct peak follower

The `peak` controller reads the FFT peak position directly. It is an oracle
control that verifies the environment and actuator direction. It has access to
information in a form unavailable to the connectome and is not a fair
biological comparator.

### Hill climber

The narrow-carrier hill climber reverses direction when measured contrast
declines. It is useful for that branch but is not currently implemented as a
panorama controller.

## 10. Paired design

For a minimum credible comparison:

- use at least 100 start positions per controller;
- draw positions once and reuse the same ordered set for every controller;
- keep the panorama fixed within a paired block;
- repeat the complete block across several panoramas recorded at different
  times;
- preserve all failed trials;
- report confidence intervals, not only point estimates.

For acquisition rate, use a paired binary analysis or bootstrap confidence
interval over paired trials. For acquisition time, account for censored failures
rather than calculating a median only among successes without qualification.

## 11. Ablation experiments

Recommended ablations:

1. vision only;
2. vision plus RF-shape JO drive, stereo and RDS set to zero;
3. vision plus stereo JO-A, RDS removed;
4. vision plus RDS JO-B, stereo removed;
5. left/right JO sides swapped;
6. shuffled connectome type labels while preserving graph degree;
7. matched random graph or random controller.

An ablation should change one declared component. If actuator parameters also
change, the result cannot isolate the sensory channel.

## 12. Avoiding target leakage

The controller may receive only the rendered panorama and explicitly declared
auxiliary sensory channels. It must not receive:

- `target_station_hz`;
- `error_hz` or `next_error_hz`;
- the target candidate index;
- `metric_success` before producing its action;
- a direction calculated directly from the evaluator's target.

The evaluator may use these fields after each action to score and terminate an
episode. Code review should verify the separation before results are published.

## 13. Reporting a run

Record:

- repository commit and upstream `flycoinrh` revision;
- MaleCNS release and graph-build counts;
- hardware and driver version;
- antenna and gain setting;
- scan command and panorama hash;
- controller, objective, polarity and all actuator parameters;
- start position, action budget and simulation steps;
- complete CSV trajectory and JSON summary;
- whether termination was external acquisition, exhausted budget or user
  interruption.

Use “acquired” only for the declared tolerance. Use “selected” for the external
target algorithm. Use “locked” only for the explicitly named lock mechanism.

## 14. Preliminary observation

One real panorama run began at 97.750 MHz with the volume objective selecting
95.200 MHz. The multisensory connectome trajectory first entered ±100 kHz after
33 recorded observations under the earlier pre-action indexing convention and
reached a minimum observed error of 16.5 kHz later in the unrestricted
100-step trace. It subsequently drifted away. DNp09 locks occurred far from the
target.

This is a software-development observation from one trajectory. It demonstrates
that the pipeline can produce acquisition, but it does not estimate success
probability or establish superiority over a baseline. Current code evaluates
post-action position, so equivalent new runs report the acquisition action
without the old one-step indexing offset.
