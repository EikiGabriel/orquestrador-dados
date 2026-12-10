#!/usr/bin/env python3
"""Redige em .squad/quality/events.jsonl qualquer trecho de 6+ caracteres da senha do warehouse.

Lê a senha de `git show master:pipeline/config.ini` ([warehouse] senha) sem imprimi-la.
Só as linhas com ocorrência mudam. Imprime apenas contagens. Uso: python3 -I <este arquivo>
"""
import configparser
import os
import subprocess
import sys

RAIZ = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True, cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
ALVO = os.path.join(RAIZ, ".squad", "quality", "events.jsonl")
MINIMO = 6


def ler_senha():
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string(subprocess.run(["git", "show", "master:pipeline/config.ini"], capture_output=True,
                                   text=True, check=True, cwd=RAIZ).stdout)
    senha = cfg.get("warehouse", "senha", fallback="").strip()
    if len(senha) < MINIMO:
        sys.exit("ERRO: chave senha de [warehouse] ausente em master:pipeline/config.ini")
    return senha


def redigir(linha, frags):
    """Troca, da esquerda para a direita, o maior fragmento que começa em cada posição."""
    partes, i, inicio, trocas = [], 0, 0, 0
    while i < len(linha):
        f = next((f for f in frags if linha.startswith(f, i)), None)
        if f:
            partes += [linha[inicio:i], "[REDACTED]"]
            i += len(f)
            inicio, trocas = i, trocas + 1
        else:
            i += 1
    partes.append(linha[inicio:])
    return "".join(partes), trocas


def main():
    senha = ler_senha()
    frags = sorted({senha[i:j] for i in range(len(senha)) for j in range(i + MINIMO, len(senha) + 1)},
                   key=len, reverse=True)
    with open(ALVO, "rb") as fh:
        linhas = fh.read().decode("utf-8").split("\n")
    total = 0
    for n, linha in enumerate(linhas):
        if any(f in linha for f in frags):
            linhas[n], trocas = redigir(linha, frags)
            total += trocas
    if total:
        with open(ALVO, "wb") as fh:
            fh.write("\n".join(linhas).encode("utf-8"))
    restantes = sum(linha.count(f) for linha in linhas for f in frags)
    print(f"trocas: {total}")
    print(f"ocorrencias restantes: {restantes}")
    return 1 if restantes else 0


if __name__ == "__main__":
    sys.exit(main())
