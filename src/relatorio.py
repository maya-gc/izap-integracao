"""Gera o relatório em Excel com openpyxl. A primeira aba é simples; as outras têm o detalhe.

Os cálculos são fórmulas: mudar uma premissa recalcula tudo. O openpyxl não grava o
resultado das fórmulas, então _gravar_resultados() coloca os valores no arquivo. Sem isso,
o relatório aparece vazio no celular, em prévias e no Modo Protegido do Excel.
"""
import re
import zipfile
from copy import copy
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.data_source import NumData, NumVal, StrData, StrRef, StrVal
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.series import SeriesLabel
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Font as FonteGrafico, Paragraph, ParagraphProperties
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName

import calculo
from mensagens import texto

AZUL, CLARO, CINZA, VERMELHO, VERDE = "1F3A5F", "EAF0F7", "8C8C8C", "C0504D", "2E8B57"
REAL = '"R$" #,##0;[Red]-"R$" #,##0;"R$" 0'
SEM_ZERO = '"R$" #,##0;-"R$" #,##0;""'
DATA, MES, PORC, INTEIRO = "dd/mm/yyyy", "mm/yyyy", "0.0%", "0"
FINA = Side(style="thin", color="D5DCE4")
ABAS = ["Antes e depois", "Projeção", "Vendas", "Cobranças", "Impostos", "Premissas", "Base de vendas", "Contas a pagar"]
T = 21  # primeira linha da tabela de prazos na aba Premissas


class Planilha:
    """Atalhos para escrever células e guardar o resultado de cada fórmula."""

    def __init__(self):
        self.wb = Workbook()
        self.wb.remove(self.wb.active)
        self.resultados, self.estilos = {}, {}
        for nome in ABAS:
            ws = self.wb.create_sheet(nome)
            ws.sheet_view.showGridLines = False
            ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", 9
            ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
            ws.sheet_properties.pageSetUpPr.fitToPage = True
            self.resultados[nome] = {}
        self.wb.calculation.fullCalcOnLoad = True

    def por(self, ws, ref, valor, formato=None, resultado=None, negrito=False, cor="262626", fundo=None,
            tam=10, alinha=None, quebra=False, borda=False, italico=False):
        c = ws[ref]
        c.value = valor
        estilo = (formato, negrito, cor, fundo, tam, alinha, quebra, borda, italico)
        if estilo in self.estilos:  # criar o estilo em cada célula deixa o arquivo grande lento
            c._style = copy(self.estilos[estilo])
        else:
            c.font = Font(name="Arial", size=tam, bold=negrito, italic=italico, color=cor)
            c.alignment = Alignment(horizontal=alinha, vertical="center", wrap_text=quebra)
            c.number_format = formato or ("dd/mm/yyyy" if isinstance(valor, date) else "General")
            if fundo:
                c.fill = PatternFill("solid", fgColor=fundo)
            if borda:
                c.border = Border(bottom=FINA)
            self.estilos[estilo] = copy(c._style)
        if isinstance(valor, str) and valor.startswith("="):
            self.resultados[ws.title][ref] = resultado
        return c

    def topo(self, ws, titulo, sub, colunas, larguras):
        for i, w in enumerate(larguras):
            ws.column_dimensions[get_column_letter(i + 1)].width = w
        self.por(ws, "A1", titulo, tam=16, negrito=True, cor=AZUL)
        self.por(ws, "A2", sub, cor="6B6B6B")
        ws.row_dimensions[1].height = 28
        if colunas:
            for i, h in enumerate(colunas):
                self.por(ws, f"{get_column_letter(i + 1)}4", h, negrito=True, cor="FFFFFF", fundo=AZUL, alinha="center", quebra=True)
            ws.row_dimensions[4].height = 46
            ws.freeze_panes = "A5"
            ws.print_title_rows = "4:4"


def _serial(v):
    return (v - date(1899, 12, 30)).days if isinstance(v, date) else v


def _gravar_resultados(caminho, resultados):
    """Preenche o valor de cada fórmula no arquivo salvo pelo openpyxl."""
    temp = caminho.with_suffix(".tmp")
    with zipfile.ZipFile(caminho) as antigo, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as novo:
        for item in antigo.infolist():
            dados = antigo.read(item)
            if m := re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", item.filename):
                valores = resultados[ABAS[int(m[1]) - 1]]
                trocar = lambda c: f"{c[1]}<v>{_serial(valores[c[2]])}</v></c>"
                dados = re.sub(r'(<c r="([A-Z]+\d+)"[^>]*><f>[^<]*</f>)<v\s*(?:/>|></v>)</c>', trocar, dados.decode("utf-8")).encode("utf-8")
            novo.writestr(item, dados)
    temp.replace(caminho)


def _texto_grafico(tam=900, negrito=False, cor="404040"):
    letra = CharacterProperties(sz=tam, b=negrito, solidFill=cor, latin=FonteGrafico(typeface="Arial"))
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=letra), endParaRPr=letra)])


def _grafico(pl, tipo, titulo, ws, categorias, series, ancora, destino, largura, altura, formato="#,##0", empilhado=False, rotulos=False):
    """series: lista de (coluna, linha do título, primeira, última, cor)."""
    g = LineChart() if tipo == "linha" else BarChart()
    if tipo == "barra":
        g.type, g.gapWidth, g.y_axis.scaling.min = "col", 60, 0
        if empilhado:
            g.grouping, g.overlap, g.y_axis.scaling.max = "stacked", 100, 1000
    g.title, g.width, g.height = titulo, largura, altura
    g.title.overlay = False
    letra = CharacterProperties(sz=1200, b=True, solidFill=AZUL, latin=FonteGrafico(typeface="Arial"))
    for p in g.title.tx.rich.p:
        p.pPr = ParagraphProperties(defRPr=letra)
        for r in p.r:
            r.rPr = letra
    c_cat, c1, c2 = categorias
    valor = lambda ref: _serial(pl.resultados[ws.title].get(ref, ws[ref].value))
    for col, l_tit, l1, l2, cor in series:
        idx = ws[f"{col}1"].column
        g.add_data(Reference(ws, min_col=idx, min_row=l1, max_row=l2), titles_from_data=False)
        s = g.series[-1]
        s.tx = SeriesLabel(v=l_tit)
        s.val.numRef.numCache = NumData(formatCode=formato, ptCount=l2 - l1 + 1, pt=[NumVal(idx=i, v=valor(f"{col}{n}") or 0) for i, n in enumerate(range(l1, l2 + 1))])
        if tipo == "linha":
            s.graphicalProperties.line.solidFill, s.graphicalProperties.line.width, s.smooth = cor, 28000, False
        else:
            s.graphicalProperties = GraphicalProperties(solidFill=cor)
            s.invertIfNegative = False
        if rotulos:
            s.dLbls = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False)
            s.dLbls.numFmt = formato
            s.dLbls.txPr = _texto_grafico(1000 if empilhado else 900, True, "FFFFFF" if empilhado else "404040")
    g.set_categories(Reference(ws, min_col=ws[f"{c_cat}1"].column, min_row=c1, max_row=c2))
    for s in g.series:
        textos = [valor(f"{c_cat}{n}") for n in range(c1, c2 + 1)]
        if isinstance(textos[0], str):
            s.cat.strRef, s.cat.numRef = StrRef(f=s.cat.numRef.f, strCache=StrData(ptCount=len(textos), pt=[StrVal(idx=i, v=t) for i, t in enumerate(textos)])), None
        else:
            s.cat.numRef.numCache = NumData(formatCode="dd/mm", ptCount=len(textos), pt=[NumVal(idx=i, v=t) for i, t in enumerate(textos)])
    g.x_axis.delete = g.y_axis.delete = False
    g.x_axis.number_format, g.x_axis.tickLblPos = "dd/mm", "low"
    g.y_axis.number_format, g.y_axis.majorGridlines.spPr = formato, GraphicalProperties(ln=LineProperties(solidFill="E3E3E3"))
    g.x_axis.txPr = g.y_axis.txPr = _texto_grafico()
    if len(series) > 1:
        g.legend.position, g.legend.overlay, g.legend.txPr = "b", False, _texto_grafico()
    else:
        g.legend = None
    g.roundedCorners = False
    destino.add_chart(g, ancora)


def _seguro(v):
    """Texto de cliente não pode virar fórmula nem levar caractere de controle ao Excel."""
    if not isinstance(v, str):
        return v
    v = ILLEGAL_CHARACTERS_RE.sub("", v)
    return "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v


def gerar_excel(dados, semanas, pasta, texto_cobranca):
    perfil, vendas, contas = dados
    limpar = lambda linha: {k: _seguro(v) for k, v in linha.items()}
    dados = limpar(perfil), [limpar(v) for v in vendas], [limpar(c) for c in contas]
    proj, diag = calculo.projecao(dados, semanas), calculo.diagnostico_split(dados)
    resumo, cobr = calculo.resumo_vendas(dados), calculo.cobrancas(dados)
    p, linhas, impostos = proj["premissas"], proj["linhas"], proj["impostos"]
    perfil, vendas, contas, afeta = p["perfil"], p["vendas"], p["contas"], diag["pode_usar_split"]
    nome, hoje, (ini, fim) = perfil["nome"].split(" (")[0], perfil["hoje"], diag["periodo"]
    ficticio = perfil["demonstracao"]
    pl = Planilha()
    por, aba = pl.por, {n: pl.wb[n] for n in ABAS}

    # ---------- Base de vendas ----------
    ws = aba["Base de vendas"]
    pl.topo(ws, "Base de vendas", "Pedidos feitos pelo WhatsApp." + " Dados fictícios." * ficticio,
            ["Pedido", "Data", "Cliente", "Tipo", "Valor", "Pagamento", "Vencimento", "Pago em", "Situação", "Entra no split?",
             "Vencimento do imposto", "Imposto x dias no caixa", "Mensagem do cliente"], [10, 13, 28, 8, 13, 12, 13, 13, 12, 12, 15, 17, 66])
    for n, v in enumerate(vendas, 5):
        venc = calculo.vencimento_imposto(v["data"].year, v["data"].month)
        entra = calculo.REGIMES[perfil["regime"]][1] and calculo.no_split(v)
        receb = v["pago_em"] or max(v["vencimento"], hoje)
        peso = v["valor"] * p["fracao"] * max(0, (venc - receb).days) if entra and ini <= v["data"] <= fim else 0
        for col, x, f, al in [("A", v["id"], None, None), ("B", v["data"], DATA, "center"), ("C", v["cliente"], None, None),
                              ("D", v["tipo"], None, "center"), ("E", v["valor"], REAL, None), ("F", v["meio"], None, "center"),
                              ("G", v["vencimento"], DATA, "center"), ("H", v["pago_em"], DATA, "center"),
                              ("I", "Pago" if v["pago_em"] else "Em aberto", None, "center"), ("J", "Sim" if entra else "Não", None, "center"),
                              ("K", venc, DATA, "center"), ("M", v["mensagem_whatsapp"], None, None)]:
            por(ws, f"{col}{n}", x, f, alinha=al, borda=True)
        por(ws, f"L{n}", f'=IF(AND(J{n}="Sim",B{n}>=periodo_inicio,B{n}<=periodo_fim),E{n}*fracao_imposto*'
                         f'MAX(0,K{n}-IF(H{n}="",MAX(G{n},data_referencia),H{n})),0)', REAL, peso, borda=True)
    ult_v = 4 + len(vendas)
    ws.auto_filter.ref = f"A4:M{ult_v}"
    V = lambda c: f"'Base de vendas'!${c}$5:${c}${ult_v}"

    # ---------- Contas a pagar ----------
    ws = aba["Contas a pagar"]
    pl.topo(ws, "Contas a pagar", "Dados fictícios. " * ficticio + "Os valores em amarelo podem ser alterados.", ["Conta", "Vencimento", "Valor"], [34, 15, 16])
    for n, k in enumerate(contas, 5):
        por(ws, f"A{n}", k["descricao"], borda=True)
        por(ws, f"B{n}", k["vencimento"], DATA, alinha="center", borda=True)
        por(ws, f"C{n}", k["valor"], REAL, cor="0000FF", fundo="FFF9DB", borda=True)
    C = lambda c: f"'Contas a pagar'!${c}$5:${c}${4 + len(contas)}"

    # ---------- Cobranças ----------
    ws = aba["Cobranças"]
    pl.topo(ws, "Quem está devendo", "As mensagens são sugestões. Nenhuma foi enviada.",
            ["Cliente", "Valor", "Vencimento", "Dias de atraso", "Mensagem sugerida"], [30, 15, 14, 12, 88])
    for n, k in enumerate(cobr, 5):
        por(ws, f"A{n}", k["cliente"], borda=True)
        por(ws, f"B{n}", k["valor"], REAL, borda=True)
        por(ws, f"C{n}", k["vencimento"], DATA, alinha="center", borda=True)
        por(ws, f"D{n}", f"=data_referencia-C{n}", INTEIRO, k["dias_atraso"], alinha="center", borda=True)
        por(ws, f"E{n}", texto_cobranca(k), quebra=True, borda=True)
        ws.row_dimensions[n].height = 32
    tot = 5 + max(1, len(cobr))
    por(ws, f"A{tot}", "Total", negrito=True, fundo=CLARO)
    por(ws, f"B{tot}", f"=SUM(B5:B{tot - 1})", REAL, p["atrasado"], negrito=True, fundo=CLARO)

    # ---------- Premissas ----------
    ws = aba["Premissas"]
    pl.topo(ws, "Premissas", "Mude só as células amarelas. O restante recalcula sozinho.", ["Premissa", "Valor", "De onde vem"], [48, 18, 62])
    media = lambda sim: f'=SUMIFS({V("E")},{V("J")},"{sim}",{V("B")},">="&data_referencia-84)/12'
    itens = [
        ("Data de referência", "data_referencia", hoje, DATA, None, "Fim dos dados fictícios" if ficticio else "Dia da consulta"),
        ("Saldo em caixa hoje", "saldo_inicial", p["saldo"], REAL, "editar", "Fictício" if ficticio else "Cadastro da empresa"),
        ("Alíquota de CBS e IBS em 2027", "aliquota", perfil["aliquota"], PORC, "editar",
         "CBS 10,4% + IBS 0,1% (Resolução do Senado 61/2026)" if perfil["aliquota"] else "Zero: CBS e IBS ficam no DAS"),
        ("Imposto dentro do valor da venda", "fracao_imposto", p["fracao"], PORC, "=aliquota/(1+aliquota)", "O preço já inclui o imposto"),
        ("Compras com crédito, em % das vendas", "compras_pct", p["compras_pct"], PORC, "editar", "Fictício" if ficticio else "Cadastro da empresa"),
        ("Vendas por semana que entram no split", "venda_split", p["semanal"]["Vendas no split"], REAL, media("Sim"), "Média das últimas 12 semanas"),
        ("Outras vendas por semana", "venda_outras", p["semanal"]["Outras vendas"], REAL, media("Não"), "Média das últimas 12 semanas"),
        ("Total em atraso", "total_atrasado", p["atrasado"], REAL, f"='Cobranças'!B{tot}", "Aba Cobranças"),
        ("Parte dos atrasados que a cobrança recupera", "recuperacao", proj["recuperacao"], PORC, "editar", "Hipótese, a validar com clientes reais"),
        ("Semanas de cobrança", "semanas_cobranca", 4, INTEIRO, "editar", "Valor recuperado em partes iguais"),
        ("Limite de semanas para separar o imposto", "limite_retencao", calculo.MAX_SEMANAS_RETENCAO, INTEIRO, None, "Depois disso o imposto já venceu e foi pago"),
        ("Início do período analisado", "periodo_inicio", ini, DATA, None, "Três meses completos"),
        ("Fim do período analisado", "periodo_fim", fim, DATA, None, "Três meses completos"),
    ]
    amarela = {"cor": "0000FF", "fundo": "FFF9DB"}
    for n, (rotulo, ref, valor, f, regra, origem) in enumerate(itens, 5):
        por(ws, f"A{n}", rotulo, borda=True)
        formula = regra if regra and regra.startswith("=") else None
        por(ws, f"B{n}", formula or valor, f, valor, alinha="right", borda=True, **(amarela if regra == "editar" else {}))
        por(ws, f"C{n}", origem, cor="6B6B6B", borda=True)
        pl.wb.defined_names[ref] = DefinedName(ref, attr_text=f"Premissas!$B${n}")
    por(ws, f"A{T - 2}", "Em quantas semanas o dinheiro entra", negrito=True, tam=12, cor=AZUL)
    for col, h in zip("ABC", ["Semanas até receber", "Vendas no split", "Outras vendas"]):
        por(ws, f"{col}{T - 1}", h, negrito=True, cor="FFFFFF", fundo=AZUL, alinha="center")
    for k in range(6):
        por(ws, f"A{T + k}", k, INTEIRO, alinha="center", borda=True)
        por(ws, f"B{T + k}", p["prazos"]["Vendas no split"][k], PORC, borda=True, **amarela)
        por(ws, f"C{T + k}", p["prazos"]["Outras vendas"][k], PORC, borda=True, alinha="right", **amarela)
    L = lambda c: f"Premissas!${c}${T}:${c}${T + 5}"

    # ---------- Projeção ----------
    ws, n2 = aba["Projeção"], 4 + len(linhas)
    pl.topo(ws, "Projeção do caixa por semana", "Simulação como se o split já estivesse em uso. As vendas repetem a média das últimas 12 semanas.",
            ["Semana", "Início", "A receber de vendas já feitas", "Vendas novas", "Compras", "Contas a pagar", "Imposto pago hoje",
             "Imposto separado no split", "Imposto restante com split", "Atrasados recuperados", "Saldo hoje", "Saldo com split",
             "Saldo com split e cobrança"], [9, 13] + [15] * 11)
    I = lambda c: f"Impostos!${c}$5:${c}${4 + len(impostos)}"
    for n, l in enumerate(linhas, 5):
        faixa = lambda r: f'{r},">="&$B{n},{r},"<"&$B{n}+7'
        ant = lambda c: "saldo_inicial" if n == 5 else f"{c}{n - 1}"
        base = f"C{n}+D{n}-E{n}-F{n}"
        por(ws, f"A{n}", l["semana"], INTEIRO, alinha="center", borda=True)
        por(ws, f"B{n}", "=data_referencia" if n == 5 else f"=B{n - 1}+7", DATA, l["inicio"], alinha="center", borda=True)
        for col, f, chave in [
            ("C", f'=SUMIFS({V("E")},{V("I")},"Em aberto",{faixa(V("G"))})', "a_receber"),
            ("D", f'=venda_split*SUMIF({L("A")},"<"&A{n},{L("B")})+venda_outras*SUMIF({L("A")},"<"&A{n},{L("C")})', "vendas_novas"),
            ("E", "=(venda_split+venda_outras)*compras_pct", "compras"),
            ("F", f'=SUMIFS({C("C")},{faixa(C("B"))})', "contas"),
            ("G", f'=SUMIFS({I("H")},{faixa(I("B"))})', "imposto_sem_split"),
            ("H", f'=venda_split*fracao_imposto*SUMIFS({L("B")},{L("A")},"<"&A{n},{L("A")},"<="&limite_retencao)', "retido_split"),
            ("I", f'=SUMIFS({I("J")},{faixa(I("B"))})', "imposto_com_split"),
            ("J", f"=IF(A{n}<=semanas_cobranca,total_atrasado*recuperacao/semanas_cobranca,0)", "cobranca"),
            ("K", f'={ant("K")}+{base}-G{n}', "saldo_sem_split"),
            ("L", f'={ant("L")}+{base}-H{n}-I{n}', "saldo_com_split"),
            ("M", f'={ant("M")}+{base}-H{n}-I{n}+J{n}', "saldo_split_cobranca"),
        ]:
            por(ws, f"{col}{n}", f, REAL, l[chave], negrito=col in "KLM", fundo=CLARO if col in "KLM" else None, borda=True)
    ws.freeze_panes = "C5"
    ws.conditional_formatting.add(f"K5:M{n2}", CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", bgColor="F9D6D5")))

    # ---------- Impostos ----------
    ws = aba["Impostos"]
    pl.topo(ws, "CBS e IBS por mês de venda", "Vence no último dia útil do mês seguinte, sem considerar feriados. No split, o imposto inteiro da venda é separado (pior caso).",
            ["Mês", "Vencimento", "Vendas já feitas", "Semanas projetadas", "Vendas previstas", "Imposto das vendas", "Crédito das compras",
             "Imposto líquido", "Separado pelo split", "A pagar com split", "Crédito parado no fim"], [11, 14] + [15] * 9)
    total_sem = sum(p["semanal"].values())
    for n, x in enumerate(impostos, 5):
        prev = x["semanas"] * total_sem
        deb = (x["vendas_passadas"] + prev) * p["fracao"]
        sobra = f"K{n - 1}" if n > 5 else "0"
        PB = f"'Projeção'!$B$5:$B${n2}"
        for col, f, fm, r in [
            ("A", x["mes"], MES, None), ("B", x["vencimento"], DATA, None),
            ("C", f'=SUMIFS({V("E")},{V("B")},">="&A{n},{V("B")},"<"&EDATE(A{n},1))', REAL, x["vendas_passadas"]),
            ("D", f'=COUNTIFS({PB},">="&A{n},{PB},"<"&EDATE(A{n},1))', INTEIRO, x["semanas"]),
            ("E", f"=D{n}*(venda_split+venda_outras)", REAL, prev),
            ("F", f"=(C{n}+E{n})*fracao_imposto", REAL, deb),
            ("G", f"=F{n}*compras_pct", REAL, deb * p["compras_pct"]),
            ("H", f"=F{n}-G{n}", REAL, x["liquido"]),
            ("I", f'=D{n}*venda_split*fracao_imposto*SUMIF({L("A")},"<="&limite_retencao,{L("B")})', REAL, x["retido"]),
            ("J", f"=MAX(0,H{n}-I{n}-{sobra})", REAL, x["a_pagar_split"]),
            ("K", f"=MAX(0,I{n}+{sobra}-H{n})", REAL, x["credito_final"]),
        ]:
            por(ws, f"{col}{n}", f, fm, r, alinha="center" if col in "ABD" else None, borda=True)

    # ---------- Vendas ----------
    ws = aba["Vendas"]
    pl.topo(ws, "Resumo das vendas", f"De {max(ini, vendas[0]['data']):%d/%m/%Y} a {vendas[-1]['data']:%d/%m/%Y}. O último mês está incompleto.",
            ["Mês", "Vendas", "", "Pagamento", "Vendas", "", "Maiores clientes", "Vendas"], [14, 15, 4, 16, 15, 4, 30, 15])
    for col in "CF":
        ws[f"{col}4"].fill = PatternFill()
    meses = list(resumo["por_mes"].items())
    for n, (m, valor) in enumerate(meses, 5):
        mm, aa = map(int, m.split("/"))
        por(ws, f"A{n}", m, alinha="center", borda=True)
        por(ws, f"B{n}", f'=SUMIFS({V("E")},{V("B")},">="&DATE({aa},{mm},1),{V("B")},"<"&DATE({aa},{mm + 1},1))', REAL, valor, borda=True)
    meios = list(resumo["pct_por_meio"].items())
    for n, (m, parte) in enumerate(meios, 5):
        por(ws, f"D{n}", m, borda=True)
        por(ws, f"E{n}", f'=SUMIFS({V("E")},{V("F")},D{n},{V("B")},">="&periodo_inicio)', REAL, parte * resumo["total"], borda=True)
    for n, (c, valor) in enumerate(resumo["maiores_clientes"], 5):
        por(ws, f"G{n}", c, borda=True)
        por(ws, f"H{n}", f'=SUMIFS({V("E")},{V("C")},G{n},{V("B")},">="&periodo_inicio)', REAL, valor, borda=True)
    _grafico(pl, "barra", "Vendas por mês (R$)", ws, ("A", 5, 4 + len(meses)), [("B", "Vendas", 5, 4 + len(meses), AZUL)], "A11", ws, 13, 7.5, rotulos=True)
    _grafico(pl, "barra", "Como os clientes pagam (R$)", ws, ("D", 5, 4 + len(meios)), [("E", "Vendas", 5, 4 + len(meios), AZUL)], "G11", ws, 10.5, 7.5, rotulos=True)

    # ---------- Antes e depois ----------
    ws, menor, fimc = aba["Antes e depois"], proj["menor_saldo"], proj["saldo_final"]
    pl.topo(ws, nome, f"Efeito do split payment no caixa. Simulação{' com dados fictícios' * ficticio}, a partir de {hoje:%d/%m/%Y}.", None, [46, 20, 20, 20, 4])
    frase = (texto("split_sim") if afeta else texto("split_nao", motivo=diag["motivo"]))
    ws.merge_cells("A4:D4")
    por(ws, "A4", frase, negrito=True, tam=12, cor="FFFFFF", fundo=AZUL, quebra=True)
    ws["A4"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[4].height = 40
    for col, h in zip("ABCD", ["", "Hoje", "Com split", "Diferença"]):
        por(ws, f"{col}6", h, negrito=True, cor=AZUL, fundo=CLARO, alinha=None if col == "A" else "right")
    P = lambda c: f"'Projeção'!{c}5:{c}{n2}"
    fr, col_dep = (p["fracao"], "L") if afeta else (0, "K")
    chave = "saldo_com_split" if afeta else "saldo_sem_split"
    sep = f'=SUMIFS({V("E")},{V("J")},"Sim",{V("B")},">="&periodo_inicio,{V("B")},"<="&periodo_fim)*fracao_imposto/3'
    giro = f"=SUM({V('L')})/(periodo_fim-periodo_inicio+1)"
    comp = [
        ("Numa venda de R$ 1.000, entra na sua conta", 1000, None, "=B7-C8", 1000 * (1 - fr)),
        ("Vai direto para o governo", 0, None, "=B7*fracao_imposto" if afeta else 0, 1000 * fr),
        ("Imposto separado na hora, por mês", 0, None, sep, diag["imposto_separado_mes"]),
        ("Dinheiro do imposto que gira no caixa (até)", giro, diag["giro_perdido_pior"], 0, 0),
        (f"Menor saldo em {proj['semanas']} semanas", f"=MIN({P('K')})", menor["saldo_sem_split"]["valor"], f"=MIN({P(col_dep)})", menor[chave]["valor"]),
        (f"Saldo no fim das {proj['semanas']} semanas", f"='Projeção'!K{n2}", fimc["saldo_sem_split"], f"='Projeção'!{col_dep}{n2}", fimc[chave]),
    ]
    for n, (rotulo, a, ra, d, rd) in enumerate(comp, 7):
        ra = a if ra is None else ra
        destaque = n == 11
        kw = {"tam": 12 if destaque else 11, "borda": True, "negrito": destaque}
        por(ws, f"A{n}", rotulo, **kw)
        por(ws, f"B{n}", a, REAL, ra, **kw)
        por(ws, f"C{n}", d, REAL, rd, **{**kw, "negrito": True})
        por(ws, f"D{n}", f"=C{n}-B{n}", REAL, rd - ra, **{**kw, "cor": "6B6B6B"})
        ws.row_dimensions[n].height = 24
    ws.conditional_formatting.add("B11:C12", CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", bgColor="F9D6D5")))

    por(ws, "A14", "O que fazer", negrito=True, tam=12, cor=AZUL)
    for n, acao in enumerate(calculo.antes_e_depois(dados, semanas)["acoes"], 15):
        ws.merge_cells(f"A{n}:D{n}")
        por(ws, f"A{n}", f"{n - 14}. {acao}".replace("R$ ", "R$\u00a0"), tam=11, quebra=True)
        ws.row_dimensions[n].height = 34
    g = 19
    linhas_g = [("K", "Hoje", 5, n2, CINZA), ("L", "Com split", 5, n2, VERMELHO), ("M", "Com split e cobrança", 5, n2, VERDE)]
    if not afeta:
        linhas_g = [("K", "Hoje", 5, n2, CINZA), ("M", "Com cobrança", 5, n2, VERDE)]
    _grafico(pl, "linha", "Seu caixa nas próximas semanas (R$)", aba["Projeção"], ("B", 5, n2), linhas_g, f"A{g}", ws, 20.5, 8.5)
    por(ws, f"A{g + 18}", "Não substitui a orientação de um contador. Os textos desta aba não mudam se você editar as premissas.", cor="6B6B6B", italico=True, tam=9)
    if afeta:
        pr, d = aba["Premissas"], T + 9
        por(pr, f"A{d - 1}", "Dados do gráfico de R$ 1.000", negrito=True, tam=12, cor=AZUL)
        for col, h in zip("ABC", ["", "Entra na conta", "Vai direto ao governo"]):
            por(pr, f"{col}{d}", h, negrito=True, cor="FFFFFF", fundo=AZUL, alinha="center")
        for n, h, c, v1, v2 in ((d + 1, "Hoje", "B", 1000, 0), (d + 2, "Com split", "C", 1000 * (1 - fr), 1000 * fr)):
            por(pr, f"A{n}", h, borda=True)
            por(pr, f"B{n}", f"='Antes e depois'!{c}7", SEM_ZERO, v1, borda=True)
            por(pr, f"C{n}", f"='Antes e depois'!{c}8", SEM_ZERO, v2, borda=True, alinha="right")
        _grafico(pl, "barra", "Para onde vai cada R$ 1.000 vendidos", pr, ("A", d + 1, d + 2),
                 [("B", "Entra na conta", d + 1, d + 2, AZUL), ("C", "Vai direto ao governo", d + 1, d + 2, VERMELHO)],
                 "F4", ws, 11, 9.8, formato=SEM_ZERO, empilhado=True, rotulos=True)
    ws.page_setup.fitToHeight = 1

    for a, cor in zip(ABAS, [VERDE, AZUL, AZUL, AZUL, CINZA, CINZA, CINZA, CINZA]):
        aba[a].sheet_properties.tabColor = cor
    limpo = re.sub(r'[<>:"/\\|?*]', "", nome)[:80].strip()
    caminho = Path(pasta) / f"Split payment - {limpo} - {hoje}.xlsx"
    pl.wb.save(caminho)
    _gravar_resultados(caminho, pl.resultados)
    return caminho
