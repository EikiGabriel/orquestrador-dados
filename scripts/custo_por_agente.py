#!/usr/bin/env python3
"""Estima o custo por agente de um run a partir dos transcripts do Claude Code.

Uso:
  python3 scripts/custo_por_agente.py <dir-do-projeto-em-~/.claude/projects> <session_id> <custo_total_usd> [saida.json]

Exemplo (run v2-kit):
  python3 scripts/custo_por_agente.py ~/.claude/projects/-home-user-squad-benchmark-workspaces-v2-kit \
      79da79f3-4e44-4aaf-ab49-10fb77321c0f 37.37 resultados/v2-kit/custo-por-agente.json

Como estima: soma os tokens de cada transcript (sessão principal = líder; subagents/*.jsonl =
subagentes, com o tipo lido do .meta.json), deduplicando por id de mensagem, pondera
entrada=1, escrita de cache=1.25, leitura de cache=0.1, saída=5 (proporção de preço da API)
e reparte o custo total medido (total_cost_usd) proporcionalmente. É uma estimativa: a
proporção real muda um pouco entre modelos (Opus/Sonnet), mas a ordem de grandeza por agente vale.
"""
import collections, glob, json, os, sys

W = dict(inp=1.0, cw=1.25, cr=0.1, out=5.0)


def uso(path):
    seen, models, tools = {}, collections.Counter(), 0
    for linha in open(path):
        try:
            d = json.loads(linha)
        except ValueError:
            continue
        m = d.get("message") or {}
        if d.get("type") == "assistant" and isinstance(m, dict) and m.get("usage"):
            seen[m.get("id") or d.get("uuid")] = m["usage"]
            models[m.get("model")] += 1
            for c in m.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    tools += 1
    t = dict(inp=0, cw=0, cr=0, out=0)
    for u in seen.values():
        t["inp"] += u.get("input_tokens", 0)
        t["cw"] += u.get("cache_creation_input_tokens", 0)
        t["cr"] += u.get("cache_read_input_tokens", 0)
        t["out"] += u.get("output_tokens", 0)
    t["peso"] = sum(t[k] * W[k] for k in W)
    t.update(turnos=len(seen), tools=tools, modelos=dict(models))
    return t


def main():
    proj, sessao, total = sys.argv[1], sys.argv[2], float(sys.argv[3])
    saida = sys.argv[4] if len(sys.argv) > 4 else None
    base = os.path.join(os.path.expanduser(proj), sessao)
    linhas = [dict(uso(base + ".jsonl"), tipo="lider (sessão principal)", descricao="", inicio="")]
    for p in sorted(glob.glob(base + "/subagents/agent-*.jsonl")):
        meta = json.load(open(p[:-len(".jsonl")] + ".meta.json"))
        primeira = json.loads(open(p).readline())
        linhas.append(dict(uso(p), tipo=meta.get("agentType", "?"), descricao=meta.get("description", ""),
                           inicio=primeira.get("timestamp", "")))
    peso = sum(r["peso"] for r in linhas) or 1
    for r in linhas:
        r["usd"] = round(total * r["peso"] / peso, 4)
    agg = collections.defaultdict(lambda: dict(invocacoes=0, usd=0.0, tokens_saida=0, turnos=0, tools=0))
    for r in linhas:
        a = agg[r["tipo"]]
        a["invocacoes"] += 1; a["usd"] += r["usd"]; a["tokens_saida"] += r["out"]
        a["turnos"] += r["turnos"]; a["tools"] += r["tools"]
    for a in agg.values():
        a["usd"] = round(a["usd"], 2); a["pct"] = round(100 * a["usd"] / total, 1)
    res = dict(custo_total_usd=total, pesos=W, por_tipo=dict(sorted(agg.items(), key=lambda x: -x[1]["usd"])),
               por_invocacao=sorted(linhas, key=lambda r: r["inicio"]))
    if saida:
        json.dump(res, open(saida, "w"), ensure_ascii=False, indent=1)
    print(f"{'agente':28s} {'n':>2s} {'US$':>7s} {'%':>5s}")
    for k, a in res["por_tipo"].items():
        print(f"{k:28s} {a['invocacoes']:2d} {a['usd']:7.2f} {a['pct']:5.1f}")


if __name__ == "__main__":
    main()
