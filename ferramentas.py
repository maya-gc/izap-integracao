"""Ferramentas da iZap que a IA pode chamar. O terminal e o ChatGPT usam as mesmas."""
import calculo
from calculo import brl
from relatorio import gerar_excel


def antes_e_depois(empresa):
    r = calculo.antes_e_depois(empresa)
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
        "resposta": "O imposto total não muda. Ele só sai mais cedo do seu caixa." if afeta else f"Nada muda para você agora. {d['motivo']}",
        "comparacao": [{"item": i, "hoje": a, "com_split": b} for i, a, b in linhas],
        "o_que_fazer": r["acoes"],
        "aviso": "Simulação com dados fictícios. Na primeira fase, o split é opcional e só entre empresas.",
    }
    if afeta and depois["valor"] < 0:
        saida["alerta"] = f"Com split, falta dinheiro na semana de {depois['semana_de']:%d/%m}."
    return saida


def resumo_vendas(empresa):
    r = calculo.resumo_vendas(empresa)
    return {
        "empresa": r["empresa"], "ate": f"{r['data_referencia']:%d/%m/%Y}", "pedidos": r["pedidos"],
        "total": brl(r["total"]), "por_mes": {k: brl(v) for k, v in r["por_mes"].items()},
        "vendido_a_empresas": f"{r['pct_empresas']:.0%}",
        "pagamento": {k: f"{v:.0%}" for k, v in r["pct_por_meio"].items()},
        "dias_para_receber": round(r["dias_para_receber"]), "atrasado": brl(r["atrasado"]),
        "observacao": "O último mês está incompleto.",
    }


def mensagem_cobranca(c):
    return (f"Olá, {c['cliente']}! O pagamento de {brl(c['valor'])}, com vencimento em {c['vencimento']:%d/%m/%Y}, "
            "ainda aparece em aberto. Se já pagou, pode desconsiderar. Quer que eu envie o Pix?")


def cobrancas_em_atraso(empresa):
    lista = calculo.cobrancas(empresa)
    return {
        "total": brl(sum(c["valor"] for c in lista)), "quantidade": len(lista),
        "maiores": [{"cliente": c["cliente"], "valor": brl(c["valor"]), "dias_de_atraso": c["dias_atraso"]} for c in lista[:5]],
        "mensagem_sugerida": mensagem_cobranca(lista[0]) if lista else "",
        "aviso": "Nenhuma mensagem foi enviada.",
    }


def gerar_relatorio_excel(empresa, semanas=13, pasta=None):
    return {"arquivo": str(gerar_excel(empresa, semanas, pasta, mensagem_cobranca)),
            "conteudo": "Antes e depois na primeira aba. Projeção, vendas, cobranças, impostos e premissas nas outras."}


# nome: (função, descrição para a IA, parâmetros)
FERRAMENTAS = {
    "antes_e_depois": (antes_e_depois, "Compara o caixa hoje e com split payment. Use para split, imposto, reforma, capital de giro, caixa ou diagnóstico.", {}),
    "resumo_vendas": (resumo_vendas, "Resumo das vendas feitas pelo WhatsApp.", {}),
    "cobrancas_em_atraso": (cobrancas_em_atraso, "Mostra quem está devendo e sugere uma mensagem. Não envia nada.", {}),
    "gerar_relatorio_excel": (gerar_relatorio_excel, "Salva o Excel detalhado, para o contador ou o financeiro. Use só quando pedirem relatório, planilha, detalhes ou Excel.",
                              {"semanas": {"type": "integer", "description": "Semanas projetadas, de 4 a 26. Padrão: 13."}}),
}


def executar(nome, argumentos, empresa, pasta=None):
    """Roda uma ferramenta. Erros voltam como texto para a IA poder explicar."""
    if nome not in FERRAMENTAS:
        return {"erro": f"Ferramenta desconhecida: {nome}"}
    funcao, _, parametros = FERRAMENTAS[nome]
    args = {k: v for k, v in (argumentos or {}).items() if k in parametros and v is not None}
    if nome == "gerar_relatorio_excel":
        args["pasta"] = pasta
    try:
        return funcao(empresa, **args)
    except (ValueError, TypeError, OSError) as e:
        return {"erro": str(e)}
