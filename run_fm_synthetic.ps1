$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m flybrain_rf.fm_cli `
    --source synthetic --controller peak --objective volume --steps 30 `
    --panorama results\fm_synthetic_panorama.npz `
    --output results\fm_synthetic_path.csv `
    --screenshot results\fm_synthetic_dashboard.png

