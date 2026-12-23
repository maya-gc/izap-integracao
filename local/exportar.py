"""Exporta as respostas da integração para o projeto de exibição, que não calcula nada.

python local/exportar.py ..\\izap-exibicao\\dados.json
"""
import base64
import json
import sys
import tempfile
from pathlib import Path

from ambiente import EMPRESAS, Ambiente, funcoes

import banco
import calculo


def exportar(ambiente):
    saida = {}
    for nome, usuario in EMPRESAS.items():
        respostas = {f: getattr(funcoes, f)({"usuario": usuario}) for f in ("antes_e_depois", "resumo_vendas", "cobrancas_em_atraso", "gerar_relatorio_excel")}
        excel = respostas["gerar_relatorio_excel"]
        del excel["link"], excel["link_vale_minutos"]
        with ambiente.como_aplicacao() as consultar:
            dados = banco.carregar(consultar, usuario)
        p, contas = calculo.projecao(dados), dados[2]
        saida[nome] = {
            "nome": dados[0]["nome"], "setor": dados[0]["setor"], "respostas": respostas,
            "vendas_por_mes": calculo.resumo_vendas(dados)["por_mes"], "saldo": p["premissas"]["saldo"], "recuperacao": p["recuperacao"],
            "semanas": p["linhas"], "contas": contas,
            "excel": base64.b64encode((ambiente.arquivos / excel["arquivo"]).read_bytes()).decode(),
        }
    return saida


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
        ambiente = Ambiente(pasta)
        try:
            texto = json.dumps(exportar(ambiente), ensure_ascii=False, default=str, indent=1)
        finally:
            ambiente.parar()
    Path(sys.argv[1]).write_text(texto + "\n", encoding="utf-8", newline="\n")
    print("Exportado:", sys.argv[1])
