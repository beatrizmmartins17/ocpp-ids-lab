# OCPP Incident Response

Automated cyber incident detection, response and recovery for OCPP-based electric vehicle (EV) charging infrastructure.

Research work by Beatriz Ferreira (ISEP, MIKADO project, GECAD), supervised by Pedro Pinto.

## Overview

Charging stations communicate with a Charging Station Management System (CSMS) through the Open Charge Point Protocol (OCPP). This repository contains the testbed, data generation, detection, response and recovery code used in the dissertation, together with the material of the systematic literature review.

## Repository structure

    .
    ├── poc/            proof of concept (Python CSMS, simulated stations, attack S1)
    ├── lab/            containerized testbed (CSMS + station emulators) - planned
    ├── src/
    │   ├── detection/  detection rules and models - planned
    │   └── response/   response and recovery playbooks - planned
    ├── data/
    │   ├── raw/        original datasets (not versioned)
    │   └── processed/  cleaned datasets (not versioned)
    ├── experiments/    experiment scripts and results - planned
    ├── slr/            systematic literature review: search log and screening
    ├── docs/           notes
    ├── requirements.txt
    └── LICENSE

## Status

| Component | Status |
| --- | --- |
| Proof of concept (S1, rules R1 and R2) | Done (`v0.1-poc`) |
| Systematic literature review | In progress |
| Containerized testbed (milestone M1) | Planned |
| Dataset generation and validation (M2) | Planned |
| Detection module (M3) | Planned |
| Response and recovery playbooks (M4) | Planned |
| Experimental evaluation (M5) | Planned |

## Data

The charging sessions come from the public SINTEF residential EV charging dataset. It is not stored in this repository. Download `Dataset1` from Zenodo (record 12730566) and place it in `data/raw/`:

> Å. L. Sørensen, I. Sartori, K. B. Lindberg and I. Andresen, "Electric vehicle charging dataset with 35,000 charging sessions from 12 residential locations in Norway," *Data in Brief*, vol. 57, p. 110883, 2024.

## Quick start (proof of concept)

    pip install -r requirements.txt
    python poc/limpar_dataset.py data/raw/Dataset1_charging_reports.csv data/processed/dataset1_limpo.csv
    python poc/laboratorio_ocpp.py data/processed/dataset1_limpo.csv poc/results

See `poc/README.md` for details.

## License

MIT, see `LICENSE`.
