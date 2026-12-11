#!/usr/bin/env python3
"""Orquestração determinística do Data Squad: o que é mecânico roda aqui, não num LLM.

  squad.py inicio "<tarefa curta>"                         cria o run (+ branch git) e imprime o run_id
  squad.py triagem --run R --modo P|M|G --motivo "..."     registra o modo
  squad.py modelo --run R --agente A --dificuldade baixa|media|alta [--retrabalho]
                                                           modelo a passar no parâmetro `model` do agente
  squad.py passo --run R --passo N --iter I [--git build|final]   checkpoint de estado (+ commit)
  squad.py delta --run R --iter I [--agendamento]          quais auditores chamar nesta iteração e por quê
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
import squad_finops as F  # noqa: E402
import squad_git as G  # noqa: E402
import squad_ledger as L  # noqa: E402

try:
    import squad_segredos  # noqa: E402  (copiado de scripts/hooks pelo setup)
except ImportError:  # pragma: no cover
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))
    try:
        import squad_segredos  # noqa: E402
    except ImportError:
        squad_segredos = None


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
    "04-finops": ("finops", "finops"), "05-revisao": ("revisao", "revisor"),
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
    est.setdefault("historico", []).append({"ts": est["atualizado_em"], **changes})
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
def escolher_modelo(agente, dificuldade, retrabalho_de=None):
    rt = ler_json(sq("roteamento.json"), {})
    ordem = rt.get("ordem") or ORDEM_PADRAO
    nivel = {m: i for i, m in enumerate(ordem)}
    padrao = (rt.get("padrao") or {}).get(agente, "sonnet")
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
    anterior = ultimo_modelo(a.run, a.agente) if (a.retrabalho and a.run) else None
    modelo = escolher_modelo(a.agente, a.dificuldade, anterior)
    if a.run:
        est = L.read_estado(a.run) or {}
        est.setdefault("modelos", []).append({"ts": L.now(), "agente": a.agente, "dificuldade": a.dificuldade,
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
    if cfg.get("git_checkpoints", "sim").lower().startswith("s"):
        code, msg = G.start(run, a.incluir_sujo, a.sem_branch)
        print(msg)
        sys.exit(code)
    print("GIT desligado (git_checkpoints: nao)")


def cmd_triagem(a):
    if a.modo not in ("P", "M", "G"):
        sys.exit("modo deve ser P, M ou G")
    set_estado(a.run, modo=a.modo, passo=0)
    ledger_add(a.run, 0, "triagem", "lider", a.modo, modo=a.modo, nota=a.motivo)
    print(f"TRIAGEM {a.modo}: {a.motivo}")


def cmd_passo(a):
    set_estado(a.run, passo=a.passo, iter=a.iter)
    msg = f"PASSO {a.passo} iter {a.iter} ok"
    if a.git:
        code, gmsg = G.checkpoint(a.run, a.iter, a.git)
        msg += f" | git: {gmsg}"
    print(msg)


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
    if p.endswith(".sql") or p.startswith(("sql/", "models/")):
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
    orq_modo = (cfg.get("modo_eng_orquestracao") or "LEVE").upper()
    files = G.changed_files(a.run, a.iter)
    areas = Counter(area(f, cfg) for f in (files or []))
    prev = revisao_anterior(a.run, a.iter - 1)
    abertos = [t for t in tickets(prev.get("tickets")) if t["sev"] in ("alta", "critica")]
    origem = lambda pref: [t["id"] for t in abertos if t["origem"].upper().startswith(pref)]  # noqa: E731
    decisoes = []

    def decide(agente, chamar, motivo):
        decisoes.append({"agente": agente, "chamar": chamar, "motivo": motivo})

    if modo == "P":
        for ag in ("seguranca", "regras-negocio (AUDITAR)", "eng-orquestracao (LEVE)"):
            decide(ag, False, "modo P")
    elif a.iter <= 1:
        decide("seguranca", True, f"modo {modo}, iteração 1")
        decide("regras-negocio (AUDITAR)", modo == "G" and (files is None or areas["dados"] > 0),
               "modo G e dados alterados" if modo == "G" else "só no modo G")
        orq = orq_modo == "LEVE" and (modo == "G" or a.agendamento)
        decide("eng-orquestracao (LEVE)", orq,
               "revisão de operabilidade única (G ou tarefa de agendamento)" if orq else
               ("modo COMPLETO: ele entra no build se a tarefa tocar DAG" if orq_modo == "COMPLETO" else "modo M sem agendamento"))
    else:
        sec = origem("SEC")
        infra_cfg = areas["infra"] + areas["config"]
        decide("seguranca", bool(sec or infra_cfg or files is None),
               (f"tickets abertos {', '.join(sec)}" if sec else "") + (f"; {infra_cfg} arquivo(s) de infra/config mudaram" if infra_cfg else "")
               or ("sem git: sem como medir o diff" if files is None else "sem ticket SEC e sem infra/config no diff"))
        br = origem("BR-AUD")
        decide("regras-negocio (AUDITAR)", modo == "G" and bool(br or areas["dados"]),
               (f"tickets {', '.join(br)}" if br else f"{areas['dados']} arquivo(s) de dados mudaram") if modo == "G" else "só no modo G")
        orq = origem("ORQ")
        decide("eng-orquestracao (LEVE)", bool(orq or areas["orquestracao"]),
               f"tickets {', '.join(orq)}" if orq else ("agendamento mudou" if areas["orquestracao"] else "nada de agendamento no diff"))
    reescrever = a.iter <= 1 and modo in ("M", "G") or prev.get("reescrever_testes", "").lower().startswith("s")
    decide("testador-adversarial (ESCREVER)", bool(reescrever) and modo != "P",
           "iteração 1" if a.iter <= 1 else ("revisor aceitou contestação contra teste adversarial" if reescrever else "testes já escritos; a execução é por script"))
    out = {"iter": a.iter, "modo": modo, "arquivos": files, "areas": dict(areas), "decisoes": decisoes}
    with open(os.path.join(run_dir(a.run), f"delta-iter{a.iter}.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    resumo_areas = ", ".join(f"{k}: {v}" for k, v in sorted(areas.items())) or ("sem git" if files is None else "nenhum")
    print(f"DELTA iter {a.iter} | modo {modo} | arquivos: {len(files) if files is not None else '?'} ({resumo_areas})")
    for d in decisoes:
        print(f"{'CHAMAR' if d['chamar'] else 'PULAR '} {d['agente']}: {d['motivo']}")
    if modo != "P" and gates.get("data.test"):
        print(f"SCRIPT python3 .squad/bin/squad.py adversarial --run {a.run} --iter {a.iter}")


# ----------------------------------------------------------- adversarial ----
def cmd_adversarial(a):
    gates, cfg = projeto()
    build, test_all = gates.get("data.build"), gates.get("data.test")
    test_adv, exec_sql = gates.get("data.test.adv"), gates.get("adv.exec_sql")
    pasta_adv = pasta(cfg, "pasta_testes_adversariais", "tests/adversarial/")
    mutacoes = ler_json(os.path.join(ROOT, pasta_adv, "mutacoes.json"), [])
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
                linhas.append((f"mutacao:{nome}", "aplicar", rc_m, ["mutação não aplicou: " + ultima[-120:]]))
                nv.append(f"mutação {nome} não aplicou")
            else:
                rc_t, _ = sh(test_all)
                detectada = rc_t != 0
                linhas.append((f"mutacao:{nome}", "suíte completa", rc_t, ["DETECTADA" if detectada else "NÃO DETECTADA"]))
                if not detectada:
                    nao_detectadas.append(nome)
            sh(build)  # restaura o dev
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
           f"mutacoes: total={len(mutacoes)} nao_detectadas={len(nao_detectadas)}", "-->", ""]
    path = os.path.join(run_dir(a.run), f"04-adversarial-iter{a.iter}.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(sem_segredos("\n".join(md)))
    print(f"ADVERSARIAL {status} | testes adversariais falhando: {falhas_adv} | mutações: {len(mutacoes)}, "
          f"não detectadas: {len(nao_detectadas)} | relatório: {os.path.relpath(path, ROOT)}")


# ---------------------------------------------------------- fim-iteracao ----
def registrar_relatorios(run, it):
    vistos = []
    for path in sorted(glob.glob(os.path.join(run_dir(run), f"0[345]-*-iter{it}.md"))):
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
    return estado, f"gasto {gasto:.2f} de {budget:.2f} {s['moeda']} ({gasto / budget:.0%})" + ("" if s["completo"] else " parcial")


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
    if veredito.startswith("BLOQUEADO"):
        print("PROXIMO: PERGUNTAR_HUMANO (decisões listadas em " + os.path.relpath(rev_path, ROOT) + ")")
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
                continue
            anterior = ultimo_modelo(a.run, dono)
            # retrabalho de ALTA/CRÍTICA: sobe um nível sobre o modelo anterior; sem histórico, dificuldade alta
            modelo = escolher_modelo(dono, "media", anterior) if anterior else escolher_modelo(dono, "alta")
            est.setdefault("modelos", []).append({"ts": L.now(), "agente": dono, "dificuldade": "retrabalho",
                                                  "retrabalho": True, "modelo": modelo, "iter": a.iter + 1})
            print(f"  {dono} (modelo {modelo}): " + ", ".join(f"{t['id']} [{t['sev'].upper()}] {t['origem']}" for t in ts))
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


def cmd_final(a):
    est = L.read_estado(a.run) or {}
    it = est.get("iter") or 1
    rev = resumo(os.path.join(run_dir(a.run), f"05-revisao-iter{it}.md")) or {}
    veredito = (a.veredito or rev.get("veredito") or "?").upper()
    ledger_add(a.run, it, "final", "lider", veredito, modo=est.get("modo"))
    novos = promover_checklists()
    s = F.summarize(a.run)
    has = bool(s["por_agente"])
    F.append({"ts": F.now(), "item": f"execução do squad (run {a.run})", "tipo": "real",
              "valor": s["total"] if has and s["completo"] else None, "moeda": s["moeda"], "periodo": "execucao",
              "metrica": "; ".join(f"{x['agente']}({x['modelo']})={x['custo']}" for x in s["por_agente"])[:800],
              "fonte": "telemetria dos hooks (SubagentStop) × precos.json", "premissas": "só subagentes", "run": a.run})
    try:
        import squad_report
        rep = squad_report.build_report(L.effective_rows(L.read_raw()), F.read_jsonl(sq("quality", "events.jsonl")))
        with open(sq("quality", "scorecard.md"), "w", encoding="utf-8") as fh:
            fh.write(rep + "\n")
    except Exception as exc:  # o scorecard nunca deve impedir o encerramento
        print(f"AVISO: scorecard não gerado ({exc})")
    set_estado(a.run, passo=8, status="concluido")
    code, gmsg = G.checkpoint(a.run, it, "final")  # por último: o commit leva ledger, checklists, custos e scorecard
    modelos = Counter(f"{m['agente']}={m['modelo']}" for m in est.get("modelos", []))
    orc_estado, orc_msg = orcamento(a.run)
    print(f"FINAL {a.run}: {veredito} | modo {est.get('modo')} | iterações {it}")
    print("EM ABERTO NO FIM C/A/M/B: " + "/".join(str(contagens(rev.get('abertos'))[s]) for s in SEVS))
    backlog = [t for t in tickets(rev.get("tickets")) if t["sev"] not in ("alta", "critica")]
    if backlog:
        print("BACKLOG: " + ", ".join(f"{t['id']} [{t['sev'].upper()}]" for t in backlog))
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
    s.set_defaults(func=cmd_modelo)
    s = sub.add_parser("passo")
    s.add_argument("--run", required=True)
    s.add_argument("--passo", type=int, required=True)
    s.add_argument("--iter", type=int, default=1)
    s.add_argument("--git", choices=["build", "final"])
    s.set_defaults(func=cmd_passo)
    s = sub.add_parser("delta")
    s.add_argument("--run", required=True)
    s.add_argument("--iter", type=int, required=True)
    s.add_argument("--agendamento", action="store_true", help="a tarefa fala em agendar, reprocessar, SLA ou alerta")
    s.set_defaults(func=cmd_delta)
    s = sub.add_parser("adversarial")
    s.add_argument("--run", required=True)
    s.add_argument("--iter", type=int, required=True)
    s.set_defaults(func=cmd_adversarial)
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
