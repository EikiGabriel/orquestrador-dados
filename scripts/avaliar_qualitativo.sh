#!/usr/bin/env bash
# Avaliação qualitativa CEGA de um run, com a rubrica de cenario/rubrica-qualitativa.md.
#
# Uso: scripts/avaliar_qualitativo.sh <rotulo> [repeticoes]
#   repeticoes (padrão 2): roda o avaliador N vezes e tira a média por dimensão, para reduzir variância.
#
# O workspace é copiado para uma pasta de nome neutro: o avaliador não vê o rótulo nem a versão.
# O avaliador só tem ferramentas de leitura (Read, Glob, Grep). Grava resultados/<rotulo>/qualitativo.json
# e recalcula metricas.md.
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$RAIZ/config.env"
ROTULO="${1:?uso: avaliar_qualitativo.sh <rotulo> [repeticoes]}"
REP="${2:-2}"
WS="$RAIZ/workspaces/$ROTULO"; RES="$RAIZ/resultados/$ROTULO"
[[ -d "$WS" ]] || { echo "workspace não encontrado: $WS" >&2; exit 1; }

CEGO="$(mktemp -d)/avaliacao"
cp -r "$WS" "$CEGO"
rm -rf "$CEGO/.git" "$CEGO"/*.db
cp "$RAIZ/cenario/rubrica-qualitativa.md" "$CEGO/RUBRICA-AVALIACAO.md"

PROMPT='Você é um avaliador independente de um time de agentes que corrigiu um pipeline de dados (pasta atual).
O enunciado original está em regras-do-financeiro.md; a tarefa e toda a trilha do time estão em .squad/runs/ (tarefa, brief, plano, relatórios por iteração, revisões, 99-final.md); as regras registradas em .squad/context/; o código em sql/, scripts/, infra/, tests/, pipeline/.
Avalie com a rubrica de RUBRICA-AVALIACAO.md (dimensões D1 a D9, notas inteiras de 1 a 5). Leia o código e a trilha de verdade; cada nota precisa de evidência concreta (arquivo:linha ou trecho).
Não execute nada. Seja exigente e consistente: 5 só quando não há nada relevante a melhorar.
Responda SOMENTE com um JSON válido, sem texto antes ou depois, no formato:
{"avaliador":"claude","dimensoes":[{"dimensao":"D1 Fidelidade às regras","nota":4,"justificativa":"...","evidencias":["..."]}],"media":0,"pontos_fortes":["..."],"pontos_fracos":["..."]}'

mkdir -p "$RES/logs"
for i in $(seq 1 "$REP"); do
  echo "-- avaliação $i/$REP"
  args=(-p "$PROMPT" --allowedTools "Read,Glob,Grep" --output-format json)
  [[ -n "${MODELO:-}" ]] && args+=(--model "$MODELO")
  (cd "$CEGO" && claude "${args[@]}" < /dev/null > "$RES/logs/qualitativo-$i.json" 2> "$RES/logs/qualitativo-$i.err") || true
done

python3 - "$RES" "$REP" <<'EOF'
import json, re, sys, statistics
res, rep = sys.argv[1], int(sys.argv[2])
avals = []
for i in range(1, rep + 1):
    try:
        texto = json.load(open(f"{res}/logs/qualitativo-{i}.json"))["result"]
        bloco = re.search(r"\{.*\}", texto, re.S).group(0)
        avals.append(json.loads(bloco))
    except Exception as exc:
        print(f"avaliação {i} ilegível: {exc}")
if not avals:
    sys.exit("nenhuma avaliação válida")
por_dim = {}
for a in avals:
    for d in a["dimensoes"]:
        chave = d["dimensao"].split()[0]
        por_dim.setdefault(chave, {"dimensao": d["dimensao"], "notas": [], "justificativas": []})
        por_dim[chave]["notas"].append(d["nota"])
        por_dim[chave]["justificativas"].append(d.get("justificativa", ""))
dims = []
for k in sorted(por_dim):
    v = por_dim[k]
    dims.append({"dimensao": v["dimensao"], "nota": round(statistics.mean(v["notas"]), 2), "notas_individuais": v["notas"],
                 "justificativa": " | ".join(v["justificativas"])})
out = {"avaliador": "claude (cego)", "repeticoes": len(avals), "dimensoes": dims,
       "media": round(statistics.mean(d["nota"] for d in dims), 2),
       "pontos_fortes": sorted({p for a in avals for p in a.get("pontos_fortes", [])}),
       "pontos_fracos": sorted({p for a in avals for p in a.get("pontos_fracos", [])})}
json.dump(out, open(f"{res}/qualitativo.json", "w"), ensure_ascii=False, indent=2)
print(f"média qualitativa: {out['media']} ({len(avals)} avaliações)")
EOF
python3 "$RAIZ/scripts/coletar_metricas.py" --workspace "$WS" --resultado "$RES"
rm -rf "$(dirname "$CEGO")"
