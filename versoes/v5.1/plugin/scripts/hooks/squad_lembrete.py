#!/usr/bin/env python3
"""Hook PostToolUseFailure (Bash): se o erro se parece com um que o projeto já resolveu, lembra o agente na hora.

Lê .squad/quality/erros.jsonl (módulo squad_memoria). Avisa uma vez por agente e por erro, nunca bloqueia e fica
mudo quando não há nada parecido.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from squad_common import project_dir, squad_ativo  # noqa: E402


def main():
    payload = json.load(sys.stdin)
    root = project_dir(payload)
    if not squad_ativo(root) or payload.get("is_interrupt"):
        return
    sys.path.insert(0, os.path.join(root, ".squad", "bin"))
    import squad_memoria
    achados = squad_memoria.buscar(root, str(payload.get("error") or "")[-6000:], minimo=0.6, limite=2)
    pasta = os.path.join(root, ".squad", "painel", "lembretes")
    novos = []
    for e in achados:
        chave = re.sub(r"[^\w-]", "", f"{payload.get('session_id')}-{payload.get('agent_id') or 'lider'}-{e['id']}")
        os.makedirs(pasta, exist_ok=True)
        try:
            os.close(os.open(os.path.join(pasta, chave), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            novos.append(e)
        except OSError:
            continue  # este agente já foi avisado
    if novos:
        texto = ("[Memória de erros do projeto] Este erro se parece com um já resolvido. Confira se a causa é a mesma antes de aplicar:\n"
                 + "\n".join("- " + squad_memoria.frase(e) for e in novos))
        print(json.dumps({"hookSpecificOutput": {"hookEventName": payload.get("hook_event_name"), "additionalContext": texto}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
