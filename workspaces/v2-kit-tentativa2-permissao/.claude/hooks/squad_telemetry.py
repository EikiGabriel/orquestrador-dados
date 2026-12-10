#!/usr/bin/env python3
"""Telemetria do squad: grava eventos em .squad/quality/events.jsonl.

Ligado em PostToolUse/PostToolUseFailure (Bash) e SubagentStart/SubagentStop.
No SubagentStop, soma os tokens do transcript do agente e registra o modelo usado.
Nunca bloqueia nada: qualquer erro é engolido e o exit é sempre 0.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from squad_common import append_event, project_dir, transcript_usage  # noqa: E402

MAX = 300


def short(value):
    if value is None:
        return None
    if not isinstance(value, str):
        try:
            value = json.dumps(value, ensure_ascii=False)
        except Exception:
            value = str(value)
    return value[:MAX]


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return
    name = payload.get("hook_event_name")
    event = {
        "event": name,
        "session_id": payload.get("session_id"),
        "agent": payload.get("agent_type") or "main",
        "agent_id": payload.get("agent_id"),
    }

    if name in ("PostToolUse", "PostToolUseFailure"):
        tool_input = payload.get("tool_input") or {}
        event["tool"] = payload.get("tool_name")
        event["command"] = short(tool_input.get("command"))
        event["ok"] = name == "PostToolUse"
        if name == "PostToolUseFailure":
            event["error"] = short(payload.get("error") or payload.get("tool_response"))
    elif name == "SubagentStop":
        event.update(transcript_usage(payload.get("agent_transcript_path")))
    elif name != "SubagentStart":
        return

    append_event(project_dir(payload), event)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
