# Proof of concept

First proof of concept of the framework (November 2026). It is kept as a record; new work goes in `lab/`, `src/` and `experiments/`.

## What it does

1. `limpar_dataset.py` cleans the SINTEF `Dataset1` (removes sessions without end time, shorter than 6 minutes, longer than 72 hours or below 0.5 kWh). Result: 34,607 of 35,377 sessions kept (97.8%).
2. `laboratorio_ocpp.py` starts a simple OCPP 1.6 CSMS (Python, `ocpp` library) and three simulated stations that replay real charging sessions (location ASK, November 2019). The CSMS logs every message with a label (normal or attack).
3. The same script runs attack S1 (station impersonation): the attacker connects with the identifier of a real station and reports 50 kWh in 15 minutes.

Detection rules:

- R1, duplicate connection: two open connections with the same station identifier.
- R2, impossible power: energy over time above 22 kW.

Result: 159 charging sessions, 13,146 OCPP messages, attack S1 detected by R1 and R2.

## How to run

From the repository root:

    pip install -r requirements.txt
    python poc/limpar_dataset.py data/raw/Dataset1_charging_reports.csv data/processed/dataset1_limpo.csv
    python poc/laboratorio_ocpp.py data/processed/dataset1_limpo.csv poc/results

Outputs (not versioned): `poc/results/dataset_ocpp_poc.csv` and `poc/results/alertas_poc.csv`.

## Limitations

- OCPP messages are synthesized from session data, with constant power per session.
- The realism of the generated traffic has not been validated yet.
- Response and recovery are not implemented.
- Code comments are in Portuguese.
