#!/usr/bin/env python3
"""PreToolUse hook (Write|Edit|MultiEdit|NotebookEdit).

1. Posse: cada agente só escreve onde é dono (.squad/ownership.json). A sessão principal
   sem agente ("main") é livre nesse ponto, porque é você conduzindo.
2. LGPD: ninguém (nem a sessão principal) grava CPF ou e-mail em claro nos artefatos do
   squad (.squad/ e a pasta de docs). Mascare antes: 123.***.***-09, ***@***.
3. Segredos: ninguém grava segredo nos artefatos do squad (valor de senha/token da
   configuração do projeto, token conhecido, `senha = valor`). Fora deles, o valor de um
   segredo da configuração só pode aparecer nos próprios arquivos de configuração.
Inerte em projetos sem .squad/. Exit 2 = bloqueia e explica.
"""
import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from squad_common import CPF_RE, EMAIL_RE, agent_name, append_event, project_dir, squad_ativo, squad_segredos  # noqa: E402

DEFAULT = {
    "protegidos": [".claude/**", ".squad/bin/**", ".squad/guardrails.json", ".squad/ownership.json",
                   ".squad/roteamento.json", ".squad/project.md", ".squad/protocol.md"],
    "agentes": {"lider": {"escrever": [".squad/runs/**"]}},
    "lgpd_pastas": [".squad/**", "docs/squad/**"],
}


def glob_to_regex(pattern):
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
            continue
        if pattern.startswith("**", i):
            out, i = out + ".*", i + 2
            continue
        c = pattern[i]
        out += "[^/]*" if c == "*" else "[^/]" if c == "?" else re.escape(c)
        i += 1
    return re.compile("^" + out + "$")


def matches(rel, patterns):
    return any(glob_to_regex(p).match(rel) for p in patterns or [])


def load(root):
    try:
        with open(os.path.join(root, ".squad", "ownership.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return DEFAULT


def decide(agent, rel, cfg, inside_project):
    if agent == "main":
        return None
    if not inside_project:
        if rel.startswith("/tmp/") or rel.startswith(os.environ.get("TMPDIR", "/tmp/")):
            return None
        return "Agentes do squad só escrevem dentro do projeto (ou em /tmp)."
    if matches(rel, cfg.get("protegidos")):
        return f"'{rel}' é configuração do squad; só humanos alteram."
    rules = (cfg.get("agentes") or {}).get(agent)
    if rules is None:
        return None
    if matches(rel, rules.get("nao_escrever")):
        return f"'{rel}' não pertence a {agent} (nao_escrever)."
    if not matches(rel, rules.get("escrever")):
        return f"{agent} só escreve em: {', '.join(rules.get('escrever') or []) or 'nenhum caminho'}."
    return None


def written_text(tool_input):
    parts = [tool_input.get(k) for k in ("content", "new_string", "new_source")]
    parts += [e.get("new_string") for e in tool_input.get("edits") or [] if isinstance(e, dict)]
    return "\n".join(p for p in parts if isinstance(p, str))


def pii_reason(rel, text, cfg):
    if not matches(rel, cfg.get("lgpd_pastas", DEFAULT["lgpd_pastas"])):
        return None
    found = CPF_RE.findall(text) + EMAIL_RE.findall(text)
    if found:
        return (f"LGPD: {len(found)} dado(s) pessoal(is) em claro (CPF/e-mail) em '{rel}'. Mascare antes de gravar "
                "(ex.: 123.***.***-09, ***@***) ou descreva só padrão e contagem.")
    return None


def secret_reason(rel, text, cfg, root):
    if not text:
        return None
    try:
        if matches(rel, cfg.get("lgpd_pastas", DEFAULT["lgpd_pastas"])):
            tipos = squad_segredos.segredos_em(text, root)
        elif squad_segredos.ARQ_CONFIG.search(os.path.basename(rel)):
            return None
        else:
            tipos = ["valor de segredo da configuração do projeto"] if "valor de segredo" in " ".join(
                squad_segredos.segredos_em(text, root)) else []
    except Exception:
        return None
    if tipos:
        return (f"SEGREDO: {', '.join(tipos)} em '{rel}'. Não copie segredos: cite arquivo:linha e o nome da "
                "chave (ex.: '[warehouse] senha em pipeline/config.ini:9') e escreva o valor como ***.")
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    tool_input = payload.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    root = os.path.realpath(project_dir(payload))
    if not target or not squad_ativo(root):
        sys.exit(0)
    full = os.path.realpath(target if os.path.isabs(target) else os.path.join(root, target))
    inside = full == root or full.startswith(root + os.sep)
    rel = os.path.relpath(full, root).replace(os.sep, "/") if inside else full
    agent = agent_name(payload)
    cfg = load(root)
    text = written_text(tool_input)
    do_painel = "As respostas e mensagens do painel são só do humano." if inside and rel.startswith(".squad/painel/") else None
    reason = do_painel or decide(agent, rel, cfg, inside) or (
        (pii_reason(rel, text, cfg) or secret_reason(rel, text, cfg, root)) if inside else None)
    if reason:
        tipo = "LgpdBlock" if reason.startswith("LGPD") else "SecretBlock" if reason.startswith("SEGREDO") else "OwnershipBlock"
        append_event(root, {"event": tipo,
                            "agent": agent, "agent_id": payload.get("agent_id"),
                            "session_id": payload.get("session_id"), "path": rel, "reason": reason})
        print(f"[squad] BLOQUEADO: {reason}", file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
