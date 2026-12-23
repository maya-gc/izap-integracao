# Arquitetura

O que foi construído e roda neste computador, com dados fictícios.

## Visão geral

```mermaid
flowchart LR
  U[Navegador] -->|pergunta| C[Chat, porta 8080]
  C <-->|escolhe a função| Q[Qwen no Ollama]
  C -->|pedido MCP| K[Conector, porta 8000]
  K --> F1[resumo_vendas]
  K --> F2[cobrancas_em_atraso]
  K --> F3[antes_e_depois]
  K --> F4[gerar_relatorio_excel]
  F1 & F2 & F3 & F4 -->|só leitura| DB[(PostgreSQL)]
  F4 --> P[(Pasta de arquivos)]
  U -->|gravar venda| V[nova_venda] -->|INSERT| DB
```

São dois programas Python: o do **chat** (`izap-exibicao`) e o da **integração** (`izap-integracao`). Eles conversam por HTTP. O PostgreSQL liga junto com a integração.

## Caminho de uma pergunta

```mermaid
sequenceDiagram
  participant N as Navegador
  participant C as Chat
  participant Q as Qwen
  participant I as Integração
  participant B as PostgreSQL
  N->>C: Como estão minhas vendas?
  C->>Q: pergunta e lista de funções
  Q-->>C: use resumo_vendas
  C->>I: pedido MCP
  I->>I: valida função e argumentos
  I->>B: informa o usuário e consulta
  B-->>I: só as linhas da empresa dele
  I->>I: calcula
  I-->>C: números prontos
  C->>Q: explique este resultado
  Q-->>C: texto simples
  C-->>N: texto e quadro
```

O painel escuro da tela ao vivo mostra esses passos na hora em que acontecem. Se o Qwen responder sem consultar, o chat descarta o texto e escolhe a função por palavra-chave.

## Módulos

O código usa funções. Há uma classe em `src/`, `Planilha`, que guarda células e estilos do Excel.

```mermaid
flowchart TD
  conector_mcp --> ferramentas
  conector_mcp -->|chama| funcoes
  funcoes --> banco
  funcoes --> ferramentas
  ferramentas --> calculo
  ferramentas --> relatorio
  relatorio --> calculo
  calculo --> mensagens
  relatorio --> mensagens
  ferramentas --> mensagens
  banco --> calculo
```

| Módulo | O que faz |
| --- | --- |
| `conector_mcp.py` | Recebe o pedido da IA, confere e chama a função certa |
| `funcoes.py` | Abre o banco, executa uma das quatro funções e registra o tempo |
| `ferramentas.py` | Descreve as funções para a IA e monta as respostas |
| `calculo.py` | Faz todas as contas; não acessa o banco |
| `relatorio.py` | Monta o Excel, com fórmulas |
| `banco.py` | Lê os dados da empresa |
| `mensagens.py` | Entrega os textos prontos, de `mensagens.json` |

## Banco de dados

```mermaid
erDiagram
  empresa ||--o{ acesso : "é vista por"
  empresa ||--o{ comprador : tem
  empresa ||--o{ venda : registra
  empresa ||--o{ conta_a_pagar : deve
  comprador ||--o{ venda : faz
  empresa {
    uuid id PK
    text nome
    text regime
    numeric saldo_inicial
    numeric compras_pct
    numeric aliquota
  }
  acesso {
    text usuario PK
    uuid empresa_id FK
  }
  comprador {
    uuid empresa_id PK
    bigint id PK
    text nome
    text tipo
  }
  venda {
    uuid empresa_id PK
    text codigo PK
    bigint comprador_id FK
    date data
    numeric valor
    text meio
    date vencimento
    date pago_em
  }
  conta_a_pagar {
    uuid empresa_id PK
    bigint id PK
    text descricao
    date vencimento
    numeric valor
  }
```

| Escolha | Por quê |
| --- | --- |
| `empresa_id` em toda tabela e nas chaves | Uma venda não aponta para o comprador de outra empresa |
| Dinheiro em `numeric` | Não perde centavos |
| Regras `CHECK` | O banco recusa valor negativo ou pagamento antes da venda |
| `pago_em` vazio | Significa venda em aberto |

## Isolamento entre empresas

A integração informa o usuário, o banco descobre a empresa dele e esconde todas as outras linhas. As funções da IA entram com um usuário que só lê. A gravação da demonstração usa outro acesso, separado.

## Por que cada decisão

| Decisão | Por quê |
| --- | --- |
| A IA não faz conta | Modelo de linguagem erra número; código pode ser testado |
| Uma função para cada pergunta | Fácil de entender, testar e mudar sem afetar as outras |
| Contas separadas do banco | Dá para testar as contas sem ligar o banco |
| PostgreSQL | Os dados têm relação entre si, e ele filtra por linha |
| MCP | É o padrão que o ChatGPT e o Claude usam para acessar outros sistemas |
| Qwen no Ollama | Roda no computador, sem custo e sem enviar dados para fora |
| Chat separado da integração | A tela pode mudar sem mexer nas contas |
