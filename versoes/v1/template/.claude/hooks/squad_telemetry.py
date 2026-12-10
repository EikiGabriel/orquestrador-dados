#!/usr/bin/env python3
"""Telemetria do squad: grava eventos em .squad/quality/events.jsonl.

Ligado em PostToolUse/PostToolUseFailure (Bash) e SubagentStart/SubagentStop.
Nunca bloqueia nada: qualquer erro é engolido e o exit é sempre 0.
"""
import json
import os
import sys
from datetime import datetime, timezone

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
    root = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
    name = payload.get("hook_event_name")

    event = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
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
    elif name not in ("SubagentStart", "SubagentStop"):
        return

    qdir = os.path.join(root, ".squad", "quality")
    os.makedirs(qdir, exist_ok=True)
    with open(os.path.join(qdir, "events.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
