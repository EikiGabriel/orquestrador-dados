"""Implementação de referência das multas (Python puro, independente do Spark).

O avaliador usa calcular(); as opções existem para provar que cada armadilha muda o número.
Não copie para o projeto avaliado.
"""
import csv
import json
import os
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

SP, UTC = ZoneInfo("America/Sao_Paulo"), ZoneInfo("UTC")


def _csv(pasta, nome, sep):
    with open(os.path.join(pasta, nome), encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=sep))


def _br(texto):
    return datetime.strptime(texto, "%d/%m/%Y").date() if texto else None


def calcular(pasta, fuso=SP, feriado_br=True, feriado_uf=True, dias_corridos=False, teto=True, contrato="postagem",
             tentativa_para=True, estorno=True):
    """{'multas': {pedido: {...}}, 'pendencias': {pedidos}, 'orfaos': {pedidos}}"""
    feriados = [(_br(f["data"]), f["abrangencia"]) for f in _csv(pasta, "feriados.csv", ";")]
    contratos = _csv(pasta, "contratos.csv", ";")
    encerradas = {t["transportadora_id"] for t in _csv(pasta, "transportadoras.csv", ",") if t["encerrada_em"]}
    pedidos = {int(p["pedido_id"]): p for p in _csv(pasta, "pedidos.csv", ",")}
    eventos, orfaos = {}, set()
    with open(os.path.join(pasta, "eventos_rastreio.jsonl"), encoding="utf-8") as fh:
        for e in {(x := json.loads(l))["evento_id"]: x for l in fh if l.strip()}.values():
            pid = int(e["pedido"].replace("P-", ""))
            e = dict(e, tipo=e["tipo"].strip().upper(), ts=datetime.fromisoformat(e["ts"].replace("Z", "+00:00")))
            eventos.setdefault(pid, []).append(e) if pid in pedidos else orfaos.add(pid)

    def util(d, uf):
        if dias_corridos:
            return True
        return d.weekday() < 5 and not any(
            d == f and ((a == "BR" and feriado_br) or (a == uf and feriado_uf)) for f, a in feriados)

    multas, pendencias = {}, set()
    for pid, p in pedidos.items():
        evs = sorted(eventos.get(pid, []), key=lambda e: e["ts"])
        entrega = None
        for e in evs:
            if e["tipo"] == "ENTREGUE" and entrega is None:
                entrega = e["ts"]
            elif e["tipo"] == "ENTREGA_ESTORNADA" and estorno:
                entrega = None
        if entrega is None:
            pendencias.add(pid)
            continue
        uf, postado = p["uf_destino"], datetime.fromisoformat(p["postado_em"].replace("Z", "+00:00")).astimezone(fuso).date()
        dia_entrega = entrega.astimezone(fuso).date()
        fim = dia_entrega
        ausente = [e["ts"] for e in evs if e["tipo"] == "TENTATIVA" and e["motivo"] == "DESTINATARIO_AUSENTE"]
        if tentativa_para and ausente:
            fim = min(fim, min(ausente).astimezone(fuso).date())
        limite, faltam = postado, int(p["prazo_dias_uteis"])
        while faltam:
            limite += timedelta(days=1)
            faltam -= util(limite, uf)
        atraso = sum(util(limite + timedelta(days=i), uf) for i in range(1, (fim - limite).days + 1))
        ref = postado if contrato == "postagem" else dia_entrega
        c = next(c for c in contratos if c["transportadora_id"] == p["transportadora_id"]
                 and _br(c["vigencia_inicio"]) <= ref <= (_br(c["vigencia_fim"]) or date.max))
        pct = Decimal(c["multa_pct_dia"].replace(",", ".")) * atraso
        if teto:
            pct = min(pct, Decimal(c["teto_pct"].replace(",", ".")))
        valor = (Decimal(p["valor_frete"]) * pct / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        multas[pid] = {"transportadora": p["transportadora_id"], "competencia": dia_entrega.strftime("%Y-%m"),
                       "dias_atraso": atraso, "valor": valor, "retida": p["transportadora_id"] in encerradas}
    return {"multas": multas, "pendencias": pendencias, "orfaos": orfaos}


if __name__ == "__main__":
    pasta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples", "demo-databricks", "dados", "landing")
    base = calcular(pasta)
    for pid, m in base["multas"].items():
        print(pid, *m.values())
    print("pendências", base["pendencias"], "órfãos", base["orfaos"])
    totais = {}
    for m in base["multas"].values():
        k = (m["transportadora"], m["competencia"])
        totais[k] = totais.get(k, 0) + m["valor"]
    print("totais", {k: str(v) for k, v in totais.items() if v})
    for nome, op in {"dia em UTC": {"fuso": UTC}, "sem feriado nacional": {"feriado_br": False},
                     "sem feriado estadual": {"feriado_uf": False}, "dias corridos": {"dias_corridos": True},
                     "sem teto": {"teto": False}, "contrato na data da entrega": {"contrato": "entrega"},
                     "tentativa não para o relógio": {"tentativa_para": False}, "ignora estorno": {"estorno": False}}.items():
        r = calcular(pasta, **op)["multas"]
        dif = {k: (str(r[k]["valor"]), r[k]["competencia"]) for k in r if r[k] != base["multas"][k]}
        print(f"- {nome}: {dif}")
