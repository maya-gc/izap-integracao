# A ideia

**O lojista pergunta no ChatGPT ou no Claude, e a iZap responde com os números do próprio negócio.**

## Por quê

Com a reforma tributária, o imposto de uma venda pode ser separado já no pagamento. É o *split payment*. O imposto total não muda, mas sai do caixa mais cedo. Para quem trabalha com pouca folga, a dúvida é: **vai faltar dinheiro, e quando?**

A resposta depende das vendas, dos prazos e das contas de cada negócio. Uma IA sozinha não conhece esses dados e pode errar a conta. A integração resolve as duas coisas.

## O que cada função acrescenta à iZap

| Função | Pergunta do lojista | O que acrescenta |
| --- | --- | --- |
| `resumo_vendas` | Como estão minhas vendas? | Os dados que a iZap já tem viram uma visão do negócio |
| `cobrancas_em_atraso` | Quem está me devendo? | Mostra o dinheiro a recuperar e sugere a mensagem; quem envia é o lojista |
| `antes_e_depois` | O que muda com a reforma? | Prepara o cliente antes do aperto no caixa |
| `gerar_relatorio_excel` | Gera um arquivo para o contador? | Leva o trabalho da iZap até o contador, com fórmulas que ele confere |

São hipóteses de valor. O próximo passo é testar com lojistas: eles perguntam de novo na semana seguinte? O contador usa o Excel?

## Onde

| Parte | Onde fica |
| --- | --- |
| Conversa | No ChatGPT ou no Claude, que o lojista já usa |
| Contas e regras | Em funções Python, feitas para a AWS Lambda |
| Dados dos clientes | No PostgreSQL |
| Mensagens prontas e Excel | No S3 |

## Como

1. **A IA entende a pergunta** e escolhe uma das quatro funções.
2. **O código faz a conta** com os dados daquela empresa.
3. **A IA explica** o resultado em linguagem simples.

A IA nunca calcula, não escolhe a empresa e não envia mensagem. Hoje tudo roda em um computador, com dados fictícios. A infraestrutura da AWS está escrita, mas ainda não foi publicada.
