"""Detecção e mascaramento de segredos do Data Squad (só biblioteca padrão).

Usado pelos hooks (telemetria, posse) e por .squad/bin/squad.py. Três fontes:
1. Valores de chaves secretas nos arquivos de configuração do projeto (`senha = ...`,
   `password: ...`, `.env`, `*.tfvars`...). Os valores nunca são gravados em claro: o
   cache guarda só SHA-256 e tamanho, em .git/squad-segredos.json (fora do que é versionado).
   Assim um segredo que sai do config.ini continua mascarado quando reaparece via
   `git show <commit>:config.ini`.
2. Formatos conhecidos de token (AWS, GitHub, Slack, Google, chaves privadas, JWT,
   credencial em URL).
3. Atribuições `chave_secreta = valor` em qualquer texto.
"""
import hashlib
import json
import os
import re

_PALAVRA = r"(?:senha|password|passwd|pwd|secret|segredo|token|api[_-]?key|access[_-]?key|private[_-]?key|salt)"
# a chave termina na palavra secreta (db_password, PGPASSWORD, api_key) ou começa com ela + "_" (SALT_CLIENTE_ID)
CHAVE = r"(?:[\w.-]*" + _PALAVRA + r"|" + _PALAVRA + r"[_-][\w.-]+)"
ATRIB_RE = re.compile(r"(?i)\b(" + CHAVE + r"[\"']?)(\s*[:=]\s*)([\"']?)([^\s\"';,]+)")
SQL_SENHA_RE = re.compile(r"(?i)\b(PASSWORD|IDENTIFIED\s+BY)(\s+)(')([^']+)'")
URL_CRED_RE = re.compile(r"(://[^/\s:@]+:)([^@\s/]+)(@)")
TOKEN_RES = [
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"),
]
MASCARA = "***"
MIN_VALOR = 6
ARQ_CONFIG = re.compile(r"(?i)(^\.env(\..*)?$|\.(ini|cfg|conf|toml|properties|tfvars)$|^profiles\.ya?ml$|^(config|settings|secrets?)[\w.-]*\.ya?ml$)")
PULAR_DIRS = {".git", ".squad", ".claude", "node_modules", ".terraform", ".venv", "venv", "__pycache__", "dist", "build"}


def placeholder(valor):
    v = valor.strip("\"'")
    return (not v or len(v) < 4 or v.isdigit() or v.startswith(("$", "<", "{", "%", "*", "[", "(")) or set(v) <= set("*x.-_")
            or v.lower() in {"none", "null", "true", "false", "changeme", "redacted", "masked", "mascarado"})


def _sha(texto):
    return hashlib.sha256(texto.encode("utf-8", "surrogatepass")).hexdigest()


def _cache_path(root):
    git_dir = os.path.join(root, ".git")
    return os.path.join(git_dir, "squad-segredos.json") if os.path.isdir(git_dir) else None


def _valores_do_projeto(root, limite_arquivos=3000):
    valores = set()
    vistos = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in PULAR_DIRS]
        if base[len(root):].count(os.sep) >= 4:
            dirs[:] = []
        for nome in files:
            vistos += 1
            if vistos > limite_arquivos:
                return valores
            if not ARQ_CONFIG.search(nome) or nome.endswith((".example", ".sample", ".template")):
                continue
            caminho = os.path.join(base, nome)
            try:
                if os.path.getsize(caminho) > 256 * 1024:
                    continue
                with open(caminho, encoding="utf-8", errors="replace") as fh:
                    texto = fh.read()
            except OSError:
                continue
            for m in ATRIB_RE.finditer(texto):
                v = m.group(4).strip()
                if len(v) >= MIN_VALOR and not placeholder(v):
                    valores.add(v)
    return valores


def segredos_conhecidos(root, max_idade=None):
    """{tamanho: {sha256}} dos valores secretos vistos no projeto (agora e antes).

    max_idade (segundos): se a última varredura dos arquivos de configuração é mais nova que isso,
    usa só o cache (hooks que rodam a cada ferramenta não varrem o repo toda vez)."""
    hashes = {}
    path = _cache_path(root)
    selo = (path + ".selo") if path else None
    if max_idade and selo and os.path.exists(selo):
        try:
            import time
            if time.time() - os.path.getmtime(selo) < max_idade:
                for k, lista in json.load(open(path, encoding="utf-8")).items() if os.path.exists(path) else []:
                    hashes.setdefault(int(k), set()).update(lista)
                return hashes
        except (OSError, ValueError):
            hashes = {}
    if path and os.path.exists(path):
        try:
            for k, lista in json.load(open(path, encoding="utf-8")).items():
                hashes.setdefault(int(k), set()).update(lista)
        except (OSError, ValueError):
            pass
    novos = False
    for v in _valores_do_projeto(root):
        h = _sha(v)
        if h not in hashes.get(len(v), set()):
            hashes.setdefault(len(v), set()).add(h)
            novos = True
    if selo:
        try:
            open(selo, "w").close()
        except OSError:
            pass
    if novos and path:
        try:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({str(k): sorted(s) for k, s in hashes.items()}, fh)
            os.replace(tmp, path)
        except OSError:
            pass
    return hashes


def _trechos_conhecidos(texto, hashes):
    """Posições (ini, fim) de valores conhecidos dentro do texto."""
    achados = []
    if not hashes or not texto:
        return achados
    for tam, conjunto in hashes.items():
        if tam > len(texto):
            continue
        i = 0
        while i <= len(texto) - tam:
            if _sha(texto[i:i + tam]) in conjunto:
                achados.append((i, i + tam))
                i += tam
            else:
                i += 1
    return achados


def mascarar(texto, root=None, hashes=None):
    """Troca segredos por ***. `root` habilita os valores conhecidos do projeto."""
    if not isinstance(texto, str) or not texto:
        return texto
    if hashes is None and root:
        hashes = segredos_conhecidos(root)
    for ini, fim in sorted(_trechos_conhecidos(texto, hashes or {}), reverse=True):
        texto = texto[:ini] + MASCARA + texto[fim:]
    for rx in TOKEN_RES:
        texto = rx.sub(MASCARA, texto)
    texto = URL_CRED_RE.sub(lambda m: m.group(1) + MASCARA + m.group(3), texto)
    texto = SQL_SENHA_RE.sub(lambda m: m.group(1) + m.group(2) + "'" + MASCARA + "'", texto)
    return ATRIB_RE.sub(lambda m: m.group(0) if placeholder(m.group(4))
                        else m.group(1) + m.group(2) + m.group(3) + MASCARA, texto)


def segredos_em(texto, root=None):
    """Lista curta do tipo de cada segredo em claro (sem o valor), para mensagens de bloqueio."""
    if not isinstance(texto, str) or not texto:
        return []
    tipos = []
    if root and _trechos_conhecidos(texto, segredos_conhecidos(root)):
        tipos.append("valor de segredo da configuração do projeto")
    if any(rx.search(texto) for rx in TOKEN_RES) or URL_CRED_RE.search(texto) or SQL_SENHA_RE.search(texto):
        tipos.append("token ou credencial")
    if any(len(m.group(4)) >= MIN_VALOR and not placeholder(m.group(4)) for m in ATRIB_RE.finditer(texto)):
        tipos.append("atribuição chave_secreta = valor")
    return tipos
