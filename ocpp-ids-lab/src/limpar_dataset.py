"""Limpeza do Dataset 1 (Sørensen et al., 2024) para uso no laboratório OCPP."""
import sys
import pandas as pd

entrada, saida = sys.argv[1], sys.argv[2]
df = pd.read_csv(entrada, sep=';', decimal=',', parse_dates=['plugin_time', 'plugout_time'])
total = len(df)
regras = []

def aplicar(nome, mascara):
    global df
    n = int(mascara.sum())
    regras.append((nome, n))
    df = df[~mascara]

aplicar('Sem hora de desligar (plugout_time em falta)', df.plugout_time.isna())
aplicar('Ligação com menos de 6 minutos (provável falha)', df.connection_time < 0.1)
aplicar('Ligação com mais de 72 horas (estacionamento prolongado)', df.connection_time > 72)
aplicar('Energia inferior a 0,5 kWh (sessão sem carregamento efetivo)', df.energy_session < 0.5)
# Potência média implícita acima do máximo de um carregador residencial trifásico (22 kW)
aplicar('Potência média acima de 22 kW (fisicamente improvável)', df.energy_session / df.connection_time > 22)

df = df.sort_values(['location', 'user_id', 'plugin_time'])
df.to_csv(saida, index=False)

print(f'Sessões originais: {total}')
for nome, n in regras:
    print(f'  - {nome}: {n}')
print(f'Sessões após limpeza: {len(df)} ({len(df)/total:.1%})')
print(f'Utilizadores: {df.user_id.nunique()} | Locais: {df.location.nunique()}')
print(df[['connection_time', 'energy_session']].describe().round(2).to_string())
