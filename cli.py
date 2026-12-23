"""Conversa no terminal que simula o lojista usando a iZap dentro do ChatGPT."""
import argparse
import sys

for fluxo in (sys.stdin, sys.stdout):
    if hasattr(fluxo, "reconfigure"):
        fluxo.reconfigure(encoding="utf-8")
try:
    import tela
    from calculo import carregar, listar_empresas
    from ia import Assistente
except ModuleNotFoundError as e:
    sys.exit(f"Falta instalar: {e.name}. Rode o instalar.bat de novo.")

ATALHOS = {"1": "Como fica meu caixa antes e depois do split?", "2": "Como estão minhas vendas?",
           "3": "Quem está me devendo?", "4": "Gere o Excel com os detalhes"}
MENU = ("[bold]1[/] Antes e depois do split   [bold]2[/] Minhas vendas\n"
        "[bold]3[/] Quem está devendo         [bold]4[/] Excel para o contador\n"
        "[dim]Digite um número ou escreva sua pergunta. /empresa troca a empresa, /sair encerra.[/]")


def main():
    ap = argparse.ArgumentParser(description="Protótipo iZap Caixa")
    ap.add_argument("pergunta", nargs="*", help="faz uma pergunta e sai; sem ela, abre a conversa")
    ap.add_argument("--empresa", default="distribuidora", choices=listar_empresas())
    ap.add_argument("--ia", default="auto", choices=["auto", "claude", "ollama", "demo"])
    ap.add_argument("--modelo", help="nome do modelo, por exemplo qwen3:4b")
    ap.add_argument("--pasta", help="onde salvar o Excel; o padrão é a pasta relatorios")
    a = ap.parse_args()
    dizer = tela.console.print
    try:
        assistente = Assistente(a.empresa, a.ia, a.modelo, a.pasta, tela.consultando, tela.mostrar)
    except Exception as e:
        sys.exit(f"Não consegui iniciar a IA: {e}\nTente: iniciar.bat --ia demo")

    def responder(texto):
        try:
            dizer()
            resposta = assistente.perguntar(ATALHOS.get(texto, texto))
            dizer("[bold green]iZap:[/] ", end="")
            dizer(resposta, markup=False)
            dizer()
            return True
        except Exception as e:
            dizer(f"Não consegui responder: {e}\n", style="red", markup=False)
            return False

    if a.pergunta:
        sys.exit(0 if responder(" ".join(a.pergunta)) else 1)
    modo = "respostas prontas, sem IA" if assistente.modo == "demo" else assistente.modelo
    dizer(f"\n[bold cyan]iZap Caixa[/]  {carregar(a.empresa)[0]['nome']}  [dim]({modo})[/]\n")
    dizer(MENU + "\n")
    while True:
        try:
            texto = tela.console.input("[bold yellow]Você:[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            dizer()
            break
        if texto.lower() in ("/sair", "sair"):
            break
        if texto.startswith("/empresa"):
            opcoes = listar_empresas()
            nome = texto.removeprefix("/empresa").strip() or next(e for e in opcoes if e != assistente.empresa)
            if nome in opcoes:
                assistente.trocar_empresa(nome)
                dizer(f"\nAgora: [bold]{carregar(nome)[0]['nome']}[/]\n")
            else:
                dizer("Opções: " + ", ".join(opcoes))
        elif texto in ("/ajuda", "/"):
            dizer(MENU)
        elif texto:
            responder(texto)


if __name__ == "__main__":
    main()
