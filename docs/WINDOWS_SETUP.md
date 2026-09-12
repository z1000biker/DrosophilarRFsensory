# Windows installation and operation

## 1. Required software

Install:

- 64-bit Python 3.12;
- Git for Windows;
- a V4-compatible RTL-SDR driver;
- Microsoft Visual C++ runtime if required by the selected driver build.

Keep the project in a path you can write to, for example:

```text
C:\Users\<name>\Documents\work\FlyBrain-RF-Explorer
```

## 2. RTL-SDR Blog V4 driver

The V4 uses circuitry that requires an updated driver. Follow the official
[RTL-SDR Blog V4 users guide](https://www.rtl-sdr.com/V4/). On Windows, the
Python process must load a compatible 64-bit `rtlsdr.dll`. A DLL bundled with an
old SDR program can take precedence and cause missing-function errors.

Connect the receiver directly during diagnosis. Avoid an unpowered USB hub and
close SDR#, SDR Console or any other application that may have claimed the
device.

## 3. Process-local PowerShell policy

If Windows refuses unsigned `.ps1` files, open PowerShell in the repository and
run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

The setting disappears when that PowerShell window closes. There is no need to
weaken the machine-wide policy.

## 4. Virtual environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[rtl,gui,test,connectome]"
.\.venv\Scripts\python.exe -m pytest -q
```

The command installs into `.venv`; it does not modify the system Python. Wheel
downloads are normally cached below the user's pip cache. They are installation
archives, not extra project copies.

## 5. Confirm the Python wrapper

```powershell
.\.venv\Scripts\python.exe -c "from rtlsdr import RtlSdr; print('RTL import OK')"
```

A `pkg_resources` deprecation warning is harmless with the pinned compatibility
version. An exception about `rtlsdr_set_dithering` means the wrapper found an
incompatible DLL.

## 6. Synthetic test

```powershell
.\run_fm_synthetic.ps1
```

Close the final figure to return to PowerShell. This test requires no radio and
no connectome.

## 7. Real FM scan

```powershell
.\run_fm_rtl.ps1 -ScanOnly
```

Expected device messages include the R828D tuner and RTL-SDR Blog V4
detection. The scan prints progress for panorama centres and service probes,
then writes `results\fm_panorama.npz`.

Longer capture:

```powershell
.\.venv\Scripts\python.exe -m flybrain_rf.fm_cli --source rtl --scan-only `
  --sample-rate 2400000 --block-size 2097152 `
  --panorama results\fm_panorama_long.npz
```

## 8. Connectome setup

```powershell
.\.venv\Scripts\python.exe .\scripts\setup_flycoinrh.py `
  --path ..\flycoinrh --skip-install
```

The script downloads three official tables: annotations, neurotransmitter
predictions and the approximately 1.1 GB connection-weight table. It then
creates:

```text
..\flycoinrh\build\graph.npz
```

Existing completed files are reused. Interrupted `.part` files can resume when
the server supplies a partial response.

## 9. One-step connectome smoke test

```powershell
.\.venv\Scripts\python.exe -m flybrain_rf.fm_cli `
  --source file --controller multisensory --objective volume `
  --panorama results\fm_panorama_long.npz --flycoinrh-path ..\flycoinrh `
  --steps 1 --sim-steps 100 --no-gui `
  --output results\connectome_smoke.csv
```

This validates graph loading, visual input, JO selection, neural simulation and
one DNa02-derived action.

## 10. Full acquisition run

```powershell
.\.venv\Scripts\python.exe -m flybrain_rf.fm_cli `
  --source file --controller multisensory --objective volume `
  --panorama results\fm_panorama_long.npz --flycoinrh-path ..\flycoinrh `
  --steps 100 --sim-steps 100 `
  --output results\fm_multisensory_acquisition.csv `
  --screenshot results\fm_multisensory_acquisition.png
```

The figure stops updating when the external evaluator first records
acquisition. Close the figure to save and print the final summary.

## 11. Clean reruns

Do not rescan merely to repeat a controller trial. Reuse the saved panorama and
choose a distinct CSV name. This preserves the environment and prevents
accidental overwriting.

No command in the normal workflow requires deleting `.venv`, the connectome or
the 1.1 GB source table. Rebuilding from scratch should be reserved for a known
corrupt file or a deliberate version change.

