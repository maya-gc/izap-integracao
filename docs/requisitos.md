# Requisitos

Cada requisito aponta para a evidência. "Teste" é um teste de `testes.py`.

## Funcionais

| Código | O sistema deve | Evidência |
| --- | --- | --- |
| RF01 | Comparar o caixa hoje e com split payment | Teste `rf01` |
| RF02 | Resumir as vendas dos últimos três meses e do mês atual | Teste `rf02` |
| RF03 | Mostrar quem está devendo e sugerir uma mensagem, sem enviar | Teste `rf02_..._rf03` |
| RF04 | Gerar o Excel, de 4 a 26 semanas | Teste `rf04` |
| RF05 | Receber pedidos de uma IA pelo protocolo MCP | Teste `rf05`; Qwen no modo ao vivo |
| RF06 | Responder com clareza quando a empresa ainda não tem vendas | Teste `rf06` |
| RF07 | Mudar as mensagens prontas sem publicar código | Teste `rf07` |

## Não funcionais

| Código | Meta | Evidência |
| --- | --- | --- |
| RNF01 | Excel com 10 mil vendas em até 12 s | Teste `rnf01`; histórico em `medidas.csv` |
| RNF05 | Funcionar se as mensagens externas falharem | Teste `rf07` |
| RNF06 | Ao menos 90% do código coberto por testes | `verificar.py` |

## Segurança e privacidade

| Código | O sistema deve | Evidência |
| --- | --- | --- |
| RS01 | Isolar cada empresa no próprio banco, mesmo se o código errar | Testes `rs01` |
| RS02 | Dar à aplicação só leitura do banco | Testes `rs02` |
| RS03 | Tirar a empresa do login, nunca do pedido da IA | Teste `rs03` |
| RS04 | Impedir que texto de cliente vire fórmula no Excel | Teste `rs04` |
| RS05 | Não registrar nome, valor nem mensagem de cliente | Teste `rs05` |
| RS06 | Não revelar detalhes de falhas | Teste `rs06` |
| RS07 | Recusar pedidos de origens desconhecidas | Teste `rs07` |

## Ameaças principais

| Ameaça | Defesa | O que sobra |
| --- | --- | --- |
| Ver dados de outra empresa | RS01, RS03 | Cadastro errado na tabela `acesso` |
| Cliente escreve instruções para a IA na mensagem | Ferramentas só leem; nada é enviado; a IA recebe aviso | A IA ainda pode ser enganada no texto da conversa |

## Regras de cálculo

- O valor da venda já inclui IBS e CBS.
- As vendas futuras repetem a média das últimas 12 semanas.
- O split vale para vendas a empresas, por Pix ou boleto, e separa o imposto inteiro (pior caso).
- O imposto vence no último dia útil do mês seguinte, sem considerar feriados.
- A cobrança recupera 70% dos atrasados em quatro semanas. É uma hipótese.

**Um contador precisa validar essas regras antes do uso real.**

## Fora desta versão

1. Entrada de dados: falta definir como as vendas da iZap chegam ao banco.
2. LGPD: base legal, prazo de guarda e atendimento ao titular precisam de decisão da iZap. O banco já apaga tudo de uma empresa em cascata.
3. Um usuário vê uma empresa. Contador com várias empresas exige mudar a tabela `acesso`.
