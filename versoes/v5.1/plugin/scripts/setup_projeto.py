#!/usr/bin/env python3
"""Instala o estado do Data Squad num projeto (usado pelo plugin e pelo install.py).

  python3 setup_projeto.py <projeto> [--modo plugin|projeto] [--force] [--atualizar-config] [--dry-run]

--modo plugin   (padrão) cria só o estado do projeto: .squad/ (perfil, protocolo, guardrails,
                posse, roteamento de modelos, contexto, qualidade, finops) e os scripts em .squad/bin/.
                Agentes, skills e hooks vêm do plugin.
--modo projeto  também copia agentes, skills e hooks para .claude/ do projeto (sem plugin),
                com nomes sem prefixo (/squad, /regras). É o modo do kit de benchmark.

Regras de sobrescrita:
- Scripts de .squad/bin/ são código do squad: sempre atualizados.
- Dados do projeto (.squad/context, quality, finops, perfis, runs, project.md) nunca são sobrescritos.
- Configuração (.squad/guardrails.json, ownership.json, roteamento.json) só com --atualizar-config (backup .bak).
- No modo projeto, agentes/skills/hooks existentes só são sobrescritos com --force.
- .claude/settings.json é mesclado (backup settings.json.bak).
"""
import argparse
import json
import os
import shutil
import subprocess
import stat
import sys

sys.dont_write_bytecode = True

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(PLUGIN_ROOT, "template", ".squad")
SQ = ".squad"
NEVER = ("context/", "quality/", "finops/", "perfis/", "runs/", "project.md")
CONFIG = ("guardrails.json", "ownership.json", "roteamento.json")
PRICES = "finops/precos.json"
DENY = [
    "Bash(terraform apply *)", "Bash(terraform destroy *)", "Bash(git push *)",
    "Read(./.env)", "Read(./.env.local)", "Read(./**/*.tfstate)", "Read(./**/*.tfstate.backup)",
    "Read(./**/credentials.json)", "Read(./**/secrets/**)",
]
# Entram no .gitignore antes do primeiro checkpoint: banco local com dado real, segredos e state
GITIGNORE = ["__pycache__/", "*.pyc", ".squad/painel/", "*.db", "*.sqlite", "*.sqlite3", "*.duckdb", "*.duckdb.wal",
             ".env", ".env.*", "!.env.example", "*.tfstate", "*.tfstate.*", ".terraform/", "*.pem"]


OBSOLETOS = ("qualidade.md", "finops.md")


def version():
    try:
        with open(os.path.join(PLUGIN_ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            return json.load(fh).get("version", "?")
    except Exception:
        return "?"


def has_real_prices(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return any(not k.startswith("_") for k in (json.load(fh).get("modelos") or {}))
    except Exception:
        return True


class Plan:
    def __init__(self, dry):
        self.dry, self.created, self.updated, self.kept = dry, [], [], []

    def copy(self, src, dst, rel, backup=False, note=""):
        existed = os.path.exists(dst)
        if not self.dry:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if existed and backup:
                shutil.copy2(dst, dst + ".bak")
            shutil.copy2(src, dst)
            if dst.endswith(".py"):
                os.chmod(dst, os.stat(dst).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        (self.updated if existed else self.created).append(rel + note)


def walk_files(base):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            if not name.endswith((".pyc", ".pyo")):
                path = os.path.join(root, name)
                yield path, os.path.relpath(path, base).replace(os.sep, "/")


def install_state(proj, plan, atualizar_config):
    for src, rel in walk_files(TEMPLATE):
        dst = os.path.join(proj, SQ, rel)
        shown = f"{SQ}/{rel}"
        if rel == PRICES and os.path.exists(dst) and not has_real_prices(dst):
            plan.copy(src, dst, shown, backup=True, note=" (estava sem preços)")
        elif not os.path.exists(dst):
            plan.copy(src, dst, shown)
        elif rel in CONFIG and atualizar_config:
            plan.copy(src, dst, shown, backup=True, note=" (backup .bak)")
        else:
            plan.kept.append(shown + (" (use --atualizar-config)" if rel in CONFIG else ""))
    for src, rel in walk_files(os.path.join(PLUGIN_ROOT, "scripts", "bin")):
        plan.copy(src, os.path.join(proj, SQ, "bin", rel), f"{SQ}/bin/{rel}")
    # mesmos módulos nos hooks e nos scripts: mascaramento de segredos e leitura do uso de tokens
    for nome in ("squad_segredos.py", "squad_common.py"):
        plan.copy(os.path.join(PLUGIN_ROOT, "scripts", "hooks", nome), os.path.join(proj, SQ, "bin", nome), f"{SQ}/bin/{nome}")
    if not plan.dry:
        os.makedirs(os.path.join(proj, SQ, "runs"), exist_ok=True)
        with open(os.path.join(proj, SQ, "VERSAO"), "w", encoding="utf-8") as fh:
            fh.write(version() + "\n")


def merge_settings(current, incoming):
    merged = json.loads(json.dumps(current))
    perms = merged.setdefault("permissions", {})
    for key, values in (incoming.get("permissions") or {}).items():
        existing = perms.setdefault(key, [])
        existing += [v for v in values if v not in existing]
    hooks = merged.setdefault("hooks", {}) if incoming.get("hooks") else merged.get("hooks", {})
    for event, groups in (incoming.get("hooks") or {}).items():
        target = hooks.setdefault(event, [])
        known = {json.dumps(g, sort_keys=True) for g in target}
        target += [g for g in groups if json.dumps(g, sort_keys=True) not in known]
    # no Windows o Python não lê nem escreve em UTF-8 por padrão, e os hooks falhariam com acento
    merged.setdefault("env", {}).setdefault("PYTHONUTF8", "1")
    return merged


def aviso_python3():
    """Hooks e scripts do squad chamam `python3`, que nem todo Python do Windows instala."""
    exe = shutil.which("python3")
    if exe and subprocess.run([exe, "-c", ""], capture_output=True).returncode == 0:
        return
    print("\nATENÇÃO: o comando python3 não funciona neste computador, e o squad depende dele.")
    if os.name == "nt":
        print("Rode isto uma vez, no PowerShell:\n"
              f'  Copy-Item "{sys.executable}" "{os.path.join(os.path.dirname(sys.executable), "python3.exe")}"\n'
              "Depois feche e abra o terminal e confira com: python3 --version")


def write_settings(proj, plan, incoming):
    path = os.path.join(proj, ".claude", "settings.json")
    current = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            current = json.load(fh)
    merged = merge_settings(current, incoming)
    if merged == current:
        return
    if not plan.dry:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            shutil.copy2(path, path + ".bak")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(merged, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
    plan.updated.append(".claude/settings.json (mesclado)")


def project_hooks():
    with open(os.path.join(PLUGIN_ROOT, "hooks", "hooks.json"), encoding="utf-8") as fh:
        text = fh.read()
    text = text.replace("${CLAUDE_PLUGIN_ROOT}/scripts/hooks/", "${CLAUDE_PROJECT_DIR}/.claude/hooks/")
    return json.loads(text)["hooks"]


def install_claude(proj, plan, force):
    """Modo projeto: agentes, skills e hooks dentro de .claude/ do projeto."""
    for kind in ("agents", "skills"):
        for src, rel in walk_files(os.path.join(PLUGIN_ROOT, kind)):
            dst = os.path.join(proj, ".claude", kind, rel)
            if os.path.exists(dst) and not force:
                plan.kept.append(f".claude/{kind}/{rel}")
            else:
                plan.copy(src, dst, f".claude/{kind}/{rel}")
    for antigo in OBSOLETOS:  # agentes da v3 que viraram script/skill
        path = os.path.join(proj, ".claude", "agents", antigo)
        if os.path.exists(path) and f"name: {antigo[:-3]}" in open(path, encoding="utf-8").read():
            if force:
                if not plan.dry:
                    os.replace(path, path + ".v3.bak")
                plan.updated.append(f".claude/agents/{antigo} -> {antigo}.v3.bak (agente da v3 que virou script)")
            else:
                plan.kept.append(f".claude/agents/{antigo} (obsoleto na v4: rode com --force para desativar)")
    for src, rel in walk_files(os.path.join(PLUGIN_ROOT, "scripts", "hooks")):
        plan.copy(src, os.path.join(proj, ".claude", "hooks", rel), f".claude/hooks/{rel}")
    write_settings(proj, plan, {"permissions": {"deny": DENY}, "hooks": project_hooks()})


def update_gitignore(proj, plan):
    path = os.path.join(proj, ".gitignore")
    lines = open(path, encoding="utf-8").read().splitlines() if os.path.exists(path) else []
    missing = [g for g in GITIGNORE if g not in lines]
    if missing:
        if not plan.dry:
            with open(path, "a", encoding="utf-8") as fh:
                if lines and lines[-1].strip():
                    fh.write("\n")
                fh.write("# Data Squad\n" + "\n".join(missing) + "\n")
        plan.updated.append(".gitignore (+ " + ", ".join(missing) + ")")


def semear_segredos(proj, plan):
    """Registra (só o hash) os segredos da configuração atual, antes que alguém os mova de lugar."""
    sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts", "hooks"))
    try:
        import squad_segredos
        n = sum(len(v) for v in squad_segredos.segredos_conhecidos(proj).values())
        if n:
            plan.updated.append(f".git/squad-segredos.json ({n} segredo(s) da configuração registrados só por hash)")
    except Exception:
        pass


def run(proj, modo="plugin", force=False, atualizar_config=False, dry=False):
    proj = os.path.abspath(proj)
    if not os.path.isdir(proj):
        sys.exit(f"Diretório não existe: {proj}")
    plan = Plan(dry)
    install_state(proj, plan, atualizar_config)
    if modo == "projeto":
        install_claude(proj, plan, force)
    else:
        write_settings(proj, plan, {"permissions": {"deny": DENY}})
    update_gitignore(proj, plan)
    if not dry:
        semear_segredos(proj, plan)
    prefix = "[dry-run] " if dry else ""
    print(f"{prefix}Data Squad {version()} ({modo}) em {proj}")
    print(f"  criados: {len(plan.created)} | atualizados: {len(plan.updated)} | mantidos: {len(plan.kept)}")
    for rel in plan.updated:
        print(f"  ~ {rel}")
    for rel in plan.kept:
        if "--atualizar-config" in rel or "--force" in rel:
            print(f"  = {rel}")
    cmd = "/squad" if modo == "projeto" else "/data-squad:squad"
    init = "/squad-init" if modo == "projeto" else "/data-squad:squad-init"
    print(f"\nPróximos passos: revise .squad/project.md ({init} detecta a stack), "
          f"faça um commit e rode {cmd} <tarefa>.")
    aviso_python3()
    return plan


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("projeto")
    p.add_argument("--modo", choices=["plugin", "projeto"], default="plugin")
    p.add_argument("--force", action="store_true")
    p.add_argument("--atualizar-config", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    run(a.projeto, a.modo, a.force, a.atualizar_config, a.dry_run)


if __name__ == "__main__":
    main()
