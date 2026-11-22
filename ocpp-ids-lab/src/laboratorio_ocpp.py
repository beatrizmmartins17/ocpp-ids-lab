"""
Prova de conceito: laboratório OCPP 1.6 com consumos reais.

- Um CSMS (central) recebe ligações de postos simulados por WebSocket.
- Cada posto reproduz carregamentos reais do dataset norueguês (Sørensen et al., 2024),
  enviando as mensagens OCPP de uma sessão: BootNotification, StatusNotification,
  Authorize, StartTransaction, MeterValues (a cada 15 min simulados) e StopTransaction.
- O CSMS grava todas as mensagens num CSV: é o "dataset entre o posto e o CSMS".
- No fim, corre o cenário de ataque S1 (personificação de um posto) e uma regra
  simples de deteção.

Uso: python3 laboratorio_ocpp.py <dataset1_limpo.csv> <pasta_de_saida>
"""
import asyncio
import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import websockets
from ocpp.routing import on
from ocpp.v16 import ChargePoint, call, call_result
from ocpp.v16.datatypes import IdTagInfo
from ocpp.v16.enums import Action, AuthorizationStatus, RegistrationStatus

PORTA = 9000
INTERVALO_MEDICAO = timedelta(minutes=15)  # MeterValues a cada 15 min simulados
POTENCIA_MAX_KW = 22.0                     # máximo de um carregador residencial trifásico

registos = []   # todas as mensagens vistas pelo CSMS
alertas = []    # alertas da regra de deteção


def iso(t):
    return t.replace(tzinfo=timezone.utc).isoformat()


# ---------------------------------------------------------------- CSMS (central)
ligacoes_ativas = {}   # station_id -> número de ligações abertas
contador_ligacoes = 0
contador_transacoes = 0


class PostoNaCentral(ChargePoint):
    """Representa, do lado da central, um posto ligado."""

    def __init__(self, station_id, ws, ligacao_id, etiqueta):
        super().__init__(station_id, ws)
        self.ligacao_id = ligacao_id
        self.etiqueta = etiqueta        # "normal" ou "ataque" (verdade conhecida, para avaliar)
        self.tempo_sim = None           # último instante simulado visto neste posto
        self.ultimo_wh = {}             # transação -> (instante, Wh)

    def _registar(self, direcao, raw):
        msg = json.loads(raw)
        tipo = {2: 'CALL', 3: 'CALLRESULT', 4: 'CALLERROR'}[msg[0]]
        acao = msg[2] if msg[0] == 2 else ''
        registos.append({
            'tempo_simulado': self.tempo_sim or '',
            'station_id': self.id,
            'ligacao_id': self.ligacao_id,
            'direcao': direcao,
            'tipo': tipo,
            'acao': acao,
            'payload': json.dumps(msg[-1], ensure_ascii=False),
            'etiqueta': self.etiqueta,
        })

    async def route_message(self, raw_msg):
        msg = json.loads(raw_msg)
        if msg[0] == 2:
            p = msg[3]
            t = p.get('timestamp') or (p.get('meterValue') or [{}])[0].get('timestamp')
            if t:
                self.tempo_sim = t
        self._registar('posto->central', raw_msg)
        return await super().route_message(raw_msg)

    async def _send(self, message):
        self._registar('central->posto', message)
        await super()._send(message)

    @on(Action.boot_notification)
    async def on_boot(self, charge_point_vendor, charge_point_model, **kw):
        # Vulnerável de propósito, como nas CVEs de 2026: aceita sem autenticação.
        return call_result.BootNotification(current_time=self.tempo_sim or iso(datetime(2019, 1, 1)),
                                            interval=3600, status=RegistrationStatus.accepted)

    @on(Action.status_notification)
    async def on_status(self, **kw):
        return call_result.StatusNotification()

    @on(Action.authorize)
    async def on_authorize(self, id_tag):
        return call_result.Authorize(id_tag_info=IdTagInfo(status=AuthorizationStatus.accepted))

    @on(Action.start_transaction)
    async def on_start(self, connector_id, id_tag, meter_start, timestamp, **kw):
        global contador_transacoes
        contador_transacoes += 1
        self.ultimo_wh[contador_transacoes] = (datetime.fromisoformat(timestamp), meter_start)
        return call_result.StartTransaction(transaction_id=contador_transacoes,
                                            id_tag_info=IdTagInfo(status=AuthorizationStatus.accepted))

    @on(Action.meter_values)
    async def on_meter(self, connector_id, meter_value, transaction_id=None, **kw):
        # Regra de deteção 2: potência implícita fisicamente impossível.
        for mv in meter_value:
            t = datetime.fromisoformat(mv['timestamp'])
            wh = float(mv['sampled_value'][0]['value'])
            if transaction_id in self.ultimo_wh:
                t0, wh0 = self.ultimo_wh[transaction_id]
                horas = (t - t0).total_seconds() / 3600
                if horas > 0 and (wh - wh0) / 1000 / horas > POTENCIA_MAX_KW:
                    alertas.append({'tempo_simulado': mv['timestamp'], 'station_id': self.id,
                                    'regra': 'R2 potência impossível',
                                    'detalhe': f'{(wh - wh0) / 1000 / horas:.1f} kW > {POTENCIA_MAX_KW} kW'})
                self.ultimo_wh[transaction_id] = (t, wh)
        return call_result.MeterValues()

    @on(Action.stop_transaction)
    async def on_stop(self, meter_stop, timestamp, transaction_id, **kw):
        return call_result.StopTransaction()


async def ao_ligar(ws):
    global contador_ligacoes
    station_id = ws.request.path.strip('/').split('?')[0]
    etiqueta = 'ataque' if 'ataque=1' in ws.request.path else 'normal'
    contador_ligacoes += 1
    ligacoes_ativas[station_id] = ligacoes_ativas.get(station_id, 0) + 1
    posto = PostoNaCentral(station_id, ws, contador_ligacoes, etiqueta)
    # Regra de deteção 1: duas ligações abertas com o mesmo identificador de posto.
    if ligacoes_ativas[station_id] > 1:
        alertas.append({'tempo_simulado': '', 'station_id': station_id,
                        'regra': 'R1 ligação duplicada',
                        'detalhe': f'{ligacoes_ativas[station_id]} ligações abertas com o mesmo ID'})
    try:
        await posto.start()
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        ligacoes_ativas[station_id] -= 1


# ---------------------------------------------------------------- Posto simulado
class PostoSimulado(ChargePoint):
    pass


def potencia_carregador(energia_kwh, horas):
    """Escolhe a potência nominal do carregador compatível com a sessão."""
    media = energia_kwh / horas
    for p in (3.7, 7.4, 11.0, 22.0):
        if media <= p:
            return p
    return 22.0


async def reproduzir_posto(station_id, sessoes):
    url = f'ws://localhost:{PORTA}/{station_id}'
    async with websockets.connect(url, subprotocols=['ocpp1.6']) as ws:
        cp = PostoSimulado(station_id, ws)
        tarefa = asyncio.create_task(cp.start())
        await cp.call(call.BootNotification(charge_point_vendor='LabSim', charge_point_model='Residencial'))
        contador_wh = 0
        for _, s in sessoes.iterrows():
            ini, fim = s.plugin_time.to_pydatetime(), s.plugout_time.to_pydatetime()
            e_wh = round(s.energy_session * 1000)
            p_kw = potencia_carregador(s.energy_session, s.connection_time)
            fim_carga = ini + timedelta(hours=s.energy_session / p_kw)

            await cp.call(call.StatusNotification(connector_id=1, error_code='NoError',
                                                  status='Preparing', timestamp=iso(ini)))
            await cp.call(call.Authorize(id_tag=s.user_id))
            r = await cp.call(call.StartTransaction(connector_id=1, id_tag=s.user_id,
                                                    meter_start=contador_wh, timestamp=iso(ini)))
            tx = r.transaction_id
            await cp.call(call.StatusNotification(connector_id=1, error_code='NoError',
                                                  status='Charging', timestamp=iso(ini)))
            t = ini + INTERVALO_MEDICAO
            suspenso = False
            while t < fim:
                carregado = min(e_wh, round(p_kw * 1000 * (t - ini).total_seconds() / 3600))
                if t >= fim_carga and not suspenso:
                    await cp.call(call.StatusNotification(connector_id=1, error_code='NoError',
                                                          status='SuspendedEV', timestamp=iso(fim_carga)))
                    suspenso = True
                await cp.call(call.MeterValues(connector_id=1, transaction_id=tx, meter_value=[{
                    'timestamp': iso(t),
                    'sampledValue': [{'value': str(contador_wh + carregado),
                                      'measurand': 'Energy.Active.Import.Register', 'unit': 'Wh'}]}]))
                t += INTERVALO_MEDICAO
            contador_wh += e_wh
            await cp.call(call.StopTransaction(meter_stop=contador_wh, timestamp=iso(fim), transaction_id=tx,
                                               reason='EVDisconnected'))
            await cp.call(call.StatusNotification(connector_id=1, error_code='NoError',
                                                  status='Available', timestamp=iso(fim)))
        tarefa.cancel()


async def ataque_s1(station_id, quando):
    """S1: o atacante liga-se com o ID de um posto legítimo que está ligado."""
    url = f'ws://localhost:{PORTA}/{station_id}?ataque=1'
    async with websockets.connect(url, subprotocols=['ocpp1.6']) as ws:
        cp = PostoSimulado(station_id, ws)
        tarefa = asyncio.create_task(cp.start())
        await cp.call(call.BootNotification(charge_point_vendor='LabSim', charge_point_model='Residencial'))
        r = await cp.call(call.StartTransaction(connector_id=1, id_tag='ATACANTE', meter_start=0,
                                                timestamp=iso(quando)))
        # Envia consumos falsos: 50 kWh em 15 minutos (200 kW).
        await cp.call(call.MeterValues(connector_id=1, transaction_id=r.transaction_id, meter_value=[{
            'timestamp': iso(quando + INTERVALO_MEDICAO),
            'sampledValue': [{'value': '50000', 'measurand': 'Energy.Active.Import.Register', 'unit': 'Wh'}]}]))
        await cp.call(call.StopTransaction(meter_stop=50000, timestamp=iso(quando + INTERVALO_MEDICAO),
                                           transaction_id=r.transaction_id))
        tarefa.cancel()


async def principal(csv_limpo, pasta):
    df = pd.read_csv(csv_limpo, parse_dates=['plugin_time', 'plugout_time'])
    # Amostra: 3 postos do local ASK, todas as sessões de novembro de 2019.
    amostra = df[(df.location == 'ASK') & (df.plugin_time >= '2019-11-01') & (df.plugin_time < '2019-12-01')]
    postos = amostra.user_id.value_counts().head(3).index.tolist()

    async with websockets.serve(ao_ligar, 'localhost', PORTA, subprotocols=['ocpp1.6']):
        # 1) Tráfego normal: os 3 postos em paralelo.
        await asyncio.gather(*(reproduzir_posto(p, amostra[amostra.user_id == p]) for p in postos))

        # 2) Ataque S1: o posto legítimo está ligado e o atacante liga-se com o mesmo ID.
        vitima = postos[0]
        async with websockets.connect(f'ws://localhost:{PORTA}/{vitima}', subprotocols=['ocpp1.6']) as ws:
            legit = PostoSimulado(vitima, ws)
            tarefa = asyncio.create_task(legit.start())
            await legit.call(call.BootNotification(charge_point_vendor='LabSim', charge_point_model='Residencial'))
            await ataque_s1(vitima, datetime(2019, 12, 1, 3, 0))
            tarefa.cancel()
        await asyncio.sleep(0.2)

    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / 'dataset_ocpp_poc.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(registos[0].keys()))
        w.writeheader()
        w.writerows(registos)
    pd.DataFrame(alertas).to_csv(pasta / 'alertas_poc.csv', index=False)

    reg = pd.DataFrame(registos)
    print(f'Postos simulados: {postos}')
    print(f'Sessões reproduzidas: {len(amostra[amostra.user_id.isin(postos)])}')
    print(f'Mensagens gravadas: {len(reg)} (normal: {(reg.etiqueta == "normal").sum()}, ataque: {(reg.etiqueta == "ataque").sum()})')
    print(reg[reg.tipo == 'CALL'].acao.value_counts().to_string())
    print('\nAlertas:')
    print(pd.DataFrame(alertas).to_string(index=False))


if __name__ == '__main__':
    asyncio.run(principal(sys.argv[1], sys.argv[2]))
