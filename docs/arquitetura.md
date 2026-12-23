# Arquitetura

```mermaid
flowchart LR
  IA[ChatGPT ou Claude] -->|login Cognito| API[API Gateway]
  API --> C[Lambda conector MCP]
  C --> F1[Lambda antes e depois]
  C --> F2[Lambda vendas]
  C --> F3[Lambda cobranças]
  C --> F4[Lambda Excel]
  F1 & F2 & F3 & F4 -->|só leitura| DB[(Aurora PostgreSQL)]
  F1 & F2 & F3 & F4 --> M[(S3 mensagens)]
  F4 --> R[(S3 Excel, 1 dia)]
```

Um pedido: o API Gateway confere o login, o conector valida os argumentos e chama uma função. Ela lê os dados da empresa daquele login, faz as contas e responde. No Excel, devolve um link de 10 minutos.

## Decisões

| Decisão | Por quê | Custo da escolha |
| --- | --- | --- |
| Dados dos clientes no PostgreSQL, não no S3 | S3 guarda arquivos; não tem relações, transações nem regra de linha | O banco é a parte mais cara |
| Mensagens no S3, com versões | Muda o texto sem publicar código; dá para voltar atrás | Leva até 5 min para valer |
| Data API do Aurora | Lambda sem VPC e sem gerenciar conexões | Resposta de até 1 MiB; por isso a leitura em páginas |
| Uma função por ferramenta, com código comum | Permissão, escala e falha separadas, sem duplicar as contas | Mudar o código comum publica todas |
| Banco compartilhado com `empresa_id` e regra de linha | Simples de operar e isolado pelo banco | Cliente que exija banco próprio pede outra pilha |
| Conector MCP próprio, sem sessão | Pequeno e cabe na Lambda | Acompanhar as versões do protocolo |

## Banco dos clientes

```mermaid
erDiagram
  empresa ||--o{ acesso : "é vista por"
  empresa ||--o{ comprador : tem
  empresa ||--o{ venda : registra
  empresa ||--o{ conta_a_pagar : deve
  comprador ||--o{ venda : compra
```

| Tabela | Guarda |
| --- | --- |
| `empresa` | Nome, regime, saldo, alíquota e parte das compras |
| `acesso` | Qual usuário do login vê qual empresa. A aplicação não consegue ler |
| `comprador` | Quem compra do lojista. Pessoa física é dado pessoal |
| `venda` | Data, valor, meio, vencimento, pagamento e mensagem |
| `conta_a_pagar` | Descrição, vencimento e valor |

O isolamento está em `banco/001_esquema.sql`: a função `empresa_atual()` descobre a empresa pelo usuário da transação, e as regras de linha escondem o resto. As chaves incluem `empresa_id`, então uma venda não aponta para o comprador de outra empresa.

Mudança no banco: crie `002_nome.sql`. Nunca edite um arquivo já aplicado.
