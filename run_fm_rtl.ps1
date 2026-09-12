param(
    [switch]$ScanOnly,
    [switch]$SkipServiceProbe,
    [ValidateSet("volume", "bandwidth", "snr")]
    [string]$Objective = "volume",
    [int]$Polarity = 1
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$python = ".\.venv\Scripts\python.exe"

if ($ScanOnly) {
    $scanArgs = @(
        "-m", "flybrain_rf.fm_cli", "--source", "rtl", "--scan-only",
        "--sample-rate", "2400000", "--panorama", "results\fm_panorama.npz"
    )
    if ($SkipServiceProbe) {
        $scanArgs += "--skip-service-probe"
    }
    & $python @scanArgs
    exit $LASTEXITCODE
}

$panorama = "results\fm_panorama.npz"
if (-not (Test-Path $panorama)) {
    throw "No measured panorama found. Run .\run_fm_rtl.ps1 -ScanOnly first."
}

& $python -m flybrain_rf.fm_cli --source file --controller multisensory `
    --objective $Objective --polarity $Polarity --sample-rate 2400000 `
    --flycoinrh-path ..\flycoinrh --steps 100 `
    --panorama $panorama `
    --output results\fm_multisensory_path.csv `
    --screenshot results\fm_multisensory_dashboard.png
