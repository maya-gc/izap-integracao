"""Cria os dados fictícios das duas empresas de exemplo (pasta dados/).

Só precisa rodar de novo se você quiser mudar os dados. A semente fixa garante
que o resultado seja sempre o mesmo.
"""
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

PASTA = Path(__file__).parent / "dados"
INICIO, HOJE = date(2027, 4, 1), date(2027, 7, 5)  # segunda-feira

EMPRESAS = {
    "distribuidora": {
        "nome": "Distribuidora Sabor do Vale (fictícia)",
        "setor": "Distribuição de alimentos e bebidas",
        "regime": "simples_hibrido",
        "saldo_inicial": 26000,
        "compras_pct": 0.60,       # compras com crédito, em % das vendas
        "aliquota": 0.105,         # CBS 10,4% + IBS 0,1% em 2027
        "contas": [("Folha de pagamento", 5, 27500), ("Aluguel do galpão", 10, 8200),
                   ("Fretes", 15, 7400), ("Energia e internet", 20, 2900)],
        "clientes": [("Mercado Boa Praça", "PJ"), ("Bar do Tonho", "PJ"), ("Padaria Trigo Bom", "PJ"),
                     ("Restaurante Panela Velha", "PJ"), ("Lanchonete Ponto Certo", "PJ"),
                     ("Hotel Serra Azul", "PJ"), ("Mercearia Dona Lu", "PJ"), ("Pizzaria Forno Alto", "PJ"),
                     ("Carlos M.", "PF"), ("Renata S.", "PF"), ("Paulo F.", "PF")],
        "vendas_dia": 2, "valor": {"PJ": (1500, 6800), "PF": (120, 700)}, "peso_pj": 0.80,
        "pagamento": {"PJ": [("Pix", 0, 40), ("Boleto", 7, 25), ("Boleto", 14, 20), ("Boleto", 28, 15)],
                      "PF": [("Pix", 0, 70), ("Cartão", 30, 30)]},
        "falas": {"PJ": ["Pode repetir o pedido da semana passada? Pago no {m}.",
                         "Preciso reforçar o estoque de bebidas. Fecha no {m}?",
                         "Manda a entrega para amanhã cedo, pagamento no {m}."],
                  "PF": ["Quero um kit para o churrasco, pago no {m}.", "Vocês entregam hoje? Pago no {m}."]},
    },
    "clinica": {
        "nome": "Clínica Bem Cuidar (fictícia)",
        "setor": "Saúde e estética",
        "regime": "simples_tradicional",
        "saldo_inicial": 31000,
        "compras_pct": 0.18,
        "aliquota": 0.0,           # IBS e CBS continuam dentro do DAS
        "contas": [("Folha de pagamento", 5, 29000), ("Aluguel da sala", 10, 6500),
                   ("DAS do Simples", 20, 7600), ("Marketing", 15, 3500)],
        "clientes": [(n, "PF") for n in ("Ana P.", "Bruno L.", "Célia R.", "Diego A.", "Elisa T.",
                                         "Fábio N.", "Gabriela C.", "Helena V.", "Igor B.", "Júlia D.")],
        "vendas_dia": 4, "valor": {"PF": (180, 1150)}, "peso_pj": 0,
        "pagamento": {"PF": [("Pix", 0, 45), ("Cartão", 30, 45), ("Boleto", 14, 10)]},
        "falas": {"PF": ["Quero marcar a consulta de retorno. Pago no {m}.",
                         "Tem horário na quinta? Prefiro pagar no {m}.",
                         "Pode confirmar meu procedimento? Vai ser no {m}."]},
    },
}


def criar_vendas(emp, sorteio):
    linhas, dia, numero = [], INICIO, 1
    pjs = [c for c in emp["clientes"] if c[1] == "PJ"]
    pfs = [c for c in emp["clientes"] if c[1] == "PF"]
    while dia < HOJE:
        for _ in range(emp["vendas_dia"] if dia.weekday() < 6 else 0):
            cliente, tipo = sorteio.choice(pjs if pjs and sorteio.random() < emp["peso_pj"] else pfs)
            opcoes = emp["pagamento"][tipo]
            meio, prazo, _ = sorteio.choices(opcoes, [o[2] for o in opcoes])[0]
            vencimento, pago = dia + timedelta(prazo), ""
            if meio == "Boleto":
                r = sorteio.random()
                atraso = 0 if r < 0.68 else sorteio.randint(2, 12) if r < 0.92 else None
                if atraso is not None and vencimento + timedelta(atraso) < HOJE:
                    pago = vencimento + timedelta(atraso)
            elif vencimento < HOJE:
                pago = vencimento
            # dívidas muito antigas saem do exemplo: considera que já foram pagas
            if not pago and (HOJE - vencimento).days > 45:
                pago = vencimento + timedelta(20)
            linhas.append({
                "id": f"V{numero:04d}", "data": dia, "cliente": cliente, "tipo": tipo,
                "valor": round(sorteio.uniform(*emp["valor"][tipo]), 2), "meio": meio,
                "vencimento": vencimento, "pago_em": pago,
                "mensagem_whatsapp": sorteio.choice(emp["falas"][tipo]).format(m=meio.lower()),
            })
            numero += 1
        dia += timedelta(1)
    return linhas


def salvar_csv(caminho, linhas):
    """Formato que o Excel em português abre certo: ponto e vírgula, vírgula decimal e BOM."""
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter=";")
        w.writeheader()
        w.writerows({**x, "valor": str(x["valor"]).replace(".", ",")} for x in linhas)


if __name__ == "__main__":
    for i, (chave, emp) in enumerate(EMPRESAS.items()):
        destino = PASTA / chave
        destino.mkdir(parents=True, exist_ok=True)
        salvar_csv(destino / "vendas.csv", criar_vendas(emp, random.Random(27 + i)))
        contas = [{"descricao": d, "vencimento": date(2027, mes, dia), "valor": v}
                  for mes in range(7, 13) for d, dia, v in emp["contas"]]
        salvar_csv(destino / "contas_a_pagar.csv", contas)
        perfil = {k: emp[k] for k in ("nome", "setor", "regime", "saldo_inicial", "compras_pct", "aliquota")}
        perfil["data_referencia"] = HOJE.isoformat()
        (destino / "empresa.json").write_text(json.dumps(perfil, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Dados criados:", destino)
