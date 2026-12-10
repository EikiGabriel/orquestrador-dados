#!/usr/bin/env python3
"""SubagentStop hook: impede um agente do squad de encerrar sem o relatório do protocolo.

Na primeira tentativa de encerrar sem os itens obrigatórios, bloqueia (exit 2) e
diz o que falta. Se o agente já foi bloqueado uma vez (stop_hook_active), deixa
encerrar e registra ContractViolation na telemetria, para não criar loop.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from squad_common import SQUAD_AGENTS, append_event, last_assistant_text, project_dir  # noqa: E402

I = re.IGNORECASE
STATUS = (r"STATUS:\s*\**\s*(CONCLUIDO_COM_LACUNAS|CONCLUIDO|CONCLUÍDO|BLOQUEADO)", "linha 'STATUS: CONCLUIDO|CONCLUIDO_COM_LACUNAS|BLOQUEADO'")
HEADER = (r"RELAT[ÓO]RIO", "cabeçalho '## RELATÓRIO <agente> | run <id> | iteração <N>'")
EXEC = (r"EXECU[ÇC][ÃA]O", "seção 'EXECUÇÃO (evidência)' com a tabela gate | comando | exit | resultado")

REQUIRED = {
    "eng-infra": [HEADER, STATUS, EXEC],
    "eng-dados": [HEADER, STATUS, EXEC],
    "regras-negocio": [HEADER, STATUS],
    "seguranca": [HEADER, STATUS, (r"ACHADOS|NENHUM ACHADO|SEM ACHADOS", "seção de ACHADOS (ou 'Nenhum achado')")],
    "qualidade": [HEADER, STATUS],
    "perfilador-dados": [HEADER, STATUS, EXEC, (r"SURPRESAS", "seção SURPRESAS (pode ser 'Nenhuma')")],
    "explorador-impacto": [HEADER, STATUS, (r"MAPA DE IMPACTO", "tabela MAPA DE IMPACTO")],
    "eng-orquestracao": [HEADER, STATUS, EXEC],
    "testador-adversarial": [HEADER, STATUS, EXEC],
    "finops": [HEADER, STATUS, (r"ESTIMATIVA|REGISTRO|REGISTRADO", "seção ESTIMATIVA (ou o que foi REGISTRADO)")],
    "documentador": [HEADER, STATUS, (r"ARQUIVOS", "seção ARQUIVOS com os documentos criados/alterados")],
    "revisor": [
        (r"VEREDITO:\s*\**\s*(APROVADO|MUDAN[ÇC]AS_SOLICITADAS|BLOQUEADO)", "linha 'VEREDITO: APROVADO|MUDANÇAS_SOLICITADAS|BLOQUEADO'"),
        (r"RUBRICA", "seção RUBRICA com nota 0-2 por dimensão (protocol.md §7)"),
        (r"VERIFICA[ÇC][ÕO]ES REEXECUTADAS", "tabela VERIFICAÇÕES REEXECUTADAS"),
    ],
}


def missing_items(agent, text):
    missing = []
    for pattern, label in REQUIRED.get(agent, []):
        if not re.search(pattern, text, I):
            missing.append(label)
    if agent in ("eng-infra", "eng-dados", "eng-orquestracao", "testador-adversarial", "perfilador-dados") \
            and re.search(EXEC[0], text, I):
        has_row = re.search(r"\|[^|\n]+\|[^|\n]+\|\s*-?\d+\s*\|", text)
        if not has_row and not re.search(r"N[ÃA]O VERIFICADO", text, I):
            missing.append("ao menos uma linha de execução com exit code (ou NÃO VERIFICADO justificado)")
    if agent == "revisor" and re.search(r"VEREDITO:\s*\**\s*MUDAN[ÇC]AS_SOLICITADAS", text, I):
        if not re.search(r"RT-\d+|ESCALAR-MODO", text):
            missing.append("tickets RT-<n> (MUDANÇAS_SOLICITADAS sem ticket não é acionável)")
    if agent == "revisor" and re.search(r"VEREDITO:\s*\**\s*APROVADO", text, I):
        dims = r"(correcao|correção|regras|seguranca|segurança|testes|escopo)"
        if re.search(r"\|\s*" + dims + r"\s*\|\s*0\s*\|", text, I) or re.search(r"\b" + dims + r"\s*=\s*0\b", text, I):
            missing.append("coerência: APROVADO com alguma dimensão da rubrica em 0 não é permitido")
    return missing


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    agent = payload.get("agent_type")
    if agent not in SQUAD_AGENTS or agent == "lider":
        sys.exit(0)

    text = last_assistant_text(payload)
    missing = missing_items(agent, text)
    if not missing:
        sys.exit(0)

    root = project_dir(payload)
    if payload.get("stop_hook_active"):
        append_event(root, {"event": "ContractViolation", "agent": agent, "agent_id": payload.get("agent_id"),
                            "session_id": payload.get("session_id"), "faltando": missing})
        sys.exit(0)

    append_event(root, {"event": "ContractRetry", "agent": agent, "agent_id": payload.get("agent_id"),
                        "session_id": payload.get("session_id"), "faltando": missing})
    print("[squad-contract] Seu relatório final não segue .squad/protocol.md. Falta:\n- "
          + "\n- ".join(missing)
          + "\nReescreva a resposta final completa no formato do protocolo (não omita falhas).",
          file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
