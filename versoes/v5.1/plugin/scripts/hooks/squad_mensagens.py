#!/usr/bin/env python3
"""Hook de mensagens do painel: entrega ao squad o que o humano escreve no chat do painel.

O painel (squad_painel.py) grava cada mensagem em .squad/painel/mensagens.jsonl
({id, ts, para, texto}). Este hook entrega cada uma exatamente uma vez:

- PostToolUse (todas as ferramentas):
  - no líder (sessão principal), entrega as mensagens para o líder. Uma mensagem para um
    agente que não pegou a dele em 60 s também vai para o líder, que repassa;
  - num subagente, entrega as mensagens endereçadas a ele.
  Sai como additionalContext: o agente lê na mesma vez, sem parar o que faz.
- UserPromptSubmit: junta as pendentes ao que o humano digitou no terminal.
- Stop (só o líder): se há mensagem pendente, impede o líder de encerrar a vez e entrega.

Cada entrega gera um evento "entregue" no atividade.jsonl, que o painel mostra.
Inerte em projeto sem .squad/, nunca levanta exceção.
"""
import json
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from squad_common import agent_name, now_iso, project_dir, squad_ativo  # noqa: E402

REPASSE_APOS_S = 60
NOMES = {"lider": "líder"}


def pendentes(root):
    pasta = os.path.join(root, ".squad", "painel")
    msgs = []
    try:
        with open(os.path.join(pasta, "mensagens.jsonl"), encoding="utf-8") as fh:
            for linha in fh:
                try:
                    m = json.loads(linha)
                except ValueError:
                    continue
                if m.get("id") and not os.path.exists(os.path.join(pasta, "entregues", m["id"])):
                    msgs.append(m)
    except OSError:
        pass
    return msgs


def reservar(root, mid):
    """Marca a mensagem como entregue; False se outro hook já pegou (criação exclusiva)."""
    pasta = os.path.join(root, ".squad", "painel", "entregues")
    os.makedirs(pasta, exist_ok=True)
    try:
        os.close(os.open(os.path.join(pasta, mid), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return True
    except OSError:
        return False


def idade_s(m):
    try:
        from datetime import datetime
        return time.time() - datetime.fromisoformat(m["ts"]).timestamp()
    except Exception:
        return 0


def registrar(root, m, quem, run):
    try:
        with open(os.path.join(root, ".squad", "painel", "atividade.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": now_iso(), "run": run, "agente": quem, "ev": "entregue",
                                 "msg_id": m["id"], "texto": f"recebeu a mensagem do painel"}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def texto_para(m, quem):
    alvo = m.get("para") or "lider"
    if alvo != quem and quem == "lider":
        return (f"[Mensagem do humano pelo painel, endereçada ao {alvo}, que não está rodando agora. "
                f"Repasse a ele quando o chamar, ou trate você mesmo.]\n{m.get('texto', '')}")
    return f"[Mensagem do humano pelo painel do squad, para você ({NOMES.get(quem, quem)})]\n{m.get('texto', '')}"


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    root = project_dir(payload)
    if not squad_ativo(root):
        return 0
    evento = payload.get("hook_event_name") or ""
    agente = agent_name(payload)
    quem = "lider" if agente == "main" else agente
    if evento == "Stop" and quem != "lider":
        return 0
    escolhidas = []
    for m in pendentes(root):
        alvo = m.get("para") or "lider"
        if alvo == quem or (quem == "lider" and (evento in ("Stop", "UserPromptSubmit") or idade_s(m) > REPASSE_APOS_S)):
            if reservar(root, m["id"]):
                escolhidas.append(m)
    if not escolhidas:
        return 0
    run = None
    try:
        from squad_atividade import run_atual
        run = run_atual(root)
    except Exception:
        pass
    for m in escolhidas:
        registrar(root, m, quem, run)
    texto = "\n\n".join(texto_para(m, quem) for m in escolhidas)
    if evento == "Stop":
        out = {"decision": "block", "reason": texto}
    else:
        out = {"hookSpecificOutput": {"hookEventName": evento, "additionalContext": texto}}
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
