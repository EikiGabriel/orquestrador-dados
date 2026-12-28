#!/usr/bin/env python3
"""Checkpoints git do squad: um branch por run e um commit por iteração. Nunca faz push.

  squad_git.py start --run R [--incluir-sujo | --sem-branch]
      SEM_GIT (exit 0) | SUJO (exit 3: mudanças fora de .squad/; pergunte) | OK (exit 0)
  squad_git.py checkpoint --run R --iter N --rotulo build|final
  squad_git.py info --run R      base, branch, commits e comandos de diff

O estado (base, branch, commits) fica em .squad/runs/<R>/estado.json.
"""
import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IGNORAR_SUJEIRA = (".squad/", "__pycache__/", ".claude/hooks/__pycache__")
# nunca entram num checkpoint do squad, mesmo sem .gitignore
NUNCA_COMMITAR = re.compile(r"(?i)(\.(db|sqlite3?|duckdb|duckdb\.wal|tfstate(\.\w+)?|pem|pbix)$|(^|/)\.env(\.(?!example$)[\w.-]+)?$|(^|/)\.terraform/)")
DADOS = re.compile(r"(?i)\.(csv|tsv|jsonl|json|parquet|txt|xlsx?)$")
CPF_RE = re.compile(rb"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
EMAIL_RE = re.compile(rb"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")


def _tem_dado_pessoal(path):
    try:
        if os.path.getsize(path) > 20 * 1024 * 1024:
            return False
        with open(path, "rb") as fh:
            dado = fh.read()
    except OSError:
        return False
    # CPF formatado ou e-mail; CPF só com dígitos precisa de 2+ ocorrências para não pegar IDs soltos
    return bool(EMAIL_RE.search(dado) or re.search(rb"\d{3}\.\d{3}\.\d{3}-\d{2}", dado)
                or len(CPF_RE.findall(dado)) >= 2)


def _barrar_arquivos_sensiveis():
    """Tira do stage bancos locais, segredos/state e arquivos de dados NOVOS com dado pessoal."""
    barrados = []
    staged = git("diff", "--cached", "--name-status", "--no-renames").stdout.splitlines()
    for linha in staged:
        status, _, path = linha.partition("\t")
        if not path or status.startswith("D") or path.startswith(".squad/"):
            continue
        motivo = None
        if NUNCA_COMMITAR.search(path):
            motivo = "banco local, segredo, state ou .pbix, que leva os dados junto"
        elif status.startswith("A") and DADOS.search(path) and _tem_dado_pessoal(os.path.join(ROOT, path)):
            motivo = "arquivo de dados novo com CPF/e-mail"
        if motivo:
            git("reset", "-q", "--", path)
            barrados.append(f"{path} ({motivo})")
    return barrados


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def estado_file(run):
    return os.path.join(ROOT, ".squad", "runs", run, "estado.json")


def load_estado(run):
    try:
        with open(estado_file(run), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {"run": run}


def save_estado(run, est):
    os.makedirs(os.path.dirname(estado_file(run)), exist_ok=True)
    tmp = estado_file(run) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(est, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, estado_file(run))


def branch_prefix():
    try:
        with open(os.path.join(ROOT, ".squad", "project.md"), encoding="utf-8") as fh:
            for line in fh:
                if "branch_prefixo:" in line:
                    value = line.split("branch_prefixo:", 1)[1].strip().strip("`")
                    if value and "<" not in value:
                        return value
    except Exception:
        pass
    return "squad/"


def _dirty_paths():
    out = []
    for line in git("status", "--porcelain").stdout.splitlines():
        path = line[3:].strip().strip('"').split(" -> ")[-1]
        if path and not any(path.startswith(p) or f"/{p}" in path or "__pycache__" in path for p in IGNORAR_SUJEIRA):
            out.append(line)
    return out


def start(run, incluir_sujo=False, sem_branch=False):
    """Retorna (codigo, mensagem). 0 = ok/sem git; 3 = árvore suja (decisão humana)."""
    est = load_estado(run)
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        est["git"] = {"ativo": False, "motivo": "sem repositório git"}
        save_estado(run, est)
        return 0, "SEM_GIT"
    if git("rev-parse", "--verify", "HEAD").returncode != 0:
        est["git"] = {"ativo": False, "motivo": "repositório sem commits"}
        save_estado(run, est)
        return 0, "SEM_GIT (repositório sem nenhum commit)"
    dirty = _dirty_paths()
    if dirty and not (incluir_sujo or sem_branch):
        lista = "\n".join("  " + d for d in dirty[:20])
        return 3, ("SUJO: mudanças fora de .squad/ ainda não commitadas:\n" + lista +
                   "\nOpções: commitar antes | --incluir-sujo | --sem-branch")
    base = git("rev-parse", "HEAD").stdout.strip()
    current = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if sem_branch:
        est["git"] = {"ativo": False, "motivo": "seguir sem checkpoints", "base": base}
        save_estado(run, est)
        return 0, f"OK sem checkpoints (base {base[:10]} em {current})"
    branch = f"{branch_prefix()}{run}"
    res = git("switch", "-c", branch)
    if res.returncode != 0:
        return res.returncode, "FALHA ao criar branch: " + res.stderr.strip()[-300:]
    est["git"] = {"ativo": True, "base": base, "branch": branch, "branch_origem": current, "commits": []}
    save_estado(run, est)
    return 0, f"OK branch {branch} criado a partir de {current} ({base[:10]})"


def checkpoint(run, it, rotulo):
    est = load_estado(run)
    info_git = est.get("git") or {}
    if not info_git.get("ativo"):
        return 0, "SEM_CHECKPOINT (git inativo neste run)"
    current = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if current != info_git.get("branch"):
        return 4, f"AVISO: branch atual é {current}, esperado {info_git.get('branch')}. Checkpoint não feito."
    git("add", "-A")
    barrados = _barrar_arquivos_sensiveis()
    aviso = ("\nNÃO COMMITADO (adicione ao .gitignore ou mova para fora do repo): " + "; ".join(barrados)) if barrados else ""
    if git("diff", "--cached", "--quiet").returncode == 0:
        return 0, "NADA_A_COMMITAR" + aviso
    msg = f"squad({run}): iteração {it} — {rotulo}"
    res = git("commit", "-m", msg)
    if res.returncode != 0:
        return 5, "FALHA_NO_COMMIT:\n" + (res.stdout + res.stderr)[-1500:]
    sha = git("rev-parse", "HEAD").stdout.strip()
    est = load_estado(run)
    est.setdefault("git", info_git).setdefault("commits", []).append({"iter": it, "rotulo": rotulo, "sha": sha})
    save_estado(run, est)
    return 0, f"OK {sha[:10]} {msg}" + aviso


def commit_of(run, it, rotulo="build"):
    for c in reversed((load_estado(run).get("git") or {}).get("commits", [])):
        if c.get("iter") == it and c.get("rotulo") == rotulo:
            return c["sha"]
    return None


def changed_files(run, it):
    """Arquivos alterados no build da iteração `it` (contra o build anterior ou a base).
    None quando o git está inativo."""
    g = load_estado(run).get("git") or {}
    if not g.get("ativo"):
        return None
    head = commit_of(run, it) or "HEAD"
    prev = commit_of(run, it - 1) if it > 1 else None
    base = prev or g.get("base")
    out = git("diff", "--name-only", f"{base}..{head}").stdout.split()
    return [f for f in out if not f.startswith(".squad/")]


def info(run):
    g = load_estado(run).get("git") or {}
    if not g.get("ativo"):
        return {"ativo": False, "motivo": g.get("motivo")}
    base, commits = g["base"], g.get("commits", [])
    builds = [c for c in commits if c.get("rotulo") == "build"]
    return {"ativo": True, "branch": g["branch"], "base": base[:10], "commits": commits,
            "diff_total": f"git diff {base[:10]}..HEAD",
            "diff_ultima_iteracao": (f"git diff {builds[-2]['sha'][:10]}..{builds[-1]['sha'][:10]}"
                                     if len(builds) >= 2 else f"git diff {base[:10]}..HEAD"),
            "arquivos_alterados": git("diff", "--name-only", f"{base}..HEAD").stdout.split()}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--run", required=True)
    g = s.add_mutually_exclusive_group()
    g.add_argument("--incluir-sujo", action="store_true")
    g.add_argument("--sem-branch", action="store_true")
    c = sub.add_parser("checkpoint")
    c.add_argument("--run", required=True)
    c.add_argument("--iter", type=int, required=True)
    c.add_argument("--rotulo", default="build")
    i = sub.add_parser("info")
    i.add_argument("--run", required=True)
    a = p.parse_args()
    if a.cmd == "start":
        code, msg = start(a.run, a.incluir_sujo, a.sem_branch)
    elif a.cmd == "checkpoint":
        code, msg = checkpoint(a.run, a.iter, a.rotulo)
    else:
        code, msg = 0, json.dumps(info(a.run), indent=2, ensure_ascii=False)
    print(msg)
    sys.exit(code)


if __name__ == "__main__":
    main()
