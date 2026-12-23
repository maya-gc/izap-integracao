"""Contas do iZap Caixa. Nenhum número aqui vem da IA.

Simplificações do protótipo (também listadas no README):
- o valor da venda já inclui IBS e CBS;
- as vendas futuras repetem a média das últimas 12 semanas;
- o split vale para vendas a empresas, por Pix ou boleto, a partir da data de referência;
- no split, o imposto inteiro da venda é separado, sem descontar créditos (pior caso).
"""
import csv
import json
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

DADOS = Path(__file__).parent / "dados"
MEIOS_SPLIT = {"Pix", "Boleto"}
REGIMES = {
    "simples_tradicional": ("Simples Nacional tradicional", False),
    "simples_hibrido": ("Simples híbrido (IBS e CBS fora do DAS)", True),
    "lucro_presumido": ("Lucro Presumido", True),
    "lucro_real": ("Lucro Real", True),
}
RECUPERACAO_PADRAO = 0.70  # parte dos atrasados que a cobrança recupera em 4 semanas
MAX_SEMANAS_RETENCAO = 4   # depois disso o imposto já venceu e foi pago


def listar_empresas():
    return sorted(p.name for p in DADOS.iterdir() if (p / "empresa.json").exists())


def _dia(texto):
    return date.fromisoformat(texto) if texto else None


def _numero(texto):
    return float(texto.replace(",", "."))


def carregar(empresa):
    if empresa not in listar_empresas():
        raise ValueError(f"Empresa '{empresa}' não existe. Opções: {', '.join(listar_empresas())}")
    pasta = DADOS / empresa
    perfil = json.loads((pasta / "empresa.json").read_text(encoding="utf-8"))
    perfil["hoje"] = _dia(perfil["data_referencia"])
    with open(pasta / "vendas.csv", encoding="utf-8-sig") as f:
        vendas = [{**v, "valor": _numero(v["valor"]), "data": _dia(v["data"]),
                   "vencimento": _dia(v["vencimento"]), "pago_em": _dia(v["pago_em"])} for v in csv.DictReader(f, delimiter=";")]
    with open(pasta / "contas_a_pagar.csv", encoding="utf-8-sig") as f:
        contas = [{**c, "valor": _numero(c["valor"]), "vencimento": _dia(c["vencimento"])} for c in csv.DictReader(f, delimiter=";")]
    return perfil, vendas, contas


def ultimo_dia_util(ano, mes):
    """Último dia útil do mês (ignora feriados)."""
    d = date(ano, mes, monthrange(ano, mes)[1])
    while d.weekday() > 4:
        d -= timedelta(1)
    return d


def vencimento_imposto(ano, mes):
    """O imposto do mês vence no último dia útil do mês seguinte."""
    return ultimo_dia_util(ano + mes // 12, mes % 12 + 1)


def no_split(venda):
    return venda["tipo"] == "PJ" and venda["meio"] in MEIOS_SPLIT


def resumo_vendas(empresa):
    perfil, vendas, _ = carregar(empresa)
    hoje = perfil["hoje"]
    por_mes, por_meio, por_cliente = defaultdict(float), defaultdict(float), defaultdict(float)
    for v in vendas:
        por_mes[f"{v['data']:%m/%Y}"] += v["valor"]
        por_meio[v["meio"]] += v["valor"]
        por_cliente[v["cliente"]] += v["valor"]
    total = sum(por_mes.values())
    pagas = [v for v in vendas if v["pago_em"]]
    abertas = [v for v in vendas if not v["pago_em"]]
    return {
        "empresa": perfil["nome"], "data_referencia": hoje, "pedidos": len(vendas), "total": total,
        "por_mes": dict(por_mes),
        "pct_empresas": sum(v["valor"] for v in vendas if v["tipo"] == "PJ") / total,
        "pct_por_meio": {k: x / total for k, x in sorted(por_meio.items(), key=lambda i: -i[1])},
        "dias_para_receber": sum((v["pago_em"] - v["data"]).days * v["valor"] for v in pagas) / sum(v["valor"] for v in pagas),
        "a_receber": sum(v["valor"] for v in abertas if v["vencimento"] >= hoje),
        "atrasado": sum(v["valor"] for v in abertas if v["vencimento"] < hoje),
        "maiores_clientes": sorted(por_cliente.items(), key=lambda i: -i[1])[:3],
    }


def cobrancas(empresa):
    perfil, vendas, _ = carregar(empresa)
    lista = [{"id": v["id"], "cliente": v["cliente"], "valor": v["valor"], "vencimento": v["vencimento"],
              "dias_atraso": (perfil["hoje"] - v["vencimento"]).days}
             for v in vendas if not v["pago_em"] and v["vencimento"] < perfil["hoje"]]
    return sorted(lista, key=lambda c: -c["valor"])


def diagnostico_split(empresa):
    """Quanto do dinheiro do imposto deixa de girar no caixa, em média por dia.

    Usa os três meses completos antes da data de referência. Cada venda conta
    pelo número de dias entre receber o dinheiro e o vencimento do imposto.
    """
    perfil, vendas, _ = carregar(empresa)
    nome_regime, permite = REGIMES[perfil["regime"]]
    fim = perfil["hoje"].replace(day=1)
    inicio = fim
    for _ in range(3):
        inicio = (inicio - timedelta(1)).replace(day=1)
    fracao = perfil["aliquota"] / (1 + perfil["aliquota"])
    periodo = [v for v in vendas if inicio <= v["data"] < fim]
    alvo = [v for v in periodo if no_split(v)] if permite else []
    giro = 0.0
    for v in alvo:
        recebimento = v["pago_em"] or max(v["vencimento"], perfil["hoje"])
        dias = (vencimento_imposto(v["data"].year, v["data"].month) - recebimento).days
        giro += v["valor"] * fracao * max(0, dias)
    giro /= (fim - inicio).days
    if not permite:
        motivo = "No Simples tradicional, IBS e CBS continuam no DAS. O split não se aplica na primeira fase."
    elif not alvo:
        motivo = "O regime permite, mas não há vendas a empresas por Pix ou boleto."
    else:
        motivo = "Vende a outras empresas por Pix ou boleto e recolhe IBS e CBS pelo regime regular."
    return {
        "empresa": perfil["nome"], "regime": nome_regime, "pode_usar_split": bool(alvo), "motivo": motivo,
        "periodo": (inicio, fim - timedelta(1)), "aliquota": perfil["aliquota"],
        "vendas_no_split_mes": sum(v["valor"] for v in alvo) / 3,
        "imposto_separado_mes": sum(v["valor"] for v in alvo) * fracao / 3,
        "giro_perdido_pior": giro, "giro_perdido_melhor": giro * (1 - perfil["compras_pct"]),
        "opcional_em_2027": True,
    }


def premissas(empresa):
    """Entradas da projeção, tiradas do histórico."""
    perfil, vendas, contas = carregar(empresa)
    hoje = perfil["hoje"]
    recentes = [v for v in vendas if v["data"] >= hoje - timedelta(weeks=12)]
    permite = REGIMES[perfil["regime"]][1]
    grupos = {
        "Vendas no split": [v for v in recentes if permite and no_split(v)],
        "Outras vendas": [v for v in recentes if not (permite and no_split(v))],
    }
    semanal = {g: sum(v["valor"] for v in vs) / 12 for g, vs in grupos.items()}
    perfil_receb = {}
    for g, vs in grupos.items():
        total = sum(v["valor"] for v in vs)
        prazos = defaultdict(float)
        for v in vs:
            prazos[min(5, round((v["vencimento"] - v["data"]).days / 7))] += v["valor"]
        perfil_receb[g] = [prazos[k] / total if total else 0.0 for k in range(6)]
    return {
        "perfil": perfil, "vendas": vendas, "contas": contas, "semanal": semanal, "prazos": perfil_receb,
        "fracao": perfil["aliquota"] / (1 + perfil["aliquota"]), "compras_pct": perfil["compras_pct"],
        "saldo": perfil["saldo_inicial"], "atrasado": sum(c["valor"] for c in cobrancas(empresa)),
    }


def projecao(empresa, semanas=13, recuperacao=RECUPERACAO_PADRAO):
    """Saldo semanal em três cenários: sem split, com split e com split mais cobrança."""
    semanas = max(4, min(26, int(semanas)))
    recuperacao = max(0.0, min(1.0, float(recuperacao)))
    p = premissas(empresa)
    hoje, fr = p["perfil"]["hoje"], p["fracao"]
    split, outras = p["semanal"]["Vendas no split"], p["semanal"]["Outras vendas"]
    inicios = [hoje + timedelta(weeks=i) for i in range(semanas)]

    # Impostos por mês de venda. O primeiro mês é o anterior à data de referência.
    meses, m = [], (hoje.replace(day=1) - timedelta(1)).replace(day=1)
    while vencimento_imposto(m.year, m.month) < inicios[-1] + timedelta(7):
        meses.append(m)
        m = (m + timedelta(32)).replace(day=1)
    impostos, sobra = [], 0.0
    for m in meses:
        passado = sum(v["valor"] for v in p["vendas"] if (v["data"].year, v["data"].month) == (m.year, m.month))
        n = sum((s.year, s.month) == (m.year, m.month) for s in inicios)
        liquido = (passado + n * (split + outras)) * fr * (1 - p["compras_pct"])
        retido = n * split * fr * sum(p["prazos"]["Vendas no split"][: MAX_SEMANAS_RETENCAO + 1])
        a_pagar = max(0.0, liquido - retido - sobra)
        sobra = max(0.0, retido + sobra - liquido)
        impostos.append({"mes": m, "vencimento": vencimento_imposto(m.year, m.month), "vendas_passadas": passado,
                         "semanas": n, "liquido": liquido, "retido": retido, "credito_final": sobra, "a_pagar_split": a_pagar})

    linhas, saldos = [], [p["saldo"]] * 3
    for i, ini in enumerate(inicios):
        fim = ini + timedelta(7)
        aberto = sum(v["valor"] for v in p["vendas"] if not v["pago_em"] and ini <= v["vencimento"] < fim)
        novas = split * sum(p["prazos"]["Vendas no split"][: i + 1]) + outras * sum(p["prazos"]["Outras vendas"][: i + 1])
        contas = sum(c["valor"] for c in p["contas"] if ini <= c["vencimento"] < fim)
        compras = (split + outras) * p["compras_pct"]
        imp_sem = sum(t["liquido"] for t in impostos if ini <= t["vencimento"] < fim)
        imp_com = sum(t["a_pagar_split"] for t in impostos if ini <= t["vencimento"] < fim)
        retido = split * fr * sum(p["prazos"]["Vendas no split"][: min(i, MAX_SEMANAS_RETENCAO) + 1])
        cobranca = p["atrasado"] * recuperacao / 4 if i < 4 else 0.0
        base = aberto + novas - contas - compras
        saldos = [saldos[0] + base - imp_sem, saldos[1] + base - retido - imp_com,
                  saldos[2] + base - retido - imp_com + cobranca]
        linhas.append({"semana": i + 1, "inicio": ini, "a_receber": aberto, "vendas_novas": novas, "compras": compras,
                       "contas": contas, "imposto_sem_split": imp_sem, "retido_split": retido,
                       "imposto_com_split": imp_com, "cobranca": cobranca,
                       "saldo_sem_split": saldos[0], "saldo_com_split": saldos[1], "saldo_split_cobranca": saldos[2]})

    def menor(campo):
        pior = min(linhas, key=lambda x: x[campo])
        return {"valor": pior[campo], "semana_de": pior["inicio"]}

    return {"empresa": p["perfil"]["nome"], "semanas": semanas, "recuperacao": recuperacao, "linhas": linhas,
            "impostos": impostos, "premissas": p,
            "menor_saldo": {c: menor(c) for c in ("saldo_sem_split", "saldo_com_split", "saldo_split_cobranca")},
            "saldo_final": {c: linhas[-1][c] for c in ("saldo_sem_split", "saldo_com_split", "saldo_split_cobranca")}}


def brl(v):
    s = f"{abs(v):,.0f}".replace(",", ".")
    return f"-R$ {s}" if round(v) < 0 else f"R$ {s}"


def antes_e_depois(empresa, semanas=13):
    """A resposta simples para o lojista: hoje, com split e o que fazer."""
    d, p, devem = diagnostico_split(empresa), projecao(empresa, semanas), cobrancas(empresa)
    afeta, menor = d["pode_usar_split"], p["menor_saldo"]
    hoje, depois = menor["saldo_sem_split"], menor["saldo_com_split" if afeta else "saldo_sem_split"]
    cobrando = menor["saldo_split_cobranca"]["valor"]
    acoes = []
    if devem:
        acoes.append(f"Cobre os {brl(p['premissas']['atrasado'])} em atraso. {devem[0]['cliente']} deve o maior valor. "
                     f"Recuperando {p['recuperacao']:.0%}, seu menor saldo fica em {brl(cobrando)}.")
    if afeta:
        acoes.append("Mostre o Excel ao seu contador antes de aderir. Na primeira fase, o split é opcional.")
        if p["impostos"][-1]["credito_final"] > 0:
            acoes.append("Pergunte a ele como usar o crédito das compras, para o imposto separado não ficar parado.")
    else:
        acoes.append("Converse com seu contador na próxima janela de opção do Simples.")
    return {"diagnostico": d, "semanas": p["semanas"], "hoje": hoje, "depois": depois, "acoes": acoes}
