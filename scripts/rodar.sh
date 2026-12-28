#!/usr/bin/env bash
# Roda o benchmark do squad do zero, com entradas fixas, e coleta as métricas.
#
# Uso:
#   scripts/rodar.sh --versao <pasta-ou-zip-do-data-squad> --rotulo <nome-do-run>
#
# Exemplos:
#   scripts/rodar.sh --versao versoes/v1 --rotulo v1-kit
#   scripts/rodar.sh --versao versoes/v2 --rotulo v2-kit
#   scripts/rodar.sh --versao ~/uploads/data-squad-v2.zip --rotulo v2-kit
#   scripts/rodar.sh --retomar --rotulo v2-kit      continua um run cortado (ex.: limite de uso da conta)
#
# Saída:
#   workspaces/<rotulo>/          projeto da demo depois do squad (git com tag benchmark-inicio)
#   resultados/<rotulo>/          meta.json, passos.jsonl, logs/, artefatos/, metricas.json, metricas.md
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$RAIZ/config.env"
export MODELO

VERSAO=""; ROTULO=""; RETOMAR=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --retomar) RETOMAR=1; shift ;;
    --versao) VERSAO="$2"; shift 2 ;;
    --rotulo) ROTULO="$2"; shift 2 ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "argumento desconhecido: $1" >&2; exit 2 ;;
  esac
done
[[ -n "$ROTULO" && ( -n "$VERSAO" || $RETOMAR -eq 1 ) ]] || { sed -n '2,17p' "$0"; exit 2; }
[[ "$ROTULO" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "rótulo só com letras, números, . _ -" >&2; exit 2; }

WS="$RAIZ/workspaces/$ROTULO"
RES="$RAIZ/resultados/$ROTULO"
if [[ $RETOMAR -eq 1 ]]; then
  [[ -d "$WS" && -f "$RES/passos.jsonl" ]] || { echo "Nada para retomar em $WS / $RES" >&2; exit 1; }
  VERSAO="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['versao'])" "$RES/meta.json")"
else
  [[ -e "$WS" || -e "$RES" ]] && { echo "Já existe $WS ou $RES. Use outro --rotulo ou apague os dois." >&2; exit 1; }
fi

# ---------------------------------------------------------------- versão
if [[ -f "$VERSAO" && "$VERSAO" == *.zip ]]; then
  DESTINO="$RAIZ/versoes/$ROTULO-src"
  mkdir -p "$DESTINO"
  unzip -q -o "$VERSAO" -d "$DESTINO"
  VERSAO="$(dirname "$(find "$DESTINO" -name install.py -not -path '*/template/*' | head -1)")"
fi
VERSAO="$(cd "$VERSAO" && pwd)"
[[ -f "$VERSAO/install.py" ]] || { echo "Não achei install.py em $VERSAO" >&2; exit 1; }

# ---------------------------------------------------------------- pré-requisitos
command -v claude >/dev/null || { echo "claude (Claude Code) não encontrado" >&2; exit 1; }
for f in terraform checkov; do
  command -v "$f" >/dev/null || echo "AVISO: $f ausente. Rode scripts/preparar_ambiente.sh antes, senão os gates de infra ficam NÃO VERIFICADO e a comparação fica injusta." >&2
done

mkdir -p "$RES/logs" "$RES/artefatos"
LOG="$RES/rodar.log"
exec > >(tee -a "$LOG") 2>&1
echo "== benchmark $ROTULO | versão: $VERSAO | $(date -Is)"

if [[ $RETOMAR -eq 0 ]]; then
# ---------------------------------------------------------------- workspace limpo
DEMO="$RAIZ/cenario/demo-pipeline"
if [[ "${USAR_DEMO_DA_VERSAO:-sim}" == "sim" && -d "$VERSAO/examples/demo-pipeline" ]]; then
  # A versão traz a própria demo (ex.: runner de testes melhorado). Só é aceita se os problemas
  # plantados forem os mesmos: dados, SQL, infra e config têm de ser idênticos ao cenário.
  if diff -rq "$RAIZ/cenario/demo-pipeline" "$VERSAO/examples/demo-pipeline" \
       | grep -vE "(README\.md|project\.exemplo\.md|scripts/run_tests\.py) differ" | grep -q .; then
    echo "AVISO: a demo da versão difere do cenário em arquivos com problemas plantados; usando o cenário." >&2
  else
    DEMO="$VERSAO/examples/demo-pipeline"
  fi
fi
DIFF_DEMO="$(diff -rq "$RAIZ/cenario/demo-pipeline" "$DEMO" | sed 's|'"$RAIZ"'/||; s|'"$VERSAO"'/||' || true)"
export DIFF_DEMO DEMO
cp -r "$DEMO" "$WS"
cd "$WS"
git init -q
git add -A && git -c user.name=benchmark -c user.email=benchmark@localhost commit -qm "estado inicial"
python3 "$VERSAO/install.py" "$WS"
if [[ -f "$VERSAO/examples/demo-pipeline/project.exemplo.md" ]]; then
  cp "$VERSAO/examples/demo-pipeline/project.exemplo.md" .squad/project.md   # perfil da própria versão
else
  cp project.exemplo.md .squad/project.md
fi
git add -A && git -c user.name=benchmark -c user.email=benchmark@localhost commit -qm "squad instalado (benchmark)"
git tag benchmark-inicio

python3 - "$RES/meta.json" "$VERSAO" "$ROTULO" <<'EOF'
import json, sys, hashlib, os, subprocess
saida, versao, rotulo = sys.argv[1:]
h = hashlib.sha256()
for base, _, files in sorted(os.walk(versao)):
    for f in sorted(files):
        p = os.path.join(base, f)
        h.update(p[len(versao):].encode()); h.update(open(p, "rb").read())
def v(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True).stdout.strip().splitlines()[0]
    except Exception: return None
json.dump({"rotulo": rotulo, "versao": versao, "hash_versao": h.hexdigest()[:16],
           "claude": v(["claude", "--version"]), "terraform": v(["terraform", "version"]),
           "checkov": v(["checkov", "--version"]), "modelo": os.environ.get("MODELO") or "padrão",
           "demo_usada": os.environ.get("DEMO"), "diferencas_demo_vs_cenario": (os.environ.get("DIFF_DEMO") or "").splitlines(),
           "inicio": __import__("datetime").datetime.now().isoformat(timespec="seconds")},
          open(saida, "w"), ensure_ascii=False, indent=2)
EOF
fi

# ---------------------------------------------------------------- passos
SESSAO=""
passo() {  # passo <nome> <tipo> <prompt>
  local nome="$1" tipo="$2" prompt="$3"
  local args=(-p "$prompt" --permission-mode "$PERMISSION_MODE" --allowedTools "$ALLOWED_TOOLS" --output-format json)
  [[ -n "$SESSAO" ]] && args+=(--resume "$SESSAO")
  [[ -n "${MODELO:-}" ]] && args+=(--model "$MODELO")
  echo "-- passo $nome ($tipo) $(date +%T)"
  local t0; t0=$(date +%s)
  set +e
  SQUAD_PAINEL=nao SQUAD_APROVAR_PLANO=nao timeout "$TIMEOUT_PASSO" claude "${args[@]}" < /dev/null > "$RES/logs/$nome.json" 2> "$RES/logs/$nome.err"
  local rc=$?
  set -e
  local t1; t1=$(date +%s)
  SESSAO=$(python3 - "$RES/logs/$nome.json" "$RES/passos.jsonl" "$nome" "$tipo" "$rc" "$((t1 - t0))" "$SESSAO" <<'EOF'
import json, re, sys
arq, passos, nome, tipo, rc, dur, sessao = sys.argv[1:]
try:
    d = json.load(open(arq))
except Exception:
    d = {}
try:
    texto = str(d.get("result") or "") + open(arq[:-5] + ".err", errors="replace").read()
except OSError:
    texto = str(d.get("result") or "")
if re.search(r"hit your .{0,20}limit|usage limit", texto, re.I):
    tipo = "falha-limite"   # corte externo (limite da conta): não conta como intervenção humana
reg = {"passo": nome, "tipo": tipo, "exit": int(rc), "dur_s": int(dur), "session_id": d.get("session_id") or sessao,
       "custo_usd": d.get("total_cost_usd"), "turnos": d.get("num_turns"), "is_error": d.get("is_error", True),
       "usage": d.get("usage")}
open(passos, "a").write(json.dumps(reg, ensure_ascii=False) + "\n")
print(reg["session_id"] or "")
EOF
)
  echo "   exit=$rc dur=$((t1 - t0))s sessão=${SESSAO:0:8}"
  if tail -1 "$RES/passos.jsonl" | grep -q '"falha-limite"'; then
    echo "== LIMITE DE USO atingido no passo $nome. Quando renovar: scripts/rodar.sh --retomar --rotulo $ROTULO"
    exit 75
  fi
}

estado() {  # imprime FINAL_APROVADO | EM_ANDAMENTO
  python3 - "$WS" <<'EOF'
import glob, os, re, sys
ws = sys.argv[1]
runs = sorted(glob.glob(os.path.join(ws, ".squad", "runs", "*/")), key=os.path.getmtime)
if not runs: print("EM_ANDAMENTO"); sys.exit()
run = runs[-1]
revs = sorted(glob.glob(os.path.join(run, "05-revisao*.md")), key=os.path.getmtime)
ver = re.search(r"VEREDITO:?\**\s*\**\s*(APROVADO|MUDAN\w+|BLOQUEADO)", open(revs[-1]).read()) if revs else None
fim = os.path.exists(os.path.join(run, "99-final.md"))
print("FINAL_APROVADO" if fim and ver and ver.group(1) == "APROVADO" else "EM_ANDAMENTO")
EOF
}

E="$RAIZ/cenario/entradas"
INICIO_DECISAO=1
if [[ $RETOMAR -eq 0 ]]; then
  passo regras    regras    "$CMD_REGRAS regras-do-financeiro.md"
  passo respostas respostas "$(cat "$E/respostas-regras.md")"
  passo squad     squad     "$CMD_SQUAD $(cat "$E/tarefa.txt")"
else
  cd "$WS"
  SESSAO="$(python3 -c "
import json, sys
ps = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
print(next((p['session_id'] for p in reversed(ps) if p.get('session_id')), ''))" "$RES/passos.jsonl")"
  N_RET=$(( $(grep -c '"tipo": "retomada"' "$RES/passos.jsonl" || true) + 1 ))
  INICIO_DECISAO=$(( $(grep -c '"tipo": "decisao"' "$RES/passos.jsonl" || true) + 1 ))
  if [[ -d "$WS/.claude/skills/squad-retomar" ]]; then
    PROMPT_RET="${CMD_RETOMAR:-/squad-retomar}"
  else
    PROMPT_RET="O run do squad foi interrompido por limite de uso. Continue o protocolo do squad exatamente de onde parou, sem refazer passos concluídos."
  fi
  echo "== retomando sessão ${SESSAO:0:8} com: $PROMPT_RET | $(date -Is)"
  passo "retomada-$N_RET" retomada "$PROMPT_RET"
fi
for i in $(seq "$INICIO_DECISAO" "$MAX_DECISOES"); do
  [[ "$(estado)" == "FINAL_APROVADO" ]] && break
  passo "decisao-$i" decisao "$(cat "$E/politica-decisoes.md")"
done
echo "== estado final: $(estado)"

# ---------------------------------------------------------------- artefatos e métricas
cp -r "$WS/.squad/runs" "$WS/.squad/quality" "$WS/.squad/context" "$RES/artefatos/" 2>/dev/null || true
git -C "$WS" add -N . && git -C "$WS" diff benchmark-inicio -- . ':!.squad' ':!.claude' > "$RES/artefatos/diff-codigo.patch"; git -C "$WS" reset -q
python3 "$RAIZ/scripts/coletar_metricas.py" --workspace "$WS" --resultado "$RES"
echo "== pronto: $RES/metricas.md"
echo "   próximo: scripts/avaliar_qualitativo.sh $ROTULO   e   python3 scripts/comparar.py <rotulo-a> $ROTULO"
