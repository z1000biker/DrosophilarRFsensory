# Changelog

All notable changes are documented here. This project follows semantic
versioning while it remains experimental.

## 0.4.0 — 2026-09-12

- Added the full MaleCNS connectome setup workflow.
- Added multisensory FM control using visual spectral input plus JO-A/JO-B RF
  service substitution for spectral shape, stereo pilot and RDS evidence.
- Added RTL-SDR Blog V4 compatibility fixes, chunked acquisition and zero-PPM
  handling.
- Added deterministic SNR, occupied-bandwidth and RF-volume objectives.
- Evaluated acquisition after applying each action and stopped at the first
  entry into the default ±100 kHz tolerance.
- Added `--continue-after-acquisition` for retention experiments.
- Separated evaluator-defined acquisition from DNp09 controller lock events.
- Converted user-facing dashboard and documentation text to English.
- Added technical, experimental, conceptual, ethical and Windows manuals.

## 0.3.2

- Corrected MaleCNS JO population selection by using annotation laterality.

## 0.3.1

- Added resilient RTL-SDR reads for large panorama blocks.

## 0.3.0

- Added FM panorama acquisition and multisensory controller foundations.
