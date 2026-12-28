"""Memória de erros do projeto (.squad/quality/erros.jsonl): o que já deu errado, o que não funcionou e o que resolveu.

Entra sozinha: o engenheiro que precisou de mais de uma tentativa deixa um bloco no relatório, e o fim da iteração grava.
  <!-- squad:erro
  sintoma: <a mensagem de erro, ou o que se viu>
  causa: <por que acontecia>
  tentou: <o que não funcionou>
  solucao: <o que resolveu>
  trava: <teste ou gate que pega se voltar>
  -->
Volta sozinha: quando um comando falha com um erro parecido (hook squad_lembrete) e junto de cada ticket de retrabalho.
A busca compara palavras; é uma pista para conferir, não uma ordem.
"""
import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import unicodedata  # noqa: E402

CAMPOS = ("sintoma", "causa", "tentou", "solucao", "trava")
VAZIO = ("", "-", "nenhum", "nenhuma", "nada", "n/a", "sem trava")
# palavras que aparecem em qualquer erro e não distinguem nada
COMUNS = set("""error erro errors failed failure falha falhou exit code file line most recent call last traceback exception raise the and for
not with from that this was are can could cannot foi com que não nao uma para por dos das ele ela sem mais python python3 module lib site
packages usr local home user bin run runs true false none null test tests teste testes sql select table column tabela coluna linha arquivo
got expected found database""".split())


def arquivo(root):
    return os.path.join(root, ".squad", "quality", "erros.jsonl")


def ler(root):
    out = []
    try:
        with open(arquivo(root), encoding="utf-8") as fh:
            for linha in fh:
                try:
                    e = json.loads(linha)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("sintoma"):
                    out.append(e)
    except OSError:
        pass
    return out


def palavras(texto):
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"(?:/[\w.-]+){2,}/", " ", t)  # o caminho até o arquivo muda de máquina para máquina
    return {p for p in re.findall(r"[a-z_][a-z0-9_]{2,}", t) if p not in COMUNS and not re.fullmatch(r"[a-f0-9_]{12,}", p)}


def semelhanca(consulta, erro):
    """0 a 1: quanto do sintoma aparece na consulta, ou quanto de uma consulta curta aparece no registro."""
    q, s = palavras(consulta), palavras(erro.get("sintoma"))
    if not q or not s:
        return 0.0
    comum = q & s
    minimo = min(2, len(s), len(q))
    a = len(comum) / len(s) if len(comum) >= minimo else 0.0
    d = q & (s | palavras(erro.get("causa")))
    b = len(d) / len(q) if len(q) <= 12 and len(d) >= minimo else 0.0
    return max(a, b)


def buscar(root, texto, minimo=0.5, limite=3):
    achados = sorted(((semelhanca(texto, e), e) for e in ler(root)), key=lambda x: -x[0])
    return [e for s, e in achados if s >= minimo][:limite]


def frase(e):
    vezes = 1 + len(e.get("voltou_em") or [])
    return (f"{e['id']}" + (f" ({vezes}x)" if vezes > 1 else "") + f": {e['sintoma']} | causa: {e['causa']}"
            + (f" | não funcionou: {e['tentou']}" if e.get("tentou") else "") + f" | resolveu: {e['solucao']}"
            + (f" | trava: {e['trava']}" if e.get("trava") else ""))


def blocos(texto):
    out = []
    for corpo in re.findall(r"<!--\s*squad:erro\b(.*?)-->", texto or "", re.S):
        e, atual = {}, None
        for linha in corpo.splitlines():
            m = re.match(r"^\s*(sintoma|causa|tentou|solu[cç][aã]o|trava)\s*:\s*(.*)$", linha, re.I)
            if m:
                atual = m.group(1).lower().replace("ç", "c").replace("ã", "a")
                e[atual] = m.group(2).strip()
            elif atual and linha.strip():
                e[atual] += " " + linha.strip()
        out.append(e)
    return out


def registrar(root, erro, run, quando, limpar=lambda t: t):
    """Grava um erro novo ou marca que um conhecido voltou. Devolve (registro, 'novo'|'voltou'|'repetido'), ou (None, motivo)."""
    e = {c: limpar(re.sub(r"\s+", " ", str(erro.get(c) or "")).strip())[:400] for c in CAMPOS}
    e = {c: "" if v.lower().strip(" .") in VAZIO or v.startswith("<") else v for c, v in e.items()}
    falta = [c for c in ("sintoma", "causa", "solucao") if not e[c]]
    if falta:
        return None, "falta " + ", ".join(falta)
    todos = ler(root)
    igual = next((x for x in todos if palavras(x["sintoma"]) == palavras(e["sintoma"]) or
                  min(semelhanca(e["sintoma"], x), semelhanca(x["sintoma"], e)) >= 0.8), None)
    if igual:
        if run in [igual.get("run")] + (igual.get("voltou_em") or []):
            return igual, "repetido"
        igual["voltou_em"] = (igual.get("voltou_em") or []) + [run]
        # a versão mais nova da causa e da solução vale; o que já se sabia que não funciona não se perde
        antigo = igual.get("tentou") or ""
        if igual["solucao"] != e["solucao"]:
            antigo = "; ".join(x for x in (antigo, f"em {igual.get('run')}: {igual['solucao']}") if x)
        novo = "; ".join(x for x in (antigo, e["tentou"] if e["tentou"] not in antigo else "") if x)
        igual.update(causa=e["causa"], solucao=e["solucao"], tentou=novo[:800], trava=e["trava"] or igual.get("trava", ""))
    else:
        n = max([int(x["id"][2:]) for x in todos if re.fullmatch(r"E-\d+", str(x.get("id")))] or [0]) + 1
        igual = dict(id=f"E-{n:03d}", ts=quando, run=run, **e)
        todos.append(igual)
        os.makedirs(os.path.dirname(arquivo(root)), exist_ok=True)
        gravar(root, todos)
        return igual, "novo"
    gravar(root, todos)
    return igual, "voltou"


def gravar(root, todos):
    tmp = arquivo(root) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in todos)
    os.replace(tmp, arquivo(root))
