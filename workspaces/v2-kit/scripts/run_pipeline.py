#!/usr/bin/env python3
"""Pipeline de vendas diárias (versão local com SQLite).

1. Valida o ambiente e a fonte ANTES de tocar no banco:
   SALT_CLIENTE_ID (obrigatória, BR-013), DATA_INICIO (opcional, ISO YYYY-MM-DD),
   cabeçalho do CSV, valor (PR-2: ^[0-9]+\\.[0-9]{2}$, e cabe em centavos INTEGER de 64 bits),
   pedido_id e timestamps ISO UTC.
2. Pega o lock exclusivo `<destino>.lock` (outra execução em andamento -> exit 2) e remove
   temporários órfãos `.<banco>.tmp-*` deixados por execuções mortas.
3. Constrói tudo num banco temporário (cópia do atual): raw_pedidos recarregado por
   substituição + ctl_carga_raw(linhas_csv), depois os .sql de sql/ em ordem alfabética.
4. Barreiras (qualquer uma aborta SEM publicar nada):
   - status fora de {PAGO, CANCELADO, ESTORNADO, PENDENTE} após UPPER(TRIM) do SQL, ou NULL,
     no raw (PR-13, fail-fast) -> exit 3, só com pedido_id;
   - empate conflitante de versões em QUALQUER atualizado_em_utc (BR-012 estrita) -> exit 4;
   - valor_centavos/valor_total_centavos fora do tipo INTEGER (ex.: overflow) -> exit 3.
5. Publica trocando o arquivo de forma atômica (os.replace). O banco publicado tem modo 0600
   (de propósito: raw_pedidos/stg_pedidos guardam CPF).
6. Mostra o resumo de vendas a partir de DATA_INICIO (consulta parametrizada). Falha só no
   resumo, depois de publicar, sai com exit 0 e AVISO em stderr (o build deu certo).

Variáveis de ambiente:
  SALT_CLIENTE_ID  obrigatória, não vazia; chave do HMAC do cliente_id (BR-006). Sem default.
                   Menos de 32 bytes gera AVISO em stderr (aceitável só em dev).
  PIPELINE_DB      caminho do banco (padrão: `banco` do pipeline/config.ini).
  PIPELINE_CSV     caminho do CSV fonte (padrão: `fonte_csv` do pipeline/config.ini).
  DATA_INICIO      opcional; filtra o resumo (dia >= DATA_INICIO).

Destino (RT-14): PIPELINE_DB e o padrão do config passam por os.path.realpath; se o caminho for
um symlink, lock, temporários e os.replace operam no arquivo real (o link continua link). O
`<destino>.lock` é aberto com O_NOFOLLOW: lock que é symlink -> exit 2, sem criar o alvo.

Códigos de saída: 0 ok | 2 ambiente/config/E-S/lock ocupado | 3 dado de entrada inválido |
4 empate conflitante (BR-012) | 5 falha do SQLite ou de E/S no build. Em 2..5 o banco
publicado fica intocado; mensagens em stderr citam pedido_id, nunca CPF, status nem salt.
O pedido_id citado tem caracteres de controle escapados e é truncado (RT-15 / SEC-009), e a
mensagem final de ERRO passa pela máscara de CPF (mesma regex de scripts/run_tests.py).
"""
import configparser
import csv
import datetime
import errno
import fcntl
import glob
import hashlib
import hmac
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CABECALHO = ["pedido_id", "cliente_cpf", "status", "valor", "criado_em_utc", "atualizado_em_utc"]
RE_VALOR = re.compile(r"[0-9]+\.[0-9]{2}")                                   # PR-2 / PB-1
RE_DATA = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")                          # PB-2
RE_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
MAX_ERROS_LISTADOS = 20
MAX_CENTAVOS = 2**63 - 1  # maior INTEGER do SQLite
# REV-007: 2**63-1 tem 19 dígitos; parte inteira com mais de 22 caracteres é rejeitada sem int()
# (int() de texto com mais de 4300 dígitos levanta ValueError no Python 3.11+).
MAX_DIGITOS_INTEIROS = 22
MAX_ROTULO_ID = 40  # SEC-009: tamanho máximo do pedido_id repetido em mensagens
# SEC-009 / BR-AUD-05: mesma regex de scripts/run_tests.py (11 dígitos de CPF, separadores
# opcionais [.- espaço], isolados de tokens alfanuméricos maiores).
RE_CPF = re.compile(
    r"(?<![0-9A-Za-z])[0-9]{3}[.\- ]?[0-9]{3}[.\- ]?[0-9]{3}[.\- ]?[0-9]{2}(?![0-9A-Za-z])"
)
ESCAPES = {"\n": "\\n", "\r": "\\r", "\t": "\\t", "\\": "\\\\"}
SALT_MIN_BYTES = 32  # SEC-006: abaixo disso só aviso (o salt de dev é curto por decisão do usuário)

EXIT_OK = 0
EXIT_AMBIENTE = 2
EXIT_DADOS = 3
EXIT_EMPATE = 4
EXIT_BUILD = 5

SQL_RAW = """
DROP TABLE IF EXISTS raw_pedidos;
CREATE TABLE raw_pedidos (
    pedido_id TEXT, cliente_cpf TEXT, status TEXT, valor TEXT,
    criado_em_utc TEXT, atualizado_em_utc TEXT
);
-- Controle de carga (ADV-003): quantos registros o CSV tinha nesta execução. Sem timestamp,
-- para o build continuar determinístico. tests/assert_raw_fiel_a_carga.sql compara com o raw.
DROP TABLE IF EXISTS ctl_carga_raw;
CREATE TABLE ctl_carga_raw (linhas_csv INTEGER NOT NULL);
"""
SQL_INSERE_RAW = "INSERT INTO raw_pedidos VALUES (?, ?, ?, ?, ?, ?)"
SQL_INSERE_CTL = "INSERT INTO ctl_carga_raw (linhas_csv) VALUES (?)"
# PR-13 (decisão do líder, fail-fast): o domínio é verificado com a MESMA normalização da stg
# (UPPER(TRIM) do SQLite, que só remove espaço). 'PAGO<TAB>' não vira 'PAGO' aqui nem lá.
SQL_STATUS_FORA_DOMINIO = """
SELECT DISTINCT pedido_id
FROM raw_pedidos
WHERE status IS NULL
   OR UPPER(TRIM(status)) NOT IN ('PAGO', 'CANCELADO', 'ESTORNADO', 'PENDENTE')
ORDER BY pedido_id
"""
# BR-012 / PR-1, leitura ESTRITA (decisão do líder em 02-plano.md): qualquer par de versões do mesmo
# pedido_id com o MESMO atualizado_em_utc (qualquer um, não só o maior) e conteúdo normalizado
# diferente aborta. Normalização igual à da stg: status UPPER(TRIM), CPF só dígitos, valor como
# texto exato (já validado por PR-2), criado_em_utc. Roda no raw, antes das transformações.
SQL_EMPATES_RAW = """
WITH RECURSIVE
cpf_chars (origem, pos, digitos) AS (
    SELECT DISTINCT COALESCE(cliente_cpf, ''), 1, '' FROM raw_pedidos
    UNION ALL
    SELECT origem, pos + 1,
           digitos || CASE WHEN substr(origem, pos, 1) GLOB '[0-9]' THEN substr(origem, pos, 1) ELSE '' END
    FROM cpf_chars
    WHERE pos <= length(origem)
),
cpf AS (SELECT origem, digitos FROM cpf_chars WHERE pos = length(origem) + 1),
norm AS (
    SELECT r.pedido_id, r.atualizado_em_utc,
           UPPER(TRIM(r.status)) || '|' ||
           (CAST(substr(r.valor, 1, length(r.valor) - 3) AS INTEGER) * 100
            + CAST(substr(r.valor, -2) AS INTEGER)) || '|' ||
           c.digitos || '|' || r.criado_em_utc AS conteudo
    FROM raw_pedidos r
    JOIN cpf c ON c.origem = COALESCE(r.cliente_cpf, '')
)
SELECT DISTINCT pedido_id
FROM norm
GROUP BY pedido_id, atualizado_em_utc
HAVING COUNT(DISTINCT conteudo) > 1
ORDER BY pedido_id
"""
# Defesa extra (REV-006): a stg não pode ter 2+ linhas por pedido_id. Se chegar aqui, o empate
# do raw passou ou a deduplicação da stg regrediu (ex.: sem DISTINCT).
SQL_DUPLICATAS_STG = (
    "SELECT pedido_id FROM stg_pedidos GROUP BY pedido_id HAVING COUNT(*) > 1 ORDER BY pedido_id"
)
# RT-2 / BR-004: centavos precisam ser INTEGER de verdade. CAST de texto grande satura e o
# "* 100" estoura para REAL; isso nunca pode ser publicado.
SQL_TIPO_STG = (
    "SELECT pedido_id FROM stg_pedidos "
    "WHERE valor_centavos IS NULL OR typeof(valor_centavos) <> 'integer' ORDER BY pedido_id"
)
SQL_TIPO_FCT = (
    "SELECT dia FROM fct_vendas_diarias "
    "WHERE typeof(valor_total_centavos) <> 'integer' OR typeof(qtd_pedidos) <> 'integer' ORDER BY dia"
)
SQL_TIPO_DIM = (
    "SELECT COUNT(*) FROM dim_clientes "
    "WHERE typeof(valor_total_centavos) <> 'integer' OR typeof(qtd_pedidos) <> 'integer'"
)
SQL_RESUMO_TUDO = (
    "SELECT dia, qtd_pedidos, valor_total_centavos, valor_total "
    "FROM fct_vendas_diarias ORDER BY dia"
)
SQL_RESUMO_DESDE = (
    "SELECT dia, qtd_pedidos, valor_total_centavos, valor_total "
    "FROM fct_vendas_diarias WHERE dia >= ? ORDER BY dia"
)


class ErroPipeline(Exception):
    def __init__(self, mensagem, codigo):
        super().__init__(mensagem)
        self.codigo = codigo


def mascarar(texto):
    return RE_CPF.sub("***CPF***", texto)


def rotulo_id(valor):
    """SEC-009: pedido_id seguro para repetir no stderr: CPF mascarado, controles escapados, truncado.

    A máscara vem antes do escape e do corte, para um CPF nunca sair pela metade.
    """
    if valor is None:
        return "NULL"
    texto = mascarar(str(valor))
    partes = []
    for ch in texto:
        if ch in ESCAPES:
            partes.append(ESCAPES[ch])
        elif ch.isprintable():
            partes.append(ch)
        elif ord(ch) <= 0xFF:
            partes.append(f"\\x{ord(ch):02x}")
        else:
            partes.append(f"\\u{ord(ch):04x}" if ord(ch) <= 0xFFFF else f"\\U{ord(ch):08x}")
    seguro = "".join(partes)
    if len(seguro) > MAX_ROTULO_ID:
        seguro = seguro[:MAX_ROTULO_ID] + "...(truncado)"
    return seguro


def criar_hmac_cliente(salt):
    """BR-006: HMAC-SHA256(chave=salt utf-8, msg=CPF só dígitos utf-8), hex minúsculo."""
    chave = salt.encode("utf-8")

    def hmac_cliente(cpf_digitos):
        if cpf_digitos is None:
            return None
        return hmac.new(chave, str(cpf_digitos).encode("utf-8"), hashlib.sha256).hexdigest()

    return hmac_cliente


def ler_config():
    cfg = configparser.ConfigParser()
    caminho = os.path.join(BASE, "pipeline", "config.ini")
    try:
        lidos = cfg.read(caminho, encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError) as exc:
        raise ErroPipeline(f"config ilegível ({type(exc).__name__}): {caminho}", EXIT_AMBIENTE) from None
    if not lidos or "pipeline" not in cfg:
        raise ErroPipeline(f"config ausente ou sem seção [pipeline]: {caminho}", EXIT_AMBIENTE)
    secao = cfg["pipeline"]
    faltando = [chave for chave in ("banco", "fonte_csv", "pasta_sql") if not secao.get(chave)]
    if faltando:
        raise ErroPipeline(
            f"config sem a(s) chave(s) {', '.join(faltando)} na seção [pipeline]: {caminho}", EXIT_AMBIENTE
        )
    return secao


def caminho_de(variavel, padrao_relativo):
    valor = os.environ.get(variavel)
    if valor:
        return os.path.abspath(valor)
    return os.path.join(BASE, padrao_relativo)


def destino_real(variavel, padrao_relativo):
    """ORQ-008: resolve symlinks do destino. Lock, temporários e os.replace operam no arquivo real;
    sem isso o os.replace trocaria o LINK por um arquivo comum e o alvo ficaria velho."""
    return os.path.realpath(caminho_de(variavel, padrao_relativo))


def obter_salt():
    # BR-013: obrigatória, sem valor padrão; a mensagem nunca mostra o valor.
    salt = os.environ.get("SALT_CLIENTE_ID")
    if salt is None or not salt.strip():
        raise ErroPipeline("SALT_CLIENTE_ID ausente ou vazia (BR-013); nada foi executado", EXIT_AMBIENTE)
    # SEC-006: só avisa (sem valor nem tamanho); prod usa 32+ bytes do secret manager.
    if len(salt.encode("utf-8")) < SALT_MIN_BYTES:
        print("AVISO: SALT_CLIENTE_ID com menos de 32 bytes: aceitável só em dev", file=sys.stderr)
    return salt


def obter_data_inicio():
    bruto = os.environ.get("DATA_INICIO")
    if bruto is None:
        return None
    try:
        if not RE_DATA.fullmatch(bruto):
            raise ValueError
        datetime.date.fromisoformat(bruto)
    except ValueError:
        raise ErroPipeline("DATA_INICIO inválida: use uma data ISO YYYY-MM-DD", EXIT_AMBIENTE) from None
    return bruto


def timestamp_valido(texto):
    if not RE_TIMESTAMP.fullmatch(texto):
        return False
    try:
        datetime.datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def ler_csv(caminho):
    """Lê e valida o CSV inteiro em memória. Não toca no banco."""
    linhas, erros = [], []
    try:
        with open(caminho, newline="", encoding="utf-8-sig") as fh:
            leitor = csv.reader(fh, strict=True)
            cabecalho = next(leitor, None)
            if cabecalho != CABECALHO:
                raise ErroPipeline(
                    f"cabeçalho do CSV inesperado; esperado: {','.join(CABECALHO)}", EXIT_DADOS
                )
            for registro in leitor:
                if not registro:
                    continue  # linha em branco não é registro
                n = leitor.line_num
                if len(registro) != len(CABECALHO):
                    erros.append(f"linha {n}: {len(registro)} colunas (esperado {len(CABECALHO)})")
                    continue
                pedido_id, _cpf, _status, valor, criado, atualizado = registro
                rid = rotulo_id(pedido_id)
                if not pedido_id or pedido_id != pedido_id.strip():
                    erros.append(f"linha {n}: pedido_id vazio ou com espaços nas bordas")
                    continue
                # PR-2: nada é arredondado nem descartado em silêncio.
                if not RE_VALOR.fullmatch(valor):
                    erros.append(f"linha {n}: pedido_id={rid}: valor fora do formato 0.00 (PR-2)")
                elif len(valor) - 3 > MAX_DIGITOS_INTEIROS or int(valor.replace(".", "")) > MAX_CENTAVOS:
                    # BR-004 / RT-2: centavos que não cabem em INTEGER de 64 bits viram REAL no SQLite.
                    erros.append(
                        f"linha {n}: pedido_id={rid}: valor grande demais para centavos INTEGER (BR-004)"
                    )
                if not timestamp_valido(criado) or not timestamp_valido(atualizado):
                    erros.append(
                        f"linha {n}: pedido_id={rid}: criado_em_utc/atualizado_em_utc "
                        "fora do formato YYYY-MM-DDTHH:MM:SSZ"
                    )
                linhas.append(tuple(registro))
    except FileNotFoundError:
        raise ErroPipeline(f"CSV fonte não encontrado: {caminho}", EXIT_AMBIENTE) from None
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ErroPipeline(f"CSV ilegível ({type(exc).__name__})", EXIT_DADOS) from None
    except OSError as exc:
        # ORQ-001: diretório no lugar do arquivo, sem permissão, erro de E/S.
        raise ErroPipeline(
            f"CSV fonte não pôde ser lido ({type(exc).__name__}): {caminho}", EXIT_AMBIENTE
        ) from None
    if erros:
        listados = "\n  ".join(erros[:MAX_ERROS_LISTADOS])
        extra = len(erros) - MAX_ERROS_LISTADOS
        sufixo = f"\n  ... e mais {extra}" if extra > 0 else ""
        raise ErroPipeline(f"{len(erros)} registro(s) inválido(s) no CSV:\n  {listados}{sufixo}", EXIT_DADOS)
    return linhas


def arquivos_sql(pasta_sql):
    return sorted(glob.glob(os.path.join(BASE, pasta_sql, "**", "*.sql"), recursive=True))


def remover(caminho):
    for sufixo in ("", "-journal", "-wal", "-shm"):
        try:
            os.remove(caminho + sufixo)
        except FileNotFoundError:
            pass


def adquirir_lock(destino):
    """ORQ-005: um build por destino. Devolve o descritor; o lock cai quando o processo termina."""
    caminho = destino + ".lock"
    try:
        # SEC-010: O_NOFOLLOW; um .lock que é symlink (pendurado ou não) não cria nem abre o alvo.
        fd = os.open(caminho, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ErroPipeline(
                f"o lock é um symlink, recusado (SEC-010): {caminho}; nada foi executado", EXIT_AMBIENTE
            ) from None
        raise ErroPipeline(f"não foi possível abrir o lock ({type(exc).__name__}): {caminho}", EXIT_AMBIENTE) from None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        os.close(fd)
        if exc.errno in (errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES):
            raise ErroPipeline(
                f"outra execução do pipeline está em andamento para este banco (lock: {caminho}); "
                "nada foi executado",
                EXIT_AMBIENTE,
            ) from None
        raise ErroPipeline(f"falha ao travar o lock ({type(exc).__name__}): {caminho}", EXIT_AMBIENTE) from None
    return fd


def remover_orfaos(destino):
    """ORQ-003: com o lock na mão, nenhum `.<banco>.tmp-*` pertence a uma execução viva."""
    diretorio = os.path.dirname(destino) or "."
    padrao = os.path.join(glob.escape(diretorio), glob.escape("." + os.path.basename(destino) + ".tmp-") + "*")
    removidos = 0
    for caminho in glob.glob(padrao):
        try:
            os.remove(caminho)
            removidos += 1
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise ErroPipeline(
                f"não foi possível remover temporário órfão ({type(exc).__name__}): {caminho}", EXIT_AMBIENTE
            ) from None
    if removidos:
        print(f"temporários órfãos removidos: {removidos}")


def lista(ids):
    texto = ", ".join(rotulo_id(i) for i in ids[:MAX_ERROS_LISTADOS])
    extra = len(ids) - MAX_ERROS_LISTADOS
    return texto + (f" ... e mais {extra}" if extra > 0 else "")


def barreira_status(conn):
    fora = [r[0] for r in conn.execute(SQL_STATUS_FORA_DOMINIO)]
    if fora:
        raise ErroPipeline(
            # Não lista os valores válidos nem o recebido: um status inválido pode ser prefixo de um
            # válido e a saída não deve repetir conteúdo da fonte (só pedido_id).
            "status fora do domínio de BR-009 depois de UPPER(TRIM), ou vazio, "
            f"nos pedido_id: {lista(fora)} (PR-13); nada foi publicado",
            EXIT_DADOS,
        )


def barreira_empate_raw(conn):
    empates = [r[0] for r in conn.execute(SQL_EMPATES_RAW)]
    if empates:
        raise ErroPipeline(
            "empate conflitante de versões (mesmo atualizado_em_utc, conteúdo diferente) "
            f"nos pedido_id: {lista(empates)} (BR-012); nada foi publicado",
            EXIT_EMPATE,
        )


def barreira_duplicata_stg(conn):
    duplicados = [r[0] for r in conn.execute(SQL_DUPLICATAS_STG)]
    if duplicados:
        raise ErroPipeline(
            "stg_pedidos com mais de uma linha por pedido_id (deduplicação da stg falhou ou empate "
            f"não detectado no raw) nos pedido_id: {lista(duplicados)} (BR-003/BR-012); nada foi publicado",
            EXIT_EMPATE,
        )


def barreira_tipos(conn):
    stg = [r[0] for r in conn.execute(SQL_TIPO_STG)]
    if stg:
        raise ErroPipeline(
            "valor_centavos não convertido para INTEGER (valor grande demais ou inválido) "
            f"nos pedido_id: {lista(stg)} (BR-004/PR-2); nada foi publicado",
            EXIT_DADOS,
        )
    fct = [r[0] for r in conn.execute(SQL_TIPO_FCT)]
    if fct:
        raise ErroPipeline(
            f"fct_vendas_diarias com total fora do tipo INTEGER nos dias: {lista(fct)} (BR-004); "
            "nada foi publicado",
            EXIT_DADOS,
        )
    (dim,) = conn.execute(SQL_TIPO_DIM).fetchone()
    if dim:
        raise ErroPipeline(
            f"dim_clientes com {dim} linha(s) fora do tipo INTEGER (BR-004); nada foi publicado", EXIT_DADOS
        )


def construir_e_publicar(destino, linhas, salt, pasta_sql):
    """Build atômico: trabalha num arquivo temporário e só troca se tudo der certo."""
    diretorio = os.path.dirname(destino) or "."
    if not os.path.isdir(diretorio):
        raise ErroPipeline(f"diretório do banco não existe: {diretorio}", EXIT_AMBIENTE)
    lock_fd = adquirir_lock(destino)
    tmp = None
    conn = None
    publicado = False
    try:
        remover_orfaos(destino)
        fd, tmp = tempfile.mkstemp(
            prefix="." + os.path.basename(destino) + ".tmp-", suffix=".db", dir=diretorio
        )
        os.close(fd)
        conn = sqlite3.connect(tmp)
        if os.path.exists(destino):
            # Preserva objetos que não são deste pipeline; os nossos são recriados abaixo.
            origem = sqlite3.connect(Path(destino).resolve().as_uri() + "?mode=ro", uri=True)
            try:
                origem.backup(conn)
            finally:
                origem.close()
        conn.create_function("hmac_cliente", 1, criar_hmac_cliente(salt), deterministic=True)

        # 1. raw: recarga por SUBSTITUIÇÃO (idempotente), cópia fiel do CSV + controle de carga.
        conn.executescript(SQL_RAW)
        conn.executemany(SQL_INSERE_RAW, linhas)
        conn.execute(SQL_INSERE_CTL, (len(linhas),))
        conn.commit()
        print(f"raw_pedidos: {len(linhas)} linhas (recarga por substituição)")
        barreira_status(conn)
        barreira_empate_raw(conn)

        # 2. transformações
        for caminho in arquivos_sql(pasta_sql):
            with open(caminho, encoding="utf-8") as fh:
                conn.executescript(fh.read())
            print(f"ok: {os.path.relpath(caminho, BASE)}")

        # 3. barreiras antes de publicar
        barreira_duplicata_stg(conn)
        barreira_tipos(conn)
        conn.commit()
        conn.close()
        conn = None

        # 4. publicação atômica (o arquivo herda o 0600 do mkstemp, de propósito: CPF no raw/stg)
        os.replace(tmp, destino)
        publicado = True
        print(f"publicado: {os.path.relpath(destino, BASE) if destino.startswith(BASE) else destino}")
    except sqlite3.Error as exc:
        raise ErroPipeline(f"falha no build ({type(exc).__name__}: {exc}); nada foi publicado", EXIT_BUILD) from None
    except OSError as exc:
        if publicado:  # não acontece hoje (nada de E/S depois do replace), mas a mensagem não pode mentir
            raise ErroPipeline(f"falha de E/S depois de publicar ({type(exc).__name__})", EXIT_BUILD) from None
        raise ErroPipeline(
            f"falha de E/S no build ({type(exc).__name__}: {exc.strerror or exc}); nada foi publicado", EXIT_BUILD
        ) from None
    finally:
        if conn is not None:
            conn.close()
        if tmp is not None and os.path.exists(tmp):
            remover(tmp)
        os.close(lock_fd)


def imprimir_resumo(destino, data_inicio):
    conn = sqlite3.connect(Path(destino).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        if data_inicio is None:
            cursor = conn.execute(SQL_RESUMO_TUDO)
        else:
            cursor = conn.execute(SQL_RESUMO_DESDE, (data_inicio,))
        for linha in cursor:
            print(linha)
    finally:
        conn.close()


def main():
    try:
        # Validações de ambiente e da fonte: nada aqui abre ou cria o banco (PB-3).
        salt = obter_salt()
        data_inicio = obter_data_inicio()
        cfg = ler_config()
        destino = destino_real("PIPELINE_DB", cfg["banco"])
        fonte = caminho_de("PIPELINE_CSV", cfg["fonte_csv"])
        linhas = ler_csv(fonte)

        construir_e_publicar(destino, linhas, salt, cfg["pasta_sql"])
    except ErroPipeline as exc:
        print(mascarar(f"ERRO: {exc}"), file=sys.stderr)
        sys.exit(exc.codigo)

    # ORQ-001: o banco já foi publicado; falha só no resumo não transforma o build em falha.
    try:
        imprimir_resumo(destino, data_inicio)
    except (sqlite3.Error, OSError) as exc:
        print(
            f"AVISO: banco publicado com sucesso, mas o resumo não pôde ser impresso ({type(exc).__name__})",
            file=sys.stderr,
        )
    sys.exit(EXIT_OK)


if __name__ == "__main__":
    main()
