"""Cria demo/izap-demo.html, a simulação de chat usada na apresentação.

Todo número vem do projeto (ferramentas.py e calculo.py). Rode de novo se mudar os dados:
    .venv\\Scripts\\python.exe gerar_demo.py
"""
import base64
import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import load_workbook

import calculo
from calculo import brl
from ferramentas import executar

PASTA = Path(__file__).parent / "demo"
NOMES_MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
LINHAS_PREVIA = 16


def _celula(c):
    v, formato = c.value, c.number_format
    if v is None:
        return ""
    if isinstance(v, datetime):
        return f"{v:%d/%m/%Y}" if "dd" in formato else f"{v:%m/%Y}"
    if isinstance(v, (int, float)):
        if "%" in formato:
            return f"{v:.1%}".replace(".", ",")
        return brl(v) if "R$" in formato else f"{v:g}"
    return str(v)


def _previa(caminho):
    """As primeiras linhas de cada aba, com os valores que estão no arquivo."""
    livro, abas = load_workbook(caminho, data_only=True), []
    for ws in livro:
        linhas = [[_celula(c) for c in linha] for linha in ws.iter_rows()]
        linhas = [x for x in linhas if any(x)]
        largura = max(max(i for i, t in enumerate(x) if t) for x in linhas) + 1
        abas.append({"nome": ws.title, "linhas": [x[:largura] for x in linhas[:LINHAS_PREVIA]], "restantes": max(0, len(linhas) - LINHAS_PREVIA)})
    livro.close()
    return abas


def _excel(empresa):
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = Path(executar("gerar_relatorio_excel", {}, empresa, pasta)["arquivo"])
        dados = arquivo.read_bytes()
        return {"tipo": "excel", "nome": arquivo.name, "tamanho": f"{len(dados) / 1024:.0f} KB",
                "abas": _previa(arquivo), "conteudo": base64.b64encode(dados).decode()}


def _caixa(proj):
    """O que entra e sai nas quatro primeiras semanas da projeção (cenário de hoje)."""
    linhas = proj["linhas"][:4]
    soma = lambda *campos: sum(x[c] for x in linhas for c in campos)
    inicio, fim = linhas[0]["inicio"], linhas[-1]["inicio"] + timedelta(7)
    contas = sorted((c for c in proj["premissas"]["contas"] if inicio <= c["vencimento"] < fim), key=lambda c: c["vencimento"])
    saidas = [("Compras", soma("compras")), ("Contas a pagar", soma("contas")), ("Imposto (CBS e IBS)", soma("imposto_sem_split"))]
    return {
        "tipo": "caixa", "saldo_hoje": brl(proj["premissas"]["saldo"]), "saldo_fim": brl(linhas[-1]["saldo_sem_split"]),
        "ate": f"{fim - timedelta(1):%d/%m}", "total_entra": brl(soma("a_receber", "vendas_novas")), "total_sai": brl(sum(v for _, v in saidas)),
        "entra": [["Vendas já feitas, a receber", brl(soma("a_receber"))], ["Vendas novas (média recente)", brl(soma("vendas_novas"))]],
        "sai": [[r, brl(v)] for r, v in saidas if v],
        "contas": [{"nome": c["descricao"], "vence": f"{c['vencimento']:%d/%m}", "valor": brl(c["valor"])} for c in contas],
    }


def _grafico(proj, *series):
    return {"semanas": [f"{x['inicio']:%d/%m}" for x in proj["linhas"]],
            "series": [{"nome": nome, "cor": cor, "valores": [round(x[campo], 2) for x in proj["linhas"]],
                        "textos": [brl(x[campo]) for x in proj["linhas"]]} for nome, cor, campo in series]}


def montar_empresa(empresa):
    vendas, split, devem = (executar(n, {}, empresa) for n in ("resumo_vendas", "antes_e_depois", "cobrancas_em_atraso"))
    bruto, proj = calculo.resumo_vendas(empresa), calculo.projecao(empresa)
    perfil, menor, caixa = proj["premissas"]["perfil"], proj["menor_saldo"], _caixa(proj)
    afeta = split["split_afeta"] == "sim"
    mes = list(vendas["por_mes"])[-2]  # o último mês está incompleto
    nome_mes, maior = NOMES_MES[int(mes[:2]) - 1], devem["maiores"][0]
    antes = menor["saldo_com_split" if afeta else "saldo_sem_split"]["valor"]
    depois = menor["saldo_split_cobranca"]["valor"]
    hoje = ("Hoje", "hoje", "saldo_sem_split")
    com_split = ("Com split", "split", "saldo_com_split")
    cobrando = ("Com split e cobrança" if afeta else "Com cobrança", "cobranca", "saldo_split_cobranca")
    turnos = [
        {"id": "vendas", "atalho": "Como foi meu mês?", "pergunta": f"Oi! Como foi meu mês de {nome_mes}?", "acao": "Olhando suas vendas",
         "palavras": ["vend", "fatur", "mes"],
         "resposta": f"Em {nome_mes} você vendeu {vendas['por_mes'][mes]}. Em média, o dinheiro leva {vendas['dias_para_receber']} dias para entrar.",
         "quadro": {"tipo": "vendas", "ate": vendas["ate"],
                    "meses": [{"mes": NOMES_MES[int(m[:2]) - 1][:3], "texto": vendas["por_mes"][m], "valor": round(v, 2)} for m, v in bruto["por_mes"].items()],
                    "resumo": [["Total no período", vendas["total"]], ["Pedidos", str(vendas["pedidos"])],
                               ["Como pagam", ", ".join(f"{k} {v}" for k, v in vendas["pagamento"].items())]]}},
        {"id": "caixa", "atalho": "O que entra e sai do caixa?", "pergunta": "E o que vai entrar e sair do meu caixa nas próximas semanas?",
         "acao": "Vendo seu caixa", "palavras": ["pagar", "conta", "entra", "sai", "saldo"],
         "resposta": f"Nas próximas 4 semanas devem entrar {caixa['total_entra']} e sair {caixa['total_sai']}. Seu saldo vai de {caixa['saldo_hoje']} para {caixa['saldo_fim']}.",
         "quadro": caixa},
        {"id": "devendo", "atalho": "Quem está me devendo?", "pergunta": "Quem está me devendo?", "acao": "Vendo quem está devendo",
         "palavras": ["devendo", "deve", "atras"],
         "resposta": f"Você tem {devem['total']} em atraso. Comece por {maior['cliente']}, que deve o maior valor. Deixei uma mensagem pronta; você decide se envia.",
         "quadro": {"tipo": "devendo", "itens": devem["maiores"], "mensagem": devem["mensagem_sugerida"]}},
        {"id": "split", "atalho": "O que muda com a reforma?", "pergunta": "Ouvi falar da reforma tributária e do split payment. O que muda para mim?",
         "acao": "Comparando seu caixa hoje e com split", "palavras": ["split", "reforma", "imposto", "tribut"],
         "resposta": split["resposta"] + (" Split payment é quando o imposto é separado na hora em que o cliente paga." if afeta else ""),
         "quadro": {"tipo": "split", "afeta": afeta, "comparacao": split["comparacao"], "alerta": split.get("alerta", ""), "aviso": split["aviso"],
                    "grafico": _grafico(proj, hoje, com_split) if afeta else None}},
        {"id": "cobrar", "atalho": "E se eu cobrar os atrasados?", "pergunta": "E se eu cobrar quem está atrasado?", "acao": "Comparando com a cobrança",
         "palavras": ["cobr", "recuper"],
         "resposta": f"Ajuda. Recuperando {proj['recuperacao']:.0%} dos atrasados em 4 semanas, seu menor saldo passa de {brl(antes)} para {brl(depois)}. Essa recuperação é uma hipótese.",
         "quadro": {"tipo": "cobrar", "grafico": _grafico(proj, com_split if afeta else hoje, cobrando)}},
        {"id": "excel", "atalho": "Gerar o Excel para o contador", "pergunta": "Gera um Excel com tudo isso para eu mandar ao meu contador?", "acao": "Montando o Excel",
         "palavras": ["excel", "planilha", "relatorio", "contador", "arquivo"],
         "resposta": "Pronto. A primeira aba tem o antes e depois; as outras trazem projeção, vendas, cobranças, impostos e premissas.",
         "quadro": _excel(empresa)},
    ]
    return {"id": empresa, "nome": perfil["nome"].split(" (")[0], "setor": perfil["setor"], "turnos": turnos}


def montar_dados():
    return [montar_empresa(e) for e in ("distribuidora", "clinica")]


def gerar(destino=PASTA / "izap-demo.html"):
    dados = json.dumps(montar_dados(), ensure_ascii=False).replace("</", "<\\/")
    modelo = (PASTA / "modelo.html").read_text(encoding="utf-8")
    Path(destino).write_text(modelo.replace("/*DADOS*/[]", dados), encoding="utf-8", newline="\n")
    return destino


if __name__ == "__main__":
    print("Demonstração criada:", gerar())
