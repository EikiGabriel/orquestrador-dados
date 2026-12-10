#!/usr/bin/env python3
"""Scorecard de qualidade do squad.

Lê .squad/quality/ledger.jsonl (métricas registradas pelo agente qualidade) e
.squad/quality/events.jsonl (telemetria dos hooks) e imprime um relatório em
Markdown. Com --write, também salva em .squad/quality/scorecard.md.
"""
import argparse
import json
import os
from collections import Counter, defaultdict
from datetime import datetime

SEVS = ("critica", "alta", "media", "baixa")


def root_dir():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read_jsonl(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def pct(num, den):
    return f"{(100.0 * num / den):.0f}%" if den else "n/a"


def parse_ts(value):
    try:
        return datetime.fromisoformat(value)
    except Exception:
        return None


def build_report(ledger, events):
    out = ["# Scorecard de qualidade do squad", ""]
    out.append(f"_Gerado em {datetime.now().strftime('%Y-%m-%d %H:%M')}. "
               f"{len(ledger)} registros no ledger, {len(events)} eventos de telemetria._")
    out.append("")

    runs = defaultdict(list)
    for row in ledger:
        if row.get("run"):
            runs[row["run"]].append(row)

    # ---- Visão geral -------------------------------------------------------
    reviewed, first_pass, approved_iters = 0, 0, []
    finals = Counter()
    for run_id, rows in runs.items():
        reviews = sorted((r for r in rows if r.get("stage") == "revisao"), key=lambda r: r.get("iter", 0))
        if reviews:
            reviewed += 1
            if reviews[0].get("status") == "APROVADO":
                first_pass += 1
            approved = [r for r in reviews if r.get("status") == "APROVADO"]
            if approved:
                approved_iters.append(approved[0].get("iter", 0))
        final = [r for r in rows if r.get("stage") == "final"]
        if final:
            finals[final[-1].get("status", "?")] += 1
    escapes = sum(1 for r in ledger if r.get("stage") == "escape")

    out += ["## Visão geral", "",
            "| Métrica | Valor |", "|---|---|",
            f"| Runs registrados | {len(runs)} |",
            f"| Runs com revisão | {reviewed} |",
            f"| Aprovação de primeira (iteração 1) | {pct(first_pass, reviewed)} ({first_pass}/{reviewed}) |",
            f"| Iterações médias até aprovar | {(sum(approved_iters) / len(approved_iters)):.1f} |" if approved_iters
            else "| Iterações médias até aprovar | n/a |",
            f"| Desfechos finais | {', '.join(f'{k}: {v}' for k, v in finals.items()) or 'n/a'} |",
            f"| Bugs que escaparam (registrados) | {escapes} |",
            ""]

    # ---- Achados por estágio ----------------------------------------------
    by_stage = defaultdict(Counter)
    for row in ledger:
        for sev in SEVS:
            by_stage[row.get("stage", "?")][sev] += int((row.get("achados") or {}).get(sev, 0) or 0)
    out += ["## Achados por estágio", "",
            "| Estágio | Crítica | Alta | Média | Baixa |", "|---|---|---|---|---|"]
    for stage in ("build", "seguranca", "regras", "revisao", "escape"):
        if stage in by_stage:
            c = by_stage[stage]
            out.append(f"| {stage} | {c['critica']} | {c['alta']} | {c['media']} | {c['baixa']} |")
    out.append("")

    # ---- Categorias recorrentes -------------------------------------------
    cats = Counter()
    cat_runs = defaultdict(set)
    for row in ledger:
        for cat in row.get("categorias") or []:
            cats[cat] += 1
            cat_runs[cat].add(row.get("run"))
    out += ["## Categorias de erro mais frequentes", ""]
    if cats:
        out += ["| Categoria | Ocorrências | Runs distintos |", "|---|---|---|"]
        for cat, n in cats.most_common(10):
            out.append(f"| {cat} | {n} | {len(cat_runs[cat])} |")
    else:
        out.append("_Nenhuma categoria registrada ainda._")
    out.append("")

    # ---- Verificação ------------------------------------------------------
    nv = sum(int(r.get("nao_verificado") or 0) for r in ledger)
    ok = sum(int(r.get("cmds_ok") or 0) for r in ledger)
    fail = sum(int(r.get("cmds_falha") or 0) for r in ledger)
    out += ["## Verificação (relatada pelos agentes)", "",
            f"- Gates executados com sucesso: {ok}",
            f"- Gates com falha: {fail}",
            f"- Itens NÃO VERIFICADO: {nv}", ""]

    # ---- Telemetria por agente --------------------------------------------
    starts, durations = {}, defaultdict(list)
    invocations = Counter()
    bash_ok, bash_fail, blocks = Counter(), Counter(), Counter()
    for ev in events:
        name, agent = ev.get("event"), ev.get("agent") or "main"
        if name == "SubagentStart":
            invocations[agent] += 1
            starts[ev.get("agent_id")] = parse_ts(ev.get("ts"))
        elif name == "SubagentStop":
            t0, t1 = starts.pop(ev.get("agent_id"), None), parse_ts(ev.get("ts"))
            if t0 and t1:
                durations[agent].append((t1 - t0).total_seconds())
        elif name == "PostToolUse":
            bash_ok[agent] += 1
        elif name == "PostToolUseFailure":
            bash_fail[agent] += 1
        elif name == "GuardBlock":
            blocks[agent] += 1
    agents = sorted(set(invocations) | set(bash_ok) | set(bash_fail) | set(blocks))
    out += ["## Telemetria por agente (hooks)", ""]
    if agents:
        out += ["| Agente | Invocações | Duração média | Comandos ok | Comandos com falha | Bloqueios do guard |",
                "|---|---|---|---|---|---|"]
        for a in agents:
            d = durations.get(a)
            dur = f"{sum(d) / len(d) / 60:.1f} min" if d else "n/a"
            out.append(f"| {a} | {invocations[a]} | {dur} | {bash_ok[a]} | {bash_fail[a]} | {blocks[a]} |")
    else:
        out.append("_Sem telemetria ainda._")
    out.append("")

    # ---- Últimos runs ------------------------------------------------------
    out += ["## Últimos runs", ""]
    if runs:
        out += ["| Run | Iterações | Desfecho | Crít+Alta encontrados |", "|---|---|---|---|"]
        for run_id in sorted(runs, reverse=True)[:10]:
            rows = runs[run_id]
            iters = max((r.get("iter", 0) for r in rows), default=0)
            final = next((r.get("status") for r in reversed(rows) if r.get("stage") == "final"), "em andamento")
            hi = sum(int((r.get("achados") or {}).get("critica", 0)) + int((r.get("achados") or {}).get("alta", 0))
                     for r in rows if r.get("stage") != "final")
            out.append(f"| {run_id} | {iters} | {final} | {hi} |")
    else:
        out.append("_Nenhum run registrado._")
    out.append("")
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true", help="salva em .squad/quality/scorecard.md")
    args = p.parse_args()
    qdir = os.path.join(root_dir(), ".squad", "quality")
    report = build_report(read_jsonl(os.path.join(qdir, "ledger.jsonl")),
                          read_jsonl(os.path.join(qdir, "events.jsonl")))
    print(report)
    if args.write:
        os.makedirs(qdir, exist_ok=True)
        with open(os.path.join(qdir, "scorecard.md"), "w", encoding="utf-8") as fh:
            fh.write(report + "\n")


if __name__ == "__main__":
    main()
