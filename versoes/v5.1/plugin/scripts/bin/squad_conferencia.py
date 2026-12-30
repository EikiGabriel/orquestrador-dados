"""Conferência final por script: o que decide "passou" ou "falhou" sem opinião de LLM.

Não compara valores com um resultado esperado e não julga a ideia. Só responde a três perguntas, iguais em qualquer tarefa:
  1. os gates obrigatórios do projeto passam agora, no código que vai ser entregue?
  2. cada critério de aceite (CA-n) aponta para um teste ou verificação que existe?
  3. os arquivos mudados são os que o plano aprovado previa?
Os testes são escritos pelos agentes a cada tarefa; aqui eles só são executados. Usado por squad.py.
"""
import sys

sys.dont_write_bytecode = True

import hashlib  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shlex  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

ENTRADA_PADRAO = {"data.query", "adv.exec_sql"}  # esperam SQL: são ferramentas dos outros passos, não verificações
ENGENHEIROS = ("eng-dados", "eng-infra", "eng-orquestracao")
ARQUIVO = re.compile(r"[\w./\\-]*\w\.(?:sql|py|ya?ml|tf|tfvars|hcl|sh|ipynb|scala|r|tmdl|bim|json|toml)\b", re.I)


def git(root, *args, entrada=None):
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=root, input=entrada, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else None


# ---------------------------------------------------------------- riscos ----
# Citar uma regra, uma pergunta ao negócio, dado pessoal, segredo ou produção tira o risco da alçada do squad.
SO_HUMANO = re.compile(r"\b(BR|PRE|Q)-(\w+-)?\d+|dados? pesso|\bCPF\b|\bLGPD\b|segredo|credencia|produ[çc][ãa]o", re.I)


def riscos(texto):
    """'R-1>dono>prazo>descrição>negocio|tecnico; ...' -> lista. Sem o tipo, vale negocio: na dúvida, o humano decide."""
    out = []
    for item in re.split(r";", texto or ""):
        p = [x.strip() for x in item.split(">")]
        if not p[0] or p[0].lower() in ("nenhum", "-", "0"):
            continue
        dono = p[1] if len(p) > 1 else ""
        prazo = p[2] if len(p) > 2 else ""
        ultimo = p[-1].lower().replace("é", "e").replace("ó", "o") if len(p) > 4 else ""
        tipo = ultimo if ultimo in ("negocio", "tecnico") else "negocio"
        desc = ">".join(p[3:-1] if ultimo in ("negocio", "tecnico") else p[3:])
        if SO_HUMANO.search(desc):
            tipo = "negocio"
        vazio = lambda x: not x or x.lower() in ("?", "-", "sem dono", "sem prazo", "n/a", "nenhum", "tbd", "a definir")  # noqa: E731
        out.append({"id": p[0], "dono": dono, "prazo": prazo, "texto": desc, "tipo": tipo, "incompleto": vazio(dono) or vazio(prazo)})
    return out


def situacao_risco(r, decididos):
    """tecnico (o squad assume) | aceito | recusado | pendente. A resposta só vale para o texto que o humano leu."""
    d = (decididos or {}).get(r["id"])
    if d and d.get("texto") == r["texto"]:
        return d["decisao"]
    return "tecnico" if r["tipo"] == "tecnico" else "pendente"


# ----------------------------------------------------------------- gates ----
def obrigatorios(project_md, gates, cfg, modo):
    """[(gate, comando, dono)] que valem para este run, com o data.build primeiro."""
    out = []
    for linha in project_md.splitlines():
        c = [x.strip().strip("`") for x in linha.strip().strip("|").split("|")] if linha.strip().startswith("|") else []
        if len(c) < 4 or c[0] not in gates or c[0] in ENTRADA_PADRAO:
            continue
        quando = c[3].lower()
        if not quando.startswith("sim") or ("m/g" in quando and modo == "P") \
                or ("completo" in quando and not cfg.get("modo_eng_orquestracao", "").upper().startswith("COMPLETO")):
            continue
        out.append((c[0], gates[c[0]], c[2]))
    return sorted(out, key=lambda g: g[0] != "data.build")


def ferramenta_ausente(root, cmd):
    """Nome do programa que falta, ou None. Olha cada parte de 'a && b'."""
    for parte in re.split(r"&&|\|\||;", cmd):
        try:
            p = [x for x in shlex.split(parte, posix=os.name != "nt") if not re.match(r"^\w+=", x)]
        except ValueError:
            return None
        if p and p[0] not in ("cd", "set", "export", "test", "[", "exit", "true", "echo", "if", "for", "source", "."):
            if not (shutil.which(p[0].strip("\"'")) or os.path.exists(os.path.join(root, p[0]))):
                return p[0]
    return None


def tem_arquivo(pasta):
    return any(fs for _, _, fs in os.walk(pasta))


# --------------------------------------------------------------- critérios ----
def cas(texto):
    return sorted({int(n) for n in re.findall(r"\bCA-0*(\d+)\b", texto or "")})


def cas_da_linha(linha):
    """CA citados numa linha, com 'CA-1..CA-3' e 'CA-1 a CA-3' abertos."""
    out = set(cas(linha))
    for a, b in re.findall(r"\bCA-(\d+)\s*(?:\.\.+|a|até|–|-)\s*(?:CA-)?(\d+)\b", linha):
        if 0 < int(b) - int(a) < 50:
            out |= set(range(int(a), int(b) + 1))
    return out


def sem_prova(ids, relatorios, testes, root, gates):
    """{ca: motivo} dos critérios sem verificação. relatorios: textos dos 03-*; testes: {arquivo: texto}."""
    provado, sumiu = {n for t in testes.values() for n in cas(t)}, {}
    for linha in "\n".join(relatorios).splitlines():
        if not linha.strip().startswith("|"):
            continue
        for n in cas_da_linha(linha):
            citados = [a.replace("\\", "/") for a in ARQUIVO.findall(linha)]
            existe = [a for a in citados if os.path.isfile(os.path.join(root, a))]
            comando = any(re.search(rf"(?<![\w.]){re.escape(g)}(?![\w.])", linha) for g in gates) or "`" in linha and not citados
            if existe or comando:
                provado.add(n)
            elif citados:
                sumiu[n] = f"aponta para {citados[-1]}, que não existe"
    return {n: sumiu.get(n, "nenhum teste ou verificação aponta para ele") for n in ids if n not in provado}


# ------------------------------------------------------------------ escopo ----
def escopo(plano):
    """Globs do bloco <!-- squad:escopo --> do plano ('eng-dados: sql/**, tests/**'), ou None se não há bloco."""
    m = re.search(r"<!--\s*squad:escopo(.*?)-->", plano or "", re.S)
    if not m:
        return None
    out = []
    for linha in m.group(1).splitlines():
        out += [g.strip().strip("`").lstrip("./") for g in linha.split(":", 1)[-1].split(",") if g.strip()] if ":" in linha else []
    return out


def largo(globs):
    return [g for g in globs if not re.sub(r"[*?/.]", "", g)]


def casa(caminho, glob):
    rx, i = "", 0
    glob = glob + "**" if glob.endswith("/") else glob
    while i < len(glob):
        if glob.startswith("**/", i):
            rx, i = rx + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            rx, i = rx + ".*", i + 2
        else:
            rx, i = rx + ("[^/]*" if glob[i] == "*" else "[^/]" if glob[i] == "?" else re.escape(glob[i])), i + 1
    return re.fullmatch(rx, caminho) is not None


def mudados(root, base):
    """Arquivos diferentes da base, com os ainda não commitados. None sem git."""
    d, n = git(root, "diff", "--name-only", "--no-renames", base, "--"), git(root, "ls-files", "-o", "--exclude-standard")
    return None if d is None or n is None else sorted(set(d.splitlines()) | set(n.splitlines()))


def impressao(root, livres):
    """Resumo do conteúdo do repositório, fora as pastas livres: mudou algo depois da conferência? None sem git."""
    nomes = git(root, "ls-files", "-co", "--exclude-standard")
    if nomes is None:
        return None
    nomes = sorted({n for n in nomes.splitlines() if not n.startswith(livres) and os.path.isfile(os.path.join(root, n))})
    hashes = git(root, "hash-object", "--stdin-paths", entrada="\n".join(nomes) + "\n") if nomes else ""
    return None if hashes is None else hashlib.sha256(("\n".join(nomes) + hashes).encode("utf-8")).hexdigest()[:16]
