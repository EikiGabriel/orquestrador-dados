#!/usr/bin/env python3
"""PreToolUse hook (Bash): bloqueia comandos destrutivos ou contra produção.

Regras em .squad/guardrails.json. Exit 2 = bloqueia; a mensagem em stderr volta
para o agente explicar o motivo. Nunca deixa o hook quebrar a sessão: erro
interno -> aplica regras padrão embutidas.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

DEFAULT_RULES = {
    "blocked_patterns": [
        {"pattern": r"\bterraform\b.*\s(apply|destroy|import)\b", "reason": "Aplicar/destruir infra é ação humana."},
        {"pattern": r"\bDROP\s+(DATABASE|SCHEMA)\b", "reason": "Remover banco/schema é ação humana."},
        {"pattern": r"\bgit\s+push\b", "reason": "Publicar no remoto é ação humana."},
    ],
    "prod_execution_tools": ["dbt", "psql", "bq", "snowsql", "terraform", "gcloud", "aws", "az", "python", "python3"],
    "protected_env_markers": ["prod", "production", "prd"],
}


def project_dir(payload):
    return os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()


def load_rules(root):
    path = os.path.join(root, ".squad", "guardrails.json")
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return DEFAULT_RULES


def log_block(root, payload, command, reason):
    try:
        qdir = os.path.join(root, ".squad", "quality")
        os.makedirs(qdir, exist_ok=True)
        event = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "event": "GuardBlock",
            "session_id": payload.get("session_id"),
            "agent": payload.get("agent_type") or "main",
            "agent_id": payload.get("agent_id"),
            "command": command[:300],
            "reason": reason,
        }
        with open(os.path.join(qdir, "events.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass


def check(command, rules):
    """Retorna o motivo do bloqueio ou None."""
    for rule in rules.get("blocked_patterns", []):
        try:
            if re.search(rule["pattern"], command, flags=re.IGNORECASE | re.MULTILINE):
                return rule.get("reason", "Comando bloqueado pelos guardrails do squad.")
        except re.error:
            continue

    tools = rules.get("prod_execution_tools", [])
    markers = rules.get("protected_env_markers", [])
    if tools and markers:
        tool_re = r"(^|[\s;|&(`$])(" + "|".join(re.escape(t) for t in tools) + r")(\s|$)"
        marker_re = r"(?<![a-z0-9])(" + "|".join(re.escape(m) for m in markers) + r")(?![a-z0-9])"
        if re.search(tool_re, command, re.IGNORECASE) and re.search(marker_re, command, re.IGNORECASE):
            return ("O comando executa uma ferramenta de dados/infra e menciona um marcador de "
                    "produção. Agentes só executam em dev. Se for falso positivo, ajuste "
                    "protected_env_markers em .squad/guardrails.json.")
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    if payload.get("tool_name") != "Bash":
        sys.exit(0)
    command = (payload.get("tool_input") or {}).get("command") or ""
    if not command.strip():
        sys.exit(0)

    root = project_dir(payload)
    reason = check(command, load_rules(root))
    if reason:
        log_block(root, payload, command, reason)
        print(
            f"[squad-guard] BLOQUEADO: {reason}\n"
            f"Comando: {command[:200]}\n"
            "Não tente contornar. Registre no relatório como AÇÃO HUMANA, com o comando pronto.",
            file=sys.stderr,
        )
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
