#!/usr/bin/env python3
"""Hook PreToolUse de AskUserQuestion: leva a pergunta do squad para o painel, com botões.

Só age quando a página do painel deste projeto está VISÍVEL; senão sai na hora e a pergunta aparece no
terminal, como sempre. Enquanto espera, grava .squad/painel/perguntas/<id>.json e o "bate-coração" dele
(mtime): se o hook morrer (Esc no terminal), o painel percebe e tira a pergunta da tela. O painel responde
em <id>.resposta.json:
  {"answers": {"<pergunta>": "<opção ou texto livre>"}}   vira a resposta da ferramenta
  {"terminal": true}                                       devolve a pergunta para o terminal
Se a página ficar sem aparecer por ESPERA_SEM_PAGINA_S, também devolve. Nunca bloqueia a ferramenta.
"""
import json
import os
import re
import sys
import time
import urllib.request

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from squad_common import now_iso, project_dir, squad_ativo  # noqa: E402

ESPERA_SEM_PAGINA_S = 180
LIMITE_S = 3500  # menor que o timeout do hook (3600 s)


def pagina_visivel(root):
    """Segundos desde que a página do painel deste projeto esteve visível, ou None."""
    try:
        with open(os.path.join(root, ".squad", "painel", "porta"), encoding="utf-8") as fh:
            url = f"http://127.0.0.1:{int(fh.read())}/api/geral?checar=1"
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2) as r:
            g = json.load(r)
        if os.path.normcase(os.path.realpath(g["raiz_abs"])) == os.path.normcase(os.path.realpath(root)):
            return g.get("visivel_ha")
    except (OSError, ValueError, KeyError):
        pass
    return None


def ler_resposta(p, perguntas):
    """A resposta do painel, só com perguntas que existem e texto de verdade."""
    try:
        with open(p, encoding="utf-8") as fh:
            r = json.load(fh)
    except (OSError, ValueError):
        return None
    if r.get("terminal"):
        return {}
    resp = {q["question"]: str((r.get("answers") or {}).get(q["question"]) or "").strip() for q in perguntas}
    return resp if all(resp.values()) else {}


def main():
    payload = json.load(sys.stdin)
    root = project_dir(payload)
    entrada = payload.get("tool_input") or {}
    perguntas = entrada.get("questions") or []
    if payload.get("tool_name") != "AskUserQuestion" or not perguntas or not squad_ativo(root):
        return
    ha = pagina_visivel(root)
    if ha is None or ha > 5:
        return
    pid = re.sub(r"[^\w-]", "", str(payload.get("tool_use_id") or "")) or str(int(time.time() * 1000))
    pasta = os.path.join(root, ".squad", "painel", "perguntas")
    os.makedirs(pasta, exist_ok=True)
    arq, resp = os.path.join(pasta, pid + ".json"), os.path.join(pasta, pid + ".resposta.json")
    with open(arq + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"id": pid, "ts": now_iso(), "questions": perguntas}, fh, ensure_ascii=False)
    os.replace(arq + ".tmp", arq)
    respostas, inicio, volta = {}, time.time(), 0
    try:
        while time.time() - inicio < LIMITE_S:
            if os.path.exists(resp):
                respostas = ler_resposta(resp, perguntas)
                if respostas is not None:
                    break
            os.utime(arq)
            volta += 1
            if volta % 20 == 0:
                ha = pagina_visivel(root)
                if ha is None or ha > ESPERA_SEM_PAGINA_S:
                    break
            time.sleep(0.5)
    finally:
        for p in (arq, resp):
            try:
                os.remove(p)
            except OSError:
                pass
    if respostas:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                                 "updatedInput": dict(entrada, answers=respostas)}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # sem painel, a pergunta segue para o terminal
    sys.exit(0)
