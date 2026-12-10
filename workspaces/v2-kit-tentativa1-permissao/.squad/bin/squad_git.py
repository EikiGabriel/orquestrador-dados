#!/usr/bin/env python3
"""Checkpoints git do squad: um branch por run e um commit por iteração.

  squad_git.py start --run R [--incluir-sujo | --sem-branch]
      SEM_GIT (exit 0)  -> projeto sem git; siga sem checkpoints
      SUJO    (exit 3)  -> há mudanças fora de .squad/; pergunte ao usuário
      OK      (exit 0)  -> branch <prefixo><R> criado a partir do HEAD
  squad_git.py checkpoint --run R --iter N --rotulo build|final
  squad_git.py info --run R      base, branch, commits do run e comandos de diff

Nunca faz push. O estado (base, branch) fica em .squad/runs/<R>/estado.json.
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def git(*args, check=True):
    res = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and res.returncode != 0:
        sys.stderr.write(res.stderr)
        sys.exit(res.returncode or 1)
    return res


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
    with open(estado_file(run), "w", encoding="utf-8") as fh:
        json.dump(est, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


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


def is_repo():
    return git("rev-parse", "--is-inside-work-tree", check=False).returncode == 0


def cmd_start(args):
    est = load_estado(args.run)
    if not is_repo():
        est["git"] = {"ativo": False, "motivo": "sem repositório git"}
        save_estado(args.run, est)
        print("SEM_GIT")
        return
    if git("rev-parse", "--verify", "HEAD", check=False).returncode != 0:
        est["git"] = {"ativo": False, "motivo": "repositório sem commits"}
        save_estado(args.run, est)
        print("SEM_GIT (repositório sem nenhum commit)")
        return
    dirty = [l for l in git("status", "--porcelain").stdout.splitlines()
             if l[3:].strip('"') and not l[3:].strip('"').startswith(".squad/")]
    if dirty and not (args.incluir_sujo or args.sem_branch):
        print("SUJO: mudanças fora de .squad/ ainda não commitadas:")
        for line in dirty[:20]:
            print("  " + line)
        print("Opções: commitar antes | start --incluir-sujo | start --sem-branch")
        sys.exit(3)
    base = git("rev-parse", "HEAD").stdout.strip()
    current = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if args.sem_branch:
        est["git"] = {"ativo": False, "motivo": "usuário optou por seguir sem checkpoints", "base": base}
        save_estado(args.run, est)
        print(f"OK sem checkpoints (base {base[:10]} em {current})")
        return
    branch = f"{branch_prefix()}{args.run}"
    git("switch", "-c", branch)
    est["git"] = {"ativo": True, "base": base, "branch": branch, "branch_origem": current, "commits": []}
    save_estado(args.run, est)
    print(f"OK branch {branch} criado a partir de {current} ({base[:10]})")


def cmd_checkpoint(args):
    est = load_estado(args.run)
    info = est.get("git") or {}
    if not info.get("ativo"):
        print("SEM_CHECKPOINT (git inativo neste run)")
        return
    current = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if current != info.get("branch"):
        print(f"AVISO: branch atual é {current}, esperado {info.get('branch')}. Checkpoint não feito.")
        sys.exit(4)
    git("add", "-A")
    if git("diff", "--cached", "--quiet", check=False).returncode == 0:
        print("NADA_A_COMMITAR")
        return
    msg = f"squad({args.run}): iteração {args.iter} — {args.rotulo}"
    res = git("commit", "-m", msg, check=False)
    if res.returncode != 0:
        print("FALHA_NO_COMMIT (hook de pre-commit?):\n" + (res.stdout + res.stderr)[-1500:])
        sys.exit(5)
    sha = git("rev-parse", "HEAD").stdout.strip()
    info.setdefault("commits", []).append({"iter": args.iter, "rotulo": args.rotulo, "sha": sha})
    est["git"] = info
    save_estado(args.run, est)
    print(f"OK {sha[:10]} {msg}")


def cmd_info(args):
    info = (load_estado(args.run).get("git") or {})
    if not info.get("ativo"):
        print(json.dumps({"ativo": False, "motivo": info.get("motivo")}, ensure_ascii=False))
        return
    base, commits = info["base"], info.get("commits", [])
    out = {"ativo": True, "branch": info["branch"], "base": base, "commits": commits,
           "diff_total": f"git diff {base[:10]}..HEAD",
           "diff_ultima_iteracao": (f"git diff {commits[-2]['sha'][:10]}..{commits[-1]['sha'][:10]}"
                                    if len(commits) >= 2 else f"git diff {base[:10]}..HEAD"),
           "arquivos_alterados": git("diff", "--name-only", f"{base}..HEAD").stdout.split()}
    print(json.dumps(out, indent=2, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--run", required=True)
    g = s.add_mutually_exclusive_group()
    g.add_argument("--incluir-sujo", action="store_true")
    g.add_argument("--sem-branch", action="store_true")
    s.set_defaults(func=cmd_start)
    c = sub.add_parser("checkpoint")
    c.add_argument("--run", required=True)
    c.add_argument("--iter", type=int, required=True)
    c.add_argument("--rotulo", default="build")
    c.set_defaults(func=cmd_checkpoint)
    i = sub.add_parser("info")
    i.add_argument("--run", required=True)
    i.set_defaults(func=cmd_info)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
