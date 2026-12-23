"""Confere o projeto sem internet e sem IA. Rodar: python testes.py"""
import asyncio
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import requests
from openpyxl import load_workbook
from rich.cells import cell_len
from rich.console import Console

import calculo
import relatorio
import tela
from ferramentas import FERRAMENTAS, executar
from ia import Assistente


class Testes(unittest.TestCase):
    def test_empresas_recebem_respostas_diferentes(self):
        self.assertEqual(executar("antes_e_depois", {}, "distribuidora")["split_afeta"], "sim")
        clinica = executar("antes_e_depois", {}, "clinica")
        self.assertEqual(clinica["split_afeta"], "não")
        self.assertTrue(all(x["hoje"] == x["com_split"] for x in clinica["comparacao"]))

    def test_split_reduz_e_cobranca_melhora_o_caixa(self):
        m = calculo.projecao("distribuidora")["menor_saldo"]
        self.assertLess(m["saldo_com_split"]["valor"], m["saldo_sem_split"]["valor"])
        self.assertGreater(m["saldo_split_cobranca"]["valor"], m["saldo_com_split"]["valor"])

    def test_excel(self):
        for empresa, graficos in (("distribuidora", 4), ("clinica", 3)):
            with self.subTest(empresa), tempfile.TemporaryDirectory() as pasta:
                arquivo = executar("gerar_relatorio_excel", {}, empresa, pasta)["arquivo"]
                formulas, valores = load_workbook(arquivo), load_workbook(arquivo, data_only=True)
                self.assertEqual(formulas.sheetnames, relatorio.ABAS)
                self.assertEqual(sum(len(ws._charts) for ws in formulas), graficos)
                for ws in formulas:
                    for linha in ws.iter_rows():
                        for c in linha:
                            if isinstance(c.value, str) and c.value.startswith("="):
                                self.assertIsNotNone(valores[ws.title][c.coordinate].value, f"{ws.title}!{c.coordinate} sem valor")
                r = calculo.antes_e_depois(empresa)
                self.assertAlmostEqual(valores["Antes e depois"]["B11"].value, r["hoje"]["valor"], 4)
                self.assertAlmostEqual(valores["Antes e depois"]["C11"].value, r["depois"]["valor"], 4)
                formulas.close()
                valores.close()

    def test_atalhos_chamam_a_ferramenta_certa(self):
        from cli import ATALHOS
        with tempfile.TemporaryDirectory() as pasta:
            for numero, esperada in zip("1234", FERRAMENTAS):
                chamadas = []
                Assistente("distribuidora", "demo", pasta=pasta, ao_chamar=lambda n, _: chamadas.append(n)).perguntar(ATALHOS[numero])
                self.assertEqual(chamadas, [esperada])

    def test_servidor_mcp_tem_as_mesmas_ferramentas(self):
        import servidor_mcp
        for nome in FERRAMENTAS:
            self.assertTrue(callable(getattr(servidor_mcp, nome)))

    def test_erro_vira_texto(self):
        self.assertIn("erro", executar("resumo_vendas", {}, "nao_existe"))

    def test_semanas_ficam_entre_4_e_26(self):
        for pedido, usado in ((3, 4), (13, 13), (27, 26)):
            self.assertEqual(calculo.projecao("distribuidora", pedido)["semanas"], usado)

    def test_quadros_alinhados_e_com_acentos(self):
        for empresa in ("distribuidora", "clinica"):
            for numero, nome in zip("1234", FERRAMENTAS):
                with self.subTest(empresa=empresa, tela=numero), tempfile.TemporaryDirectory() as pasta:
                    saida = io.StringIO()
                    with mock.patch.object(tela, "console", Console(file=saida, width=100, highlight=False, legacy_windows=False)):
                        tela.mostrar(nome, executar(nome, {}, empresa, pasta))
                    linhas = saida.getvalue().splitlines()
                    self.assertEqual({cell_len(x) for x in linhas}, {tela.LARGURA})
                    self.assertEqual((linhas[0][0], linhas[0][-1], linhas[-1][0], linhas[-1][-1]), tuple("╭╮╰╯"))
                    self.assertTrue(all(x[0] == x[-1] == "│" for x in linhas[1:-1]))
                    self.assertNotRegex(saida.getvalue(), "Ã|�")

    def test_terminal_de_ponta_a_ponta(self):
        cli = Path(__file__).with_name("cli.py")
        with tempfile.TemporaryDirectory() as pasta:
            for args, esperado in ((["1"], "O imposto total não muda"), (["--empresa", "clinica", "1"], "Nada muda para você"),
                                   (["4"], "Excel pronto")):
                with self.subTest(args):
                    r = subprocess.run([sys.executable, str(cli), "--ia", "demo", "--pasta", pasta, *args],
                                       capture_output=True, encoding="utf-8", timeout=60)
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertIn(esperado, r.stdout)
            self.assertEqual(len(list(Path(pasta).glob("*.xlsx"))), 1)

    def test_servidor_mcp_responde(self):
        import servidor_mcp
        self.assertEqual({t.name for t in asyncio.run(servidor_mcp.mcp.list_tools())}, set(FERRAMENTAS))
        r = asyncio.run(servidor_mcp.mcp.call_tool("resumo_vendas", {"empresa": "clinica"}))
        self.assertEqual(json.loads(r.content[0].text), executar("resumo_vendas", {}, "clinica"))

    def test_claude_chama_ferramenta_e_responde(self):
        bloco = SimpleNamespace(type="tool_use", id="t1", name="resumo_vendas", input={})
        respostas = [SimpleNamespace(stop_reason="tool_use", content=[bloco]),
                     SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Pronto.")])]
        with mock.patch("anthropic.Anthropic") as api:
            api.return_value.messages.create.side_effect = respostas
            ia = Assistente("distribuidora", "claude")
            self.assertEqual(ia.perguntar("Como estão minhas vendas?"), "Pronto.")
        resultado = ia.historico[2]["content"][0]
        self.assertEqual(resultado["tool_use_id"], "t1")
        self.assertEqual(json.loads(resultado["content"]), executar("resumo_vendas", {}, "distribuidora"))

    def test_ollama_chama_ferramenta_e_esconde_o_raciocinio(self):
        mensagens = [{"role": "assistant", "tool_calls": [{"function": {"name": "resumo_vendas", "arguments": {}}}]},
                     {"role": "assistant", "content": "<think>rascunho</think>Pronto."}]
        respostas = [mock.Mock(status_code=200, **{"json.return_value": {"message": m}}) for m in mensagens]
        with mock.patch("ia.requests.post", side_effect=respostas):
            ia = Assistente("distribuidora", "ollama")
            self.assertEqual(ia.perguntar("Como estão minhas vendas?"), "Pronto.")
        self.assertEqual(json.loads(ia.historico[2]["content"]), executar("resumo_vendas", {}, "distribuidora"))

    def test_falha_da_ia_nao_deixa_conversa_pela_metade(self):
        with mock.patch("ia.requests.post", side_effect=requests.ConnectionError):
            ia = Assistente("distribuidora", "ollama")
            with self.assertRaises(requests.ConnectionError):
                ia.perguntar("Oi")
        self.assertEqual(ia.historico, [])


if __name__ == "__main__":
    unittest.main()
