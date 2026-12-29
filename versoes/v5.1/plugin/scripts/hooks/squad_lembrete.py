#!/usr/bin/env python3
"""Hook PostToolUseFailure e PostToolUse (Bash): se o erro se parece com um que o projeto já resolveu, lembra o agente na hora.

Lê .squad/quality/erros.jsonl (módulo squad_memoria). Avisa uma vez por agente e por erro, nunca bloqueia e fica
mudo quando não há nada parecido. Também olha comando que terminou bem: em `a; b | tail`, a falha de `a` se perde
no exit code e só aparece na saída.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from squad_common import project_dir, squad_ativo  # noqa: E402


LENDO_REGISTRO = re.compile(r"\.squad/(quality|runs)/|squad\.py[\"']?\s+erro\b")


def procurar(squad_memoria, root, payload):
    if payload.get("hook_event_name") != "PostToolUse":
        return squad_memoria.buscar(root, str(payload.get("error") or "")[-6000:], minimo=0.6, limite=2)
    if LENDO_REGISTRO.search(str((payload.get("tool_input") or {}).get("command") or "")):
        return []  # ler o relatório ou a memória não é errar de novo
    r = payload.get("tool_response")
    saida = "\n".join(str(r.get(k) or "") for k in ("stdout", "stderr")) if isinstance(r, dict) else str(r or "")
    achados = {}
    for linha in saida[-6000:].splitlines()[-60:]:  # linha a linha: numa saída longa, palavras soltas casariam por acaso
        if len(squad_memoria.palavras(linha)) >= 3:
            achados.update({e["id"]: e for e in squad_memoria.buscar(root, linha, minimo=0.7, limite=1)})
    return list(achados.values())[:2]


def main():
    payload = json.load(sys.stdin)
    root = project_dir(payload)
    if not squad_ativo(root) or payload.get("is_interrupt"):
        return
    sys.path.insert(0, os.path.join(root, ".squad", "bin"))
    import squad_memoria
    achados = procurar(squad_memoria, root, payload)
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
