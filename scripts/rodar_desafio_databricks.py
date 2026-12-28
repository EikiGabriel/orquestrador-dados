#!/usr/bin/env python3
"""Prepara o desafio Databricks numa pasta isolada e abre o squad com o painel ao vivo (Windows, Mac ou Linux).

  python scripts/rodar_desafio_databricks.py --host https://<seu-workspace>.cloud.databricks.com
  python scripts/rodar_desafio_databricks.py --host ... --retomar     continua a última conversa

Antes: git, Claude Code e Databricks CLI instalados, e login feito com
  databricks auth login --host <endereço> --profile DEFAULT

O que ele faz:
- copia só o projeto (sem gabarito, respostas e avaliador), cria o git, instala o squad e confere o isolamento;
- libera para os agentes, só nessa pasta, `databricks bundle deploy` e `bundle run`; apagar, compartilhar,
  mexer em segredo e rodar job avulso continuam bloqueados;
- sobe o painel e abre o Claude Code com a leitura deste clone bloqueada.
"""
import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
CLONE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSAO = os.path.join(CLONE, "versoes", "v5.1")
PROIBIDO = re.compile(r"gabarito|respostas-humanas|desafio|exercitar", re.I)
TAREFA_1 = "/regras ata-reuniao-multas.md"
REGRA_ANTIGA = r"jobs\s+(run-now|submit|delete)|bundle\s+(deploy|run|destroy)"
REGRAS_NOVAS = [
    {"pattern": r"\bdatabricks\b.*\s(jobs\s+(run-now|submit|delete|create|update|reset)|bundle\s+(destroy|deployment))\b",
     "reason": "No Databricks, só bundle deploy e bundle run do target dev. O resto é ação humana."},
    {"pattern": r"\bdatabricks\b.*\sbundle\b.*\s(-t|--target)[\s=]+(?!dev\b)", "reason": "Só o target dev."},
    {"pattern": r"\bdatabricks\b.*\s(api\s+(post|put|patch|delete)|auth\s+token|tokens|secrets|permissions|lakeview|"
                r"workspace\s+delete|(catalogs|schemas|tables|volumes|warehouses)\s+(delete|edit|update))\b",
     "reason": "Publicar, compartilhar, apagar ou mexer em segredo no workspace é ação humana."},
]


def ler(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def gravar(p, texto):
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(texto)


def git(pasta, *args):
    r = subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=pasta, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def preparar(pasta, host):
    shutil.copytree(os.path.join(VERSAO, "examples", "demo-databricks"), pasta, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(".databricks", "__pycache__"))
    git(pasta, "init", "-q", "-b", "main")
    for k, v in (("user.name", "squad"), ("user.email", "squad@local"), ("core.autocrlf", "false")):
        git(pasta, "config", k, v)
    git(pasta, "add", "-A")
    git(pasta, "commit", "-qm", "estado inicial")
    r = subprocess.run([sys.executable, "-B", os.path.join(VERSAO, "install.py"), pasta], capture_output=True, text=True,
                       encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1"))
    if r.returncode:
        sys.exit("a instalação do squad falhou:\n" + r.stdout + r.stderr)
    # o demo do painel traz a solução de outro exercício e não faz falta aqui
    os.remove(os.path.join(pasta, ".squad", "bin", "squad_painel_demo.py"))
    for rel in (".squad/bin/squad_painel.py", ".claude/skills/painel/SKILL.md"):
        p = os.path.join(pasta, rel)
        gravar(p, ler(p).replace("um run do desafio do repasse", "um run de exemplo"))

    p = os.path.join(pasta, "project.exemplo.md")
    gravar(os.path.join(pasta, ".squad", "project.md"), ler(p).replace("<PREENCHER com o endereço do workspace>", host))
    p = os.path.join(pasta, ".squad", "guardrails.json")
    g = json.loads(ler(p))
    antes = len(g["blocked_patterns"])
    g["blocked_patterns"] = [r for r in g["blocked_patterns"] if REGRA_ANTIGA not in r["pattern"]]
    if len(g["blocked_patterns"]) != antes - 1:
        sys.exit("não achei a trava do Databricks em guardrails.json; confira antes de rodar")
    g["blocked_patterns"] += REGRAS_NOVAS
    gravar(p, json.dumps(g, ensure_ascii=False, indent=2) + "\n")
    p = os.path.join(pasta, ".squad", "ownership.json")
    o = json.loads(ler(p))
    o["agentes"]["testador-adversarial"]["escrever"].append("testes/adversarial/**")
    o["agentes"]["eng-orquestracao"]["escrever"].append("resources/**")
    for agente in ("eng-dados", "eng-infra"):
        o["agentes"][agente]["nao_escrever"].append("testes/adversarial/**")
    gravar(p, json.dumps(o, ensure_ascii=False, indent=2) + "\n")
    git(pasta, "add", "-A")
    git(pasta, "commit", "-qm", "instala data squad")
    git(pasta, "tag", "benchmark-inicio")


def conferir_isolamento(pasta):
    ruins = [l for l in git(pasta, "log", "--all", "-p", "benchmark-inicio").splitlines() if PROIBIDO.search(l)]
    if ruins:
        sys.exit("o isolamento falhou; o squad veria:\n" + "\n".join(ruins[:5]))
    print("Isolamento conferido: nenhuma menção ao gabarito na pasta nem no histórico.")


def ambiente(host, perfil):
    env = dict(os.environ, PYTHONUTF8="1", SQUAD_PAINEL="nao",  # este script já abre o painel
               DATABRICKS_HOST=host, DATABRICKS_CONFIG_PROFILE=perfil)
    env.pop("DATABRICKS_TOKEN", None)
    exe = shutil.which("python3")
    if not exe or subprocess.run([exe, "-c", ""], capture_output=True).returncode:
        # os hooks do squad chamam python3, que nem sempre existe no Windows
        atalho = tempfile.mkdtemp(prefix="python3-")
        gravar(os.path.join(atalho, "python3"), f'#!/bin/sh\nexec "{sys.executable.replace(os.sep, "/")}" "$@"\n')
        gravar(os.path.join(atalho, "python3.cmd"), f'@"{sys.executable}" %*\n')
        os.chmod(os.path.join(atalho, "python3"), 0o755)
        env["PATH"] = atalho + os.pathsep + env["PATH"]
    return env


def regras_de_leitura():
    """Bloqueio de leitura do clone. Fica fora da pasta do projeto: os agentes leriam os nomes."""
    unidade, resto = os.path.splitdrive(CLONE)
    posix = (f"/{unidade[0].lower()}" if unidade else "") + resto.replace(os.sep, "/")
    negar = [f"Read(/{posix}/**)", f"Edit(/{posix}/**)", f"Bash(*{os.path.basename(CLONE)}*)", "Bash(*GABARITO*)",
             "Bash(*respostas-humanas*)", "PowerShell"]
    fd, p = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    gravar(p, json.dumps({"permissions": {"deny": negar}}))
    return p


def porta_livre(porta=8765):
    while True:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", porta)):
                return porta
        porta += 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", required=True, help="endereço do workspace Databricks")
    ap.add_argument("--perfil", default="DEFAULT", help="perfil do databricks auth login")
    ap.add_argument("--pasta", default=os.path.join(os.path.expanduser("~"), "runs_claude", "entregas"))
    ap.add_argument("--permissao", default="auto", help="modo de permissão do Claude Code")
    ap.add_argument("--retomar", action="store_true", help="continua a última conversa nessa pasta")
    ap.add_argument("--so-preparar", action="store_true", help="prepara a pasta e não abre nada")
    a = ap.parse_args()
    m = re.match(r"https://[\w.-]+", a.host)
    if not m:
        sys.exit("--host precisa começar com https://")
    host, pasta = m.group(0), os.path.abspath(a.pasta)
    if os.path.commonpath([CLONE, os.path.realpath(pasta)] if os.path.splitdrive(CLONE)[0].lower() ==
                          os.path.splitdrive(os.path.realpath(pasta))[0].lower() else ["/a", "/b"]) == CLONE:
        sys.exit("a pasta precisa ficar fora deste clone, senão o squad enxerga o gabarito")

    exes = {n: shutil.which(n) for n in (["git"] if a.so_preparar else ["git", "claude", "databricks"])}
    faltam = [n for n, e in exes.items() if not e]
    if faltam:
        sys.exit("não achei no PATH: " + ", ".join(faltam) + ". Instale, feche o VS Code inteiro e abra de novo.")
    if not a.so_preparar:
        env = ambiente(host, a.perfil)
        r = subprocess.run([exes["databricks"], "current-user", "me"], env=env, capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            sys.exit(f"o login no Databricks não funcionou: {r.stderr.strip()[:400]}\nRode: "
                     f"databricks auth login --host {host} --profile {a.perfil}")

    existe = os.path.isdir(pasta) and os.listdir(pasta)
    if a.retomar and not existe:
        sys.exit(f"não há nada para retomar em {pasta}")
    if existe and not a.retomar:
        sys.exit(f"{pasta} já existe. Use --retomar para continuar, ou --pasta com outro nome para começar do zero.")
    if not existe:
        preparar(pasta, host)
        conferir_isolamento(pasta)
    print(f"Projeto em {pasta}")
    if a.so_preparar:
        return

    porta, regras = porta_livre(), regras_de_leitura()
    log = open(os.path.join(tempfile.gettempdir(), "painel-squad.log"), "w", encoding="utf-8")
    painel = subprocess.Popen([sys.executable, "-B", os.path.join(pasta, ".squad", "bin", "squad_painel.py"),
                               "--porta", str(porta), "--sem-retomar"], cwd=pasta, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    print(f"Painel ao vivo: http://127.0.0.1:{porta}")
    try:
        subprocess.run([exes["claude"], "--permission-mode", a.permissao, "--settings", regras]
                       + (["--continue"] if a.retomar else [TAREFA_1]), cwd=pasta, env=env)
        input("Claude Code encerrado. Enter para fechar o painel… ")
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        painel.terminate()
        os.remove(regras)


if __name__ == "__main__":
    main()
