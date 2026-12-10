#!/usr/bin/env python3
"""PreToolUse hook (Bash): bloqueia comandos destrutivos ou contra produção.

Regras em .squad/guardrails.json. Cada comando da linha (separado por &&, ||, ;, |)
é avaliado sozinho, sem comentários '#'. Scripts internos do squad (exempt_scripts)
são ignorados, porque seus argumentos são texto livre (notas, nome do run).
Exit 2 = bloqueia; a mensagem em stderr volta para o agente explicar o motivo.
Erro ao ler as regras -> aplica regras padrão embutidas.
"""
import json
import os
import re
import shlex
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


DEFAULT_EXEMPT = [".squad/bin/", ".claude/hooks/"]
# Identificadores do próprio squad: caminhos de run, branches e run_ids. Um run chamado
# "...-pipeline-vendas-prod" não aponta para produção; só o resto do comando é avaliado.
SQUAD_IDS = re.compile(r"\.squad/runs/[^\s'\"|;&]*|\bsquad/\d{8}-\d{6}-[\w.-]+|\b\d{8}-\d{6}-[\w.-]+")
WRAPPERS = {"sudo", "env", "time", "nohup", "nice", "command", "exec"}


def split_segments(command):
    """Divide a linha em comandos (&&, ||, ;, |, &, quebra de linha) fora de aspas e remove
    comentários '#'. Mantém o texto original de cada comando (com aspas)."""
    segs, buf, quote, i, n = [], [], None, 0, len(command)
    while i < n:
        c = command[i]
        if quote:
            buf.append(c)
            if c == "\\" and quote == '"' and i + 1 < n:
                buf.append(command[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in ("'", '"'):
            quote = c
            buf.append(c)
        elif c == "\\" and i + 1 < n:
            buf += [c, command[i + 1]]
            i += 1
        elif c == "#" and (not buf or buf[-1].isspace()):
            j = command.find("\n", i)
            i = n if j < 0 else j
            continue
        elif command.startswith("&&", i) or command.startswith("||", i):
            segs.append("".join(buf))
            buf = []
            i += 1
        elif c in ";|&\n":
            segs.append("".join(buf))
            buf = []
        else:
            buf.append(c)
        i += 1
    segs.append("".join(buf))
    return [s.strip() for s in segs if s.strip()]


def is_exempt(segment, exempt_prefixes):
    """Scripts internos do squad (ledger, git, relatórios, hooks) não tocam produção:
    o texto livre dos argumentos deles (notas, nome do run) não deve disparar bloqueio."""
    try:
        tokens = shlex.split(segment)
    except ValueError:
        tokens = segment.split()
    i = 0
    while i < len(tokens) and (re.match(r"^[A-Za-z_]\w*=", tokens[i]) or tokens[i] in WRAPPERS):
        i += 1
    if i >= len(tokens):
        return False

    def squad_path(tok):
        tok = tok.replace("\\", "/")
        return any(tok.startswith(p) or tok.startswith("./" + p) or ("/" + p) in tok for p in exempt_prefixes)

    exe = tokens[i]
    if squad_path(exe):
        return True
    if re.match(r"^(.*/)?python(\d+(\.\d+)?)?$", exe):
        rest = [t for t in tokens[i + 1:] if not t.startswith("-")]
        return bool(rest) and squad_path(rest[0]) and "-c" not in tokens[i + 1:]
    return False


def check(command, rules):
    """Retorna o motivo do bloqueio ou None. Avalia cada comando da linha separadamente."""
    tools = rules.get("prod_execution_tools", [])
    markers = rules.get("protected_env_markers", [])
    exempt = rules.get("exempt_scripts", DEFAULT_EXEMPT)
    tool_re = (r"(^|[\s;|&(`$\"'])(" + "|".join(re.escape(t) for t in tools) + r")(\s|$)") if tools else None
    # fronteira = qualquer coisa que não seja letra/dígito (Unicode); '_', '-', '.', '/' contam como separador
    marker_re = (r"(?<![^\W_])(" + "|".join(re.escape(m) for m in markers) + r")(?![^\W_])") if markers else None

    for segment in split_segments(command):
        if is_exempt(segment, exempt):
            continue
        for rule in rules.get("blocked_patterns", []):
            try:
                if re.search(rule["pattern"], segment, flags=re.IGNORECASE | re.MULTILINE):
                    return rule.get("reason", "Comando bloqueado pelos guardrails do squad.")
            except re.error:
                continue
        if tool_re and marker_re and re.search(tool_re, segment, re.IGNORECASE):
            found = re.search(marker_re, SQUAD_IDS.sub(" ", segment), re.IGNORECASE)
            if found:
                return (f"O comando executa uma ferramenta de dados/infra e menciona o marcador de produção "
                        f"'{found.group(1)}' (trecho: {segment[:120]!r}). Agentes só executam em dev. Se for "
                        "falso positivo, ajuste protected_env_markers em .squad/guardrails.json.")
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
