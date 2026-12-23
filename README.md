# iZap Integração

**O lojista pergunta a uma IA, e a resposta vem com os números do próprio negócio.**

Protótipo feito para o processo seletivo de desenvolvedora na iZap. Esta é a parte de trás: funções em Python que leem o PostgreSQL, fazem as contas e montam um Excel para o contador. A tela fica em [izap-exibicao](https://github.com/maya-gc/izap-exibicao).

## ▶ [Assista ao vídeo do projeto (4 min)](https://youtu.be/REnOaZW6ss4)

[![Chat à esquerda e, à direita, a integração consultando o banco](docs/imagens/ao-vivo.png)](https://youtu.be/REnOaZW6ss4)

## O problema

Com a reforma tributária, o imposto de uma venda pode ser separado já no pagamento, o *split payment*. O total não muda, mas o dinheiro sai antes do caixa. O lojista quer saber se vai faltar, e quando.

## O que responde

| Pergunta | Função |
| --- | --- |
| Como estão minhas vendas? | `resumo_vendas` |
| Quem está me devendo? | `cobrancas_em_atraso` |
| O que muda com a reforma? | `antes_e_depois` |
| Gera um arquivo para o contador? | `gerar_relatorio_excel` |

## Como funciona

```mermaid
flowchart LR
  IA[Chat com IA] -->|pedido MCP| C[Conector] --> F[Quatro funções]
  F -->|só leitura| DB[(PostgreSQL)]
  F --> X[Excel com fórmulas]
```

- **A IA não faz conta.** Ela escolhe a função; quem calcula é código testado.
- **O banco separa as empresas.** O PostgreSQL filtra cada linha pelo usuário, mesmo se o código esquecer um filtro.
- **As funções da IA só leem.** Elas não alteram o banco nem enviam mensagens.

## Tecnologias

Python 3.13, PostgreSQL 16, MCP, openpyxl e psycopg. Nos testes: unittest, coverage, ruff, bandit e pip-audit. A [lista completa](docs/tecnologias.md) diz para que serve cada uma.

## Rodar no Windows

Precisa do Python 3.13. O PostgreSQL já vem junto na instalação.

```powershell
git clone https://github.com/maya-gc/izap-integracao.git
cd izap-integracao
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r src\requirements.txt -r requirements-dev.txt
.venv\Scripts\python.exe verificar.py
```

O último comando roda todas as verificações: 24 testes com PostgreSQL de verdade e 96% do código coberto. Para ver funcionando com o chat, siga o [izap-exibicao](https://github.com/maya-gc/izap-exibicao).

## Pastas

| Pasta | O que tem |
| --- | --- |
| `src/` | Conector, funções, contas e Excel |
| `banco/` | Tabelas e regras de acesso |
| `local/` | Dados fictícios e servidores deste computador |
| `infra/` | Plano da AWS como código |
| `docs/` | Documentação |

## Documentação

[Ideia](docs/ideia.md) · [Requisitos](docs/requisitos.md) · [Arquitetura e banco](docs/arquitetura.md) · [Tecnologias](docs/tecnologias.md) · [Qualidade](docs/qualidade.md) · [Plano para a AWS](docs/aws.md)

## Limites

- É um protótipo, com dados fictícios, que roda em um computador. A AWS está planejada, mas não publicada.
- A ligação com os aplicativos do ChatGPT e do Claude ainda não foi testada.
- As regras de imposto precisam da validação de um contador antes do uso real.
