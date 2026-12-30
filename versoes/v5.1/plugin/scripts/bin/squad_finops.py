#!/usr/bin/env python3
"""Custos do squad (.squad/finops/).

  squad_finops.py add --item "<o quê>" --tipo estimativa|real --valor N --moeda USD
                      --periodo execucao|dia|mes|unico --fonte "<comando/fatura>"
                      [--metrica "1.2 TB lidos"] [--premissas "..."] [--run R]
  squad_finops.py squad --run R        registra no custos.jsonl o custo dos subagentes no run
  squad_finops.py orcamento --run R    confere o gasto do run contra orcamento_run_usd (project.md)
                                       exit 0 = OK | 10 = ALERTA | 11 = ESTOURO (o líder escala)
  squad_finops.py show                 imprime o registro

custos.jsonl é a fonte; custos.md é regenerado a cada gravação. Preços: precos.json.
O gasto do run soma os agentes que terminaram (SubagentStop), os que começaram e não registraram o fim
(interrompidos, lidos do transcript) e a sessão do líder (idem). Transcript que sumiu vira aviso de INCOMPLETO.
Fica fora só a última mensagem do líder, escrita depois do relatório final.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import functools
import glob
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from squad_common import SQUAD_AGENTS, transcript_usage  # copiado de scripts/hooks pelo setup
except ImportError:  # rodando de dentro do plugin
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))
    from squad_common import SQUAD_AGENTS, transcript_usage

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FDIR = os.path.join(ROOT, ".squad", "finops")
JSONL = os.path.join(FDIR, "custos.jsonl")
MD = os.path.join(FDIR, "custos.md")
FAMILIA = re.compile(r"opus|sonnet|haiku|fable|mythos")
TOKEN_KEYS = ("tokens_in", "tokens_out", "cache_read", "cache_write", "cache_write_1h")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_jsonl(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    return rows


def load_prices():
    try:
        with open(os.path.join(FDIR, "precos.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def price_for(model, prices):
    """Preço do modelo: igualdade ou o trecho de nome MAIS LONGO contido no id do modelo
    (assim 'opus-5-5' vence 'opus-5' para claude-opus-5-5-2026...)."""
    table = {k: v for k, v in (prices.get("modelos") or {}).items() if not k.startswith("_")}
    if not model:
        return None
    if model in table:
        return table[model]
    hits = [k for k in table if k and k in model]
    if hits:
        return table[max(hits, key=len)]
    # versão mais nova que a tabela: o maior preço da família. Contar zero desligaria o limite de orçamento em silêncio.
    familia = FAMILIA.search(model)
    irmaos = [v for k, v in table.items() if familia and familia.group(0) in k]
    return max(irmaos, key=lambda v: v.get("saida_por_mtok", 0)) if irmaos else None


def fora_da_tabela(model, prices):
    return not any(k and k in (model or "") for k in (prices.get("modelos") or {}) if not k.startswith("_"))


def ressalva(s):
    """Aviso que acompanha o total quando ele não é exato ('' se é)."""
    if s.get("sem_registro"):
        return f" (INCOMPLETO: sem registro do gasto de {', '.join(s['sem_registro'])}, que não terminou)"
    if s["sem_preco"]:
        return f" (INCOMPLETO: falta o preço de {', '.join(s['sem_preco'])} em .squad/finops/precos.json)"
    if s["aproximados"]:
        return f" (aproximado: {', '.join(s['aproximados'])} com o preço de outra versão da família)"
    return ""


def cost_of(model, tokens, prices):
    """Custo em moeda para um dicionário de tokens; None se não houver preço."""
    p = price_for(model, prices)
    if not p:
        return None
    return (tokens.get("tokens_in", 0) * p.get("entrada_por_mtok", 0)
            + tokens.get("tokens_out", 0) * p.get("saida_por_mtok", 0)
            + tokens.get("cache_read", 0) * p.get("cache_leitura_por_mtok", 0)
            + tokens.get("cache_write", 0) * p.get("cache_escrita_por_mtok", 0)
            + tokens.get("cache_write_1h", 0) * p.get("cache_escrita_1h_por_mtok", 2 * p.get("entrada_por_mtok", 0))) / 1_000_000


def render():
    rows = read_jsonl(JSONL)
    out = ["# Registro de custos", "",
           "> Gerado por `.squad/bin/squad_finops.py` a partir de `custos.jsonl`. Não edite à mão.", "",
           "| Data | Item | Tipo | Valor | Período | Métrica | Fonte | Premissas | Run |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in reversed(rows):
        v = r.get("valor")
        valor = (f"{v:.4f} {r.get('moeda', '')}" if isinstance(v, (int, float)) and abs(v) < 1
                 else f"{v:,.2f} {r.get('moeda', '')}" if isinstance(v, (int, float)) else "sem preço")
        out.append(f"| {r['ts'][:10]} | {r['item']} | {r['tipo']} | {valor} | {r.get('periodo', '')} | "
                   f"{r.get('metrica', '')} | {r.get('fonte', '')} | {r.get('premissas', '')} | {r.get('run') or ''} |")
    os.makedirs(FDIR, exist_ok=True)
    with open(MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")


def append(row):
    os.makedirs(FDIR, exist_ok=True)
    with open(JSONL, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    render()


@functools.lru_cache(maxsize=256)
def _uso(path, _tamanho, desde, ate):
    return transcript_usage(path, desde, ate)


def uso_do_transcript(sessao, agente=None, desde="", ate=""):
    """Tokens lidos do transcript que o Claude Code guarda na máquina; None se ele não existe mais."""
    if not re.fullmatch(r"[\w-]+", sessao or "") or (agente and not re.fullmatch(r"[\w-]+", agente)):
        return None
    nome = os.path.join(sessao, "subagents", f"agent-{agente}.jsonl") if agente else f"{sessao}.jsonl"
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    achados = glob.glob(os.path.join(glob.escape(base), "projects", "*", nome))
    if not achados:
        return None
    uso = _uso(achados[0], os.path.getsize(achados[0]), desde, ate)
    return uso if uso["mensagens"] else None


def inicio_do_lider(run, start):
    """O líder lê as instruções e o pedido antes de o run ganhar número: conta até 10 min antes, sem invadir o run anterior."""
    limite = (datetime.fromisoformat(start) - timedelta(minutes=10)).isoformat(timespec="seconds") if start else ""
    for p in glob.glob(os.path.join(glob.escape(ROOT), ".squad", "runs", "*", "estado.json")):
        try:
            with open(p, encoding="utf-8") as fh:
                e = json.load(fh)
        except Exception:
            continue
        if e.get("run") != run and (e.get("criado_em") or "") < start:
            limite = max(limite, e.get("atualizado_em") or "")
    return min(limite, start)


def eventos_de_gasto(run):
    """Um evento por agente do run e um por sessão do líder: [evento]. Quem não registrou o fim vem do transcript.

    `interrompido`: começou e não terminou (caiu, foi parado ou ainda roda). `sem_registro`: nem o transcript existe."""
    try:
        with open(os.path.join(ROOT, ".squad", "runs", run, "estado.json"), encoding="utf-8") as fh:
            est = json.load(fh)
    except Exception:
        sys.exit(f"run não encontrado: {run}")
    start = est.get("criado_em") or ""
    aberto = est.get("status") == "em_andamento"
    end = now() if aberto else (est.get("atualizado_em") or now())
    ultimo, sessoes, lideres = {}, [], {}
    for e in read_jsonl(os.path.join(ROOT, ".squad", "quality", "events.jsonl")):
        if not start <= (e.get("ts") or "") <= end:
            continue
        if e.get("event") in ("SubagentStart", "SubagentStop"):
            ultimo[e.get("agent_id") or id(e)] = e
            s = e.get("session_id")
            if e["event"] == "SubagentStart" and s and s not in sessoes and e.get("agent") in SQUAD_AGENTS:
                sessoes.append(s)
        elif e.get("event") == "SessaoLider":
            lideres[e.get("session_id")] = e
    out = []
    for agent_id, e in ultimo.items():
        if e["event"] == "SubagentStart":
            uso = uso_do_transcript(e.get("session_id"), str(agent_id))
            if uso is None and e.get("agent") not in SQUAD_AGENTS:
                continue
            e = {**e, "event": "SubagentStop", "interrompido": True, **(uso or {"sem_registro": True})}
        out.append(e)
    for s in sessoes:
        uso = uso_do_transcript(s, desde=inicio_do_lider(run, start), ate="" if aberto else end)
        if uso:
            lideres[s] = {"event": "SessaoLider", "ts": start, "session_id": s, "agent": "lider", **uso}
    return out + list(lideres.values())


def registrar_pendentes(run):
    """No fim do run, grava em events.jsonl o que só estava nos transcripts, que o Claude Code apaga com o tempo."""
    with open(os.path.join(ROOT, ".squad", "quality", "events.jsonl"), "a", encoding="utf-8") as fh:
        for e in eventos_de_gasto(run):
            if e["event"] == "SessaoLider" or (e.get("interrompido") and not e.get("gravado")):
                fh.write(json.dumps({**e, "ts": now(), "gravado": True}, ensure_ascii=False) + "\n")


def summarize(run):
    prices = load_prices()
    by_model = defaultdict(lambda: defaultdict(int))
    by_agent = defaultdict(lambda: defaultdict(int))
    sem_registro = []
    for e in eventos_de_gasto(run):
        agent = e.get("agent") or "?"
        if e.get("sem_registro"):
            sem_registro.append(agent)
            continue
        model = e.get("modelo") or "desconhecido"
        for key in TOKEN_KEYS:
            by_model[model][key] += int(e.get(key) or 0)
            by_agent[(agent, model, bool(e.get("interrompido")))][key] += int(e.get(key) or 0)
    total, priced_all = 0.0, not sem_registro
    agents, partes = [], {"agentes": 0.0, "interrompidos": 0.0, "lider": 0.0}
    for (agent, model, interrompido), t in sorted(by_agent.items()):
        c = cost_of(model, t, prices)
        if c is None:
            priced_all = False
        else:
            total += c
            partes["lider" if agent == "lider" else "interrompidos" if interrompido else "agentes"] += c
        agents.append({"agente": agent, "modelo": model, "interrompido": interrompido, "custo": None if c is None else round(c, 4), **t})
    modelos = sorted({m for _, m, _ in by_agent})
    return {"total": round(total, 4), "completo": priced_all, "sem_preco": [m for m in modelos if price_for(m, prices) is None],
            "aproximados": [m for m in modelos if price_for(m, prices) and fora_da_tabela(m, prices)], "moeda": prices.get("moeda", "USD"),
            "sem_registro": sem_registro, "partes": {k: round(v, 4) for k, v in partes.items()},
            "por_modelo": {m: dict(t) for m, t in by_model.items()}, "por_agente": agents}


def detalhe(s):
    """'agentes 9.01 + interrompidos 1.59 + líder 3.31' (só as partes que existem)."""
    nomes = {"agentes": "agentes", "interrompidos": "agentes que não terminaram", "lider": "líder"}
    return " + ".join(f"{nomes[k]} {v:.2f}" for k, v in s["partes"].items() if v)


def cmd_add(args):
    if args.tipo not in ("estimativa", "real"):
        sys.exit("tipo deve ser estimativa ou real")
    append({"ts": now(), "item": args.item, "tipo": args.tipo, "valor": args.valor, "moeda": args.moeda,
            "periodo": args.periodo, "metrica": args.metrica, "fonte": args.fonte,
            "premissas": args.premissas, "run": args.run})
    print(f"ok: {args.item} = {args.valor} {args.moeda} ({args.tipo})")


def cmd_squad(args):
    s = summarize(args.run)
    lines = [f"{a['agente']} ({a['modelo']}{', não terminou' if a['interrompido'] else ''}): in={a['tokens_in']:,} out={a['tokens_out']:,} "
             f"cache_r={a['cache_read']:,} cache_w={a['cache_write']:,} "
             f"custo={'%.4f %s' % (a['custo'], s['moeda']) if a['custo'] is not None else 'sem preço'}"
             for a in s["por_agente"]]
    metric = "; ".join(lines) or "sem telemetria de subagentes no período do run"
    has = bool(s["por_agente"])
    append({"ts": now(), "item": f"execução do squad (run {args.run})", "tipo": "real",
            "valor": s["total"] if has and s["completo"] else None, "moeda": s["moeda"],
            "periodo": "execucao", "metrica": metric[:800], "fonte": "telemetria dos hooks e transcripts × precos.json",
            "premissas": ressalva(s).strip(),
            "run": args.run})
    print("\n".join(lines) or metric)
    print(f"total: {s['total']:.2f} {s['moeda']}" + ressalva(s) + (f" = {detalhe(s)}" if s["total"] else ""))


def read_budget():
    budget, alert = None, 0.7
    try:
        with open(os.path.join(ROOT, ".squad", "project.md"), encoding="utf-8") as fh:
            text = fh.read()
        m = re.search(r"orcamento_run_usd:\s*([\d.,]+)", text)
        if m:
            budget = float(m.group(1).replace(",", "."))
        m = re.search(r"alerta_orcamento:\s*([\d.,]+)", text)
        if m:
            alert = float(m.group(1).replace(",", "."))
    except Exception:
        pass
    return budget, alert


def cmd_orcamento(args):
    budget, alert = read_budget()
    s = summarize(args.run)
    gasto = s["total"]
    if budget is None:
        print(f"SEM_ORCAMENTO gasto={gasto:.2f} {s['moeda']} (defina orcamento_run_usd em .squad/project.md)")
        return
    parcial = ressalva(s)
    if gasto >= budget:
        print(f"ESTOURO gasto={gasto:.2f} de {budget:.2f} {s['moeda']}{parcial}. Pergunte ao usuário antes de seguir.")
        sys.exit(11)
    if gasto >= budget * alert:
        print(f"ALERTA gasto={gasto:.2f} de {budget:.2f} {s['moeda']} ({gasto / budget:.0%}){parcial}")
        sys.exit(10)
    print(f"OK gasto={gasto:.2f} de {budget:.2f} {s['moeda']} ({gasto / budget:.0%}){parcial} = {detalhe(s) or 'nada ainda'}")


def cmd_show(_args):
    if not os.path.exists(MD):
        render()
    with open(MD, encoding="utf-8") as fh:
        print(fh.read())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--item", required=True)
    a.add_argument("--tipo", required=True)
    a.add_argument("--valor", type=float)
    a.add_argument("--moeda", default="USD")
    a.add_argument("--periodo", default="unico")
    a.add_argument("--fonte", required=True)
    a.add_argument("--metrica", default="")
    a.add_argument("--premissas", default="")
    a.add_argument("--run")
    a.set_defaults(func=cmd_add)
    s = sub.add_parser("squad")
    s.add_argument("--run", required=True)
    s.set_defaults(func=cmd_squad)
    o = sub.add_parser("orcamento")
    o.add_argument("--run", required=True)
    o.set_defaults(func=cmd_orcamento)
    sh = sub.add_parser("show")
    sh.set_defaults(func=cmd_show)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
