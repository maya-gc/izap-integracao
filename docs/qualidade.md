# Qualidade e CMMI

**Este projeto não é CMMI nível 5, e documentos não bastam para ser.** O nível é dado a uma organização, em avaliação oficial, e o 5 exige processos medidos e melhorados com estatística ao longo do tempo. Aqui estão as práticas que já seguimos e o que falta.

| Tema do CMMI | O que já existe | O que falta |
| --- | --- | --- |
| Requisitos | `requisitos.md`, com código ligado a teste | Aprovação formal da iZap |
| Solução técnica e decisões | `arquitetura.md`, com motivo e custo | Revisão por outra pessoa |
| Verificação e validação | `verificar.py` roda tudo; PostgreSQL real nos testes | Teste na AWS e com lojistas |
| Configuração | Git, infraestrutura como código, banco com versões | Publicação com aprovação |
| Riscos e segurança | Ameaças e defesas em `requisitos.md` | Teste de invasão, plano de incidentes |
| Medição | `medidas.csv` guarda cada verificação | Meses de histórico para ter limites estatísticos |
| Causa de defeitos | Tabela abaixo | Usar em todo defeito e medir se diminuem |
| Planejamento, treinamento e governança | Nada neste repositório | Depende da organização |

## Caminho

1. **Níveis 2 e 3:** toda mudança com requisito, revisão de outra pessoa e o mesmo processo em todos os projetos.
2. **Nível 4:** com cerca de 20 medidas ou mais, definir limites normais e investigar o que sair deles.
3. **Nível 5:** escolher melhorias pelos dados e provar o efeito nas medidas.

## Pronto para publicar quando

- `verificar.py` termina sem falhas e com ao menos 90% de cobertura.
- Cada requisito novo tem teste.
- Outra pessoa revisou.

## Causas de defeitos

| Defeito | Causa | Prevenção |
| --- | --- | --- |
| Conselhos do Excel ignoravam o prazo pedido | Valor padrão usado sem repassar o prazo | Teste com 4 e 26 semanas |
| Mensagem de cliente podia virar fórmula no Excel | Texto externo tratado como confiável | Limpeza na entrada e teste `rs04` |
| Excel de 10 mil vendas perto do limite da Lambda | Estilo recriado em cada célula | Estilo reaproveitado e tempo medido |
