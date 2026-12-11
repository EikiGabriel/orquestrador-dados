#!/usr/bin/env python3
"""Ledger de qualidade e estado dos runs do squad.

  squad_ledger.py new-run "<slug>"                     cria o run e imprime o run_id
  squad_ledger.py add --run R --iter N --stage S --agent A --status X [opções]
  squad_ledger.py anular --id <id> --motivo "<por quê>"
  squad_ledger.py show [--run R] [--efetivo]           --efetivo: só o que vale após correções
  squad_ledger.py estado set --run R [--passo N] [--iter N] [--modo P|M|G] [--status s] [--nota t]
  squad_ledger.py estado show [--run R]                sem --run: último run em andamento

Correções (o ledger é só-acréscimo; nada é apagado):
  - Regravar a mesma chave (run, iter, stage, agent) SUBSTITUI a linha anterior: vale a mais recente.
  - `anular --id` invalida uma linha gravada por engano (ex.: iteração errada).
  - Linhas antigas sem id aparecem como L<número da linha> no `show` e podem ser anuladas assim.

Stages: triagem, perfil, impacto, build, orquestracao, adversarial, seguranca, regras,
finops, revisao, docs, final, escape.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
import re
import sys
import unicodedata
import uuid
from datetime import datetime, timezone

STAGES = {"triagem", "perfil", "impacto", "build", "orquestracao", "adversarial", "seguranca", "regras",
          "finops", "revisao", "docs", "final", "escape"}
RUBRIC_DIMS = ("correcao", "regras", "seguranca", "testes", "escopo")
PROCESS_GROUPS = ("especificacao", "desalinhamento", "verificacao")


def root_dir():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def squad_path(*parts):
    return os.path.join(root_dir(), ".squad", *parts)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def prod_markers():
    try:
        with open(squad_path("guardrails.json"), encoding="utf-8") as fh:
            return {m.lower() for m in json.load(fh).get("protected_env_markers", [])}
    except Exception:
        return {"prod", "prd", "production", "producao"}


def slugify(text):
    """Slug do run sem marcadores de produção: o nome do run aparece em caminhos e
    comandos e não deve parecer um alvo de produção para o guard."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    markers = prod_markers()
    words = [w for w in re.split(r"[^a-zA-Z0-9]+", text.lower()) if w and w not in markers]
    return "-".join(words)[:40].strip("-") or "tarefa"


def csv_list(value):
    return [c.strip() for c in (value or "").split(",") if c.strip()]


# ---------------------------------------------------------------- leitura ----
def read_raw(path=None):
    """Linhas do ledger, cada uma com '_id' (id gravado ou L<n> para linhas antigas)."""
    path = path or squad_path("quality", "ledger.jsonl")
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            row["_id"] = row.get("id") or f"L{n}"
            rows.append(row)
    return rows


def row_key(row):
    return (row.get("run"), row.get("iter"), row.get("stage"), row.get("agent"))


def effective_rows(rows):
    """Aplica anulações e substituições: para cada (run, iter, stage, agent) vale a linha mais recente."""
    annulled = {r.get("alvo") for r in rows if r.get("tipo") == "anulacao"}
    latest = {}
    order = []
    for row in rows:
        if row.get("tipo") == "anulacao" or row["_id"] in annulled:
            continue
        key = row_key(row)
        if key not in latest:
            order.append(key)
        latest[key] = row
    return [latest[k] for k in order]


# ---------------------------------------------------------------- estado ----
def estado_path(run):
    return squad_path("runs", run, "estado.json")


def read_estado(run):
    try:
        with open(estado_path(run), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def write_estado(run, data):
    os.makedirs(squad_path("runs", run), exist_ok=True)
    tmp = estado_path(run) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, estado_path(run))


def latest_open_run():
    runs_dir = squad_path("runs")
    if not os.path.isdir(runs_dir):
        return None
    for run in sorted(os.listdir(runs_dir), reverse=True):
        est = read_estado(run)
        if est and est.get("status") == "em_andamento":
            return run
    return None


def cmd_new_run(args):
    run_id = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slugify(args.slug)}"
    write_estado(run_id, {"run": run_id, "criado_em": now(), "status": "em_andamento",
                          "passo": None, "iter": 0, "modo": None, "git": {}, "historico": []})
    print(run_id)


def cmd_estado_set(args):
    est = read_estado(args.run)
    if est is None:
        sys.exit(f"run não encontrado: {args.run}")
    changes = {f: getattr(args, f) for f in ("passo", "iter", "modo", "status", "nota") if getattr(args, f) is not None}
    if "modo" in changes and changes["modo"] not in ("P", "M", "G"):
        sys.exit("modo deve ser P, M ou G")
    est.update(changes)
    est["atualizado_em"] = now()
    est.setdefault("historico", []).append({"ts": est["atualizado_em"], **changes})
    write_estado(args.run, est)
    print(f"estado {args.run}: passo={est.get('passo')} iter={est.get('iter')} modo={est.get('modo')} status={est.get('status')}")


def cmd_estado_show(args):
    run = args.run or latest_open_run()
    if not run:
        print("Nenhum run em andamento.")
        return
    est = read_estado(run)
    if est is None:
        sys.exit(f"run não encontrado: {run}")
    est = dict(est)
    est["arquivos"] = sorted(f for f in os.listdir(squad_path("runs", run)) if f != "estado.json")
    est.pop("historico", None)
    print(json.dumps(est, indent=2, ensure_ascii=False))


# ---------------------------------------------------------------- ledger ----
def parse_rubrica(value):
    rubric = {}
    for item in csv_list(value):
        if "=" not in item:
            sys.exit(f"rubrica inválida: '{item}' (use dimensao=nota)")
        dim, score = item.split("=", 1)
        dim = dim.strip().lower()
        if dim not in RUBRIC_DIMS:
            sys.exit(f"dimensão desconhecida: {dim}. Use: {', '.join(RUBRIC_DIMS)}")
        rubric[dim] = int(score)
        if rubric[dim] not in (0, 1, 2):
            sys.exit("nota da rubrica deve ser 0, 1 ou 2")
    return rubric


def parse_processo(value):
    cats = csv_list(value)
    for cat in cats:
        if "/" not in cat or cat.split("/", 1)[0] not in PROCESS_GROUPS:
            sys.exit(f"categoria de processo inválida: '{cat}'. Use <grupo>/<categoria>, grupos: {', '.join(PROCESS_GROUPS)}")
    return cats


def append(row):
    os.makedirs(squad_path("quality"), exist_ok=True)
    with open(squad_path("quality", "ledger.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def cmd_add(args):
    if args.stage not in STAGES:
        sys.exit(f"stage inválido: {args.stage}. Use um de: {', '.join(sorted(STAGES))}")
    row = {
        "id": uuid.uuid4().hex[:8], "ts": now(), "run": args.run, "iter": args.iter, "stage": args.stage,
        "agent": args.agent, "status": args.status.upper(),
        "modo": args.modo or (read_estado(args.run) or {}).get("modo"),
        "achados": {"critica": args.critica, "alta": args.alta, "media": args.media, "baixa": args.baixa},
        "categorias": csv_list(args.categorias),
        "processo": parse_processo(args.processo),
        "rubrica": parse_rubrica(args.rubrica),
        "cmds_ok": args.cmds_ok, "cmds_falha": args.cmds_falha,
        "nao_verificado": args.nao_verificado, "contestados": args.contestados,
        "nota": args.nota,
    }
    replaced = [r["_id"] for r in effective_rows(read_raw()) if row_key(r) == row_key(row)]
    append(row)
    msg = f"ok {row['id']}: {args.run} iter={args.iter} stage={args.stage} agent={args.agent} status={row['status']}"
    if replaced:
        msg += f" (substitui {', '.join(replaced)})"
    print(msg)


def cmd_anular(args):
    ids = {r["_id"] for r in read_raw()}
    if args.id not in ids:
        sys.exit(f"id não encontrado: {args.id}. Veja os ids com: squad_ledger.py show")
    append({"id": uuid.uuid4().hex[:8], "ts": now(), "tipo": "anulacao", "alvo": args.id, "motivo": args.motivo})
    print(f"ok: linha {args.id} anulada ({args.motivo})")


def cmd_show(args):
    rows = read_raw()
    if not rows:
        print("(ledger vazio)")
        return
    if args.efetivo:
        rows = effective_rows(rows)
    for row in rows:
        if args.run and row.get("run") != args.run and row.get("tipo") != "anulacao":
            continue
        rid = row.pop("_id")
        print(f"[{rid}] " + json.dumps(row, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    n = sub.add_parser("new-run")
    n.add_argument("slug")
    n.set_defaults(func=cmd_new_run)

    a = sub.add_parser("add")
    a.add_argument("--run", required=True)
    a.add_argument("--iter", type=int, required=True)
    a.add_argument("--stage", required=True)
    a.add_argument("--agent", required=True)
    a.add_argument("--status", required=True)
    a.add_argument("--modo", choices=["P", "M", "G"])
    for sev in ("critica", "alta", "media", "baixa"):
        a.add_argument(f"--{sev}", type=int, default=0)
    a.add_argument("--categorias", default="", help="categorias de produto, separadas por vírgula")
    a.add_argument("--processo", default="", help="falhas de processo <grupo>/<categoria>, separadas por vírgula")
    a.add_argument("--rubrica", default="", help="ex.: correcao=2,regras=1,seguranca=2,testes=1,escopo=2")
    a.add_argument("--cmds-ok", dest="cmds_ok", type=int, default=0)
    a.add_argument("--cmds-falha", dest="cmds_falha", type=int, default=0)
    a.add_argument("--nao-verificado", dest="nao_verificado", type=int, default=0)
    a.add_argument("--contestados", type=int, default=0)
    a.add_argument("--nota", default="")
    a.set_defaults(func=cmd_add)

    x = sub.add_parser("anular")
    x.add_argument("--id", required=True)
    x.add_argument("--motivo", required=True)
    x.set_defaults(func=cmd_anular)

    s = sub.add_parser("show")
    s.add_argument("--run")
    s.add_argument("--efetivo", action="store_true")
    s.set_defaults(func=cmd_show)

    e = sub.add_parser("estado")
    esub = e.add_subparsers(dest="ecmd", required=True)
    es = esub.add_parser("set")
    es.add_argument("--run", required=True)
    es.add_argument("--passo", type=int)
    es.add_argument("--iter", type=int)
    es.add_argument("--modo")
    es.add_argument("--status", choices=["em_andamento", "concluido", "escalado", "abandonado"])
    es.add_argument("--nota")
    es.set_defaults(func=cmd_estado_set)
    eh = esub.add_parser("show")
    eh.add_argument("--run")
    eh.set_defaults(func=cmd_estado_show)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
