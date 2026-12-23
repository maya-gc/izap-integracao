"""Confere a integração em um PostgreSQL de verdade, sem AWS. Rodar: python testes.py

Os códigos (RF, RNF, RS) são os de docs/requisitos.md.
"""
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from time import monotonic
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent / "local"))
import psycopg
from ambiente import EMPRESAS, RAIZ, Ambiente, conector_mcp, funcoes
from openpyxl import load_workbook
from servidor import criar, evento

import banco
import calculo
import mensagens
import relatorio
from ferramentas import FERRAMENTAS, executar

DISTRIBUIDORA, CLINICA = EMPRESAS.values()


def setUpModule():
    global pasta, amb
    pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    amb = Ambiente(pasta.name)


def tearDownModule():
    amb.parar()
    pasta.cleanup()


def dados_de(usuario):
    with amb.como_aplicacao() as consultar:
        return banco.carregar(consultar, usuario)


def mcp(metodo, params=None, usuario=DISTRIBUIDORA, **cabecalhos):
    corpo = json.dumps({"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}})
    return conector_mcp.tratar(evento("POST", "/mcp", corpo, usuario, cabecalhos))


def usar(nome, **args):
    return json.loads(mcp("tools/call", {"name": nome, "arguments": args})["body"])


class Contas(unittest.TestCase):
    def test_rf01_antes_e_depois(self):
        r = funcoes.antes_e_depois({"usuario": DISTRIBUIDORA})
        self.assertEqual([(x["hoje"], x["com_split"]) for x in r["comparacao"]], [("R$ 1.000", "R$ 905"), ("R$ 0", "R$ 15.870"), ("R$ 5.466", "-R$ 1.906")])
        self.assertIn("R$ 7.404", r["o_que_fazer"][0])
        self.assertEqual(funcoes.antes_e_depois({"usuario": CLINICA})["split_afeta"], "não")

    def test_rf02_vendas_e_rf03_cobrancas(self):
        self.assertEqual(funcoes.resumo_vendas({"usuario": DISTRIBUIDORA})["total"], "R$ 536.458")
        r = funcoes.cobrancas_em_atraso({"usuario": DISTRIBUIDORA})
        self.assertEqual((r["total"], r["quantidade"], r["maiores"][0]["cliente"]), ("R$ 19.916", 5, "Bar do Tonho"))
        self.assertIn("Nenhuma mensagem foi enviada", r["aviso"])

    def test_rf04_excel(self):
        for usuario, graficos in ((DISTRIBUIDORA, 4), (CLINICA, 3)):
            for semanas in (4, 26):
                with self.subTest(usuario=usuario, semanas=semanas):
                    r = funcoes.gerar_relatorio_excel({"usuario": usuario, "argumentos": {"semanas": semanas}})
                    arquivo = amb.arquivos / r["arquivo"]
                    formulas, valores = load_workbook(arquivo), load_workbook(arquivo, data_only=True)
                    self.assertEqual(formulas.sheetnames, relatorio.ABAS)
                    self.assertEqual(sum(len(ws._charts) for ws in formulas), graficos)
                    vazias = [f"{ws.title}!{c.coordinate}" for ws in formulas for linha in ws for c in linha
                              if c.data_type == "f" and valores[ws.title][c.coordinate].value is None]
                    self.assertEqual(vazias, [])
                    r = calculo.antes_e_depois(dados_de(usuario), semanas)
                    self.assertAlmostEqual(valores["Antes e depois"]["C11"].value, r["depois"]["valor"], 4)

    def test_saldo_fecha_com_entradas_e_saidas(self):
        for usuario in EMPRESAS.values():
            p = calculo.projecao(dados_de(usuario), 26)
            soma = lambda campo: sum(x[campo] for x in p["linhas"])
            esperado = p["premissas"]["saldo"] + soma("a_receber") + soma("vendas_novas") - soma("compras") - soma("contas") - soma("imposto_sem_split")
            self.assertAlmostEqual(p["saldo_final"]["saldo_sem_split"], esperado, 4)

    def test_rf06_empresa_nova_sem_vendas(self):
        perfil, _, contas = dados_de(DISTRIBUIDORA)
        for nome in FERRAMENTAS:
            self.assertEqual(executar(nome, {}, (perfil, [], contas)), {"erro": mensagens.PADRAO["sem_vendas"]})

    def test_atraso_antigo_conta_na_cobranca_mas_nao_nas_vendas(self):
        perfil, vendas, contas = dados_de(DISTRIBUIDORA)
        antiga = {**vendas[0], "id": "V0", "data": date(2026, 1, 5), "vencimento": date(2026, 2, 5), "pago_em": None, "valor": 100.0}
        antes, depois = calculo.resumo_vendas((perfil, vendas, contas)), calculo.resumo_vendas((perfil, [antiga, *vendas], contas))
        self.assertEqual(depois["total"], antes["total"])
        self.assertAlmostEqual(depois["atrasado"], antes["atrasado"] + 100)


class Seguranca(unittest.TestCase):
    def test_rs01_cada_usuario_ve_so_a_propria_empresa(self):
        nomes = {}
        for usuario in EMPRESAS.values():
            perfil, vendas, _ = dados_de(usuario)
            nomes[usuario] = {v["cliente"] for v in vendas}
            with amb.como_aplicacao() as consultar:
                consultar("SELECT set_config('izap.usuario', :usuario, true)", usuario=usuario)
                for tabela in ("empresa", "comprador", "venda", "conta_a_pagar"):
                    coluna = "id" if tabela == "empresa" else "empresa_id"
                    self.assertEqual(len(consultar(f"SELECT DISTINCT {coluna} FROM izap.{tabela}")), 1, tabela)
        self.assertFalse(nomes[DISTRIBUIDORA] & nomes[CLINICA])

    def test_rs01_sem_usuario_valido_nada_aparece(self):
        for usuario in ("", "ninguem", "' OR '1'='1", f"{DISTRIBUIDORA}' --"):
            self.assertIn("erro", funcoes.resumo_vendas({"usuario": usuario}))
        with amb.como_aplicacao() as consultar:
            self.assertEqual(consultar("SELECT * FROM izap.venda"), [])

    def test_rs01_usuario_nao_passa_para_a_proxima_transacao(self):
        with psycopg.connect(amb.dono, user="izap_app", password="senhalocal") as c:
            c.execute("SELECT set_config('izap.usuario', %s, true)", [DISTRIBUIDORA])
            self.assertGreater(c.execute("SELECT count(*) FROM izap.venda").fetchone()[0], 0)
            c.commit()
            self.assertEqual(c.execute("SELECT count(*) FROM izap.venda").fetchone()[0], 0)

    def test_rs02_aplicacao_so_le(self):
        for sql in ("UPDATE izap.venda SET valor = 1", "DELETE FROM izap.venda", "SELECT * FROM izap.acesso", "INSERT INTO izap.acesso VALUES ('x', gen_random_uuid())",
                    "ALTER TABLE izap.venda DISABLE ROW LEVEL SECURITY", "SET ROLE postgres"):
            with self.subTest(sql), self.assertRaises(psycopg.errors.InsufficientPrivilege), amb.como_aplicacao() as consultar:
                consultar(sql)

    def test_rs02_toda_tabela_tem_regra_de_linha(self):
        with amb.como_dono() as consultar:
            sem = consultar("SELECT relname FROM pg_class WHERE relnamespace = 'izap'::regnamespace AND relkind = 'r' AND NOT relrowsecurity")
        self.assertEqual(sem, [])

    def test_venda_nao_aponta_para_comprador_de_outra_empresa(self):
        with self.assertRaises(psycopg.errors.ForeignKeyViolation), amb.como_dono() as consultar:
            consultar("INSERT INTO izap.venda SELECT e.id, 'X1', c.id, '2027-01-01', 10, 'Pix', '2027-01-01' FROM izap.empresa e "
                      "JOIN izap.comprador c ON c.empresa_id <> e.id LIMIT 1")

    def test_rs03_ia_nao_escolhe_a_empresa(self):
        for args in ({"empresa": "clinica"}, {"usuario": CLINICA}, {"semanas": 99}, {"semanas": "13"}, {"semanas": True}, {"semanas": None}):
            for nome in FERRAMENTAS:
                self.assertEqual(usar(nome, **args)["error"]["code"], -32602, (nome, args))

    def test_rs04_texto_de_cliente_nao_vira_formula(self):
        perfil, vendas, contas = dados_de(DISTRIBUIDORA)
        for v in vendas:
            v["mensagem_whatsapp"] = '=HYPERLINK("http://mal","clique")\x07'
            v["cliente"] = "+" + v["cliente"]
        perfil["nome"] = "../../=Empresa: teste?"
        with tempfile.TemporaryDirectory() as t:
            arquivo = Path(executar("gerar_relatorio_excel", {}, (perfil, vendas, contas), t)["arquivo"])
            self.assertEqual(arquivo.resolve().parent, Path(t).resolve())
            livro = load_workbook(arquivo)
            self.assertTrue(all(c.data_type != "f" for col in "CM" for c in livro["Base de vendas"][col]))
            self.assertTrue(all(c.data_type != "f" for col in "AE" for c in livro["Cobranças"][col]))
            livro.close()

    def test_rs05_registros_sem_dados_de_clientes(self):
        with self.assertLogs(level="INFO") as registros:
            usar("cobrancas_em_atraso")
        texto = " ".join(registros.output)
        self.assertIn('"resultado": "ok"', texto)
        self.assertNotRegex(texto, r"Tonho|R\$|" + DISTRIBUIDORA)

    def test_rs06_falha_interna_nao_revela_detalhes(self):
        with mock.patch.object(funcoes, "abrir_banco", side_effect=RuntimeError("senha secreta")), self.assertLogs(level="ERROR") as registros:
            r = usar("resumo_vendas")["result"]
        self.assertTrue(r["isError"])
        self.assertNotIn("secreta", json.dumps(r) + " ".join(registros.output))


class Conector(unittest.TestCase):
    def test_rf05_conversa_mcp_por_http(self):
        servidor = criar(DISTRIBUIDORA, porta=0)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{servidor.server_port}/mcp"

        def pedir(metodo, **params):
            corpo = json.dumps({"jsonrpc": "2.0", "id": 7, "method": metodo, "params": params}).encode()
            with urllib.request.urlopen(urllib.request.Request(url, corpo, {"content-type": "application/json"}), timeout=20) as r:
                return json.load(r)["result"]
        try:
            self.assertEqual(pedir("initialize", protocolVersion="2025-06-18")["protocolVersion"], "2025-06-18")
            self.assertEqual({t["name"] for t in pedir("tools/list")["tools"]}, set(FERRAMENTAS))
            r = pedir("tools/call", name="antes_e_depois", arguments={})
            self.assertEqual(r["structuredContent"]["alerta"], "Com split, falta dinheiro na semana de 09/08.")
            with self.assertRaises(urllib.error.HTTPError) as erro:
                urllib.request.urlopen(url, timeout=20)
            self.assertEqual(erro.exception.code, 405)
        finally:
            servidor.shutdown()
            servidor.server_close()

    def test_pedidos_invalidos(self):
        for corpo, status in (("{", 400), ("[]", 400), ('{"method": 1}', 400), ('{"id":1,"method":"ping","params":[1]}', 400), ('{"method":"notifications/initialized"}', 202)):
            self.assertEqual(conector_mcp.tratar(evento("POST", "/mcp", corpo, DISTRIBUIDORA))["statusCode"], status, corpo)
        self.assertEqual(json.loads(mcp("outro")["body"])["error"]["code"], -32601)
        self.assertEqual(json.loads(mcp("tools/call", {"name": ["x"]})["body"])["error"]["code"], -32602)

    def test_rs07_origem_e_descoberta_do_login(self):
        with mock.patch.dict(os.environ, ORIGENS="https://chatgpt.com,https://claude.ai", EMISSOR="https://login"):
            self.assertEqual(mcp("ping", Origin="https://mal.example")["statusCode"], 403)
            self.assertEqual(mcp("ping", Origin="https://claude.ai")["statusCode"], 200)
            r = conector_mcp.tratar(evento("GET", "/.well-known/oauth-protected-resource", "", ""))
            self.assertEqual(json.loads(r["body"])["authorization_servers"], ["https://login"])


class Aws(unittest.TestCase):
    """Partes que falam com a AWS, com clientes falsos."""

    def test_data_api_confirma_ou_desfaz(self):
        api = mock.Mock()
        api.exceptions.DatabaseResumingException = type("Pausado", (Exception,), {})
        api.begin_transaction.side_effect = [api.exceptions.DatabaseResumingException(), {"transactionId": "t"}] * 2
        api.execute_statement.return_value = {"formattedRecords": '[{"n": 1}]'}
        with mock.patch.dict(os.environ, CLUSTER_ARN="c", SEGREDO_ARN="s"), mock.patch("banco.time.sleep"):
            with banco.data_api(api) as consultar:
                self.assertEqual(consultar("SELECT :a, :b", a="x", b=2), [{"n": 1}])
            self.assertEqual(api.execute_statement.call_args.kwargs["parameters"], [{"name": "a", "value": {"stringValue": "x"}}, {"name": "b", "value": {"longValue": 2}}])
            api.commit_transaction.assert_called_once()
            with self.assertRaises(ZeroDivisionError), banco.data_api(api):
                raise ZeroDivisionError
            api.rollback_transaction.assert_called_once()

    def test_paginas_grandes(self):
        with mock.patch.object(banco, "PAGINA", 50):
            self.assertEqual(len(dados_de(DISTRIBUIDORA)[1]), 162)

    def test_rf07_mensagens_do_s3_com_reserva(self):
        with mock.patch.dict(os.environ, BUCKET_MENSAGENS="b"):
            for resposta, esperado in (({"mes_incompleto": "Novo texto."}, "Novo texto."), ({"mes_incompleto": "{errado}"}, mensagens.PADRAO["mes_incompleto"]),
                                       (OSError(), mensagens.PADRAO["mes_incompleto"])):
                with mock.patch.dict(mensagens._cache, ate=0.0, textos=mensagens.PADRAO), mock.patch.object(mensagens, "_buscar", side_effect=[resposta]):
                    self.assertEqual(mensagens.texto("mes_incompleto"), esperado)

    def test_template_aponta_para_funcoes_que_existem(self):
        template = (RAIZ / "infra" / "template.yaml").read_text(encoding="utf-8")
        usados = set(re.findall(r"Handler: (\w+)\.(\w+)", template))
        self.assertEqual(usados, {("conector_mcp", "tratar"), *(("funcoes", f) for f in FERRAMENTAS)})
        self.assertTrue(all(callable(getattr({"funcoes": funcoes, "conector_mcp": conector_mcp}[m], f)) for m, f in usados))


class Desempenho(unittest.TestCase):
    def test_rnf01_excel_com_10_mil_vendas(self):
        perfil, vendas, contas = dados_de(DISTRIBUIDORA)
        muitas = [{**v, "id": f"{v['id']}-{i}"} for i in range(62) for v in vendas]
        inicio = monotonic()
        with tempfile.TemporaryDirectory() as t:
            executar("gerar_relatorio_excel", {}, (perfil, sorted(muitas, key=lambda v: v["data"]), contas), t)
        segundos = monotonic() - inicio
        print(f"excel_10_mil={segundos:.1f}")
        self.assertLess(segundos, 12)


if __name__ == "__main__":
    unittest.main()
