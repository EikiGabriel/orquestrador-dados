"""Tela de entrega do painel: o que o run mudou, o diff e a criação do pull request (só por clique humano)."""
import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402

MAX_DIFF = 200_000


def git(root, *args, timeout=60):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=root, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout, r.stderr.strip()


def estado(root, run):
    if not re.fullmatch(r"[\w.-]+", run or "") or run.startswith("."):
        return None
    try:
        with open(os.path.join(root, ".squad", "runs", run, "estado.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def remoto(root):
    """(url sem credencial, 'dono/repo' se for GitHub) do remoto origin."""
    url = ""
    # com insteadOf no git, a url configurada e a efetiva são diferentes: serve a que for do GitHub
    for args in (("remote", "get-url", "origin"), ("config", "--get", "remote.origin.url")):
        code, achada, _ = git(root, *args)
        if code:
            continue
        url = url or re.sub(r"^(https?://)[^/@]+@", r"\1", achada.strip())
        m = re.match(r"(?:https?://(?:[^/@]+@)?|ssh://git@|git@)github\.com[/:]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", achada.strip())
        if m:
            return f"https://github.com/{m.group(1)}", m.group(1)
    return url, None


def entrega(root, run):
    est = estado(root, run)
    if est is None:
        return None
    g = est.get("git") or {}
    out = {"run": run, "pronta": est.get("status") == "concluido", "resultado": est.get("resultado"), "branch": g.get("branch"),
           "base": g.get("branch_origem"), "pr": est.get("pr"), "arquivos": [], "squad": 0, "motivo": None}
    try:
        with open(os.path.join(root, ".squad", "runs", run, "99-final.md"), encoding="utf-8") as fh:
            out["final"] = fh.read()
    except OSError:
        out["final"] = ""
    if not g.get("ativo"):
        out["motivo"] = "Este run não usou branch próprio, então não há o que comparar nem PR para criar."
        return out
    if git(root, "rev-parse", "--verify", "-q", "refs/heads/" + g["branch"])[0] != 0:
        out["motivo"] = f"O branch {g['branch']} não existe mais neste computador."
        return out
    code, txt, err = git(root, "diff", "--numstat", "--no-renames", g["base"], g["branch"], "--")
    if code:
        out["motivo"] = "Não consegui comparar com a base: " + err[-200:]
        return out
    for linha in txt.splitlines():
        mais, menos, caminho = linha.split("\t", 2)
        if caminho.startswith((".squad/", ".claude/")):
            out["squad"] += 1
        else:
            out["arquivos"].append({"caminho": caminho, "mais": None if mais == "-" else int(mais), "menos": None if menos == "-" else int(menos)})
    url, gh = remoto(root)
    out.update(remoto=url, github=gh)
    if out["resultado"] == "cancelado":
        out["motivo"] = "O run foi cancelado antes do build."
    elif not out["pronta"]:
        out["motivo"] = "O squad ainda está trabalhando. O PR fica disponível quando o run terminar."
    elif not out["arquivos"]:
        out["motivo"] = "O run não mudou nenhum arquivo do projeto."
    elif not url:
        out["motivo"] = "O projeto não tem um repositório remoto (origin)."
    elif not gh:
        out["motivo"] = "O botão de PR só funciona com o GitHub."
    return out


def diff(root, run, caminho):
    e = entrega(root, run)
    if not e or caminho not in {a["caminho"] for a in e["arquivos"]}:
        return None
    g = estado(root, run)["git"]
    _, txt, _ = git(root, "diff", "--no-renames", g["base"], g["branch"], "--", ":(literal)" + caminho)
    return txt if len(txt) <= MAX_DIFF else txt[:MAX_DIFF] + "\n… (diff cortado; veja o resto no editor)"


def criar_pr(root, run, mascarar=lambda t: t):
    """Envia o branch do run e abre o PR. {'ok', 'url', 'msg'}. Sem o gh, devolve o link que abre o PR no GitHub."""
    e = entrega(root, run)
    if not e:
        return {"ok": False, "msg": "run não encontrado"}
    if e["motivo"]:
        return {"ok": False, "msg": e["motivo"]}
    if e["pr"]:
        return {"ok": True, "url": e["pr"], "msg": "O PR deste run já existe."}
    code, base_remota, err = git(root, "ls-remote", "--heads", "origin", e["base"], timeout=60)
    if code:
        return {"ok": False, "msg": "Não consegui falar com o repositório remoto: " + mascarar(err[-300:])}
    if not base_remota.strip():
        return {"ok": False, "msg": f"O branch de origem ({e['base']}) ainda não está no GitHub. Envie-o antes: git push -u origin {e['base']}"}
    code, _, err = git(root, "push", "-u", "origin", f"refs/heads/{e['branch']}:refs/heads/{e['branch']}", timeout=180)
    if code:
        return {"ok": False, "msg": "O envio do branch falhou: " + mascarar(err[-400:])}
    comparar = f"https://github.com/{e['github']}/compare/{e['base']}...{e['branch']}?expand=1"
    tarefa = re.search(r"^## Tarefa\s*\n+(.+)$", e["final"], re.M)
    titulo = mascarar(tarefa.group(1).strip().lstrip("#* ") if tarefa else run)
    titulo = titulo if len(titulo) <= 90 else titulo[:89].rstrip() + "…"
    aprovado = str(e["resultado"] or "").startswith("APROVADO")
    gh = shutil.which("gh")
    if not gh:
        return {"ok": True, "url": comparar, "msg": "Branch enviado. Sem o GitHub CLI (gh) neste computador, termine o PR na página que abriu."}
    corpo = mascarar(re.sub(r"^# Resultado\s*", "", e["final"])) + "\n\n---\nEntrega do Data Squad, revisada e enviada por uma pessoa pelo painel.\n"
    fd, arq = tempfile.mkstemp(suffix=".md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(corpo)
        r = subprocess.run([gh, "pr", "create", "--repo", e["github"], "--base", e["base"], "--head", e["branch"], "--title", titulo,
                            "--body-file", arq] + ([] if aprovado else ["--draft"]), cwd=root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90, stdin=subprocess.DEVNULL, env=dict(os.environ, GH_PROMPT_DISABLED="1"))
    except subprocess.TimeoutExpired:
        return {"ok": True, "url": comparar, "msg": "Branch enviado, mas o GitHub CLI demorou demais. Termine o PR na página que abriu."}
    finally:
        os.remove(arq)
    m = re.search(r"https://github\.com/\S+/pull/\d+", r.stdout + r.stderr)
    if not m:
        return {"ok": True, "url": comparar, "msg": "Branch enviado, mas o GitHub CLI não criou o PR ("
                + mascarar((r.stderr or r.stdout).strip()[-200:]) + "). Termine na página que abriu."}
    est = estado(root, run)
    est["pr"] = m.group(0)
    p = os.path.join(root, ".squad", "runs", run, "estado.json")
    with open(p + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(est, fh, indent=2, ensure_ascii=False)
    os.replace(p + ".tmp", p)
    return {"ok": True, "url": m.group(0), "msg": "PR criado." if aprovado else "PR criado como rascunho, porque o run não terminou aprovado."}
