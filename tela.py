"""O que o lojista vê no terminal: um quadro simples para cada resposta."""
from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console(highlight=False)
LARGURA = 76
CONSULTA = {"antes_e_depois": "Comparando seu caixa hoje e com split", "resumo_vendas": "Olhando suas vendas",
            "cobrancas_em_atraso": "Vendo quem está devendo", "gerar_relatorio_excel": "Montando o Excel"}


def _quadro(titulo, *partes, cor="cyan"):
    console.print(Panel(Group(*partes), title=f"[bold]{titulo}[/]", border_style=cor, width=min(LARGURA, console.width), padding=(1, 2)))


def _tabela(*colunas):
    t = Table(box=box.SIMPLE_HEAD, expand=True, padding=(0, 1), header_style="bold")
    for i, c in enumerate(colunas):
        t.add_column(c, justify="left" if i == 0 else "right", no_wrap=i > 0)
    return t


def _dinheiro(v):
    return Text(v, style="bold red" if v.startswith("-") else "bold")


def consultando(nome, args):
    console.print(f"  [dim]iZap: {CONSULTA.get(nome, nome)}...[/]")


def mostrar(nome, r):
    if "erro" in r:
        _quadro("Não deu certo", Text(r["erro"]), cor="red")
    elif nome == "antes_e_depois":
        t = _tabela("", "Hoje", "Com split")
        for x in r["comparacao"]:
            t.add_row(x["item"], _dinheiro(x["hoje"]), _dinheiro(x["com_split"]))
        partes = [Text(r["resposta"], style="bold"), t if r["split_afeta"] == "sim" else Text("")]
        if "alerta" in r:
            partes += [Text(f"Atenção: {r['alerta']}", style="bold red"), Text("")]
        partes.append(Text(f"O que fazer: {r['o_que_fazer'][0]}", style="green"))
        _quadro("Antes e depois do split payment", *partes, cor="yellow" if r["split_afeta"] == "sim" else "green")
    elif nome == "resumo_vendas":
        t = Table(box=None, show_header=False, padding=(0, 2, 0, 0))
        for k, v in [("Total", r["total"]), ("Pedidos", str(r["pedidos"])), ("Vendido a empresas", r["vendido_a_empresas"]),
                     ("Como pagam", ", ".join(f"{k} {v}" for k, v in r["pagamento"].items())),
                     ("Tempo para receber", f"{r['dias_para_receber']} dias"), ("Atrasado", r["atrasado"])]:
            t.add_row(k, Text(v, style="bold"))
        _quadro(f"Suas vendas até {r['ate']}", t)
    elif nome == "cobrancas_em_atraso":
        if not r["quantidade"]:
            _quadro("Quem está devendo", Text("Ninguém está atrasado."), cor="green")
            return
        t = _tabela("Cliente", "Valor", "Atraso")
        for c in r["maiores"]:
            t.add_row(c["cliente"], _dinheiro(c["valor"]), f"{c['dias_de_atraso']} dias")
        _quadro("Quem está devendo", Text(f"{r['total']} em {r['quantidade']} pagamentos", style="bold"), t,
                Text("Mensagem sugerida (não enviada):", style="dim"), Text(r["mensagem_sugerida"]))
    elif nome == "gerar_relatorio_excel":
        _quadro("Excel pronto", Text(r["arquivo"], style="bold", overflow="fold"), Text(""), Text(r["conteudo"]), cor="green")
