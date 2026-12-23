"""Servidor MCP: leva as mesmas ferramentas para o ChatGPT ou o Claude.

ChatGPT:     python servidor_mcp.py           ->  http://localhost:8000/mcp
Claude Code: python servidor_mcp.py --stdio   (veja como conectar no README)
Só tem dados fictícios e não tem login. Não use com dados reais.
"""
import sys
from typing import Literal

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

import ferramentas as f

Empresa = Literal["distribuidora", "clinica"]
LEITURA = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
GRAVA = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)

mcp = MCPServer("iZap Caixa (protótipo)", instructions=(
    "Ferramentas da iZap para um lojista, com dados fictícios. Copie os valores e não calcule. "
    "Em antes_e_depois, mostre a comparacao como tabela Hoje x Com split, depois o alerta e a primeira ação. "
    "Seja breve e ofereça o Excel para os detalhes. Não recomende regime tributário."))


def descricao(nome):
    return f.FERRAMENTAS[nome][1]


@mcp.tool(description=descricao("antes_e_depois"), annotations=LEITURA)
def antes_e_depois(empresa: Empresa = "distribuidora") -> dict:
    return f.executar("antes_e_depois", {}, empresa)


@mcp.tool(description=descricao("resumo_vendas"), annotations=LEITURA)
def resumo_vendas(empresa: Empresa = "distribuidora") -> dict:
    return f.executar("resumo_vendas", {}, empresa)


@mcp.tool(description=descricao("cobrancas_em_atraso"), annotations=LEITURA)
def cobrancas_em_atraso(empresa: Empresa = "distribuidora") -> dict:
    return f.executar("cobrancas_em_atraso", {}, empresa)


@mcp.tool(description=descricao("gerar_relatorio_excel") + " O arquivo fica no computador que roda este servidor.", annotations=GRAVA)
def gerar_relatorio_excel(empresa: Empresa = "distribuidora", semanas: int = 13) -> dict:
    return f.executar("gerar_relatorio_excel", {"semanas": semanas}, empresa)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        mcp.run("stdio")
    else:
        mcp.run("streamable-http", host="127.0.0.1", port=8000)
