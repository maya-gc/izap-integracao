# Plano para a AWS

**Ainda não publicado.** Este é o plano, já escrito em `infra/template.yaml`. O que roda hoje está em [arquitetura.md](arquitetura.md).

## Visão geral

```mermaid
flowchart LR
  IA[ChatGPT ou Claude] -->|token do login| API[API Gateway]
  COG[Cognito] -.->|confere o token| API
  API --> C[Lambda conector MCP]
  C --> F1[Lambda antes e depois]
  C --> F2[Lambda vendas]
  C --> F3[Lambda cobranças]
  C --> F4[Lambda Excel]
  F1 & F2 & F3 & F4 -->|só leitura| DB[(Aurora PostgreSQL)]
  F1 & F2 & F3 & F4 --> M[(S3 mensagens)]
  F4 --> R[(S3 Excel, 1 dia)]
```

Três ideias guiam o desenho:

1. **A IA conversa, o código calcula.** Toda conta está em Python, com teste.
2. **O banco protege os dados.** O isolamento não depende de o código lembrar de filtrar.
3. **O menor desenho que resolve.** Sem servidor para manter e sem peça que ainda não tem uso.

## Caminho de um pedido

```mermaid
sequenceDiagram
  participant IA
  participant API as API Gateway
  participant C as Conector
  participant F as Função
  participant B as PostgreSQL
  IA->>API: chama antes_e_depois com o token
  API->>API: confere token e permissão izap/usar
  API->>C: entrega o pedido e o usuário
  C->>C: valida ferramenta e argumentos
  C->>F: usuário, argumentos e código do pedido
  F->>B: abre transação e informa o usuário
  B-->>F: só as linhas da empresa dele
  F->>F: calcula e monta o texto
  F-->>C: resposta
  C-->>IA: resposta em MCP
```

No Excel, a função salva o arquivo no S3 e devolve um link que vale 10 minutos. O código do pedido aparece nos registros das duas funções, o que permite seguir um problema de ponta a ponta.

## Módulos

O código usa funções simples. A única classe em produção é `Planilha`, que guarda células, estilos e resultados do Excel.

```mermaid
flowchart TD
  conector_mcp --> ferramentas
  conector_mcp -->|invoca na AWS| funcoes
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

| Módulo | Papel | Como funciona |
| --- | --- | --- |
| `conector_mcp.py` | Fala MCP com a IA | Trata `initialize`, `tools/list` e `tools/call`; não guarda sessão |
| `funcoes.py` | As quatro Lambdas | O mesmo molde abre o banco, chama a ferramenta e registra o tempo |
| `ferramentas.py` | Lista e resposta de cada ferramenta | Transforma números em textos prontos para a IA copiar |
| `calculo.py` | Todas as contas | Recebe os dados e devolve números; não acessa banco nem AWS |
| `relatorio.py` | Excel | Escreve fórmulas e também o resultado, para abrir certo no celular |
| `banco.py` | Leitura do banco | Uma transação por pedido, em páginas de mil linhas |
| `mensagens.py` | Textos prontos | Lê do S3 a cada 5 minutos; se falhar, usa a cópia do código |

Como `calculo.py` só recebe dados, as contas são testadas sem AWS e o banco pode mudar sem mexer nelas.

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
| `empresa_id` em toda tabela e nas chaves | Uma venda não consegue apontar para o comprador de outra empresa |
| Valor em `numeric`, não `float` | Dinheiro guardado sem erro de arredondamento |
| Regras `CHECK` | O banco recusa valor negativo, meio desconhecido ou pagamento antes da venda |
| Índice por empresa e data, e outro só das vendas em aberto | São as duas buscas que o sistema faz |
| `pago_em` vazio significa em aberto | Evita um campo de situação que poderia contradizer a data |

### Isolamento entre empresas

1. A função informa ao banco o usuário do login, válido só naquela transação.
2. `empresa_atual()` procura a empresa dele na tabela `acesso`, que a aplicação não consegue ler.
3. As regras de linha (`CREATE POLICY`) escondem tudo o que não é dessa empresa.
4. A aplicação entra como `izap_app`, que só lê e não pode desligar as regras.

Sem usuário válido, a consulta volta vazia. Os testes `rs01` e `rs02` tentam furar cada passo.

Mudança no banco: crie `banco/002_nome.sql`. Nunca edite um arquivo já aplicado.

## Ferramentas usadas e motivo

| Ferramenta | Para quê | Por que ela | Alternativa e o que pesou |
| --- | --- | --- | --- |
| AWS Lambda | Executar as funções | Uso irregular; não há servidor parado | Contêiner: melhor com uso constante, mas fica ligado |
| Python 3.13 | Linguagem | Boa para contas e Excel | Node: início rápido, Excel mais fraco |
| API Gateway (HTTP) | Porta de entrada | Confere o token e limita pedidos sem código | Endereço direto da Lambda: sem essas proteções |
| Cognito | Login com segundo fator | OAuth, exigido para ligar a IA, já na AWS | Auth0: mais recursos, outro fornecedor |
| MCP | Ligar à IA | O mesmo conector atende ChatGPT e Claude | Uma integração por IA: trabalho dobrado |
| Aurora PostgreSQL Serverless | Dados dos clientes | Relações, transações e regra de linha; cresce sozinho | DynamoDB: não filtra por linha desse jeito nem cruza tabelas |
| Data API | Ligar Lambda ao banco | Sem gerenciar conexões nem rede | Conexão direta com RDS Proxy: mais rápida, mais peças |
| S3 | Mensagens e Excel | Barato, com versões e link temporário | Guardar no banco: caro para arquivos |
| KMS e Secrets Manager | Chave e senha do banco | Senha fora do código | Variável de ambiente: mais exposta |
| CloudWatch, X-Ray e SNS | Registros, rastreio e alarmes | Já integrados à Lambda | Datadog: melhor painel, custo extra |
| SAM | AWS como código | Curto para Lambda | Terraform: serve a várias nuvens, mais longo |
| openpyxl | Montar o Excel | Faz fórmulas e gráficos sem o Excel instalado | XlsxWriter: também serviria |

Só no desenvolvimento: `pixeltable-pgserver` (PostgreSQL embutido, sem Docker), `psycopg` (ligação local), `ruff` (erros no código), `bandit` (falhas de segurança), `pip-audit` (dependências com falha conhecida), `cfn-lint` (template da AWS) e `coverage` (parte do código testada).

## O que cada decisão custa

| Decisão | Ganho | Custo |
| --- | --- | --- |
| Uma função por ferramenta, com código comum | Permissão, escala e falha separadas | Mudar o código comum publica todas |
| Um banco para todas as empresas | Simples de operar | Quem exigir banco próprio pede outra cópia da estrutura |
| Banco pausado em `dev` | Economia | O primeiro pedido pode levar vários segundos |
| Mensagens no S3 | Mudar texto sem publicar código | Leva até 5 minutos para valer |
| Conector MCP próprio | Pequeno e sem sessão | Acompanhar as versões do protocolo |

## Verificação

`verificar.py` roda ao mesmo tempo os testes, a análise do código, a de segurança, a das dependências e a do template. Depois mede o Excel com 10 mil vendas e guarda tudo em `medidas.csv`.

## Requisitos que dependem da publicação

| Código | Requisito | Evidência |
| --- | --- | --- |
| RNF02 | 95% dos pedidos em até 5 s | Alarme no template. Em `dev`, o banco pausa e o primeiro pedido demora mais |
| RNF03 | 99,5% de disponibilidade por mês | Banco reserva em `prod`; medir após publicar |
| RNF04 | Perder no máximo 5 min de dados; voltar em até 1 h | Backup contínuo do Aurora; falta ensaiar a restauração |
| RS08 | Criptografar dados guardados e em trânsito | Template |
| RS09 | Dar a cada função só a permissão de que precisa | Template |
| RS10 | Apagar os Excel depois de um dia e os registros depois de 90 | Template |

Também dependem dela o login com segundo fator e o link do Excel com prazo de 10 minutos.

| Ameaça | Defesa | O que sobra |
| --- | --- | --- |
| Link do Excel vazar | Vale 10 minutos e tem endereço aleatório | Quem tiver o link nesse prazo consegue baixar |
| Excesso de pedidos | Limite geral no API Gateway | Falta limite por empresa e WAF |

## Como publicar

Gera custo, mesmo parado. Precisa do AWS CLI e do SAM CLI, com uma conta configurada.

1. `sam build -t infra/template.yaml` e `sam deploy --guided --capabilities CAPABILITY_IAM`. Os endereços de retorno OAuth vêm do ChatGPT e do Claude.
2. `python banco/aplicar.py CLUSTER_ARN SEGREDO_MESTRE_ARN SEGREDO_APP_ARN`, com os valores que o deploy mostrar.
3. `aws s3 cp src/mensagens.json s3://BUCKET_MENSAGENS/pt-BR.json`
4. Crie o usuário no Cognito e ligue o `sub` dele à empresa na tabela `izap.acesso`.
5. No ChatGPT ou no Claude, adicione o conector com o endereço, o ID e o segredo do cliente do Cognito. Confirme essa ligação antes de prometer prazo: ela ainda não foi testada.
