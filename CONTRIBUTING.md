# Contributing

Contributions are welcome when they preserve the distinction between measured
RF data, engineered sensory encoding and simulated connectome dynamics.

## Development setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test,gui,audio]"
.\.venv\Scripts\python.exe -m pytest -q
```

Connectome tests that require the external MaleCNS graph should be documented
as integration tests. Do not commit downloaded Feather files, `graph.npz`,
recorded panoramas or generated results.

## Pull requests

1. Open an issue for changes that alter sensory mappings, neuron selectors,
   actuator semantics, target selection or success criteria.
2. Add or update tests for behavioural changes.
3. Keep user-facing interfaces, reports, plots and documentation in English.
4. State whether results use synthetic input, a saved measurement or live RF.
5. Report unsuccessful trials and controller failures as well as successes.
6. Do not describe evaluation acquisition as DNp09 neural lock unless the
   neural-lock protocol independently supports that statement.

## Reproducibility checklist

Include the receiver, driver, antenna, gain, sample rate, block size, PPM,
panorama timestamp, software commit, objective, controller, start frequency,
step budget and connectome simulation steps. For comparative experiments, use
the same saved panorama and paired starts for all controllers.

## Style

Prefer small, testable changes. Public classes and non-obvious transforms need
docstrings. Run `pytest` before submitting. By contributing, you agree that
your contribution may be distributed under the repository's MIT License.
