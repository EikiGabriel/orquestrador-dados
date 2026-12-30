#!/usr/bin/env python3
"""Orquestração determinística do Data Squad: o que é mecânico roda aqui, não num LLM.

  squad.py inicio "<tarefa curta>"                         cria o run (+ branch git), roda a varredura e imprime o run_id
  squad.py varredura --run R                               varredura do repositório inteiro (SQL montado, DAG, segredo, IaC)
  squad.py triagem --run R --modo P|M|G --motivo "..."     registra o modo
  squad.py modelo --run R --agente A --dificuldade baixa|media|alta [--retrabalho]
                                                           modelo a passar no parâmetro `model` do agente
  squad.py passo --run R --passo N --iter I [--git build|final]   checkpoint de estado (+ commit); no passo 2 valida o plano
  squad.py pos-build --run R --iter I [--agendamento] [--dinheiro]
                                                           commit + conferência de contrato + entrega não vazia + delta
  squad.py delta --run R --iter I [--agendamento] [--dinheiro]    quais auditores chamar nesta iteração e por quê
  squad.py adversarial --run R --iter I                    roda testes adversariais e mutações (sem LLM)
  squad.py fim-iteracao --run R --iter I                   ledger + orçamento + próxima ação (sem LLM)
  squad.py final --run R [--veredito X]                    encerra: ledger, commit, checklists, custo, scorecard

Os relatórios dos agentes terminam com um bloco legível por máquina:
  <!-- squad:resumo
  status: CONCLUIDO
  achados: C=0 A=1 M=0 B=2
  ...
  -->
"""
import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import glob  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
import uuid  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from datetime import datetime  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import squad_conferencia as C  # noqa: E402
import squad_estimativa as E  # noqa: E402
import squad_finops as F  # noqa: E402
import squad_git as G  # noqa: E402
import squad_ledger as L  # noqa: E402
import squad_memoria as M  # noqa: E402

try:
    import squad_segredos  # noqa: E402  (copiado de scripts/hooks pelo setup)
except ImportError:  # pragma: no cover
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))
    try:
        import squad_segredos  # noqa: E402
    except ImportError:
        squad_segredos = None


L_AGENTES = F.SQUAD_AGENTS - {"lider", "revisor"}


def sem_segredos(texto):
    """Saída de gate vai para relatório versionado: mascara segredos e CPF/e-mail antes."""
    if squad_segredos:
        texto = squad_segredos.mascarar(texto, root=ROOT)
    texto = re.sub(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b", lambda m: m.group(0)[:3] + ".***.***-" + m.group(0)[-2:], texto)
    return re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "***@***", texto)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEVS = ("critica", "alta", "media", "baixa")
SEV_LETRA = {"C": "critica", "A": "alta", "M": "media", "B": "baixa"}
ORDEM_PADRAO = ["haiku", "sonnet", "opus"]
REPORT_MAP = {  # prefixo do arquivo -> (stage do ledger, agente)
    "03-dados": ("build", "eng-dados"), "03-infra": ("build", "eng-infra"),
    "03-orquestracao": ("orquestracao", "eng-orquestracao"),
    "03-testes-adv": ("adversarial", "testador-adversarial"),
    "04-seguranca": ("seguranca", "seguranca"), "04-regras": ("regras", "regras-negocio"),
    "04-adversarial": ("adversarial", "script-adversarial"),
    "04-orquestracao": ("orquestracao", "eng-orquestracao"),
    "05-conferencia": ("conferencia-final", "script-conferencia-final"),
    "04-finops": ("finops", "finops"), "05-revisao": ("revisao", "revisor"),
    "01-varredura": ("varredura", "script-varredura"), "04-conferencia": ("conferencia", "script-conferencia"),
    "04-entrega": ("entrega", "script-entrega"),
}


# ------------------------------------------------------------------ util ----
def sq(*parts):
    return os.path.join(ROOT, ".squad", *parts)


def run_dir(run):
    return sq("runs", run)


def ler(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def ler_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def projeto():
    """Gates e chaves de configuração de .squad/project.md."""
    gates, cfg = {}, {}
    for line in ler(sq("project.md")).splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip().strip("`") for c in s.strip("|").split("|")]
            if len(cells) >= 2 and re.fullmatch(r"[a-z]+(\.[a-z_]+)+", cells[0]):
                cmd = re.sub(r"\s+\((inclui|ferramenta|exige|se |só|so )[^)]*\)\s*$", "", cells[1]).strip()
                if cmd and "<PREENCHER" not in cmd and cmd not in ("-", "—"):
                    gates[cells[0]] = cmd
        m = re.match(r"^\s*-\s*([a-z_]+):\s*(.+?)\s*$", line)
        if m:
            cfg[m.group(1)] = m.group(2).strip("`")
    return gates, cfg


def cfg_int(cfg, key, default):
    try:
        return int(re.match(r"\d+", cfg.get(key, "")).group(0))
    except Exception:
        return default


def pasta(cfg, key, default):
    value = cfg.get(key, default)
    if "<" in value or "não se aplica" in value or "nao se aplica" in value:
        value = default
    value = value.split()[0] if value else default
    return value.rstrip("/") + "/"


def resumo(path):
    """Lê o bloco <!-- squad:resumo ... --> de um relatório."""
    text = ler(path)
    m = None
    for m in re.finditer(r"<!--\s*squad:resumo(.*?)-->", text, re.S):
        pass
    if not m:
        return None
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def contagens(texto):
    c = {s: 0 for s in SEVS}
    for letra, n in re.findall(r"\b([CAMB])\s*=\s*(\d+)", texto or ""):
        c[SEV_LETRA[letra]] = int(n)
    return c


def lista(texto):
    return [x.strip() for x in re.split(r"[,;]", texto or "") if x.strip() and x.strip() not in ("-", "nenhuma", "nenhum")]


def tickets(texto):
    """'RT-1>eng-dados>ALTA>SEC-008; RT-2>eng-infra>MEDIA>REV-003' -> lista de dicts."""
    out = []
    for item in re.split(r";", texto or ""):
        parts = [p.strip() for p in item.split(">")]
        if len(parts) >= 3 and parts[0]:
            sev = parts[2].lower().replace("í", "i")
            out.append({"id": parts[0], "dono": parts[1].split(":")[-1], "sev": sev,
                        "origem": parts[3] if len(parts) > 3 else ""})
    return out


def ledger_add(run, it, stage, agent, status, **kw):
    est = L.read_estado(run) or {}
    row = {"id": uuid.uuid4().hex[:8], "ts": L.now(), "run": run, "iter": it, "stage": stage, "agent": agent,
           "status": status.upper(), "modo": kw.get("modo") or est.get("modo"),
           "achados": kw.get("achados") or {s: 0 for s in SEVS}, "categorias": kw.get("categorias") or [],
           "processo": kw.get("processo") or [], "rubrica": kw.get("rubrica") or {},
           "cmds_ok": kw.get("cmds_ok", 0), "cmds_falha": kw.get("cmds_falha", 0),
           "nao_verificado": kw.get("nao_verificado", 0), "contestados": kw.get("contestados", 0),
           "nota": kw.get("nota", "")}
    L.append(row)


def set_estado(run, **changes):
    est = L.read_estado(run)
    if est is None:
        sys.exit(f"run não encontrado: {run}")
    changes = {k: v for k, v in changes.items() if v is not None}
    est.update(changes)
    est["atualizado_em"] = L.now()
    est.setdefault("historico", []).append({"ts": est["atualizado_em"], **{k: v for k, v in changes.items() if k != "conferencia"}})
    L.write_estado(run, est)
    return est


def marcadores_prod():
    try:
        return [m.lower() for m in ler_json(sq("guardrails.json"), {}).get("protected_env_markers", [])] or ["prod", "prd"]
    except Exception:
        return ["prod", "prd", "production", "producao"]


def comando_seguro(cmd):
    rx = r"(?<![^\W_])(" + "|".join(map(re.escape, marcadores_prod())) + r")(?![^\W_])"
    return not re.search(rx, cmd, re.I)


def sh(cmd, stdin=None, timeout=900):
    try:
        r = subprocess.run(cmd, shell=True, cwd=ROOT, input=stdin, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr)
    except subprocess.TimeoutExpired:
        return 124, "timeout"


# --------------------------------------------------------------- modelos ----
def escolher_modelo(agente, dificuldade, retrabalho_de=None, modo=None):
    rt = ler_json(sq("roteamento.json"), {})
    ordem = rt.get("ordem") or ORDEM_PADRAO
    nivel = {m: i for i, m in enumerate(ordem)}
    padrao = (rt.get("padrao") or {}).get(agente, "sonnet")
    if modo:  # ex.: regras-negocio INGERIR/BRIEF em sonnet, AUDITAR em opus
        padrao = ((rt.get("por_modo") or {}).get(agente) or {}).get(modo.upper(), padrao)
    alvo = (rt.get("por_dificuldade") or {}).get(dificuldade, "padrao")
    modelo = padrao if alvo in (None, "padrao") else alvo
    if retrabalho_de and rt.get("retrabalho_sobe_um_nivel", True) and retrabalho_de in nivel:
        modelo = ordem[min(nivel[retrabalho_de] + 1, len(ordem) - 1)] if nivel.get(modelo, 0) <= nivel[retrabalho_de] else modelo
    piso = (rt.get("piso") or {}).get(agente)
    teto = (rt.get("teto") or {}).get(agente)
    if piso in nivel and nivel.get(modelo, 0) < nivel[piso]:
        modelo = piso
    if teto in nivel and nivel.get(modelo, 0) > nivel[teto]:
        modelo = teto
    return modelo


def ultimo_modelo(run, agente):
    for m in reversed((L.read_estado(run) or {}).get("modelos", [])):
        if m.get("agente") == agente:
            return m.get("modelo")
    return None


def cmd_modelo(a):
    if a.run and a.agente in E.ENGENHEIROS and (L.read_estado(a.run) or {}).get("aprovacao") == "pendente":
        sys.exit("BLOQUEADO: o plano ainda não foi aprovado pelo humano. Pergunte e rode: "
                 f"python3 .squad/bin/squad.py aprovar --run {a.run} --decisao aprovado")
    anterior = ultimo_modelo(a.run, a.agente) if (a.retrabalho and a.run) else None
    modelo = escolher_modelo(a.agente, a.dificuldade, anterior, a.modo)
    if a.run:
        est = L.read_estado(a.run) or {}
        est.setdefault("modelos", []).append({"ts": L.now(), "agente": a.agente, "dificuldade": a.dificuldade,
                                              "modo_agente": a.modo,
                                              "retrabalho": bool(a.retrabalho), "modelo": modelo})
        L.write_estado(a.run, est)
    print(modelo)


# ------------------------------------------------------- início/triagem ----
def cmd_inicio(a):
    _, cfg = projeto()
    run = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{L.slugify(a.tarefa)}"
    L.write_estado(run, {"run": run, "criado_em": L.now(), "status": "em_andamento", "passo": 0,
                         "iter": 0, "modo": None, "git": {}, "modelos": [], "historico": []})
    print(f"RUN {run}")
    code = 0
    if cfg.get("git_checkpoints", "sim").lower().startswith("s"):
        code, msg = G.start(run, a.incluir_sujo, a.sem_branch)
        print(msg)
    else:
        print("GIT desligado (git_checkpoints: nao)")
    if code == 0:
        varredura(run)
    sys.exit(code)


def cmd_triagem(a):
    if a.modo not in ("P", "M", "G"):
        sys.exit("modo deve ser P, M ou G")
    set_estado(a.run, modo=a.modo, passo=0)
    ledger_add(a.run, 0, "triagem", "lider", a.modo, modo=a.modo, nota=a.motivo)
    print(f"TRIAGEM {a.modo}: {a.motivo}")


def precisa_aprovar(cfg, modo):
    """aprovar_plano no project.md: sim (padrão: modos M e G) | sempre (também o P) | nao."""
    v = os.environ.get("SQUAD_APROVAR_PLANO") or cfg.get("aprovar_plano", "sim")
    v = v.lower().split()[0].replace("ã", "a")
    return v == "sempre" or (v != "nao" and modo in ("M", "G"))


def cmd_aprovar(a):
    if a.decisao == "aprovado":
        set_estado(a.run, aprovacao="aprovado")
        print("PLANO APROVADO. PROXIMO: BUILD (Passo 3)")
    elif a.decisao == "ajustar":
        set_estado(a.run, aprovacao="pendente")
        print("PROXIMO: ajuste o 02-plano.md com o pedido do humano e rode 'passo --passo 2' de novo")
    else:
        set_estado(a.run, aprovacao="cancelado", status="concluido", resultado="cancelado")
        g = (L.read_estado(a.run) or {}).get("git") or {}
        print("RUN CANCELADO antes do build. Nenhum código foi alterado."
              + (f" Para voltar: git switch {g['branch_origem']}" if g.get("ativo") else ""))


def cmd_passo(a):
    pedir = None
    if a.passo == 2:
        modo = (L.read_estado(a.run) or {}).get("modo") or "G"
        faltas = validar_plano(a.run, modo)
        if faltas:
            print("PLANO INCOMPLETO (complete o 02-plano.md e rode de novo):")
            for f in faltas:
                print(f"  - {f}")
            sys.exit(4)
        est = L.read_estado(a.run) or {}
        if est.get("aprovacao") != "aprovado":  # depois do sim, mexer no plano não alarga mais o escopo
            set_estado(a.run, escopo=C.escopo(ler(os.path.join(run_dir(a.run), "02-plano.md"))))
        if a.iter == 1 and est.get("aprovacao") != "aprovado" and precisa_aprovar(projeto()[1], modo):
            pedir = E.estimar(a.run, modo, ler(os.path.join(run_dir(a.run), "02-plano.md")))
            set_estado(a.run, aprovacao="pendente", estimativa=pedir)
    set_estado(a.run, passo=a.passo, iter=a.iter)
    msg = f"PASSO {a.passo} iter {a.iter} ok"
    if a.git:
        code, gmsg = G.checkpoint(a.run, a.iter, a.git)
        msg += f" | git: {gmsg}"
    print(msg)
    if pedir:
        print(f"ESTIMATIVA: {E.frase(pedir)}")
        teto = F.read_budget()[0]
        if teto and pedir["gasto"] + pedir["max"] > teto:
            print(f"AVISO: o máximo passa do orçamento do run (US$ {teto:.0f}); conte isso ao humano.")
        print("PROXIMO: PEDIR_APROVACAO (mostre o plano resumido e a estimativa; os engenheiros ficam bloqueados até 'aprovar')")


# ----------------------------------------------------------------- delta ----
def area(path, cfg):
    p = path.lower()
    dags = pasta(cfg, "pasta_dags", "dags/")
    adv = pasta(cfg, "pasta_testes_adversariais", "tests/adversarial/")
    docs = pasta(cfg, "pasta_docs", "docs/squad/")
    if p.startswith(dags) or re.search(r"(^|/)(dags|orquestracao|airflow|dagster|prefect)/", p) \
            or p.endswith(".cron") or p.startswith(".github/workflows") or "crontab" in p:
        return "orquestracao"
    if p.endswith((".tf", ".tfvars", ".hcl")) or p.startswith(("infra/", "terraform/")):
        return "infra"
    if p.startswith(adv):
        return "testes-adv"
    if p.startswith(("tests/", "test/")) or "/tests/" in p:
        return "testes"
    if p.startswith(docs) or p.endswith((".md", ".txt")):
        return "docs"
    if p.endswith((".sql", ".tmdl", ".bim")) or p.startswith(("sql/", "models/")) \
            or re.search(r"(^|/)(models|macros|snapshots|seeds)/", p):
        return "dados"
    if p.endswith((".ini", ".env", ".yaml", ".yml", ".toml", ".cfg", ".json")):
        return "config"
    if p.endswith(".py"):
        return "dados"
    return "outros"


def revisao_anterior(run, it):
    r = resumo(os.path.join(run_dir(run), f"05-revisao-iter{it}.md")) if it >= 1 else None
    return r or {}


def cmd_delta(a):
    gates, cfg = projeto()
    est = L.read_estado(a.run) or {}
    modo = est.get("modo") or "G"
    files = G.changed_files(a.run, a.iter)
    areas = Counter(area(f, cfg) for f in (files or []))
    prev = revisao_anterior(a.run, a.iter - 1)
    abertos = [t for t in tickets(prev.get("tickets")) if t["sev"] in ("alta", "critica")]
    origem = lambda pref: [t["id"] for t in abertos if t["origem"].upper().startswith(pref)]  # noqa: E731
    decisoes = []

    def decide(agente, chamar, motivo):
        decisoes.append({"agente": agente, "chamar": chamar, "motivo": motivo})

    if modo == "P":
        for ag in ("seguranca", "regras-negocio (AUDITAR)"):
            decide(ag, False, "modo P")
    elif a.iter <= 1:
        decide("seguranca", True, f"modo {modo}, iteração 1: diff + confirmar/dispensar cada achado de 01-varredura-iter1.md")
        decide("regras-negocio (AUDITAR)", modo == "G" and (files is None or areas["dados"] > 0),
               "modo G e dados alterados" if modo == "G" else "só no modo G")
    else:
        sec = origem("SEC")
        infra_cfg = areas["infra"] + areas["config"]
        decide("seguranca", bool(sec or infra_cfg or files is None),
               (f"tickets abertos {', '.join(sec)}" if sec else "") + (f"; {infra_cfg} arquivo(s) de infra/config mudaram" if infra_cfg else "")
               or ("sem git: sem como medir o diff" if files is None else "sem ticket SEC e sem infra/config no diff"))
        br = origem("BR-AUD")
        decide("regras-negocio (AUDITAR)", modo == "G" and bool(br or areas["dados"]),
               (f"tickets {', '.join(br)}" if br else f"{areas['dados']} arquivo(s) de dados mudaram") if modo == "G" else "só no modo G")
    usou_testador = any(m.get("agente") == "testador-adversarial" for m in est.get("modelos", []))
    if a.iter <= 1:
        chamar = modo == "G" and getattr(a, "dinheiro", False)
        decide("testador-adversarial (ESCREVER)", chamar,
               "modo G com dinheiro: testes de caixa-preta independentes, 1 vez" if chamar else
               "o eng-dados cobre o checklist adversarial; as mutações-padrão do contrato rodam por script")
    else:
        reescrever = usou_testador and prev.get("reescrever_testes", "").lower().startswith("s")
        decide("testador-adversarial (ESCREVER)", reescrever,
               "revisor aceitou contestação contra teste adversarial" if reescrever else "testes já escritos; a execução é por script")
    out = {"iter": a.iter, "modo": modo, "arquivos": files, "areas": dict(areas), "decisoes": decisoes}
    with open(os.path.join(run_dir(a.run), f"delta-iter{a.iter}.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    resumo_areas = ", ".join(f"{k}: {v}" for k, v in sorted(areas.items())) or ("sem git" if files is None else "nenhum")
    print(f"DELTA iter {a.iter} | modo {modo} | arquivos: {len(files) if files is not None else '?'} ({resumo_areas})")
    for d in decisoes:
        print(f"{'CHAMAR' if d['chamar'] else 'PULAR '} {d['agente']}: {d['motivo']}")
    if modo != "P" and gates.get("data.test"):
        print(f"SCRIPT python3 .squad/bin/squad.py adversarial --run {a.run} --iter {a.iter}")


# ------------------------------------------------------------- varredura ----
EXT_VARRER = (".py", ".sql", ".tf", ".tfvars", ".hcl", ".ini", ".cfg", ".conf", ".toml", ".yml", ".yaml", ".sh")
EXT_CONFIG = (".ini", ".cfg", ".conf", ".toml", ".tfvars", ".env")
FSTRING = re.compile(r"""\bf("{3}|'{3}|"|')(.*?)\1""")
SQL_KW = re.compile(r"\b(?:SELECT|INSERT|UPDATE|DELETE|WHERE|MERGE)\b", re.I)
SQL_VALOR = re.compile(r"""'\{|"\{|(?:=|<|>|\bLIKE|\bIN\s*\()\s*'?\{""", re.I)
SQL_FORMAT = re.compile(r"""["'][^"']*\b(?:SELECT|INSERT|UPDATE|DELETE|WHERE)\b[^"']*["']\s*(?:\.format\(|%\s*[\w(])""", re.I)
DAG_AGORA = re.compile(r"\b(?:datetime\.now|datetime\.utcnow|date\.today|pendulum\.now|days_ago)\s*\(")
IAC_PUBLICO = re.compile(r"0\.0\.0\.0/0|\ballUsers\b|\ballAuthenticatedUsers\b")
IAC_AMPLO = re.compile(r"roles/(?:owner|editor)\b|roles/[\w.]*admin\b", re.I)
VALOR_INDIRETO = re.compile(r"^(?:os\.|getenv|env|var\.|local\.|data\.|module\.|secrets?\.|vault|\{\{)|\(", re.I)


def arquivos_do_repo():
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0:
        nomes = r.stdout.splitlines()
    else:
        nomes = []
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in {".git", ".squad", ".claude", "node_modules", ".terraform", "__pycache__", ".venv", "venv"}]
            nomes += [os.path.relpath(os.path.join(base, f), ROOT) for f in files]
    return [n for n in nomes if not n.startswith((".squad/", ".claude/")) and
            (n.endswith(EXT_VARRER) or os.path.basename(n).startswith(".env"))]


def varredura(run):
    """Padrões conhecidos no repositório inteiro, 1x por run (a segurança confirma; o plano dá dono a cada um)."""
    _, cfg = projeto()
    dags = pasta(cfg, "pasta_dags", "dags/")
    achados = []

    def add(sev, cat, arq, n, trecho):
        achados.append({"sev": sev, "cat": cat, "onde": f"{arq}:{n}", "trecho": sem_segredos(trecho.strip())[:110]})

    for rel in arquivos_do_repo():
        caminho = os.path.join(ROOT, rel)
        try:
            if os.path.getsize(caminho) > 512 * 1024:
                continue
            linhas = ler(caminho).splitlines()
        except OSError:
            continue
        eh_dag = rel.startswith(dags) or any("from airflow" in l or "DAG(" in l for l in linhas[:60])
        eh_config = rel.endswith(EXT_CONFIG) or os.path.basename(rel).startswith(".env")
        for n, linha in enumerate(linhas, 1):
            if rel.endswith(".py"):
                for m in FSTRING.finditer(linha):
                    corpo = m.group(2)
                    if "{" in corpo and SQL_KW.search(corpo):
                        if SQL_VALOR.search(corpo):
                            add("ALTA", "sql-injecao", rel, n, linha)
                        elif re.search(r"(?i)\bWHERE\b", corpo):
                            add("MEDIA", "sql-montado", rel, n, linha)
                        break
                else:
                    if SQL_FORMAT.search(linha):
                        add("ALTA", "sql-injecao", rel, n, linha)
                if eh_dag and DAG_AGORA.search(linha):
                    add("ALTA", "dag-nao-deterministica", rel, n, linha)
            if rel.endswith((".tf", ".hcl", ".tfvars")):
                if IAC_PUBLICO.search(linha):
                    add("ALTA", "exposicao-publica", rel, n, linha)
                if IAC_AMPLO.search(linha):
                    add("ALTA", "iam-privilegio", rel, n, linha)
            if squad_segredos:
                tokens = any(rx.search(linha) for rx in squad_segredos.TOKEN_RES)
                atrib = [m for m in squad_segredos.ATRIB_RE.finditer(linha)
                         if len(m.group(4)) >= 6 and not squad_segredos.placeholder(m.group(4))
                         and not VALOR_INDIRETO.search(m.group(4))]
                if tokens or atrib:
                    chave = atrib[0].group(1) if atrib else "token"
                    add("MEDIA" if eh_config and not tokens else "ALTA",
                        "segredo-em-config" if eh_config and not tokens else "segredo-hardcoded", rel, n, f"{chave} = ***")
    for i, a in enumerate(achados, 1):
        a["id"] = f"VAR-{i:02d}"
    cont = Counter(a["sev"] for a in achados)
    md = [f"## varredura do repositório (script) | run {run}",
          "Padrões conhecidos no repositório INTEIRO, não só no diff. Cada achado vira item do plano com dono, "
          "ou backlog com dono, ou é dispensado pela segurança com motivo.", "",
          "| ID | Sev | Categoria | Onde | Trecho |", "|---|---|---|---|---|"]
    md += [f"| {a['id']} | {a['sev']} | {a['cat']} | {a['onde']} | `{a['trecho'].replace('|', '/').replace('`', '')}` |" for a in achados]
    if not achados:
        md.append("| — | — | — | — | nenhum padrão encontrado |")
    md += ["", "<!-- squad:resumo", "status: CONCLUIDO",
           f"achados: C=0 A={cont['ALTA']} M={cont['MEDIA']} B=0",
           f"categorias: {', '.join(sorted({a['cat'] for a in achados}))}", "cmds: ok=1 falha=0 nv=0", "-->", ""]
    path = os.path.join(run_dir(run), "01-varredura-iter1.md")
    os.makedirs(run_dir(run), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))
    print(f"VARREDURA {len(achados)} achado(s) (ALTA {cont['ALTA']}, MÉDIA {cont['MEDIA']}) -> {os.path.relpath(path, ROOT)}"
          + (" | cada um vira item ou backlog com dono no plano" if achados else ""))
    return achados


def cmd_varredura(a):
    varredura(a.run)


# ------------------------------------------------------ contrato / plano ----
def contrato(run):
    """Bloco <!-- squad:contrato ... --> do 02-plano.md: uma linha por objeto entregue."""
    m = re.search(r"<!--\s*squad:contrato(.*?)-->", ler(os.path.join(run_dir(run), "02-plano.md")), re.S)
    itens = []
    for linha in (m.group(1).splitlines() if m else []):
        campos = {}
        for parte in linha.split("|"):
            if ":" in parte:
                k, v = parte.split(":", 1)
                campos[k.strip().lower()] = v.strip()
        if campos.get("objeto"):
            campos["colunas"] = [c.strip().lower() for c in re.split(r"[,;]", campos.get("colunas", "")) if c.strip()]
            campos["dono"] = campos.get("dono", "").split(":")[-1].strip()
            itens.append(campos)
    return itens


def nome_curto(obj):
    return re.sub(r"\s*\(.*$", "", obj).strip().split(".")[-1].strip("`\"' ").lower()


def eh_tabela(item):
    return bool(item.get("colunas")) and item.get("dono") in ("eng-dados", "") and \
        not re.search(r"\((dataset|bucket|dag|recurso)\)", item["objeto"], re.I)


def validar_plano(run, modo):
    texto = ler(os.path.join(run_dir(run), "02-plano.md"))
    faltas = []
    if not texto:
        return ["02-plano.md não existe"]
    if modo in ("M", "G"):
        if not contrato(run):
            faltas.append("falta o bloco <!-- squad:contrato --> (uma linha 'objeto: … | dono: … | consumo: … | colunas: …' por objeto)")
        m = re.search(r"#+\s*Modos de falha(.*?)(\n#+\s|\Z)", texto, re.S | re.I)
        linhas = [l for l in (m.group(1).splitlines() if m else []) if l.strip().startswith("|") and not re.match(r"^\|\s*[-:|\s]+\|?\s*$", l)]
        if len(linhas) - 1 < 3:  # menos o cabeçalho
            faltas.append("falta a tabela '## Modos de falha' com pelo menos 3 cenários (cenário | comportamento esperado | teste | dono)")
        globs = C.escopo(texto)
        if not globs:
            faltas.append("falta o bloco <!-- squad:escopo --> com os arquivos de cada dono (uma linha 'eng-dados: sql/vendas/**, tests/**')")
        elif C.largo(globs):
            faltas.append(f"escopo sem limite ({', '.join(C.largo(globs))}): cite as pastas ou arquivos que vão mudar")
    var = resumo(os.path.join(run_dir(run), "01-varredura-iter1.md")) is not None
    if var:
        ids = re.findall(r"\|\s*(VAR-\d+)\s*\|\s*ALTA", ler(os.path.join(run_dir(run), "01-varredura-iter1.md")))
        sem = [i for i in ids if i not in texto]
        if sem:
            faltas.append("achados ALTA da varredura sem item, backlog ou dispensa no plano: " + ", ".join(sem))
    return faltas


# -------------------------------------------------- conferência e entrega ----
def entregas(run, it):
    """Campo 'entrega:' do resumo de cada engenheiro: 'obj(col, col); obj2'."""
    out = {}
    for prefixo, dono in (("03-dados", "eng-dados"), ("03-infra", "eng-infra"), ("03-orquestracao", "eng-orquestracao")):
        r = resumo(os.path.join(run_dir(run), f"{prefixo}-iter{it}.md"))
        if r is None:
            continue
        objs = {}
        for item in re.split(r";", r.get("entrega", "")):
            item = item.strip()
            if not item:
                continue
            m = re.match(r"([^()]+)(?:\((.*)\))?", item)
            cols = [c.strip().lower() for c in (m.group(2) or "").split(",") if c.strip()]
            objs[nome_curto(m.group(1))] = cols
        out[dono] = objs
    return out


def escrever_relatorio(run, nome, titulo, linhas_md, achados, cats, cmds):
    cont = Counter(a for a in achados)
    md = [f"## {titulo} (script) | run {run}", ""] + linhas_md + ["", "<!-- squad:resumo",
          f"status: {'CONCLUIDO' if not cmds.get('nv') else 'CONCLUIDO_COM_LACUNAS'}",
          f"achados: C=0 A={cont['ALTA']} M={cont['MEDIA']} B=0", f"categorias: {', '.join(sorted(set(cats)))}",
          f"cmds: ok={cmds.get('ok', 0)} falha={cmds.get('falha', 0)} nv={cmds.get('nv', 0)}", "-->", ""]
    path = os.path.join(run_dir(run), nome)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(sem_segredos("\n".join(md)))
    return os.path.relpath(path, ROOT)


def conferir(run, it):
    itens, ent = contrato(run), entregas(run, it)
    probs = []  # (sev, texto, donos)
    if not itens:
        return [], "sem contrato no plano"
    nomes_contrato = {nome_curto(i["objeto"]) for i in itens}
    for i in itens:
        dono, nome = i["dono"], nome_curto(i["objeto"])
        if dono not in ent:
            continue  # o dono não rodou nesta iteração
        if nome not in ent[dono]:
            probs.append(("ALTA", f"{nome}: está no contrato com dono {dono}, mas não aparece na entrega dele", [dono]))
            continue
        cols_e = ent[dono][nome]
        if i["colunas"] and cols_e and set(cols_e) != set(i["colunas"]):
            falta, sobra = sorted(set(i["colunas"]) - set(cols_e)), sorted(set(cols_e) - set(i["colunas"]))
            externo = "extern" in (i.get("consumo") or "").lower()
            if falta:
                probs.append(("ALTA", f"{nome}: faltam colunas do contrato: {falta}", [dono]))
            if sobra:  # coluna a mais num objeto externo pode vazar dado
                probs.append(("ALTA" if externo else "MEDIA", f"{nome}: colunas fora do contrato: {sobra}"
                              + (" (consumo externo: o que sai para terceiro precisa estar no contrato)" if externo else ""), [dono]))
    for dono, objs in ent.items():
        for nome, cols in objs.items():
            if nome in nomes_contrato:
                continue
            outros = [d for d, o in ent.items() if d != dono and nome in o]
            probs.append(("ALTA" if outros or dono != "eng-dados" else "MEDIA",
                          f"{nome}: entregue/referenciado por {dono}" + (f" e {', '.join(outros)}" if outros else "") + " mas fora do contrato",
                          [dono] + outros))
    # o que a infra ou a orquestração referenciam precisa existir na entrega de dados
    dados = ent.get("eng-dados", {})
    for dono in ("eng-infra", "eng-orquestracao"):
        for nome, cols in ent.get(dono, {}).items():
            item = next((i for i in itens if nome_curto(i["objeto"]) == nome), None)
            if item and eh_tabela(item) and "eng-dados" in ent and nome not in dados:
                probs.append(("ALTA", f"{nome}: {dono} referencia, mas o eng-dados não entregou", ["eng-dados", dono]))
            if cols and nome in dados and dados[nome] and set(cols) != set(dados[nome]):
                probs.append(("ALTA", f"{nome}: {dono} espera colunas {cols}, eng-dados entregou {dados[nome]}", ["eng-dados", dono]))
    return probs, ""


def checar_entrega(run, it):
    gates, _ = projeto()
    build, query = gates.get("data.build"), gates.get("data.query")
    itens = [i for i in contrato(run) if eh_tabela(i)]
    probs, nv, linhas, cmds = [], [], [], {"ok": 0, "falha": 0, "nv": 0}
    if not itens:
        return probs, ["nenhuma tabela/view com colunas no contrato"], linhas, cmds
    if not (build and query):
        nv.append("faltam os gates data.build e/ou data.query (executa SQL da entrada padrão e imprime o resultado)")
        cmds["nv"] = 1
        return probs, nv, linhas, cmds
    for c in (build, query):
        if not comando_seguro(c):
            sys.exit(f"RECUSADO: o gate '{c}' cita marcador de produção.")
    rc, out = sh(build)
    linhas.append(f"| data.build | {rc} | {(out.strip().splitlines() or [''])[-1][:90]} |")
    if rc != 0:
        cmds["falha"] += 1
        probs.append(("ALTA", "entrega-fora-do-build", "o gate data.build falha: a entrega não se reproduz com o comando declarado", ["eng-dados"]))
        return probs, nv, linhas, cmds
    cmds["ok"] += 1
    set_estado(run, build_ok=impressao())
    for i in itens:
        nome = re.sub(r"\s*\(.*$", "", i["objeto"]).strip()
        cols = ", ".join(i["colunas"])
        rc, out = sh(query, stdin=f"SELECT {cols} FROM {nome} LIMIT 0;")
        if rc != 0:
            cmds["falha"] += 1
            ultima = (out.strip().splitlines() or [""])[-1][:120]
            cat = "contrato-divergente" if re.search(r"(?i)column|coluna", ultima) else "entrega-fora-do-build"
            probs.append(("ALTA", cat, f"{nome}: depois do data.build, `SELECT {cols}` falha: {ultima}", [i["dono"] or "eng-dados"]))
            linhas.append(f"| {nome} | erro | {ultima} |")
            continue
        rc, out = sh(query, stdin=f"SELECT COUNT(*) FROM {nome};")
        n = int((re.search(r"-?\d+", out) or [0])[0]) if rc == 0 else -1
        cmds["ok" if rc == 0 else "falha"] += 1
        linhas.append(f"| {nome} | {rc} | {n} linha(s) |")
        vazio_ok = (i.get("vazio_ok") or "").strip()
        if n == 0 and not (vazio_ok and not vazio_ok.lower().startswith(("nao", "não", "no"))):
            probs.append(("ALTA", "entrega-vazia", f"{nome} ({i.get('consumo') or 'consumo'}) está vazia no lote de dev depois do data.build. "
                          "Corrija, ou registre no contrato 'vazio_ok: <motivo>'.", [i["dono"] or "eng-dados"]))
    return probs, nv, linhas, cmds


def cmd_pos_build(a):
    gates, cfg = projeto()
    est = L.read_estado(a.run) or {}
    set_estado(a.run, passo=3, iter=a.iter)
    if cfg.get("git_checkpoints", "sim").lower().startswith("s"):
        _, gmsg = G.checkpoint(a.run, a.iter, "build")
        print(f"GIT: {gmsg}")
    probs_c, motivo = conferir(a.run, a.iter)
    md_c = ["| Sev | Divergência | Donos |", "|---|---|---|"] + [f"| {s} | {t} | {', '.join(d)} |" for s, t, d in probs_c]
    if motivo:
        md_c.append(f"NÃO VERIFICADO: {motivo}")
    path_c = escrever_relatorio(a.run, f"04-conferencia-iter{a.iter}.md", "conferência de contrato eng-dados × eng-infra × eng-orquestracao",
                                md_c, [s for s, _, _ in probs_c], ["contrato-divergente"] if probs_c else [],
                                {"ok": 1, "nv": 1 if motivo else 0})
    print(f"CONFERENCIA {'CONFERE' if not probs_c and not motivo else ('DIVERGE ' + str(len(probs_c))) if probs_c else 'NAO_VERIFICADA (' + motivo + ')'} -> {path_c}")
    for sev, texto, donos in probs_c:
        print(f"  DIVERGE [{sev}] {texto} (donos: {', '.join(donos)})")
    probs_e, nv_e, linhas_e, cmds_e = checar_entrega(a.run, a.iter)
    md_e = ["| Objeto | exit | Resultado |", "|---|---|---|"] + linhas_e + \
        [f"| {s} | {c} | {t} |" for s, c, t, _ in probs_e] + [f"NÃO VERIFICADO: {x}" for x in nv_e]
    path_e = escrever_relatorio(a.run, f"04-entrega-iter{a.iter}.md", "entrega reproduzível e não vazia", md_e,
                                [s for s, _, _, _ in probs_e], [c for _, c, _, _ in probs_e], cmds_e)
    print(f"ENTREGA {'OK' if not probs_e and not nv_e else ('PROBLEMA ' + str(len(probs_e))) if probs_e else 'NAO_VERIFICADA'} -> {path_e}")
    for sev, cat, texto, donos in probs_e:
        print(f"  {cat} [{sev}] {texto} (dono: {', '.join(donos)})")
    chave = f"pre_auditoria_iter{a.iter}"
    altos = [x for x in probs_c if x[0] == "ALTA"] + [x for x in probs_e if x[0] == "ALTA"]
    if altos and not est.get(chave):
        set_estado(a.run, **{chave: 1})
        donos = sorted({d for _, _, ds in probs_c for d in ds} | {d for _, _, _, ds in probs_e for d in ds})
        print(f"PROXIMO: CORRIGIR_ANTES_DAS_AUDITORIAS ({', '.join(donos)}): chame só esses donos com as linhas acima "
              f"(agente novo, dificuldade baixa) e rode pos-build de novo. Só 1 vez por iteração.")
        return
    cmd_delta(a)
    print("PROXIMO: AUDITAR (chame as linhas CHAMAR na mesma mensagem; depois o SCRIPT)")


def mutacoes_padrao(run):
    """Mutações geradas do contrato quando não há tests/adversarial/mutacoes.json."""
    muts = []
    for i in contrato(run):
        if not eh_tabela(i):
            continue
        t = re.sub(r"\s*\(.*$", "", i["objeto"]).strip()
        k = i["colunas"][0]
        dinheiro = [c for c in i["colunas"] if re.search(r"valor|cent|amount|preco|taxa|comiss|total", c)
                    and not re.match(r"(data|dt|dia|ts|hora)(_|$)", c)]
        muts.append({"nome": f"{nome_curto(t)}:duplica_linha", "sql": f"INSERT INTO {t} SELECT * FROM {t} LIMIT 1;"})
        muts.append({"nome": f"{nome_curto(t)}:remove_linha", "sql": f"DELETE FROM {t} WHERE {k} = (SELECT MIN({k}) FROM {t});"})
        for c in dinheiro[:1]:
            muts.append({"nome": f"{nome_curto(t)}:{c}+1", "sql": f"UPDATE {t} SET {c} = {c} + 1 WHERE {k} = (SELECT MIN({k}) FROM {t});"})
    return muts


riscos = C.riscos


def risco_trava():
    """No kit de benchmark (SQUAD_APROVAR_PLANO=nao) não há humano para responder: os riscos só ficam listados como sem aceite."""
    return (os.environ.get("SQUAD_APROVAR_PLANO") or "").lower().replace("ã", "a") != "nao"


def cmd_decidir_risco(a):
    est = L.read_estado(a.run) or {}
    rev = resumo(os.path.join(run_dir(a.run), f"05-revisao-iter{est.get('iter') or 1}.md")) or {}
    rs = {r["id"]: r for r in riscos(rev.get("riscos"))}
    faltam = [i for i in a.id if i not in rs]
    if faltam:
        sys.exit(f"risco não está na última revisão: {', '.join(faltam)}. Existem: {', '.join(rs) or 'nenhum'}")
    decididos = dict(est.get("riscos_decididos") or {})
    for i in a.id:
        dono = a.dono or rs[i]["dono"]
        if a.decisao == "recusado" and dono not in L_AGENTES:
            sys.exit(f"{i}: '{dono}' não é agente do squad. Diga quem corrige: --dono eng-dados")
        decididos[i] = {"decisao": a.decisao, "motivo": a.motivo, "texto": rs[i]["texto"], "corrige": dono, "ts": L.now()}
    set_estado(a.run, riscos_decididos=decididos)
    print(f"RISCO {a.decisao.upper()} pelo humano: {', '.join(a.id)}. PROXIMO: rode fim-iteracao de novo")


# ----------------------------------------------------------- adversarial ----
def cmd_adversarial(a):
    gates, cfg = projeto()
    build, test_all = gates.get("data.build"), gates.get("data.test")
    test_adv, exec_sql = gates.get("data.test.adv"), gates.get("adv.exec_sql")
    pasta_adv = pasta(cfg, "pasta_testes_adversariais", "tests/adversarial/")
    mutacoes = ler_json(os.path.join(ROOT, pasta_adv, "mutacoes.json"), [])
    origem_mut = "mutacoes.json"
    if not mutacoes:
        mutacoes, origem_mut = mutacoes_padrao(a.run), "padrão do contrato"
    for c in filter(None, (build, test_all, test_adv, exec_sql)):
        if not comando_seguro(c):
            sys.exit(f"RECUSADO: o gate '{c}' cita marcador de produção. Testes adversariais só rodam em dev.")
    linhas, nv, falhas_adv, nao_detectadas = [], [], 0, []
    cmds_ok = cmds_falha = 0
    if not (build and test_all):
        nv.append("faltam os gates data.build e/ou data.test em .squad/project.md")
    else:
        rc, out = sh(build)
        linhas.append(("data.build", build, rc, out.strip().splitlines()[-1:] or [""]))
        cmds_ok, cmds_falha = (cmds_ok + 1, cmds_falha) if rc == 0 else (cmds_ok, cmds_falha + 1)
        alvo = test_adv or test_all
        rc, out = sh(alvo)
        linhas.append(("data.test.adv" if test_adv else "data.test", alvo, rc, out.strip().splitlines()[-1:] or [""]))
        if rc != 0:
            falhas_adv = max(1, len(re.findall(r"^(FALHA|FAIL|ERRO|ERROR)\b", out, re.M)))
            cmds_falha += 1
        else:
            cmds_ok += 1
        if mutacoes and not exec_sql:
            nv.append("há mutações em mutacoes.json, mas falta o gate adv.exec_sql (comando que recebe SQL pela entrada padrão)")
        for mut in (mutacoes if exec_sql else []):
            nome, sql_mut = mut.get("nome", "?"), mut.get("sql", "")
            rc_m, out_m = sh(exec_sql, stdin=sql_mut)
            if rc_m != 0:
                ultima = (out_m.strip().splitlines() or [""])[-1]
                if re.search(r"(?i)constraint|unique|check|not null|foreign key|primary key", out_m):
                    linhas.append((f"mutacao:{nome}", "aplicar", rc_m, ["DETECTADA (barrada por constraint)"]))
                elif re.search(r"(?i)\bview\b", out_m):
                    linhas.append((f"mutacao:{nome}", "aplicar", rc_m, ["não se aplica (é view)"]))
                else:
                    linhas.append((f"mutacao:{nome}", "aplicar", rc_m, ["mutação não aplicou: " + ultima[-120:]]))
                    nv.append(f"mutação {nome} não aplicou")
            else:
                rc_t, _ = sh(test_all)
                detectada = rc_t != 0
                linhas.append((f"mutacao:{nome}", "suíte completa", rc_t, ["DETECTADA" if detectada else "NÃO DETECTADA"]))
                if not detectada:
                    nao_detectadas.append(nome)
            rc, _ = sh(build)  # restaura o dev
            set_estado(a.run, build_ok=impressao() if rc == 0 else "")
    status = "CONCLUIDO" if not nv else "CONCLUIDO_COM_LACUNAS"
    cats = (["regra-violada"] if falhas_adv else []) + (["teste-fraco"] if nao_detectadas else [])
    md = [f"## adversarial (script) | run {a.run} | iter {a.iter}", f"STATUS: {status}", "",
          "| gate | comando | exit | resultado |", "|---|---|---|---|"]
    cel = lambda t: str(t).replace("|", "/").replace("`", "'")  # noqa: E731
    md += [f"| {g} | `{cel(c[:70])}` | {rc} | {cel((r[0] if r else '')[:100])} |" for g, c, rc, r in linhas]
    if falhas_adv:
        md += ["", f"ADV-script-1 | ALTA | regra-violada | {falhas_adv} teste(s) adversarial(is) falhando: o código não cumpre algum CA (dono: eng-dados, ou o testador se o teste estiver errado)."]
    if nao_detectadas:
        md += ["", f"ADV-script-2 | MÉDIA | teste-fraco | mutações não detectadas pela suíte: {', '.join(nao_detectadas)} (dono: eng-dados)."]
    if nv:
        md += ["", "NÃO VERIFICADO:"] + [f"- {x}" for x in nv]
    md += ["", "<!-- squad:resumo", f"status: {status}",
           f"achados: C=0 A={1 if falhas_adv else 0} M={1 if nao_detectadas else 0} B=0",
           f"categorias: {', '.join(cats)}", f"cmds: ok={cmds_ok} falha={cmds_falha} nv={len(nv)}",
           f"mutacoes: total={len(mutacoes)} nao_detectadas={len(nao_detectadas)} origem={origem_mut}", "-->", ""]
    path = os.path.join(run_dir(a.run), f"04-adversarial-iter{a.iter}.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(sem_segredos("\n".join(md)))
    print(f"ADVERSARIAL {status} | testes adversariais falhando: {falhas_adv} | mutações: {len(mutacoes)}, "
          f"não detectadas: {len(nao_detectadas)} | relatório: {os.path.relpath(path, ROOT)}")


# ------------------------------------------------------ conferência final ----
def livres():
    """Pastas que não contam como mudança de código: registros do squad, docs e testes adversariais."""
    _, cfg = projeto()
    return (".squad/", pasta(cfg, "pasta_docs", "docs/squad/"), pasta(cfg, "pasta_testes_adversariais", "tests/adversarial/"))


def impressao():
    return C.impressao(ROOT, livres()[:2]) or ""


def fora_do_plano(run):
    """Arquivos mudados que o plano não previa e o humano ainda não aceitou, ou (None, motivo)."""
    est = L.read_estado(run) or {}
    globs, base = est.get("escopo") or C.escopo(ler(os.path.join(run_dir(run), "02-plano.md"))), (est.get("git") or {}).get("base")
    if globs is None:
        return None, "o plano não tem o bloco squad:escopo"
    lista_arq = C.mudados(ROOT, base) if base else None
    if lista_arq is None:
        return None, "sem git, não dá para saber o que mudou"
    ok = est.get("escopo_aceito") or {}
    return [f for f in lista_arq if not f.startswith(livres()) and f not in ok and not any(C.casa(f, g) for g in globs)], None


def conferencia(run, it):
    """Roda a conferência, grava 05-conferencia-iterN.md e devolve {'falhas': [{id, dono, texto}], 'nv': [...]}."""
    gates, cfg = projeto()
    est = L.read_estado(run) or {}
    modo = est.get("modo") or "G"
    falhas, nv, linhas = [], [], []
    antes = impressao()

    def falha(dono, texto):
        falhas.append({"id": f"CF-{it}{len(falhas) + 1:02d}", "dono": dono, "texto": texto})

    build_falhou = False
    for nome, cmd, dono in C.obrigatorios(ler(sq("project.md")), gates, cfg, modo):
        if not comando_seguro(cmd):
            falha(dono, f"gate {nome} cita marcador de produção e não foi executado")
            linhas.append(f"| {nome} | recusado | cita produção |")
            continue
        if nome == "data.test.adv" and not C.tem_arquivo(os.path.join(ROOT, pasta(cfg, "pasta_testes_adversariais", "tests/adversarial/"))):
            linhas.append(f"| {nome} | não se aplica | sem testes adversariais neste run |")
            continue
        falta = C.ferramenta_ausente(ROOT, cmd)
        if falta:
            nv.append(f"gate {nome}: `{falta}` não está instalado")
            linhas.append(f"| {nome} | não verificado | falta {falta} |")
            continue
        if nome == "data.build" and antes and est.get("build_ok") == antes:
            linhas.append(f"| {nome} | passou | já executado neste mesmo código |")
            continue
        if build_falhou and nome.startswith("data."):
            nv.append(f"gate {nome}: não rodou porque o data.build falhou")
            linhas.append(f"| {nome} | não verificado | o build falhou antes |")
            continue
        rc, out = sh(cmd)
        fim = " ".join(l.strip() for l in sem_segredos(out).splitlines()[-4:] if l.strip())[-300:].replace("|", "/")
        linhas.append(f"| {nome} | {'passou' if rc == 0 else 'FALHOU'} | exit {rc} {'' if rc == 0 else fim[:160]} |")
        if rc != 0:
            build_falhou = build_falhou or nome == "data.build"
            falha(dono, f"gate {nome} falhou (exit {rc}): {fim}")
        if nome == "data.build":
            set_estado(run, build_ok=impressao() if rc == 0 else "")

    texto_ca = ler(os.path.join(run_dir(run), "01-brief.md")) + "\n" + ler(os.path.join(run_dir(run), "02-plano.md"))
    ids = C.cas(texto_ca)
    base = (est.get("git") or {}).get("base")
    adv = pasta(cfg, "pasta_testes_adversariais", "tests/adversarial/")
    candidatos = [f for f in (C.mudados(ROOT, base) if base else None) or [] if not f.startswith(".squad/")] \
        + [os.path.relpath(os.path.join(d, f), ROOT) for d, _, fs in os.walk(os.path.join(ROOT, adv)) for f in fs]
    testes = {f: ler(os.path.join(ROOT, f)) for f in candidatos if re.search(r"test|assert", f, re.I) and os.path.isfile(os.path.join(ROOT, f))}
    relatos = [ler(os.path.join(run_dir(run), f)) for f in sorted(os.listdir(run_dir(run))) if re.match(r"03-.*\.md$", f)]
    faltam = C.sem_prova(ids, relatos, testes, ROOT, gates)
    for n, motivo in faltam.items():
        dono = next((e for l in texto_ca.splitlines() if n in C.cas_da_linha(l) for e in C.ENGENHEIROS if e in l), "eng-dados")
        falha(dono, f"CA-{n}: {motivo}")
    if not ids:
        nv.append("nenhum critério de aceite (CA-n) no brief nem no plano")
    fora, motivo = fora_do_plano(run)
    if motivo:
        nv.append(motivo)
    md = ["| Gate | Resultado | Detalhe |", "|---|---|---|"] + linhas + ["", f"Critérios de aceite com verificação: {len(ids) - len(faltam)} de {len(ids)}",
          f"Arquivos fora do plano: {', '.join(fora) if fora else 'nenhum' if fora is not None else 'não verificado'}"]
    if falhas:
        md += ["", "## Falhas"] + [f"- {f['id']} | ALTA | {f['dono']} | {f['texto']}" for f in falhas]
    if nv:
        md += ["", "NÃO VERIFICADO:"] + [f"- {x}" for x in nv]
    caminho = escrever_relatorio(run, f"05-conferencia-iter{it}.md", "conferência final", md, ["ALTA"] * len(falhas),
                                 ["gate-falhando"] if falhas else [], {"ok": sum("| passou |" in l for l in linhas), "falha": len(falhas), "nv": len(nv)})
    c = {"iter": it, "impressao": impressao(), "falhas": falhas, "nv": nv, "gates": linhas, "ca": [len(ids) - len(faltam), len(ids)], "relatorio": caminho}
    set_estado(run, conferencia=c)
    return c


def conferencia_atual(run, it):
    """A última conferência, se o código não mudou desde então; senão roda de novo."""
    c = (L.read_estado(run) or {}).get("conferencia")
    if c and c.get("iter") == it and c.get("impressao") and c["impressao"] == impressao():
        return c
    print("CONFERENCIA: " + ("o código mudou depois da última; rodando de novo" if c else "rodando os gates obrigatórios"), flush=True)
    return conferencia(run, it)


def lembrar(texto, recuo="    "):
    for e in M.buscar(ROOT, texto, limite=2):
        print(f"{recuo}JA_ACONTECEU {M.frase(e)}")


def cmd_conferencia(a):
    c = conferencia(a.run, a.iter)
    fora, _ = fora_do_plano(a.run)
    print(f"CONFERENCIA {'REPROVADA' if c['falhas'] else 'OK'} | critérios com verificação: {c['ca'][0]} de {c['ca'][1]} | relatório: {c['relatorio']}")
    for f in c["falhas"]:
        print(f"  FALHA {f['id']} ({f['dono']}): {f['texto']}")
        lembrar(f["texto"])
    for x in c["nv"]:
        print(f"  NÃO VERIFICADO {x}")
    for f in fora or []:
        print(f"  FORA_DO_PLANO {f}")
    chave = f"pre_revisao_iter{a.iter}"
    if c["falhas"] and not (L.read_estado(a.run) or {}).get(chave):
        set_estado(a.run, **{chave: 1})
        print(f"PROXIMO: CORRIGIR_ANTES_DA_REVISAO ({', '.join(sorted({f['dono'] for f in c['falhas']}))}): chame só esses donos com as linhas "
              "FALHA (agente novo) e rode conferencia de novo. Só 1 vez por iteração.")
    elif fora:
        print("PROXIMO: PERGUNTAR_ESCOPO: mostre os arquivos e o motivo ao humano. Aceitou: aceitar-escopo. Não aceitou: o dono desfaz.")
    else:
        print("PROXIMO: REVISAR (Passo 5)" + (": a conferência continua reprovando; o revisor abre ticket ALTA" if c["falhas"] else ""))


def cmd_aceitar_escopo(a):
    est = L.read_estado(a.run) or {}
    aceitos = dict(est.get("escopo_aceito") or {}, **{f.replace("\\", "/"): a.motivo for f in a.arquivo})
    set_estado(a.run, escopo_aceito=aceitos)
    fora, _ = fora_do_plano(a.run)
    print("ESCOPO: " + (f"ainda fora do plano: {', '.join(fora)}" if fora else "nada mais fora do plano. PROXIMO: REVISAR (Passo 5)"))


# ------------------------------------------------------- memória de erros ----
def recolher_erros(run, it):
    """Grava na memória os blocos squad:erro dos relatórios da iteração."""
    for f in sorted(os.listdir(run_dir(run))):
        if not re.match(rf"0[345]-.*-iter{it}\.md$", f):
            continue
        for bloco in M.blocos(ler(os.path.join(run_dir(run), f))):
            e, r = M.registrar(ROOT, bloco, run, L.now(), sem_segredos)
            if e is None:
                print(f"AVISO: {f} tem um bloco squad:erro incompleto ({r})")
            elif r == "novo":
                print(f"MEMORIA: {e['id']} gravado: {e['sintoma'][:100]}")
            elif r == "voltou" and not e.get("trava"):
                print(f"MEMORIA: {e['id']} voltou e não tem trava. Ponha no backlog um teste ou gate que pegue este erro: {e['sintoma'][:100]}")


def cmd_erro(a):
    if a.acao == "buscar":
        achados = M.buscar(ROOT, a.texto or sys.stdin.read())
        print("\n".join(M.frase(e) for e in achados) or "Nada parecido na memória de erros deste projeto.")
    elif a.acao == "listar":
        print("\n".join(M.frase(e) for e in M.ler(ROOT)) or "A memória de erros está vazia.")
    else:
        e, r = M.registrar(ROOT, vars(a), a.run or "manual", L.now(), sem_segredos)
        if e is None:
            sys.exit(f"não gravei: {r}")
        print(f"{e['id']} {r}")


# ---------------------------------------------------------- fim-iteracao ----
def registrar_relatorios(run, it):
    vistos = []
    for path in sorted(glob.glob(os.path.join(run_dir(run), f"0[1345]-*-iter{it}.md"))):
        base = re.sub(r"-iter\d+\.md$", "", os.path.basename(path))
        if base not in REPORT_MAP:
            continue
        stage, agent = REPORT_MAP[base]
        r = resumo(path)
        if r is None:
            vistos.append((base, "SEM_RESUMO"))
            continue
        cmds = r.get("cmds", "")
        num = lambda k: int((re.search(k + r"\s*=\s*(\d+)", cmds) or [0, 0])[1])  # noqa: E731
        rubrica = {}
        for item in lista(r.get("rubrica")):
            if "=" in item:
                k, v = item.split("=", 1)
                if v.strip().isdigit():
                    rubrica[k.strip()] = int(v.strip())
        status = r.get("veredito") or r.get("status") or "?"
        ledger_add(run, it, stage, agent, status.replace("Ç", "C").replace("ç", "c"),
                   achados=contagens(r.get("abertos") if stage == "revisao" else r.get("achados")),
                   categorias=lista(r.get("categorias")), processo=[p for p in lista(r.get("processo")) if "/" in p],
                   rubrica=rubrica, cmds_ok=num("ok"), cmds_falha=num("falha"), nao_verificado=num("nv"),
                   contestados=int(re.sub(r"\D", "", r.get("contestados", "0")) or 0))
        vistos.append((base, status))
    return vistos


def orcamento(run):
    budget, alert = F.read_budget()
    s = F.summarize(run)
    gasto = s["total"]
    if budget is None:
        return "SEM_ORCAMENTO", f"gasto {gasto:.2f} {s['moeda']} (sem orcamento_run_usd)"
    estado = "ESTOURO" if gasto >= budget else "ALERTA" if gasto >= budget * alert else "OK"
    return estado, f"gasto {gasto:.2f} de {budget:.2f} {s['moeda']} ({gasto / budget:.0%})" + F.ressalva(s)


def cmd_fim_iteracao(a):
    _, cfg = projeto()
    max_it = cfg_int(cfg, "max_iteracoes", 2)
    vistos = registrar_relatorios(a.run, a.iter)
    rev_path = os.path.join(run_dir(a.run), f"05-revisao-iter{a.iter}.md")
    rev = resumo(rev_path)
    if rev is None:
        m = re.search(r"VEREDITO:\s*\**\s*(APROVADO|MUDAN[ÇC]AS_SOLICITADAS|BLOQUEADO)", ler(rev_path), re.I)
        if not m:
            print(f"SEM_REVISAO: {os.path.relpath(rev_path, ROOT)} não tem veredito. Peça ao revisor para salvar o relatório com o bloco squad:resumo.")
            sys.exit(2)
        rev = {"veredito": m.group(1)}
    veredito = rev.get("veredito", "").upper().replace("Ç", "C")
    abertos = contagens(rev.get("abertos"))
    tks = tickets(rev.get("tickets"))
    altos = [t for t in tks if t["sev"] in ("alta", "critica")]
    backlog = [t for t in tks if t not in altos]
    orc_estado, orc_msg = orcamento(a.run)
    set_estado(a.run, passo=7, iter=a.iter)
    print(f"ITERACAO {a.iter}: {veredito} | em aberto C/A/M/B = "
          + "/".join(str(abertos[s]) for s in SEVS) + f" | rubrica: {rev.get('rubrica', '-')}")
    print(f"RELATORIOS: " + ", ".join(f"{b}={s}" for b, s in vistos))
    print(f"ORCAMENTO: {orc_estado} {orc_msg}")
    sem_resumo = [b for b, s in vistos if s == "SEM_RESUMO"]
    if sem_resumo:
        print("AVISO: relatórios sem bloco squad:resumo (métricas incompletas): " + ", ".join(sem_resumo))
    recolher_erros(a.run, a.iter)
    fora = []
    if veredito.startswith("APROVADO") or (not altos and not veredito.startswith("BLOQUEADO")):
        # o revisor opina; quem confirma que os gates passam no código entregue é o script
        c = conferencia_atual(a.run, a.iter)
        fora = fora_do_plano(a.run)[0] or []
        print(f"CONFERENCIA: {'REPROVADA' if c['falhas'] else 'OK'} ({c['relatorio']})")
        if c["falhas"]:
            veredito = "REPROVADO_NA_CONFERENCIA"
            altos = [{"id": f["id"], "dono": f["dono"], "sev": "alta", "origem": f["texto"]} for f in c["falhas"]]
    rs = riscos(rev.get("riscos"))
    sem_dono = [r["id"] for r in rs if r["incompleto"]]
    decididos = (L.read_estado(a.run) or {}).get("riscos_decididos")
    situacao = {r["id"]: C.situacao_risco(r, decididos) for r in rs}
    pendentes = [r for r in rs if situacao[r["id"]] == "pendente"] if risco_trava() else []
    if rs:
        print("RISCOS: " + ", ".join(f"{r['id']} {situacao[r['id']]} (dono {r['dono'] or '?'}, prazo {r['prazo'] or '?'})" for r in rs))
    recusados = [r for r in rs if situacao[r["id"]] == "recusado"]
    if recusados and not veredito.startswith("BLOQUEADO"):
        veredito = "RISCO_RECUSADO"
        altos = altos + [{"id": r["id"], "dono": decididos[r["id"]]["corrige"], "sev": "alta",
                          "origem": f"risco recusado pelo humano: {r['texto']} ({decididos[r['id']]['motivo']})"} for r in recusados]
    if veredito.startswith("BLOQUEADO"):
        print("PROXIMO: PERGUNTAR_HUMANO (decisões listadas em " + os.path.relpath(rev_path, ROOT) + ")")
    elif fora and not altos:
        print(f"PROXIMO: PERGUNTAR_ESCOPO: arquivo(s) fora do plano: {', '.join(fora)}. Aceitou: aceitar-escopo e fim-iteracao de novo. "
              "Não aceitou: o dono desfaz.")
    elif veredito.startswith("APROVADO") and sem_dono:
        print(f"PROXIMO: PERGUNTAR_HUMANO: risco aceito sem dono ou prazo ({', '.join(sem_dono)}); sem isso o run não fecha como aprovado")
    elif pendentes and not altos:
        print("PROXIMO: PERGUNTAR_RISCO: só o humano aceita estes riscos (regra de negócio, dinheiro, dado pessoal, terceiro ou produção):")
        for r in pendentes:
            print(f"  {r['id']}: {r['texto']} (dono {r['dono']}, prazo {r['prazo']})")
        print(f"  Registre a resposta: squad.py decidir-risco --run {a.run} --id <R-n> --decisao aceito|recusado --motivo \"<palavras dele>\"")
    elif veredito.startswith("APROVADO"):
        print("PROXIMO: ENCERRAR (Passo 7)")
    elif not altos:
        print("PROXIMO: ENCERRAR_COM_BACKLOG (revisor pediu mudanças sem ticket ALTA/CRÍTICA: só ALTA reabre iteração)")
    elif a.iter >= max_it:
        print(f"PROXIMO: ESCALAR_LIMITE (max_iteracoes={max_it}): apresente os tickets abertos e as opções ao usuário")
    elif orc_estado == "ESTOURO":
        print("PROXIMO: ESCALAR_ORCAMENTO: pergunte se segue com teto maior, encerra no estado atual ou cancela")
    else:
        print(f"PROXIMO: NOVA_ITERACAO {a.iter + 1}")
        por_dono = defaultdict(list)
        for t in altos:
            por_dono[t["dono"]].append(t)
        est = L.read_estado(a.run) or {}
        for dono, ts in por_dono.items():
            ja = [m for m in est.get("modelos", []) if m.get("agente") == dono and m.get("iter") == a.iter + 1]
            if ja:  # fim-iteracao rodado de novo (retomada): reaproveita a escolha
                print(f"  {dono} (modelo {ja[-1]['modelo']}): " + ", ".join(f"{t['id']} [{t['sev'].upper()}] {t['origem']}" for t in ts))
                lembrar(" ".join(t["origem"] for t in ts))
                continue
            anterior = ultimo_modelo(a.run, dono)
            # retrabalho de ALTA/CRÍTICA: sobe um nível sobre o modelo anterior; sem histórico, dificuldade alta
            modelo = escolher_modelo(dono, "media", anterior) if anterior else escolher_modelo(dono, "alta")
            est.setdefault("modelos", []).append({"ts": L.now(), "agente": dono, "dificuldade": "retrabalho",
                                                  "retrabalho": True, "modelo": modelo, "iter": a.iter + 1})
            print(f"  {dono} (modelo {modelo}): " + ", ".join(f"{t['id']} [{t['sev'].upper()}] {t['origem']}" for t in ts))
            lembrar(" ".join(t["origem"] for t in ts))
        L.write_estado(a.run, est)
    if backlog:
        print("BACKLOG (não reabre iteração): " + ", ".join(f"{t['id']} [{t['sev'].upper()}]" for t in backlog))


# ----------------------------------------------------------------- final ----
CHECK_PRODUTO = {
    "dinheiro-float": "Todo valor monetário é DECIMAL ou inteiro em centavos (grep por FLOAT/REAL/DOUBLE nas colunas de valor).",
    "fuso-horario": "Toda conversão de data declara o fuso de origem e o de destino, inclusive horário de verão histórico.",
    "deduplicacao": "Toda chave de negócio tem teste de unicidade e critério de deduplicação documentado.",
    "join-multiplica": "Todo join tem cardinalidade provada por teste (contagem antes e depois do join).",
    "sql-injecao": "Nenhum SQL é montado com f-string/concatenação de entrada externa.",
    "lgpd-dado-pessoal": "Nenhum dado pessoal em claro em fct_/dim_ nem nos artefatos .squad/ e docs/.",
    "segredo-hardcoded": "Nenhum segredo em arquivo versionado (gitleaks ou grep por senha/token).",
    "iam-privilegio": "Nenhum papel owner/editor/admin na IaC; ACL explícita em cada recurso novo.",
    "exposicao-publica": "Nenhum allUsers/allAuthenticatedUsers ou 0.0.0.0/0 na IaC.",
    "idempotencia": "Rodar o pipeline duas vezes produz o mesmo resultado (gate de idempotência).",
    "teste-fraco": "Cada CA tem um teste que falha quando o código volta ao estado com bug (mutação).",
    "teste-ausente": "Cada CA do brief aparece na tabela CA × teste do revisor.",
    "quebra-de-consumidor": "Mudança de schema consumido por outro time tem estratégia de compatibilidade no plano.",
    "entrega-vazia": "Objeto de consumo não pode ficar vazio no lote de dev (pos-build); view de publicação filtra a última execução concluída.",
    "entrega-fora-do-build": "O gate data.build reproduz toda a entrega num dev limpo.",
    "contrato-divergente": "Colunas e objetos entregues batem com o contrato do plano (pos-build).",
    "dag-nao-deterministica": "Nenhuma DAG usa now()/today()/days_ago(); data lógica passada ao pipeline.",
    "pagamento-duplicado": "Reexecução e execução interrompida não publicam em dobro (teste de modo de falha).",
}
CHECK_PROCESSO = {
    "desalinhamento/ticket-ignorado": "Todo ticket aparece em TICKETS do relatório seguinte como RESOLVIDO ou CONTESTADO.",
    "desalinhamento/relato-divergente": "O revisor reexecuta os gates obrigatórios e compara com o relatado.",
    "desalinhamento/delegacao-sem-contexto": "Toda decisão do brief/plano vira item com dono antes do build.",
    "especificacao/triagem-subestimada": "Na dúvida entre dois modos, escolha o maior.",
    "verificacao/gate-nao-executado": "Gate obrigatório sem execução vira NÃO VERIFICADO com motivo, nunca omitido.",
}


def promover_checklists():
    rows = L.effective_rows(L.read_raw())
    prod, proc = defaultdict(set), defaultdict(set)
    for r in rows:
        for c in r.get("categorias") or []:
            prod[c].add(r.get("run"))
        for c in r.get("processo") or []:
            proc[c].add(r.get("run"))
    novos = []
    for arquivo, contagem, mapa in (("checklist.md", prod, CHECK_PRODUTO), ("checklist-processo.md", proc, CHECK_PROCESSO)):
        path = sq("quality", arquivo)
        texto = ler(path)
        add = []
        for cat, ocorr in sorted(contagem.items()):
            if len(ocorr) >= 2 and f"(categoria: {cat})" not in texto:
                add.append(f"- [ ] {mapa.get(cat, 'Verifique a recorrência de ' + cat + '.')} (categoria: {cat}, {len(ocorr)} runs)")
        if add:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write("\n".join(add) + "\n")
            novos += add
    return novos


def escrever_final(run, est, veredito, rev, custo_txt):
    """99-final.md: o resumo que o humano lê para aprovar (painel, PR e kit de benchmark)."""
    sem_comentario = lambda t: re.sub(r"<!--.*?-->", "", t, flags=re.S).strip()  # noqa: E731
    tarefa = sem_comentario(ler(os.path.join(run_dir(run), "00-tarefa.md")))
    acoes = sem_comentario(ler(os.path.join(run_dir(run), "98-acoes-humanas.md")))
    md = ["# Resultado", "", f"**Veredito:** {veredito} | modo {est.get('modo')} | {est.get('iter') or 1} iteração(ões) | {custo_txt}",
          "", "## Tarefa", re.sub(r"^#+\s*", "", tarefa, flags=re.M) or "(sem 00-tarefa.md)", "", "## O que foi entregue"]
    itens = contrato(run)
    md += [f"- `{i['objeto']}`" + (f": {', '.join(i['colunas'])}" if i["colunas"] else "") for i in itens] or ["- veja o diff do branch"]
    c = est.get("conferencia")
    if c:
        fora, _ = fora_do_plano(run)
        md += ["", "## Conferência por script", "| Gate | Resultado | Detalhe |", "|---|---|---|"] + c["gates"]
        md += ["", f"- Critérios de aceite com verificação: {c['ca'][0]} de {c['ca'][1]}"]
        md += [f"- **FALHA** {f['texto']} (dono: {f['dono']})" for f in c["falhas"]] + [f"- Fora do plano, sem aceite: `{f}`" for f in fora or []]
        md += [f"- Fora do plano, aceito por você: `{f}` ({m})" for f, m in (est.get("escopo_aceito") or {}).items()] + [f"- Não verificado: {x}" for x in c["nv"]]
    rs, decididos = riscos(rev.get("riscos")), est.get("riscos_decididos") or {}
    titulos = (("pendente", "Riscos esperando a sua decisão (ninguém aceitou)"), ("recusado", "Riscos que você recusou e continuam abertos"),
               ("aceito", "Riscos aceitos por você"), ("tecnico", "Riscos técnicos assumidos pelo squad"))
    for sit, titulo in titulos:
        linhas = [f"- **{r['id']}** {r['texto']} (dono: {r['dono'] or '?'}, prazo: {r['prazo'] or '?'})"
                  + (f". Você disse: {decididos[r['id']]['motivo']}" if sit in ("aceito", "recusado") else "")
                  for r in rs if C.situacao_risco(r, decididos) == sit]
        md += ["", f"## {titulo}"] + linhas if linhas else []
    md += [] if rs else ["", "## Riscos", "- nenhum"]
    altos, resto = [], []
    for t in tickets(rev.get("tickets")):
        (altos if t["sev"] in ("alta", "critica") else resto).append(f"- **{t['id']}** [{t['sev'].upper()}] {t['origem']} (dono: {t['dono']})")
    if altos:
        md += ["", "## Em aberto (ALTA ou CRÍTICA)"] + altos
    md += ["", "## Para depois (backlog)"] + (resto or ["- nada"])
    md += ["", "## O que falta você fazer", acoes or "- Nada registrado pelo squad.", ""]
    with open(os.path.join(run_dir(run), "99-final.md"), "w", encoding="utf-8") as fh:
        fh.write(sem_segredos("\n".join(md)))


def cmd_final(a):
    est = L.read_estado(a.run) or {}
    it = est.get("iter") or 1
    rev = resumo(os.path.join(run_dir(a.run), f"05-revisao-iter{it}.md")) or {}
    veredito = (a.veredito or rev.get("veredito") or "?").upper()
    rs = riscos(rev.get("riscos"))
    sem_dono = [r["id"] for r in rs if r["incompleto"]]
    if veredito.startswith("APROVADO") and sem_dono:
        veredito = "NAO_APROVADO_RISCO_SEM_DONO"
    situacao = {r["id"]: C.situacao_risco(r, est.get("riscos_decididos")) for r in rs}
    if veredito.startswith("APROVADO") and risco_trava() and {"pendente", "recusado"} & set(situacao.values()):
        veredito = "NAO_APROVADO_RISCO_SEM_ACEITE"
    recolher_erros(a.run, it)
    if veredito.startswith("APROVADO"):
        c = conferencia_atual(a.run, it)
        if c["falhas"] or fora_do_plano(a.run)[0]:
            veredito = "NAO_APROVADO_CONFERENCIA"
        est = L.read_estado(a.run) or est
    ledger_add(a.run, it, "final", "lider", veredito, modo=est.get("modo"))
    novos = promover_checklists()
    F.registrar_pendentes(a.run)
    s = F.summarize(a.run)
    has = bool(s["por_agente"])
    F.append({"ts": F.now(), "item": f"execução do squad (run {a.run})", "tipo": "real",
              "valor": s["total"] if has and s["completo"] else None, "moeda": s["moeda"], "periodo": "execucao",
              "metrica": "; ".join(f"{x['agente']}({x['modelo']})={x['custo']}" for x in s["por_agente"])[:800],
              "fonte": "telemetria dos hooks e transcripts × precos.json", "premissas": F.ressalva(s).strip(), "run": a.run})
    try:
        import squad_report
        rep = squad_report.build_report(L.effective_rows(L.read_raw()), F.read_jsonl(sq("quality", "events.jsonl")))
        with open(sq("quality", "scorecard.md"), "w", encoding="utf-8") as fh:
            fh.write(rep + "\n")
    except Exception as exc:  # o scorecard nunca deve impedir o encerramento
        print(f"AVISO: scorecard não gerado ({exc})")
    set_estado(a.run, passo=8, status="concluido", resultado=veredito)
    escrever_final(a.run, est, veredito, rev, f"gasto: US$ {s['total']:.2f}{F.ressalva(s)}" + (f" = {F.detalhe(s)}" if s["total"] else ""))
    code, gmsg = G.checkpoint(a.run, it, "final")  # por último: o commit leva ledger, checklists, custos e scorecard
    modelos = Counter(f"{m['agente']}={m['modelo']}" for m in est.get("modelos", []))
    orc_estado, orc_msg = orcamento(a.run)
    print(f"FINAL {a.run}: {veredito} | modo {est.get('modo')} | iterações {it}")
    print("EM ABERTO NO FIM C/A/M/B: " + "/".join(str(contagens(rev.get('abertos'))[s]) for s in SEVS))
    backlog = [t for t in tickets(rev.get("tickets")) if t["sev"] not in ("alta", "critica")]
    if backlog:
        print("BACKLOG: " + ", ".join(f"{t['id']} [{t['sev'].upper()}]" for t in backlog))
    if rs:
        print("RISCOS: " + ", ".join(f"{r['id']}>{situacao[r['id']]}>{r['dono'] or '?'}>{r['prazo'] or '?'}" for r in rs)
              + (f" | SEM DONO/PRAZO: {', '.join(sem_dono)}" if sem_dono else ""))
    print(f"GIT: {gmsg}")
    print(f"CUSTO (subagentes): {orc_msg}")
    if modelos:
        print("MODELOS: " + ", ".join(f"{k} ×{v}" if v > 1 else k for k, v in modelos.items()))
    if novos:
        print(f"CHECKLISTS: {len(novos)} item(ns) novo(s) promovido(s)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("inicio")
    s.add_argument("tarefa")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--incluir-sujo", action="store_true")
    g.add_argument("--sem-branch", action="store_true")
    s.set_defaults(func=cmd_inicio)
    s = sub.add_parser("triagem")
    s.add_argument("--run", required=True)
    s.add_argument("--modo", required=True)
    s.add_argument("--motivo", default="")
    s.set_defaults(func=cmd_triagem)
    s = sub.add_parser("modelo")
    s.add_argument("--run")
    s.add_argument("--agente", required=True)
    s.add_argument("--dificuldade", choices=["baixa", "media", "alta"], default="media")
    s.add_argument("--retrabalho", action="store_true")
    s.add_argument("--modo", help="modo do agente, quando muda o modelo (ex.: regras-negocio INGERIR|BRIEF|AUDITAR)")
    s.set_defaults(func=cmd_modelo)
    s = sub.add_parser("aprovar", help="registra a decisão do humano sobre o plano")
    s.add_argument("--run", required=True)
    s.add_argument("--decisao", required=True, choices=["aprovado", "ajustar", "cancelado"])
    s.set_defaults(func=cmd_aprovar)
    s = sub.add_parser("passo")
    s.add_argument("--run", required=True)
    s.add_argument("--passo", type=int, required=True)
    s.add_argument("--iter", type=int, default=1)
    s.add_argument("--git", choices=["build", "final"])
    s.set_defaults(func=cmd_passo)
    for nome, func in (("delta", cmd_delta), ("pos-build", cmd_pos_build)):
        s = sub.add_parser(nome)
        s.add_argument("--run", required=True)
        s.add_argument("--iter", type=int, required=True)
        s.add_argument("--agendamento", action="store_true", help="a tarefa fala em agendar, reprocessar, SLA ou alerta")
        s.add_argument("--dinheiro", action="store_true", help="a tarefa calcula valores monetários")
        s.set_defaults(func=func)
    s = sub.add_parser("varredura")
    s.add_argument("--run", required=True)
    s.set_defaults(func=cmd_varredura)
    s = sub.add_parser("adversarial")
    s.add_argument("--run", required=True)
    s.add_argument("--iter", type=int, required=True)
    s.set_defaults(func=cmd_adversarial)
    s = sub.add_parser("conferencia", help="roda os gates obrigatórios, confere CA × teste e os arquivos do plano")
    s.add_argument("--run", required=True)
    s.add_argument("--iter", type=int, required=True)
    s.set_defaults(func=cmd_conferencia)
    s = sub.add_parser("aceitar-escopo", help="registra que o humano aceitou arquivos fora do plano")
    s.add_argument("--run", required=True)
    s.add_argument("--arquivo", action="append", required=True)
    s.add_argument("--motivo", required=True)
    s.set_defaults(func=cmd_aceitar_escopo)
    s = sub.add_parser("decidir-risco", help="registra a resposta do humano a um risco")
    s.add_argument("--run", required=True)
    s.add_argument("--id", action="append", required=True)
    s.add_argument("--decisao", choices=["aceito", "recusado"], required=True)
    s.add_argument("--motivo", required=True)
    s.add_argument("--dono", help="agente que corrige um risco recusado")
    s.set_defaults(func=cmd_decidir_risco)
    s = sub.add_parser("erro", help="memória de erros: buscar <mensagem> | listar | registrar")
    s.add_argument("acao", choices=["buscar", "listar", "registrar"])
    s.add_argument("texto", nargs="?")
    s.add_argument("--run")
    for campo in M.CAMPOS:
        s.add_argument("--" + campo)
    s.set_defaults(func=cmd_erro)
    s = sub.add_parser("fim-iteracao")
    s.add_argument("--run", required=True)
    s.add_argument("--iter", type=int, required=True)
    s.set_defaults(func=cmd_fim_iteracao)
    s = sub.add_parser("final")
    s.add_argument("--run", required=True)
    s.add_argument("--veredito")
    s.set_defaults(func=cmd_final)
    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
