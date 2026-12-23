"""Confere o projeto sem internet e sem IA. Rodar: python testes.py"""
import tempfile
import unittest

from openpyxl import load_workbook

import calculo
import relatorio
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


if __name__ == "__main__":
    unittest.main()
