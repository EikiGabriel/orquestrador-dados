#!/usr/bin/env python3
"""PreToolUse hook (Bash): bloqueia comandos destrutivos ou contra produção.

Regras em .squad/guardrails.json. Antes de avaliar:
- corpos de heredoc que só gravam texto (cat/tee > arquivo) são descartados; heredoc que
  alimenta um interpretador (python3 - <<EOF, sqlite3 <<EOF, ... | bash) continua avaliado;
- variáveis simples definidas na própria linha (L=.squad/bin/x.py; python3 $L) são expandidas.
Cada comando da linha (&&, ||, ;, |) é avaliado sozinho, sem comentários '#'.
Scripts do squad (exempt_scripts) são ignorados: seus argumentos são texto livre.
Inerte em projetos sem .squad/ (o hook do plugin roda em todo projeto).
Exit 2 = bloqueia; a mensagem em stderr volta para o agente.
"""
import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shlex  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from squad_common import agent_name, append_event, mask_all, project_dir, squad_ativo  # noqa: E402

DEFAULT_RULES = {
    "blocked_patterns": [
        {"pattern": r"\bterraform\b.*\s(apply|destroy|import)\b", "reason": "Aplicar/destruir infra é ação humana."},
        {"pattern": r"\bDROP\s+(DATABASE|SCHEMA)\b", "reason": "Remover banco/schema é ação humana."},
        {"pattern": r"\bgit\s+push\b", "reason": "Publicar no remoto é ação humana."},
    ],
    "prod_execution_tools": ["dbt", "psql", "bq", "snowsql", "terraform", "gcloud", "aws", "az", "python", "python3"],
    "protected_env_markers": ["prod", "production", "prd", "producao"],
}
DEFAULT_EXEMPT = [".squad/bin/", ".claude/hooks/"]
SQUAD_IDS = re.compile(r"\.squad/runs/[^\s'\"|;&]*|\bsquad/\d{8}-\d{6}-[\w.-]+|\b\d{8}-\d{6}-[\w.-]+")
WRAPPERS = {"sudo", "env", "time", "nohup", "nice", "command", "exec", "export"}
TEXT_WRITERS = {"cat", "tee"}
HEREDOC = re.compile(r"<<(-?)\s*(['\"]?)([A-Za-z_][\w-]*)\2")
ASSIGN = re.compile(r"^(?:export\s+)?([A-Za-z_]\w*)=(.*)$", re.S)
VAR_REF = re.compile(r"\$\{([A-Za-z_]\w*)\}|\$([A-Za-z_]\w*)")


def load_rules(root):
    try:
        with open(os.path.join(root, ".squad", "guardrails.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return DEFAULT_RULES


def split_segments(command):
    """Divide em comandos (&&, ||, ;, |, &, quebra de linha) fora de aspas, sem comentários '#'."""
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


def first_word(text):
    try:
        tokens = shlex.split(text)
    except ValueError:
        tokens = text.split()
    i = 0
    while i < len(tokens) and (ASSIGN.match(tokens[i]) or tokens[i] in WRAPPERS):
        i += 1
    return os.path.basename(tokens[i]) if i < len(tokens) else ""


def strip_heredocs(command):
    """Descarta corpos de heredoc que só gravam texto em arquivo."""
    lines = command.split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        m = HEREDOC.search(line)
        if not m:
            out.append(line)
            i += 1
            continue
        dash, delim = m.group(1), m.group(3)
        body_end = i + 1
        while body_end < len(lines):
            candidate = lines[body_end].lstrip("\t") if dash else lines[body_end]
            if candidate.strip() == delim:
                break
            body_end += 1
        before = split_segments(line[:m.start()])
        writer = first_word(before[-1]) in TEXT_WRITERS if before else False
        piped = "|" in line[m.end():]
        out.append(line)
        if not writer or piped:
            out.extend(lines[i + 1:body_end])  # corpo executável: continua avaliado
        i = body_end + 1
    return "\n".join(out)


def expand(segment, variables):
    return VAR_REF.sub(lambda m: variables.get(m.group(1) or m.group(2), m.group(0)), segment)


def assignments_only(segment):
    """Se o segmento é só atribuição (A=1 B=2 / export A=1), devolve o dict; senão None."""
    try:
        tokens = shlex.split(segment)
    except ValueError:
        return None
    if tokens and tokens[0] == "export":
        tokens = tokens[1:]
    found = {}
    for tok in tokens:
        m = ASSIGN.match(tok)
        if not m or "$(" in tok or "`" in tok:
            return None
        found[m.group(1)] = m.group(2)
    return found or None


def is_exempt(segment, exempt_prefixes):
    try:
        tokens = shlex.split(segment)
    except ValueError:
        tokens = segment.split()
    i = 0
    while i < len(tokens) and (ASSIGN.match(tokens[i]) or tokens[i] in WRAPPERS):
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


PAINEL_HUMANO = re.compile(r"/api/(pr|mensagem|resposta|retomada)\b|\.squad/painel/(perguntas|mensagens|entregues)")

# o líder registra a decisão depois de perguntar ao humano; um subagente não fala com o humano
DECISAO_HUMANA = re.compile(r"squad\.py[\"']?\s+(aprovar|aceitar-escopo|decidir-risco)\b")


def check(command, rules, subagente=False):
    """Motivo do bloqueio ou None."""
    if subagente and DECISAO_HUMANA.search(command):
        return "Aprovar o plano e aceitar arquivo fora dele é decisão do humano, pelo líder. Diga no relatório o que precisa e por quê."
    if PAINEL_HUMANO.search(command):
        return "Responder perguntas, mandar mensagem e criar PR pelo painel é só do humano."
    tools = rules.get("prod_execution_tools", [])
    markers = rules.get("protected_env_markers", [])
    exempt = rules.get("exempt_scripts", DEFAULT_EXEMPT)
    tool_re = (r"(^|[\s;|&(`$\"'])(" + "|".join(re.escape(t) for t in tools) + r")(\s|$)") if tools else None
    marker_re = (r"(?<![^\W_])(" + "|".join(re.escape(m) for m in markers) + r")(?![^\W_])") if markers else None
    variables = {}
    for raw in split_segments(strip_heredocs(command)):
        segment = expand(raw, variables)
        assigned = assignments_only(segment)
        if assigned is not None:
            variables.update({k: expand(v, variables) for k, v in assigned.items()})
            continue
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
                return (f"O comando executa uma ferramenta de dados/infra e cita o marcador de produção "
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
    root = project_dir(payload)
    if not command.strip() or not squad_ativo(root):
        sys.exit(0)
    reason = check(command, load_rules(root), subagente=bool(payload.get("agent_id")))
    if reason:
        append_event(root, {"event": "GuardBlock", "session_id": payload.get("session_id"),
                            "agent": agent_name(payload), "agent_id": payload.get("agent_id"),
                            "command": mask_all(command, root)[:300], "reason": reason})
        print(f"[squad-guard] BLOQUEADO: {reason}\nComando: {mask_all(command, root)[:200]}\n"
              "Não tente contornar. Registre no relatório como AÇÃO HUMANA, com o comando pronto.", file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
