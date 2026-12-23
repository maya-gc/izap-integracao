# Qualidade

| O que conferimos | Resultado |
| --- | --- |
| Testes automáticos | 24, com PostgreSQL de verdade |
| Código coberto pelos testes | 96% |
| Excel com 10 mil vendas | Cerca de 3 segundos |
| Erros no código e falhas de segurança conhecidas | Nenhum encontrado |

Um comando, `verificar.py`, confere tudo e guarda o resultado em `medidas.csv`.

## O que os testes garantem

- As contas dão o resultado esperado.
- Uma empresa não vê os dados de outra.
- As funções da IA não conseguem alterar o banco.
- Texto de cliente não vira fórmula no Excel.

## Problemas encontrados e corrigidos

| Defeito | Causa | Prevenção |
| --- | --- | --- |
| Conselhos do Excel ignoravam o prazo pedido | Valor padrão usado sem repassar o prazo | Teste com 4 e 26 semanas |
| Mensagem de cliente podia virar fórmula no Excel | Texto externo tratado como confiável | Limpeza na entrada e teste `rs04` |
| Excel de 10 mil vendas demorava 11 segundos | Estilo recriado em cada célula | Estilo reaproveitado e tempo medido |
