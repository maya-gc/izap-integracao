"""Leitura dos dados do cliente no PostgreSQL (Aurora, pela Data API).

O código informa só o usuário do login. Quem decide a empresa e o que ele pode ver é o banco
(função empresa_atual e regras de linha em banco/001_esquema.sql).
"""
import json
import os
import time
from contextlib import contextmanager
from datetime import date

from calculo import inicio_periodo

PAGINA = 1000  # a Data API limita cada resposta a 1 MiB

PERFIL = """SELECT nome, setor, regime, demonstracao, CAST(saldo_inicial AS text) AS saldo_inicial,
  CAST(compras_pct AS text) AS compras_pct, CAST(aliquota AS text) AS aliquota,
  CAST(COALESCE(data_referencia, CAST(now() AT TIME ZONE 'America/Sao_Paulo' AS date)) AS text) AS hoje
  FROM izap.empresa"""
VENDAS = """SELECT v.codigo AS id, CAST(v.data AS text) AS data, c.nome AS cliente, c.tipo, CAST(v.valor AS text) AS valor,
  v.meio, CAST(v.vencimento AS text) AS vencimento, CAST(v.pago_em AS text) AS pago_em, v.mensagem AS mensagem_whatsapp
  FROM izap.venda v JOIN izap.comprador c ON c.empresa_id = v.empresa_id AND c.id = v.comprador_id
  WHERE v.data >= CAST(:desde AS date) OR v.pago_em IS NULL
  ORDER BY v.data, v.codigo LIMIT :limite OFFSET :pulo"""
CONTAS = """SELECT descricao, CAST(vencimento AS text) AS vencimento, CAST(valor AS text) AS valor
  FROM izap.conta_a_pagar WHERE vencimento >= CAST(:hoje AS date) ORDER BY vencimento, id LIMIT :limite OFFSET :pulo"""


def _dia(texto):
    return date.fromisoformat(texto) if texto else None


def _paginas(consultar, sql, **p):
    pulo = 0
    while True:
        linhas = consultar(sql, limite=PAGINA, pulo=pulo, **p)
        yield from linhas
        if len(linhas) < PAGINA:
            return
        pulo += PAGINA


def carregar(consultar, usuario):
    """Devolve (perfil, vendas, contas) da empresa do usuário. `consultar` já está em uma transação."""
    consultar("SELECT set_config('izap.usuario', :usuario, true)", usuario=usuario)
    perfis = consultar(PERFIL)
    if len(perfis) != 1:
        raise PermissionError("usuário sem empresa")
    perfil = perfis[0]
    perfil.update({k: float(perfil[k]) for k in ("saldo_inicial", "compras_pct", "aliquota")}, hoje=_dia(perfil["hoje"]))
    vendas = [{**v, "valor": float(v["valor"]), **{k: _dia(v[k]) for k in ("data", "vencimento", "pago_em")}}
              for v in _paginas(consultar, VENDAS, desde=str(inicio_periodo(perfil["hoje"])))]
    contas = [{**c, "valor": float(c["valor"]), "vencimento": _dia(c["vencimento"])}
              for c in _paginas(consultar, CONTAS, hoje=str(perfil["hoje"]))]
    return perfil, vendas, contas


def _parametro(nome, v):
    return {"name": nome, "value": {"longValue": v} if isinstance(v, int) else {"stringValue": v}}


@contextmanager
def data_api(cliente=None, segredo=None):
    """Abre uma transação na Data API e entrega a função consultar(sql, **parametros)."""
    if cliente is None:
        import boto3
        cliente = boto3.client("rds-data")
    alvo = {"resourceArn": os.environ["CLUSTER_ARN"], "secretArn": segredo or os.environ["SEGREDO_ARN"]}
    for tentativa in range(5):
        try:
            transacao = cliente.begin_transaction(**alvo, database="izap")["transactionId"]
            break
        except cliente.exceptions.DatabaseResumingException:  # banco pausado para economizar
            if tentativa == 4:
                raise
            time.sleep(4)

    def consultar(sql, **p):
        r = cliente.execute_statement(**alvo, database="izap", transactionId=transacao, sql=sql, formatRecordsAs="JSON",
                                      parameters=[_parametro(k, v) for k, v in p.items()])
        return json.loads(r.get("formattedRecords") or "[]")
    try:
        yield consultar
    except BaseException:
        cliente.rollback_transaction(**alvo, transactionId=transacao)
        raise
    cliente.commit_transaction(**alvo, transactionId=transacao)
