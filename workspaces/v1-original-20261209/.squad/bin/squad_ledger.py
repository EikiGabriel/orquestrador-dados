#!/usr/bin/env python3
"""Ledger de qualidade do squad (.squad/quality/ledger.jsonl).

Uso:
  squad_ledger.py new-run "<slug da tarefa>"     -> imprime run_id e cria .squad/runs/<run_id>/
  squad_ledger.py add --run R --iter N --stage S --agent A --status X [contagens...]
  squad_ledger.py show [--run R]                 -> imprime as linhas (filtradas)
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone

STAGES = {"build", "seguranca", "regras", "revisao", "final", "escape"}


def root_dir():
    here = os.path.dirname(os.path.abspath(__file__))  # .squad/bin
    return os.path.dirname(os.path.dirname(here))


def squad_path(*parts):
    return os.path.join(root_dir(), ".squad", *parts)


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return text[:40] or "tarefa"


def cmd_new_run(args):
    now = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_id = f"{now}-{slugify(args.slug)}"
    os.makedirs(squad_path("runs", run_id), exist_ok=True)
    print(run_id)


def cmd_add(args):
    if args.stage not in STAGES:
        sys.exit(f"stage inválido: {args.stage}. Use um de: {', '.join(sorted(STAGES))}")
    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "run": args.run,
        "iter": args.iter,
        "stage": args.stage,
        "agent": args.agent,
        "status": args.status.upper(),
        "achados": {"critica": args.critica, "alta": args.alta, "media": args.media, "baixa": args.baixa},
        "categorias": [c.strip() for c in (args.categorias or "").split(",") if c.strip()],
        "cmds_ok": args.cmds_ok,
        "cmds_falha": args.cmds_falha,
        "nao_verificado": args.nao_verificado,
        "nota": args.nota,
    }
    os.makedirs(squad_path("quality"), exist_ok=True)
    with open(squad_path("quality", "ledger.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"ok: {args.run} iter={args.iter} stage={args.stage} agent={args.agent} status={row['status']}")


def cmd_show(args):
    path = squad_path("quality", "ledger.jsonl")
    if not os.path.exists(path):
        print("(ledger vazio)")
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            if args.run and row.get("run") != args.run:
                continue
            print(json.dumps(row, ensure_ascii=False))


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
    for sev in ("critica", "alta", "media", "baixa"):
        a.add_argument(f"--{sev}", type=int, default=0)
    a.add_argument("--categorias", default="")
    a.add_argument("--cmds-ok", dest="cmds_ok", type=int, default=0)
    a.add_argument("--cmds-falha", dest="cmds_falha", type=int, default=0)
    a.add_argument("--nao-verificado", dest="nao_verificado", type=int, default=0)
    a.add_argument("--nota", default="")
    a.set_defaults(func=cmd_add)

    s = sub.add_parser("show")
    s.add_argument("--run")
    s.set_defaults(func=cmd_show)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
