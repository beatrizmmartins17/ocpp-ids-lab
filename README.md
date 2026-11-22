# OCPP IDS Lab

Laboratório de deteção, resposta e recuperação de incidentes de cibersegurança
em infraestruturas de carregamento de veículos elétricos baseadas em OCPP.

Projeto MIKADO (GECAD, ISEP) — Beatriz Ferreira.

## O que é

Um ambiente de laboratório, em software, onde postos de carregamento simulados
comunicam com uma central (CSMS) através do protocolo OCPP 1.6. Os postos
reproduzem sessões de carregamento reais de um dataset público. Sobre este
tráfego é possível injetar ataques e testar regras de deteção.

## Estrutura

    ocpp-ids-lab/
    ├── src/                     código
    │   ├── limpar_dataset.py    limpa o dataset de carregamentos
    │   └── laboratorio_ocpp.py  central + postos simulados + ataque S1
    ├── data/
    │   ├── raw/                 dataset original (não vai para o GitHub)
    │   └── processed/           dataset limpo
    ├── results/                 resultados gerados (não vão para o GitHub)
    ├── docs/                    notas
    ├── requirements.txt         bibliotecas necessárias
    └── README.md

## Como correr

1. Instalar as bibliotecas:

       pip install -r requirements.txt

2. Colocar o ficheiro `Dataset1_charging_reports.csv` em `data/raw/`.

3. Limpar o dataset:

       python src/limpar_dataset.py data/raw/Dataset1_charging_reports.csv data/processed/dataset1_limpo.csv

4. Correr o laboratório (gera o dataset OCPP e corre o ataque S1):

       python src/laboratorio_ocpp.py data/processed/dataset1_limpo.csv results

## Cenários de ataque

- **S1 — personificação de um posto:** um atacante liga-se à central com o
  identificador de um posto legítimo e envia consumos falsos. (implementado)
- **S2 — força bruta / sobrecarga:** por fazer.
- **S3 — configuração maliciosa:** por fazer.

## Regras de deteção

- **R1 — ligação duplicada:** duas ligações abertas com o mesmo identificador.
- **R2 — potência impossível:** energia a dividir pelo tempo acima de 22 kW.

## Fonte dos dados

Sørensen, Å. L., Sartori, I., Lindberg, K. B., & Andresen, I. (2024).
Electric vehicle charging dataset with 35,000 charging sessions from 12
residential locations in Norway. *Data in Brief*, 57, 110883.
Disponível em: https://zenodo.org/records/12730566

## Nota sobre uso de IA

Parte do código e da documentação foi desenvolvida com apoio de IA (Claude),
revista e compreendida pela autora.
