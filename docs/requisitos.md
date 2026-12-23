# Requisitos

Cada requisito aponta para a evidência. "Teste" é um teste de `testes.py`; "template" é `infra/template.yaml`.

## Funcionais

| Código | O sistema deve | Evidência |
| --- | --- | --- |
| RF01 | Comparar o caixa hoje e com split payment | Teste `rf01` |
| RF02 | Resumir as vendas dos últimos três meses e do mês atual | Teste `rf02` |
| RF03 | Mostrar quem está devendo e sugerir uma mensagem, sem enviar | Teste `rf02_..._rf03` |
| RF04 | Gerar o Excel, de 4 a 26 semanas, com link temporário | Teste `rf04`; o link na AWS está por testar |
| RF05 | Atender o ChatGPT e o Claude pelo protocolo MCP | Teste `rf05`, local; os aplicativos reais estão por testar |
| RF06 | Responder com clareza quando a empresa ainda não tem vendas | Teste `rf06` |
| RF07 | Mudar as mensagens prontas sem publicar código | Teste `rf07` |

## Não funcionais

As metas da AWS só podem ser confirmadas depois da publicação.

| Código | Meta | Evidência |
| --- | --- | --- |
| RNF01 | Excel com 10 mil vendas em até 12 s | Teste `rnf01`; histórico em `medidas.csv` |
| RNF02 | 95% dos pedidos em até 5 s | Alarme no template. Em `dev`, o banco pausa e o primeiro pedido demora mais |
| RNF03 | 99,5% de disponibilidade por mês | Banco reserva em `prod`; medir após publicar |
| RNF04 | Perder no máximo 5 min de dados; voltar em até 1 h | Backup contínuo do Aurora; falta ensaiar a restauração |
| RNF05 | Funcionar se o S3 das mensagens falhar | Teste `rf07` |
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
| RS07 | Exigir login com segundo fator e recusar origens desconhecidas | Teste `rs07` (origem); template (login) |
| RS08 | Criptografar dados guardados e em trânsito | Template |
| RS09 | Dar a cada função só a permissão de que precisa | Template |
| RS10 | Apagar os Excel depois de um dia e os registros depois de 90 | Template |

## Ameaças principais

| Ameaça | Defesa | O que sobra |
| --- | --- | --- |
| Ver dados de outra empresa | RS01, RS03 | Cadastro errado na tabela `acesso` |
| Cliente escreve instruções para a IA na mensagem | Ferramentas só leem; nada é enviado; a IA recebe aviso | A IA ainda pode ser enganada no texto da conversa |
| Link do Excel vazar | Vale 10 minutos e tem endereço aleatório | Quem tiver o link nesse prazo consegue baixar |
| Excesso de pedidos | Limite geral no API Gateway | Falta limite por empresa e WAF |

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
