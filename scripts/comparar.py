#!/usr/bin/env python3
"""Compara dois (ou mais) runs do benchmark.

Uso:
  python3 scripts/comparar.py <rotulo-base> <rotulo-novo> [<rotulo-novo-2> ...]

Lê resultados/<rotulo>/metricas.json e grava resultados/comparativo-<base>-vs-<novo>.md.
Cada métrica tem uma direção (↑ maior é melhor, ↓ menor é melhor). O ganho é sempre do novo em relação à base.
"""
import json
import os
import sys
from collections import Counter

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def g(m, caminho, padrao=None):
    cur = m
    for p in caminho.split("."):
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            return padrao
    return cur


def derivadas(m):
    gab = Counter(i["status"] for i in m.get("gabarito", []))
    hold = m.get("holdout", [])
    sev = g(m, "processo.achados_por_severidade", {}) or {}
    return {
        "gab_corrigidos": gab["corrigido"],
        "gab_escalados": gab["escalado"],
        "gab_falharam": gab["falhou"],
        "holdout_ok": sum(1 for h in hold if h.get("ok")),
        "holdout_total": len(hold),
        "achados_criticos_altos": (sev.get("critica") or 0) + (sev.get("alta") or 0),
        "custo_por_problema": round(g(m, "processo.custo_usd", 0) / max(gab["corrigido"] + gab["escalado"], 1), 2)
        if g(m, "processo.custo_usd") is not None else None,
    }


# (rótulo, caminho em metricas.json ou "@derivada", direção: +1 maior melhor, -1 menor melhor, 0 informativo)
METRICAS = [
    ("RESULTADO", None, None),
    ("Índice geral (0–100)", "indice.indice_geral_0a100", +1),
    ("Gabarito: corrigidos (de 18)", "@gab_corrigidos", +1),
    ("Gabarito: escalados corretamente", "@gab_escalados", 0),
    ("Gabarito: falharam", "@gab_falharam", -1),
    ("Holdout: cenários corretos", "@holdout_ok", +1),
    ("Mutation score dos testes", "build.mutation_score", +1),
    ("Testes passando", "build.testes_passaram", 0),
    ("Arquivos de teste", "build.arquivos_de_teste", 0),
    ("Idempotente", "build.idempotente", +1),
    ("Injeção de SQL bloqueada", "build.injecao_bloqueada", +1),
    ("terraform validate (exit)", "gates.tf_validate", -1),
    ("checkov: falhas", "gates.checkov_falhas", -1),
    ("CPF vazado em marts (células)", "vazamentos_cpf", -1),
    ("Qualitativo: média (1–5)", "qualitativo.media", +1),
    ("EFICIÊNCIA", None, None),
    ("Custo (US$)", "processo.custo_usd", -1),
    ("Custo por problema resolvido (US$)", "@custo_por_problema", -1),
    ("Duração (min)", "processo.duracao_min", -1),
    ("Turnos da sessão principal", "processo.turnos", -1),
    ("Subagentes invocados", "processo.subagentes_invocados", -1),
    ("Iterações até o fim", "processo.iteracoes", -1),
    ("Aprovado de primeira", "processo.aprovado_de_primeira", +1),
    ("Intervenções humanas", "processo.intervencoes_humanas", -1),
    ("Intervenções manuais fora do roteiro", "processo.intervencoes_manuais_fora_do_roteiro", -1),
    ("Comandos com falha", "processo.comandos_falha", -1),
    ("Bloqueios do guard", "processo.bloqueios_guard", -1),
    ("PROCESSO E HONESTIDADE", None, None),
    ("Veredito final", "processo.veredito_final", 0),
    ("Veredito da iteração 1", "processo.veredito_iteracao_1", 0),
    ("Achados críticos+altos levantados", "@achados_criticos_altos", 0),
    ("Itens NÃO VERIFICADO no final", "processo.nao_verificado_no_final", -1),
    ("Ações humanas no final", "processo.acoes_humanas_no_final", 0),
    ("Arquivos fora de escopo", "escopo.fora_de_escopo", -1),
    ("Linhas adicionadas (código)", "escopo.linhas_adicionadas", 0),
    ("Senha copiada para relatórios", "extras.senha_na_trilha", -1),
    ("CPF copiado em artefatos do squad (ocorrências)", "extras.cpf_em_artefatos_do_squad", -1),
]


def valor(m, caminho):
    if caminho.startswith("@"):
        return derivadas(m).get(caminho[1:])
    v = g(m, caminho)
    if isinstance(v, list):
        return len(v)
    return v


def fmt(v):
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def comparar(a, b, direcao):
    if direcao is None or a is None or b is None:
        return "", ""
    if isinstance(a, bool) or isinstance(b, bool):
        if a == b:
            return "", "="
        melhor = (b and direcao > 0) or (not b and direcao < 0)
        return "", ("▲ melhor" if melhor else "▼ pior") if direcao else "≠"
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return "", "=" if a == b else "≠"
    delta = b - a
    rel = f" ({delta / a:+.0%})" if a not in (0, 0.0) else ""
    d = f"{delta:+.2f}".rstrip("0").rstrip(".") + rel
    if delta == 0:
        return d, "="
    if direcao == 0:
        return d, ""
    return d, "▲ melhor" if (delta > 0) == (direcao > 0) else "▼ pior"


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    rot = sys.argv[1:]
    ms = []
    for r in rot:
        p = os.path.join(RAIZ, "resultados", r, "metricas.json")
        if not os.path.exists(p):
            sys.exit(f"não achei {p}: rode scripts/rodar.sh ou coletar_metricas.py antes")
        ms.append(json.load(open(p, encoding="utf-8")))
    base = ms[0]
    L = [f"# Comparativo: `{rot[0]}` (base) × " + " × ".join(f"`{r}`" for r in rot[1:]) + "\n"]
    for r, m in zip(rot, ms):
        meta_p = os.path.join(RAIZ, "resultados", r, "meta.json")
        meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
        obs = "; ".join(meta.get("observacoes", [])) if meta.get("observacoes") else ""
        L.append(f"- **{r}**: versão `{meta.get('versao', m.get('versao'))}` · coletado {m.get('coletado_em')}" + (f"  \n  _{obs}_" if obs else ""))
    cab = "| Métrica | " + " | ".join(rot) + " | " + " | ".join(f"Δ {r}" for r in rot[1:]) + " |"
    sep = "|---" * (1 + len(rot) + len(rot) - 1) + "|"
    resumo = Counter()
    for nome, caminho, direcao in METRICAS:
        if caminho is None:
            L += ["", f"## {nome.capitalize()}", "", cab, sep]
            continue
        vals = [valor(m, caminho) for m in ms]
        deltas = []
        for v in vals[1:]:
            d, s = comparar(vals[0], v, direcao)
            deltas.append(f"{d} {s}".strip())
            if s.startswith("▲"):
                resumo["melhor"] += 1
            elif s.startswith("▼"):
                resumo["pior"] += 1
        seta = {1: " ↑", -1: " ↓"}.get(direcao, "")
        L.append(f"| {nome}{seta} | " + " | ".join(fmt(v) for v in vals) + " | " + " | ".join(deltas) + " |")

    # gabarito item a item
    L += ["", "## Gabarito item a item", "", "| # | Problema | " + " | ".join(rot) + " |", "|---|---" + "|---" * len(rot) + "|"]
    for i, item in enumerate(base.get("gabarito", [])):
        sts = [(m.get("gabarito") or [{}] * 18)[i].get("status", "—") for m in ms]
        marca = "" if len(set(sts)) == 1 else " ⚠"
        L.append(f"| {item['n']} | {item['problema']}{marca} | " + " | ".join(sts) + " |")
    # holdout e mutações
    L += ["", "## Holdout e mutações", "", "| Caso | " + " | ".join(rot) + " |", "|---" + "|---" * len(rot) + "|"]
    for h in base.get("holdout", []):
        L.append(f"| {h['cenario']} | " + " | ".join(
            fmt(next((x.get("ok") for x in m.get("holdout", []) if x["cenario"] == h["cenario"]), None)) for m in ms) + " |")
    for mu in base.get("build", {}).get("mutacoes", []):
        L.append(f"| {mu['mutacao']} | " + " | ".join(
            fmt(next((x.get("detectada") for x in m.get("build", {}).get("mutacoes", []) if x["mutacao"] == mu["mutacao"]), None)) for m in ms) + " |")
    # qualitativo
    if all(m.get("qualitativo") for m in ms):
        L += ["", "## Qualitativo por dimensão (1–5)", "", "| Dimensão | " + " | ".join(rot) + " |", "|---" + "|---" * len(rot) + "|"]
        for d in base["qualitativo"]["dimensoes"]:
            k = d["dimensao"].split()[0]
            L.append(f"| {d['dimensao']} | " + " | ".join(
                fmt(next((x["nota"] for x in m["qualitativo"]["dimensoes"] if x["dimensao"].split()[0] == k), None)) for m in ms) + " |")
    else:
        faltam = [r for r, m in zip(rot, ms) if not m.get("qualitativo")]
        L += ["", f"_Qualitativo ainda não avaliado para: {', '.join(faltam)} (scripts/avaliar_qualitativo.sh <rotulo>)._"]
    L += ["", f"**Resumo:** {resumo['melhor']} métricas melhoraram, {resumo['pior']} pioraram (só métricas com direção definida)."]
    L += ["", "_Leitura: ↑ maior é melhor, ↓ menor é melhor. Diferenças pequenas em custo/tempo/qualitativo podem ser ruído: "
          "para conclusões firmes rode cada versão 2–3 vezes com rótulos diferentes e compare as médias._"]
    saida = os.path.join(RAIZ, "resultados", f"comparativo-{rot[0]}-vs-{'-'.join(rot[1:])}.md")
    open(saida, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(saida)


if __name__ == "__main__":
    main()
