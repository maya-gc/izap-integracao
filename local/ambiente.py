"""Roda a integração neste computador: PostgreSQL embutido no lugar do Aurora e uma pasta no lugar do S3."""
import csv
import json
import logging
import re
import shutil
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import pixeltable_pgserver as pgserver
import psycopg
from psycopg.rows import dict_row

RAIZ = Path(__file__).parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "banco")]
import conector_mcp  # noqa: E402
import funcoes  # noqa: E402
from aplicar import aplicar  # noqa: E402

logging.getLogger("pixeltable_pgserver").setLevel(logging.WARNING)
EMPRESAS = {"distribuidora": "usuario-distribuidora", "clinica": "usuario-clinica"}


def _consultar(conexao, observar=None):
    def consultar(sql, **p):
        cursor = conexao.execute(re.sub(r"(?<!:):([a-z]+)", r"%(\1)s", sql), p) if p else conexao.execute(sql)
        linhas = cursor.fetchall() if cursor.description else []
        if observar:
            observar(sql, len(linhas))
        return linhas
    return consultar


def semear(consultar, pasta, usuario):
    """Carrega uma empresa de exemplo a partir dos arquivos em local/dados."""
    ler = lambda nome: csv.DictReader((pasta / nome).read_text(encoding="utf-8-sig").splitlines(), delimiter=";")
    p = json.loads((pasta / "empresa.json").read_text(encoding="utf-8"))
    empresa = consultar("INSERT INTO izap.empresa (nome, setor, regime, saldo_inicial, compras_pct, aliquota, data_referencia, demonstracao) VALUES "
                        "(:nome, :setor, :regime, :saldo, :compras, :aliquota, :dia, true) RETURNING id", nome=p["nome"], setor=p["setor"],
                        regime=p["regime"], saldo=p["saldo_inicial"], compras=p["compras_pct"], aliquota=p["aliquota"],
                        dia=date.fromisoformat(p["data_referencia"]))[0]["id"]
    consultar("INSERT INTO izap.acesso (usuario, empresa_id) VALUES (:usuario, :empresa)", usuario=usuario, empresa=empresa)
    compradores = {}
    for v in ler("vendas.csv"):
        quem = v["cliente"], v["tipo"]
        if quem not in compradores:
            compradores[quem] = consultar("INSERT INTO izap.comprador (empresa_id, nome, tipo) VALUES (:empresa, :nome, :tipo) RETURNING id",
                                          empresa=empresa, nome=quem[0], tipo=quem[1])[0]["id"]
        consultar("INSERT INTO izap.venda VALUES (:empresa, :codigo, :comprador, :data, :valor, :meio, :vencimento, :pago, :mensagem)",
                  empresa=empresa, codigo=v["id"], comprador=compradores[quem], data=v["data"], valor=v["valor"].replace(",", "."), meio=v["meio"],
                  vencimento=v["vencimento"], pago=v["pago_em"] or None, mensagem=v["mensagem_whatsapp"])
    for c in ler("contas_a_pagar.csv"):
        consultar("INSERT INTO izap.conta_a_pagar (empresa_id, descricao, vencimento, valor) VALUES (:empresa, :descricao, :vencimento, :valor)",
                  empresa=empresa, descricao=c["descricao"], vencimento=c["vencimento"], valor=c["valor"].replace(",", "."))
    return empresa


class Ambiente:
    observar = None  # ao_vivo.py usa para mostrar cada consulta

    def __init__(self, pasta):
        """`pasta` recebe um banco novo; se já existir um dentro dela, ele é reaproveitado."""
        self.pasta = Path(pasta)
        novo = not (self.pasta / "banco" / "PG_VERSION").exists()
        self.arquivos = self.pasta / "arquivos"
        self.arquivos.mkdir(parents=True, exist_ok=True)
        self.servidor = pgserver.get_server(self.pasta / "banco", cleanup_mode="stop")
        self.dono = self.servidor.get_uri()
        if novo:
            with self.como_dono() as consultar:
                aplicar(consultar, "senhalocal")
                for nome, usuario in EMPRESAS.items():
                    semear(consultar, RAIZ / "local" / "dados" / nome, usuario)
        funcoes.abrir_banco, funcoes.guardar_excel = self.como_aplicacao, self._guardar
        conector_mcp.chamar = lambda nome, evento: getattr(funcoes, nome)(evento)

    @contextmanager
    def como_dono(self):
        with psycopg.connect(self.dono, row_factory=dict_row) as c:
            yield _consultar(c, self.observar)

    @contextmanager
    def como_aplicacao(self, silencio=False):
        """O mesmo usuário restrito que as funções usam na AWS."""
        with psycopg.connect(self.dono, user="izap_app", password="senhalocal", row_factory=dict_row) as c:
            yield _consultar(c, None if silencio else self.observar)

    def _guardar(self, caminho):
        destino = self.arquivos / caminho.name
        shutil.copy(caminho, destino)
        return destino.as_uri()

    def parar(self):
        self.servidor.cleanup()
