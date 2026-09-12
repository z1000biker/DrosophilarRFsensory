param(
    [switch]$SetupConnectome,
    [switch]$IncludePluto
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e ".[rtl,gui,test]"

if ($IncludePluto) {
    & .\.venv\Scripts\python.exe -m pip install -e ".[pluto,audio]"
}

if ($SetupConnectome) {
    Write-Host "Connectome setup will download approximately 1.16 GB of public FlyEM data."
    & .\.venv\Scripts\python.exe -m pip install -e ".[connectome]"
    & .\.venv\Scripts\python.exe .\scripts\setup_flycoinrh.py --path ..\flycoinrh --skip-install
}

& .\.venv\Scripts\python.exe -m pytest -q
Write-Host "Installation complete."
Write-Host "RTL scan test: .\run_fm_rtl.ps1 -ScanOnly"
