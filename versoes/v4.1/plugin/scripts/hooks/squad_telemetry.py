#!/usr/bin/env python3
"""Telemetria do squad em .squad/quality/events.jsonl (nunca bloqueia; inerte sem .squad/).

PostToolUse/PostToolUseFailure (Bash): comando e erro, com segredos e CPF/e-mail mascarados
ANTES de gravar (o events.jsonl entra no git do run).
SubagentStart/SubagentStop: duração e, no Stop, tokens e modelo do transcript do agente.
"""
import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from squad_common import agent_name, append_event, mask_all, project_dir, squad_ativo, squad_segredos, transcript_usage  # noqa: E402

MAX = 300


def short(value, root, hashes):
    if value is None:
        return None
    if not isinstance(value, str):
        try:
            value = json.dumps(value, ensure_ascii=False)
        except Exception:
            value = str(value)
    # mascara antes de cortar: um segredo partido no limite de 300 caracteres escaparia
    return mask_all(value, root, hashes)[:MAX]


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return
    root = project_dir(payload)
    if not squad_ativo(root):
        return
    name = payload.get("hook_event_name")
    event = {"event": name, "session_id": payload.get("session_id"), "agent": agent_name(payload),
             "agent_id": payload.get("agent_id")}
    if name in ("PostToolUse", "PostToolUseFailure"):
        tool_input = payload.get("tool_input") or {}
        hashes = squad_segredos.segredos_conhecidos(root)
        event.update({"tool": payload.get("tool_name"), "command": short(tool_input.get("command"), root, hashes),
                      "ok": name == "PostToolUse"})
        if name == "PostToolUseFailure":
            event["error"] = short(payload.get("error") or payload.get("tool_response"), root, hashes)
    elif name == "SubagentStop":
        event.update(transcript_usage(payload.get("agent_transcript_path")))
    elif name != "SubagentStart":
        return
    append_event(root, event)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
