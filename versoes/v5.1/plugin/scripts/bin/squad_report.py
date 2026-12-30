#!/usr/bin/env python3
"""Scorecard de qualidade do squad.

Lê .squad/quality/ledger.jsonl (escrito por squad.py a partir dos blocos squad:resumo) e
.squad/quality/events.jsonl (telemetria dos hooks) e imprime Markdown.
Com --write, salva em .squad/quality/scorecard.md.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from squad_finops import cost_of, load_prices  # noqa: E402
from squad_ledger import effective_rows, read_raw  # noqa: E402

SEVS = ("critica", "alta", "media", "baixa")
DIMS = ("correcao", "regras", "seguranca", "testes", "escopo")
GROUPS = ("especificacao", "desalinhamento", "verificacao")


def root_dir():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read_jsonl(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    return rows


def pct(num, den):
    return f"{(100.0 * num / den):.0f}%" if den else "n/a"


def avg(values):
    return f"{sum(values) / len(values):.2f}" if values else "n/a"


def parse_ts(value):
    try:
        return datetime.fromisoformat(value)
    except Exception:
        return None


def fmt_tokens(n):
    return f"{n / 1_000_000:.2f}M" if n >= 1_000_000 else f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def build_report(ledger, events):
    out = ["# Scorecard de qualidade do squad", "",
           f"_Gerado em {datetime.now().strftime('%Y-%m-%d %H:%M')}. "
           f"{len(ledger)} registros no ledger, {len(events)} eventos de telemetria._", ""]

    runs = defaultdict(list)
    for row in ledger:
        if row.get("run"):
            runs[row["run"]].append(row)

    def run_mode(rows):
        modes = [r.get("modo") for r in rows if r.get("modo")]
        return modes[-1] if modes else "?"

    # ---- Visão geral -------------------------------------------------------
    reviewed, first_pass, approved_iters = 0, 0, []
    finals = Counter()
    by_mode = defaultdict(lambda: {"runs": 0, "primeira": 0, "revisados": 0, "iters": []})
    for run_id, rows in runs.items():
        mode = run_mode(rows)
        by_mode[mode]["runs"] += 1
        reviews = sorted((r for r in rows if r.get("stage") == "revisao"), key=lambda r: r.get("iter", 0))
        if reviews:
            reviewed += 1
            by_mode[mode]["revisados"] += 1
            if reviews[0].get("status") == "APROVADO":
                first_pass += 1
                by_mode[mode]["primeira"] += 1
            approved = [r for r in reviews if r.get("status") == "APROVADO"]
            if approved:
                approved_iters.append(approved[0].get("iter", 0))
                by_mode[mode]["iters"].append(approved[0].get("iter", 0))
        final = [r for r in rows if r.get("stage") == "final"]
        if final:
            finals[final[-1].get("status", "?")] += 1
    escapes = sum(1 for r in ledger if r.get("stage") == "escape")
    contest = sum(int(r.get("contestados") or 0) for r in ledger)

    out += ["## Visão geral", "", "| Métrica | Valor |", "|---|---|",
            f"| Runs registrados | {len(runs)} |",
            f"| Aprovação de primeira (iteração 1) | {pct(first_pass, reviewed)} ({first_pass}/{reviewed}) |",
            f"| Iterações médias até aprovar | {avg(approved_iters)} |",
            f"| Desfechos finais | {', '.join(f'{k}: {v}' for k, v in finals.items()) or 'n/a'} |",
            f"| Contestações de tickets | {contest} |",
            f"| Bugs que escaparam (registrados) | {escapes} |", ""]

    if by_mode:
        out += ["## Por modo (triagem)", "", "| Modo | Runs | Aprovação de primeira | Iterações até aprovar |", "|---|---|---|---|"]
        for mode in ("P", "M", "G", "?"):
            if mode in by_mode:
                m = by_mode[mode]
                out.append(f"| {mode} | {m['runs']} | {pct(m['primeira'], m['revisados'])} | {avg(m['iters'])} |")
        out.append("")

    # ---- Rubrica -----------------------------------------------------------
    scores = defaultdict(list)
    for row in ledger:
        if row.get("stage") == "revisao":
            for dim, value in (row.get("rubrica") or {}).items():
                scores[dim].append(int(value))
    out += ["## Rubrica do revisor (média 0–2)", ""]
    if scores:
        out += ["| Dimensão | Média | Notas 0 |", "|---|---|---|"]
        for dim in DIMS:
            vals = scores.get(dim, [])
            out.append(f"| {dim} | {avg(vals)} | {sum(1 for v in vals if v == 0)} |")
    else:
        out.append("_Sem notas registradas._")
    out.append("")

    # ---- Achados por estágio ----------------------------------------------
    by_stage = defaultdict(Counter)
    for row in ledger:
        for sev in SEVS:
            by_stage[row.get("stage", "?")][sev] += int((row.get("achados") or {}).get(sev, 0) or 0)
    out += ["## Achados registrados por estágio (soma das iterações)", "",
            "_Um achado que continua aberto é contado em cada iteração. Para o que está aberto agora, veja 'Últimos runs'._", "",
            "| Estágio | Crítica | Alta | Média | Baixa |", "|---|---|---|---|---|"]
    for stage in ("perfil", "impacto", "build", "orquestracao", "adversarial", "seguranca", "regras", "revisao", "escape"):
        if stage in by_stage:
            c = by_stage[stage]
            out.append(f"| {stage} | {c['critica']} | {c['alta']} | {c['media']} | {c['baixa']} |")
    out.append("")

    # ---- Categorias de produto --------------------------------------------
    cats, cat_runs = Counter(), defaultdict(set)
    for row in ledger:
        for cat in row.get("categorias") or []:
            cats[cat] += 1
            cat_runs[cat].add(row.get("run"))
    out += ["## Erros de produto mais frequentes", ""]
    if cats:
        out += ["| Categoria | Ocorrências | Runs distintos |", "|---|---|---|"]
        out += [f"| {c} | {n} | {len(cat_runs[c])} |" for c, n in cats.most_common(10)]
    else:
        out.append("_Nenhuma categoria registrada._")
    out.append("")

    # ---- Falhas de processo (MAST) ----------------------------------------
    proc = Counter()
    for row in ledger:
        for cat in row.get("processo") or []:
            proc[cat] += 1
    contract_viol = sum(1 for e in events if e.get("event") == "ContractViolation")
    contract_retry = sum(1 for e in events if e.get("event") == "ContractRetry")
    own_blocks = sum(1 for e in events if e.get("event") == "OwnershipBlock")
    out += ["## Falhas de processo do squad", "",
            "| Grupo | Ocorrências | Principais |", "|---|---|---|"]
    for group in GROUPS:
        items = {k: v for k, v in proc.items() if k.startswith(group + "/")}
        top = ", ".join(f"{k.split('/', 1)[1]} ({v})" for k, v in Counter(items).most_common(3)) or "-"
        out.append(f"| {group} | {sum(items.values())} | {top} |")
    out += ["", f"Telemetria: relatório fora do contrato corrigido após bloqueio = {contract_retry}, "
                f"encerrado fora do contrato = {contract_viol}, escrita fora da posse bloqueada = {own_blocks}.", ""]

    # ---- Verificação -------------------------------------------------------
    out += ["## Verificação (relatada pelos agentes)", "",
            f"- Gates executados com sucesso: {sum(int(r.get('cmds_ok') or 0) for r in ledger)}",
            f"- Gates com falha: {sum(int(r.get('cmds_falha') or 0) for r in ledger)}",
            f"- Itens NÃO VERIFICADO: {sum(int(r.get('nao_verificado') or 0) for r in ledger)}", ""]

    # ---- Telemetria por agente --------------------------------------------
    starts, durations = {}, defaultdict(list)
    invocations, bash_ok, bash_fail, blocks = Counter(), Counter(), Counter(), Counter()
    last_stop = {}
    for ev in events:
        name, agent = ev.get("event"), ev.get("agent") or "main"
        if name == "SubagentStart":
            invocations[agent] += 1
            starts[ev.get("agent_id")] = parse_ts(ev.get("ts"))
        elif name == "SubagentStop":
            last_stop[ev.get("agent_id") or id(ev)] = ev
        elif name == "PostToolUse":
            bash_ok[agent] += 1
        elif name == "PostToolUseFailure":
            bash_fail[agent] += 1
        elif name in ("GuardBlock", "OwnershipBlock"):
            blocks[agent] += 1
    tokens = defaultdict(Counter)
    models = defaultdict(Counter)
    for agent_id, ev in last_stop.items():
        agent = ev.get("agent") or "?"
        t0, t1 = starts.get(agent_id), parse_ts(ev.get("ts"))
        if t0 and t1:
            durations[agent].append((t1 - t0).total_seconds())
        for key in ("tokens_in", "tokens_out", "cache_read", "cache_write", "cache_write_1h"):
            tokens[agent][key] += int(ev.get(key) or 0)
        if ev.get("modelo"):
            models[agent][ev["modelo"]] += 1
    agents = sorted(set(invocations) | set(bash_ok) | set(bash_fail) | set(blocks) | set(tokens))
    prices = load_prices()
    out += ["## Telemetria por agente (hooks)", ""]
    if agents:
        out += ["| Agente | Invocações | Duração média | Tokens entrada (+cache) | Tokens saída | Modelo mais usado | Custo (US$) | Cmds ok | Cmds falha | Bloqueios |",
                "|---|---|---|---|---|---|---|---|---|---|"]
        total_cost, priced_all = 0.0, True
        for a in agents:
            d = durations.get(a)
            dur = f"{sum(d) / len(d) / 60:.1f} min" if d else "n/a"
            t = tokens.get(a, Counter())
            tin = t["tokens_in"] + t["cache_read"] + t["cache_write"] + t["cache_write_1h"]
            model = models[a].most_common(1)[0][0] if models.get(a) else "-"
            cost = cost_of(model, t, prices) if t else 0.0
            if cost is None:
                priced_all = False
            else:
                total_cost += cost
            cost_txt = "sem preço" if cost is None else f"{cost:,.2f}"
            out.append(f"| {a} | {invocations[a]} | {dur} | {fmt_tokens(tin)} | {fmt_tokens(t['tokens_out'])} | {model} | "
                       f"{cost_txt} | {bash_ok[a]} | {bash_fail[a]} | {blocks[a]} |")
        out += ["", f"Custo total de subagentes: **US$ {total_cost:,.2f}**"
                + ("" if priced_all else " (parcial: há modelos sem preço em .squad/finops/precos.json)")
                + ". A sessão do líder fica fora desta tabela; o gasto de cada run, em custos.md, inclui o líder."]
    else:
        out.append("_Sem telemetria ainda._")
    out.append("")

    # ---- Últimos runs ------------------------------------------------------
    out += ["## Últimos runs", ""]
    if runs:
        out += ["| Run | Modo | Iterações | Desfecho | Em aberto no fim (C/A/M/B) |", "|---|---|---|---|---|"]
        for run_id in sorted(runs, reverse=True)[:10]:
            rows = runs[run_id]
            iters = max((r.get("iter", 0) for r in rows), default=0)
            final = next((r.get("status") for r in reversed(rows) if r.get("stage") == "final"), "em andamento")
            reviews = [r for r in rows if r.get("stage") == "revisao"]
            if reviews:
                last = max(reviews, key=lambda r: r.get("iter", 0)).get("achados") or {}
                aberto = "/".join(str(int(last.get(s, 0) or 0)) for s in SEVS)
            else:
                aberto = "sem revisão"
            out.append(f"| {run_id} | {run_mode(rows)} | {iters} | {final} | {aberto} |")
        out += ["", "_Em aberto no fim = contagens da última revisão do run (o que o revisor ainda considera aberto, de todas as origens)._"]
    else:
        out.append("_Nenhum run registrado._")
    out.append("")
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true", help="salva em .squad/quality/scorecard.md")
    args = p.parse_args()
    qdir = os.path.join(root_dir(), ".squad", "quality")
    report = build_report(effective_rows(read_raw(os.path.join(qdir, "ledger.jsonl"))),
                          read_jsonl(os.path.join(qdir, "events.jsonl")))
    print(report)
    if args.write:
        os.makedirs(qdir, exist_ok=True)
        with open(os.path.join(qdir, "scorecard.md"), "w", encoding="utf-8") as fh:
            fh.write(report + "\n")


if __name__ == "__main__":
    main()
