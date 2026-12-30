"""Estimativa de custo do run, mostrada antes do build, junto com o plano.

Base: o histórico deste projeto, quando um agente já rodou 2 vezes ou mais; senão, o que o benchmark mediu
por chamada em dois projetos (v4 e v4.1, 2026-12). É uma faixa, não um orçamento.
"""
import sys

sys.dont_write_bytecode = True

import re  # noqa: E402
import os  # noqa: E402
from collections import defaultdict  # noqa: E402

import squad_finops as F  # noqa: E402

# US$ por chamada: (projeto menor, projeto maior). O líder é por iteração.
MEDIDO = {"eng-dados": (1.03, 2.54), "eng-infra": (0.37, 0.70), "eng-orquestracao": (0.11, 0.38), "revisor": (0.66, 1.69),
          "seguranca": (0.37, 0.34), "regras-negocio": (0.39, 0.47), "testador-adversarial": (0.35, 1.01),
          "documentador": (0.33, 1.09), "perfilador-dados": (0.17, 0.29), "explorador-impacto": (0.21, 0.27),
          "lider": (0.94, 1.72)}
# o mesmo, em tarefas de 1 tabela num projeto de 3 arquivos (2 runs em dezembro de 2026): vale como mínimo sem histórico
PEQUENA = {"eng-dados": 0.21, "revisor": 0.23, "seguranca": 0.05, "regras-negocio": 0.07, "testador-adversarial": 0.17,
           "documentador": 0.08, "lider": 0.38}
ENGENHEIROS = ("eng-dados", "eng-infra", "eng-orquestracao")
DINHEIRO = re.compile(r"valor|cent|amount|preco|preço|taxa|comiss|receita|multa|faturamento", re.I)


def historico():
    """{agente: [custo por chamada]} dos runs anteriores deste projeto."""
    precos, ultimo, out = F.load_prices(), {}, defaultdict(list)
    for e in F.read_jsonl(os.path.join(F.ROOT, ".squad", "quality", "events.jsonl")):
        if e.get("event") == "SubagentStop" and not e.get("interrompido"):  # trabalho pela metade puxaria a média para baixo
            ultimo[e.get("agent_id") or id(e)] = e
    for e in ultimo.values():
        c = F.cost_of(e.get("modelo") or "", {k: int(e.get(k) or 0) for k in F.TOKEN_KEYS}, precos)
        if c:
            out[(e.get("agent") or "").split(":")[-1]].append(c)
    return out


def escala(hist):
    """Quanto este projeto custa em relação ao benchmark, para quem não tem histórico próprio (o líder nunca tem)."""
    vistos = [a for a in MEDIDO if hist.get(a)]
    if len(vistos) < 3:
        return None
    return sum(sum(hist[a]) / len(hist[a]) for a in vistos) / sum(sum(MEDIDO[a]) / 2 for a in vistos)


def faixa(agente, hist):
    h = hist.get(agente) or []
    if len(h) >= 2:
        media = sum(h) / len(h)
        return 0.8 * min(media, *h) + 0.2 * media, 0.8 * max(media, *h) + 0.2 * media, True
    if len(h) == 1:  # uma amostra já diz o tamanho do projeto, com folga maior
        return 0.7 * h[0], 1.6 * h[0], True
    a, b = sorted(MEDIDO[agente])
    f = escala(hist)
    return (a * f, b * f, False) if f else (PEQUENA.get(agente, a), b, False)


def estimar(run, modo, plano):
    """Faixa do que falta gastar: mínimo = aprovado de primeira; máximo = com uma 2ª iteração."""
    hist = historico()
    eng = [e for e in ENGENHEIROS if re.search(rf"\b{e}\b", plano)] or ["eng-dados"]
    uma = eng + ["revisor", "lider"]
    if modo in ("M", "G"):
        uma += ["seguranca"]
    if modo == "G":
        uma += ["regras-negocio"] + (["testador-adversarial"] if DINHEIRO.search(plano) else [])
    fim = ["documentador"] if modo in ("M", "G") else []
    refazer = eng + ["revisor", "lider"]
    minimo = sum(faixa(a, hist)[0] for a in uma + fim)
    maximo = sum(faixa(a, hist)[1] for a in uma + fim + refazer)
    try:
        gasto = F.summarize(run)["total"]
    except BaseException:  # summarize sai com sys.exit sem run
        gasto = 0.0
    do_projeto = sorted({a for a in uma + fim if faixa(a, hist)[2]})
    return {"modo": modo, "min": round(minimo, 2), "max": round(maximo, 2), "gasto": round(gasto, 2), "agentes": sorted(set(uma + fim)),
            "base": "histórico deste projeto" if len(do_projeto) > len(set(uma + fim)) / 2 else "medições do benchmark"}


def frase(e, moeda="US$"):
    v = lambda x: f"{x:.0f}" if x >= 10 or x == 0 else f"{x:.1f}".replace(".", ",")  # noqa: E731
    if e["base"] != "histórico deste projeto":
        e = dict(e, base="medições de outros projetos; uma tarefa pequena fica perto do mínimo, e a faixa se ajusta depois da primeira tarefa")
    return (f"mais {moeda} {v(e['min'])} a {v(e['max'])} (já gastos {v(e['gasto'])}); "
            f"o máximo conta uma 2ª rodada de correções. Base: {e['base']}")
