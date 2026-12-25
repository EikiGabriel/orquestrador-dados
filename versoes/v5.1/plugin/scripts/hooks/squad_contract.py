#!/usr/bin/env python3
"""SubagentStop hook: confere, SEM BLOQUEAR, se o agente deixou o relatório do protocolo.

Na v3 este hook bloqueava (exit 2) quando o texto final não tinha o relatório. Com
subagentes em segundo plano, o relatório vai no argumento do SubagentHandback, e o hook
gerou 34 falsos alarmes em 32 agentes sem fazer ninguém refazer nada. Agora ele:
- lê o texto final e o SubagentHandback;
- procura o arquivo .squad/runs/<run>/<relatorio>.md citado e confere o bloco squad:resumo;
- só registra ReportOk / ReportMissing na telemetria (o squad.py fim-iteracao também avisa).
"""
import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from squad_common import (REPORT_RE, SQUAD_AGENTS, agent_name, append_event, final_report_text,  # noqa: E402
                          project_dir, squad_ativo)


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    root = project_dir(payload)
    agent = agent_name(payload)
    if agent not in SQUAD_AGENTS or agent == "lider" or not squad_ativo(root):
        sys.exit(0)
    text = final_report_text(payload)
    paths = sorted(set(REPORT_RE.findall(text)))
    ok = []
    for rel in paths:
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                if "squad:resumo" in fh.read():
                    ok.append(rel)
        except OSError:
            pass
    append_event(root, {"event": "ReportOk" if ok else "ReportMissing", "agent": agent,
                        "agent_id": payload.get("agent_id"), "session_id": payload.get("session_id"),
                        "relatorios": ok or paths})
    sys.exit(0)


if __name__ == "__main__":
    main()
