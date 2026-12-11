#!/usr/bin/env python3
"""Instala o Data Squad v4 num projeto SEM plugin (modo projeto).

  python3 install.py <projeto> [--force] [--atualizar-config] [--dry-run]

Copia agentes, skills e hooks para .claude/ do projeto (comandos sem prefixo: /squad, /regras)
e o estado do squad para .squad/. É o modo usado pelo kit de benchmark.

Para usar como plugin do Claude Code (recomendado no dia a dia), veja o README:
  /plugin marketplace add <este repositório ou pasta>
  /plugin install data-squad@data-squad-marketplace
  /data-squad:squad-init
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugin", "scripts"))
import setup_projeto  # noqa: E402

if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("projeto")
    p.add_argument("--force", action="store_true", help="sobrescreve agentes/skills já existentes no projeto")
    p.add_argument("--atualizar-config", action="store_true", help="sobrescreve guardrails/ownership/roteamento (backup .bak)")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    setup_projeto.run(a.projeto, "projeto", a.force, a.atualizar_config, a.dry_run)
