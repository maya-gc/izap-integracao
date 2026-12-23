"""Ferramentas da iZap que a IA pode chamar. Cada uma vira uma função Lambda (funcoes.py)."""
import calculo
from calculo import brl
from mensagens import texto


def antes_e_depois(dados):
    r = calculo.antes_e_depois(dados)
    d, hoje, depois = r["diagnostico"], r["hoje"], r["depois"]
    afeta = d["pode_usar_split"]
    fracao = d["aliquota"] / (1 + d["aliquota"]) if afeta else 0
    linhas = [
        ("Vendeu R$ 1.000, entra na conta", brl(1000), brl(1000 * (1 - fracao))),
        ("Imposto separado na hora, por mês", brl(0), brl(d["imposto_separado_mes"])),
        (f"Menor saldo em {r['semanas']} semanas", brl(hoje["valor"]), brl(depois["valor"])),
    ]
    saida = {
        "empresa": d["empresa"], "regime": d["regime"], "split_afeta": "sim" if afeta else "não",
        "resposta": texto("split_sim") if afeta else texto("split_nao", motivo=d["motivo"]),
        "comparacao": [{"item": i, "hoje": a, "com_split": b} for i, a, b in linhas],
        "o_que_fazer": r["acoes"],
        "aviso": "Simulação com dados fictícios. " * dados[0]["demonstracao"] + texto("aviso_split"),
    }
    if afeta and depois["valor"] < 0:
        saida["alerta"] = texto("alerta_falta", semana=f"{depois['semana_de']:%d/%m}")
    return saida


def resumo_vendas(dados):
    r = calculo.resumo_vendas(dados)
    return {
        "empresa": r["empresa"], "ate": f"{r['data_referencia']:%d/%m/%Y}", "pedidos": r["pedidos"],
        "total": brl(r["total"]), "por_mes": {k: brl(v) for k, v in r["por_mes"].items()},
        "vendido_a_empresas": f"{r['pct_empresas']:.0%}",
        "pagamento": {k: f"{v:.0%}" for k, v in r["pct_por_meio"].items()},
        "dias_para_receber": round(r["dias_para_receber"]), "atrasado": brl(r["atrasado"]),
        "observacao": texto("mes_incompleto"),
    }


def mensagem_cobranca(c):
    return texto("cobranca", cliente=c["cliente"], valor=brl(c["valor"]), vencimento=f"{c['vencimento']:%d/%m/%Y}")


def cobrancas_em_atraso(dados):
    lista = calculo.cobrancas(dados)
    return {
        "total": brl(sum(c["valor"] for c in lista)), "quantidade": len(lista),
        "maiores": [{"cliente": c["cliente"], "valor": brl(c["valor"]), "dias_de_atraso": c["dias_atraso"]} for c in lista[:5]],
        "mensagem_sugerida": mensagem_cobranca(lista[0]) if lista else "",
        "aviso": texto("cobranca_nao_enviada"),
    }


def gerar_relatorio_excel(dados, pasta, semanas=13):
    from relatorio import gerar_excel  # só esta função precisa do openpyxl
    return {"arquivo": str(gerar_excel(dados, semanas, pasta, mensagem_cobranca)), "conteudo": texto("excel_conteudo")}


# nome: (função, descrição para a IA, parâmetros)
FERRAMENTAS = {
    "antes_e_depois": (antes_e_depois, "Compara o caixa hoje e com split payment. Use para split, imposto, reforma, capital de giro, caixa ou diagnóstico.", {}),
    "resumo_vendas": (resumo_vendas, "Resumo das vendas feitas pelo WhatsApp.", {}),
    "cobrancas_em_atraso": (cobrancas_em_atraso, "Mostra quem está devendo e sugere uma mensagem. Não envia nada.", {}),
    "gerar_relatorio_excel": (gerar_relatorio_excel, "Salva o Excel detalhado, para o contador ou o financeiro. Use só quando pedirem relatório, planilha, detalhes ou Excel.",
                              {"semanas": {"type": "integer", "minimum": 4, "maximum": 26, "description": "Semanas projetadas, de 4 a 26. Padrão: 13."}}),
}


def executar(nome, argumentos, dados, pasta=None):
    """Roda uma ferramenta. Problemas do pedido voltam como texto; defeitos do código sobem como erro."""
    if nome not in FERRAMENTAS:
        return {"erro": f"Ferramenta desconhecida: {nome}"}
    if not any(v["data"] >= calculo.inicio_periodo(dados[0]["hoje"]) for v in dados[1]):
        return {"erro": texto("sem_vendas")}
    funcao, _, parametros = FERRAMENTAS[nome]
    args = {k: v for k, v in (argumentos or {}).items() if k in parametros and v is not None}
    return funcao(dados, pasta, **args) if nome == "gerar_relatorio_excel" else funcao(dados)
