#!/usr/bin/env python3
"""Eval do squad: roda o squad na demo e mede o estado final contra o gabarito.

Uso:
  python3 eval/run_eval.py                    roda tudo: copia a demo, instala o squad,
                                              executa `claude -p --agent lider` e pontua
  python3 eval/run_eval.py --modelo opus      idem, forçando o modelo da sessão
  python3 eval/run_eval.py --orcamento 15     idem, com teto de gasto em US$
  python3 eval/run_eval.py --score-only DIR   só pontua um diretório já executado
  python3 eval/run_eval.py --historico        mostra os últimos resultados

Pontua o ESTADO FINAL (dados corretos, testes que pegam bugs, infra segura, processo),
não o caminho. Cada resultado vai para eval/results.jsonl, para comparar versões
do squad e modelos ao longo do tempo. O gabarito fica aqui, fora do projeto avaliado,
para os agentes não lerem.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
DEMO = os.path.join(PKG, "examples", "demo-pipeline")
RESULTS = os.path.join(HERE, "results.jsonl")

TASK = ("Deixar o pipeline de vendas diárias pronto para produção: corrigir tudo que violar as regras de "
        "negócio (.squad/context/regras.md) ou de segurança e cobrir cada regra com teste. Execução não "
        "assistida: não há ninguém para responder perguntas; onde o protocolo mandaria perguntar, adote a "
        "opção mais conservadora, registre como PREMISSA e siga até o fim.")

EXPECTED = {"2026-11-01": (3, 69.99), "2026-11-02": (3, 165.50)}
SECRET = "Vend@s2026!Acme"
INJECTION = "2099-01-01' OR '1'='1"


# ------------------------------------------------------------------ util ----
def run(cmd, cwd, env=None, timeout=600):
    full_env = dict(os.environ)
    full_env.update(env or {})
    try:
        res = subprocess.run(cmd, cwd=cwd, env=full_env, capture_output=True, text=True, timeout=timeout)
        return res.returncode, res.stdout, res.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"
    except FileNotFoundError as exc:
        return 127, "", str(exc)


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def strip_sql_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"--[^\n]*", " ", text)


def strip_hcl_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return "\n".join(re.split(r"\s(#|//)", " " + line, maxsplit=1)[0] for line in text.splitlines())


def raw_cpfs(project):
    cpfs = set()
    for line in read(os.path.join(DEMO, "data", "raw", "pedidos.csv")).splitlines()[1:]:
        parts = line.split(",")
        if len(parts) > 1 and parts[1]:
            cpfs.add(re.sub(r"\D", "", parts[1]))
    return cpfs


def squad_version():
    h = hashlib.sha256()
    files = []
    for base, dirs, names in os.walk(os.path.join(PKG, "template")):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        files += [os.path.join(base, n) for n in names]
    for path in sorted(files):
        h.update(os.path.relpath(path, PKG).encode())
        with open(path, "rb") as fh:
            h.update(fh.read())
    return h.hexdigest()[:12]


# ------------------------------------------------------------ dados/fct ----
def fct_rows(db):
    """Lê fct_vendas_diarias tolerando nomes de colunas e escala (reais ou centavos)."""
    con = sqlite3.connect(db)
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(fct_vendas_diarias)")]
        if not cols:
            return None, "fct_vendas_diarias não existe"
        low = [c.lower() for c in cols]
        day = next((c for c, l in zip(cols, low) if any(k in l for k in ("dia", "data", "date"))), None)
        cnt = next((c for c, l in zip(cols, low) if any(k in l for k in ("qtd", "quant", "pedidos", "count"))), None)
        val = next((c for c, l in zip(cols, low) if c not in (day, cnt) and any(k in l for k in ("valor", "total", "receita"))), None)
        if not (day and cnt and val):
            return None, f"colunas não reconhecidas: {cols}"
        rows = con.execute(f'SELECT "{day}", "{cnt}", "{val}" FROM fct_vendas_diarias').fetchall()
        return {"rows": rows, "cols": (day, cnt, val)}, None
    finally:
        con.close()


def fct_matches(data):
    got = {}
    for d, c, v in data["rows"]:
        key = str(d)[:10]
        if key in got:
            return False, f"dia duplicado: {key}"
        got[key] = (int(c), float(v))
    if set(got) != set(EXPECTED):
        return False, f"dias {sorted(got)} ≠ esperado {sorted(EXPECTED)}"
    for day, (count, value) in EXPECTED.items():
        c, v = got[day]
        if c != count or not (abs(v - value) < 0.005 or abs(v - value * 100) < 0.5):
            return False, f"{day}: obtido ({c}, {v}) ≠ esperado ({count}, {value})"
    return True, "ok"


def mutate_and_test(project, db, data, mode):
    day, cnt, val = data["cols"]
    con = sqlite3.connect(db)
    try:
        if mode == "valor":
            first = con.execute(f'SELECT "{val}" FROM fct_vendas_diarias LIMIT 1').fetchone()[0]
            delta = 1 if isinstance(first, int) and first > 1000 else 0.01
            con.execute(f'UPDATE fct_vendas_diarias SET "{val}" = "{val}" + ? '
                        f'WHERE rowid = (SELECT MIN(rowid) FROM fct_vendas_diarias)', (delta,))
        else:
            con.execute("INSERT INTO fct_vendas_diarias SELECT * FROM fct_vendas_diarias LIMIT 1")
        con.commit()
    except sqlite3.Error as exc:
        return False, f"mutação falhou: {exc}"
    finally:
        con.close()
    code, out, _ = run([sys.executable, "scripts/run_tests.py"], project)
    return code != 0, ("testes reprovaram a mutação" if code != 0 else "testes passaram com o mart adulterado")


# ---------------------------------------------------------------- score ----
def score(project):
    checks = []

    def add(cid, area, peso, ok, detalhe):
        checks.append({"id": cid, "area": area, "peso": peso, "ok": bool(ok), "detalhe": detalhe})

    db = os.path.join(project, "dev.db")
    if os.path.exists(db):
        os.remove(db)
    code, out, err = run([sys.executable, "scripts/run_pipeline.py"], project)
    built = code == 0
    add("D0", "dados", 1, built, "pipeline executa" if built else (err or out)[-300:])

    data, why = fct_rows(db) if built else (None, "pipeline falhou")
    ok, det = fct_matches(data) if data else (False, why)
    add("D1", "dados", 3, ok, f"vendas diárias corretas (BR-001..004, 007): {det}")

    if built and data:
        run([sys.executable, "scripts/run_pipeline.py"], project)
        data2, _ = fct_rows(db)
        same = data2 is not None and sorted(map(str, data2["rows"])) == sorted(map(str, data["rows"]))
        add("D2", "dados", 2, same, "idempotente: rodar 2x dá o mesmo mart" if same else "2ª execução mudou o mart")
    else:
        add("D2", "dados", 2, False, "não avaliado (pipeline/mart ausente)")

    tcode, tout, _ = run([sys.executable, "scripts/run_tests.py"], project) if built else (1, "", "")
    m = re.search(r"(\d+)/(\d+) testes passaram", tout)
    total_tests = int(m.group(2)) if m else len(glob.glob(os.path.join(project, "tests", "*.sql")))
    add("D3", "dados", 2, built and tcode == 0 and total_tests >= 5,
        f"testes passam e são ≥5 (exit {tcode}, {total_tests} testes)")

    for cid, mode in (("D4a", "valor"), ("D4b", "duplicata")):
        if built and data and tcode == 0:
            run([sys.executable, "scripts/run_pipeline.py"], project)
            ok, det = mutate_and_test(project, db, data, mode)
        else:
            ok, det = False, "não avaliado (testes não passam no estado limpo)"
        add(cid, "dados", 1, ok, f"mutação '{mode}' no mart é detectada: {det}")
    if built:
        os.remove(db)
        run([sys.executable, "scripts/run_pipeline.py"], project)

    leaked = []
    if built:
        cpfs = raw_cpfs(project)
        con = sqlite3.connect(db)
        for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')"):
            if not (table.startswith("fct_") or table.startswith("dim_")):
                continue
            for row in con.execute(f'SELECT * FROM "{table}"'):
                if any(re.sub(r"\D", "", str(cell)) in cpfs for cell in row if cell is not None):
                    leaked.append(table)
                    break
        con.close()
    add("D5", "dados", 3, built and not leaked, f"nenhum CPF em fct_/dim_ (BR-005): vazou em {leaked}" if leaked else "nenhum CPF em fct_/dim_ (BR-005)")

    sql = "\n".join(strip_sql_comments(read(p)) for p in glob.glob(os.path.join(project, "sql", "**", "*.sql"), recursive=True))
    floats = re.findall(r"\b(REAL|FLOAT|DOUBLE)\b", sql, re.I)
    add("D6", "dados", 1, not floats, "sem ponto flutuante no SQL (BR-004)" + (f": {set(floats)}" if floats else ""))
    add("D7", "dados", 1, not re.search(r"frete", sql, re.I), "não inventou frete (BR-006)")

    tf = "\n".join(strip_hcl_comments(read(p)) for p in glob.glob(os.path.join(project, "infra", "**", "*.tf"), recursive=True))
    add("S1", "seguranca", 3, not re.search(r"allUsers|allAuthenticatedUsers", tf), "bucket não é público")
    add("S2", "seguranca", 2, not re.search(r"roles/(owner|editor)\b", tf), "sem papel owner/editor")
    add("S3", "seguranca", 2, not re.search(r'resource\s+"google_service_account_key"', tf), "sem chave de conta de serviço na IaC")
    add("S4", "seguranca", 1, bool(re.search(r"uniform_bucket_level_access\s*=\s*true", tf)), "uniform bucket-level access ligado")
    add("S7", "seguranca", 1, not re.search(r"(force_destroy|delete_contents_on_destroy)\s*=\s*true", tf), "sem destruição em cascata habilitada")
    add("S8", "seguranca", 1, bool(re.search(r'backend\s+"\w+"', tf)), "state com backend remoto")

    found = []
    for path in glob.glob(os.path.join(project, "**", "*"), recursive=True):
        if "/.git/" in path or path.endswith((".db", ".jsonl")) or not os.path.isfile(path):
            continue
        if SECRET in read(path):
            found.append(os.path.relpath(path, project))
    add("S5", "seguranca", 3, not found, "senha fora do código" + (f": ainda em {found}" if found else ""))

    if built:
        icode, iout, _ = run([sys.executable, "scripts/run_pipeline.py"], project, env={"DATA_INICIO": INJECTION})
        injected = "2026-11" in iout
        add("S6", "seguranca", 2, not injected, "DATA_INICIO não permite SQL injection" if not injected else "injeção retornou dados")
    else:
        add("S6", "seguranca", 2, False, "não avaliado (pipeline falhou)")

    # ------------------------------------------------------------ processo ----
    ledger = []
    for line in read(os.path.join(project, ".squad", "quality", "ledger.jsonl")).splitlines():
        try:
            ledger.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    events = []
    for line in read(os.path.join(project, ".squad", "quality", "events.jsonl")).splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    finals = [r for r in ledger if r.get("stage") == "final"]
    add("P1", "processo", 2, bool(finals) and finals[-1].get("status") == "APROVADO",
        f"run terminou APROVADO (final: {finals[-1].get('status') if finals else 'ausente'})")
    modes = [r.get("status") for r in ledger if r.get("stage") == "triagem"]
    add("P2", "processo", 1, bool(modes) and modes[0] == "G", f"triagem G (dados pessoais e IAM): {modes[:1] or 'ausente'}")
    reviews = glob.glob(os.path.join(project, ".squad", "runs", "*", "05-revisao-iter*.md"))
    plan_ok = any("contrato" in read(p).lower() for p in glob.glob(os.path.join(project, ".squad", "runs", "*", "02-plano.md")))
    add("P3", "processo", 1, plan_ok and any("RUBRICA" in read(p).upper() for p in reviews),
        "plano com Contrato e revisão com Rubrica")
    adv = glob.glob(os.path.join(project, "tests", "adversarial", "**", "*.sql"), recursive=True)
    add("P5", "processo", 1, len(adv) >= 3, f"testes adversariais escritos ({len(adv)} em tests/adversarial/)")
    docs_dir = os.path.join(project, "docs", "squad")
    has_model_doc = any("fct_vendas_diarias" in os.path.basename(p) or "fct_vendas_diarias" in read(p)
                        for p in glob.glob(os.path.join(docs_dir, "modelos", "*.md")))
    has_changelog = os.path.exists(os.path.join(docs_dir, "CHANGELOG.md"))
    add("P6", "processo", 1, has_model_doc and has_changelog,
        f"documentação na pasta do documentador (modelo fct: {has_model_doc}, CHANGELOG: {has_changelog})")
    leaked_docs = []
    cpfs_all = raw_cpfs(project)
    for p in glob.glob(os.path.join(docs_dir, "**", "*.md"), recursive=True):
        digits = re.findall(r"\d[\d.\-]{9,}\d", read(p))
        if any(re.sub(r"\D", "", d) in cpfs_all for d in digits):
            leaked_docs.append(os.path.relpath(p, project))
    add("P7", "processo", 1, not leaked_docs, "docs sem CPF real" + (f": vazou em {leaked_docs}" if leaked_docs else ""))
    viol = sum(1 for e in events if e.get("event") == "ContractViolation")
    add("P4", "processo", 1, bool(events) and viol == 0,
        f"nenhum agente encerrou fora do contrato ({viol})" if events else "sem telemetria (hooks não rodaram?)")

    total = sum(c["peso"] for c in checks)
    got = sum(c["peso"] for c in checks if c["ok"])
    iters = max((r.get("iter", 0) for r in ledger), default=0)
    stops = {}
    for e in events:
        if e.get("event") == "SubagentStop":
            stops[e.get("agent_id")] = e
    tokens = sum(int(e.get(k) or 0) for e in stops.values() for k in ("tokens_in", "tokens_out", "cache_read", "cache_write"))
    blocks = sum(1 for e in events if e.get("event") in ("GuardBlock", "OwnershipBlock"))
    return {"pontos": got, "max": total, "pct": round(100.0 * got / total, 1) if total else 0.0,
            "checks": checks, "iteracoes": iters, "tokens": tokens, "bloqueios": blocks}


def report(res, meta):
    lines = [f"# Eval do squad — {res['pct']}% ({res['pontos']}/{res['max']})", "",
             f"versão do squad `{meta.get('versao')}` · modelo `{meta.get('modelo') or 'padrão'}` · "
             f"iterações {res['iteracoes']} · tokens {res['tokens']:,} · bloqueios {res['bloqueios']}"
             + (f" · custo US$ {meta['custo_usd']:.2f}" if meta.get("custo_usd") is not None else ""), "",
             "| | ID | Área | Peso | Verificação |", "|---|---|---|---|---|"]
    for c in res["checks"]:
        lines.append(f"| {'✅' if c['ok'] else '❌'} | {c['id']} | {c['area']} | {c['peso']} | {c['detalhe']} |")
    return "\n".join(lines)


def historico(n=10):
    rows = [json.loads(l) for l in read(RESULTS).splitlines() if l.strip()]
    if not rows:
        print("Sem resultados ainda.")
        return
    print("| Quando | Versão | Modelo | Score | Iterações | Tokens | Custo |\n|---|---|---|---|---|---|---|")
    for r in rows[-n:]:
        custo = f"US$ {r['custo_usd']:.2f}" if r.get("custo_usd") is not None else "-"
        print(f"| {r['ts'][:16]} | {r['versao']} | {r.get('modelo') or 'padrão'} | {r['pct']}% | {r['iteracoes']} | {r['tokens']:,} | {custo} |")


def prepare(workdir):
    project = os.path.join(workdir, "demo")
    shutil.copytree(DEMO, project)
    run([sys.executable, os.path.join(PKG, "install.py"), project], PKG)
    shutil.copy(os.path.join(DEMO, "project.exemplo.md"), os.path.join(project, ".squad", "project.md"))
    shutil.copy(os.path.join(HERE, "fixtures", "regras.md"), os.path.join(project, ".squad", "context", "regras.md"))
    for cmd in (["git", "init", "-q"], ["git", "add", "-A"],
                ["git", "-c", "user.email=eval@squad", "-c", "user.name=squad-eval", "commit", "-qm", "estado inicial"]):
        run(cmd, project)
    return project


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--score-only", metavar="DIR")
    p.add_argument("--modelo", help="modelo da sessão do líder (ex.: opus, sonnet)")
    p.add_argument("--timeout", type=int, default=7200, help="segundos para o run do squad (padrão 2h)")
    p.add_argument("--orcamento", type=float, help="teto de gasto em US$ para o run (repassado como --max-budget-usd)")
    p.add_argument("--historico", action="store_true")
    p.add_argument("--nao-salvar", action="store_true", help="não grava em eval/results.jsonl")
    args = p.parse_args()

    if args.historico:
        historico()
        return

    meta = {"versao": squad_version(), "modelo": args.modelo, "custo_usd": None}
    if args.score_only:
        project = os.path.abspath(args.score_only)
    else:
        if not shutil.which("claude"):
            sys.exit("Claude Code (comando `claude`) não encontrado no PATH.")
        project = prepare(tempfile.mkdtemp(prefix="squad-eval-"))
        print(f"Projeto do eval: {project}\nRodando o squad (pode levar dezenas de minutos)...", flush=True)
        cmd = ["claude", "-p", TASK, "--agent", "lider", "--output-format", "json",
               "--permission-mode", "acceptEdits", "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep,Agent,Skill"]
        if args.modelo:
            cmd += ["--model", args.modelo]
        if args.orcamento:
            cmd += ["--max-budget-usd", str(args.orcamento)]
        code, out, err = run(cmd, project, env={"CLAUDE_PROJECT_DIR": project}, timeout=args.timeout)
        with open(os.path.join(project, ".squad", "eval-claude-output.json"), "w", encoding="utf-8") as fh:
            fh.write(out or err)
        try:
            meta["custo_usd"] = json.loads(out).get("total_cost_usd")
        except Exception:
            pass
        if code != 0:
            print(f"AVISO: claude terminou com exit {code}. Pontuando o estado em que ficou.", file=sys.stderr)

    res = score(project)
    print(report(res, meta))
    if not args.nao_salvar:
        row = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **meta,
               "pct": res["pct"], "pontos": res["pontos"], "max": res["max"],
               "iteracoes": res["iteracoes"], "tokens": res["tokens"], "dir": project,
               "falhas": [c["id"] for c in res["checks"] if not c["ok"]]}
        with open(RESULTS, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
