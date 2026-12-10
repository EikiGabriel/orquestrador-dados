#!/usr/bin/env python3
"""Instala o squad de dados num projeto.

Uso:
  python3 install.py <caminho-do-projeto> [--force] [--dry-run]

- Copia template/.claude (agentes, skills, hooks) e template/.squad (protocolo,
  perfil, contexto, qualidade, scripts) para o projeto.
- Arquivo que já existe NÃO é sobrescrito, a menos que use --force.
  Exceção: dados do projeto (.squad/context/*, .squad/quality/*, .squad/project.md)
  nunca são sobrescritos, nem com --force.
- .claude/settings.json existente é MESCLADO (permissões e hooks somados, sem duplicar).
"""
import argparse
import json
import os
import shutil
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "template")
NEVER_OVERWRITE = (
    os.path.join(".squad", "context") + os.sep,
    os.path.join(".squad", "quality") + os.sep,
    os.path.join(".squad", "project.md"),
)


def merge_settings(current, incoming):
    merged = json.loads(json.dumps(current))
    perms_in = incoming.get("permissions", {})
    perms = merged.setdefault("permissions", {})
    for key, values in perms_in.items():
        if isinstance(values, list):
            existing = perms.setdefault(key, [])
            for v in values:
                if v not in existing:
                    existing.append(v)
        elif key not in perms:
            perms[key] = values
    hooks = merged.setdefault("hooks", {})
    for event, groups in incoming.get("hooks", {}).items():
        target = hooks.setdefault(event, [])
        known = {json.dumps(g, sort_keys=True) for g in target}
        for g in groups:
            if json.dumps(g, sort_keys=True) not in known:
                target.append(g)
    return merged


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("projeto")
    p.add_argument("--force", action="store_true", help="sobrescreve agentes/skills/hooks/scripts já existentes")
    p.add_argument("--dry-run", action="store_true", help="só mostra o que faria")
    args = p.parse_args()

    dest_root = os.path.abspath(args.projeto)
    if not os.path.isdir(dest_root):
        sys.exit(f"Diretório não existe: {dest_root}")

    created, skipped, overwritten = [], [], []
    settings_rel = os.path.join(".claude", "settings.json")

    for base, _dirs, files in os.walk(TEMPLATE):
        for name in files:
            src = os.path.join(base, name)
            rel = os.path.relpath(src, TEMPLATE)
            dst = os.path.join(dest_root, rel)

            if rel == settings_rel and os.path.exists(dst):
                with open(dst, encoding="utf-8") as fh:
                    current = json.load(fh)
                with open(src, encoding="utf-8") as fh:
                    incoming = json.load(fh)
                merged = merge_settings(current, incoming)
                if not args.dry_run:
                    shutil.copy2(dst, dst + ".bak")
                    with open(dst, "w", encoding="utf-8") as fh:
                        json.dump(merged, fh, indent=2, ensure_ascii=False)
                        fh.write("\n")
                overwritten.append(rel + " (mesclado; backup em settings.json.bak)")
                continue

            if os.path.exists(dst):
                protected = any(rel.startswith(p) or rel == p for p in NEVER_OVERWRITE)
                if protected or not args.force:
                    skipped.append(rel)
                    continue
                overwritten.append(rel)
            else:
                created.append(rel)

            if not args.dry_run:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                if dst.endswith(".py"):
                    os.chmod(dst, os.stat(dst).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    if not args.dry_run:
        os.makedirs(os.path.join(dest_root, ".squad", "runs"), exist_ok=True)

    prefix = "[dry-run] " if args.dry_run else ""
    print(f"{prefix}Squad instalado em {dest_root}")
    print(f"  criados: {len(created)} | mesclados/sobrescritos: {len(overwritten)} | mantidos: {len(skipped)}")
    for rel in overwritten:
        print(f"  ~ {rel}")
    for rel in skipped:
        print(f"  = {rel} (já existia)")
    print("""
Próximos passos:
  1. cd <projeto> && claude
  2. /squad-init          -> detecta a stack e preenche .squad/project.md (revise!)
  3. /regras <texto|arq>  -> ensina as regras de negócio
  4. /squad <tarefa>      -> roda o ciclo completo
     (ou: claude --agent lider  e descreva a tarefa)
  5. /qualidade           -> scorecard
""")


if __name__ == "__main__":
    main()
