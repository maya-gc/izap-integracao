# iZap Integração

O produto: ChatGPT e Claude consultam os dados do lojista na iZap, sem fazer conta. Funções Lambda em Python leem o PostgreSQL, calculam e montam o Excel. A apresentação fica em outro projeto, `izap-exibicao`.

**Situação:** testado neste computador, com PostgreSQL de verdade. Ainda não foi publicado na AWS.

| Pasta | O que tem |
| --- | --- |
| `src/` | O que vai para a Lambda |
| `banco/` | Tabelas e regras de acesso |
| `infra/` | A AWS como código (SAM) |
| `local/` | Dados fictícios, servidor local e exportação. Não vai para a AWS |
| `docs/` | Ideia, requisitos, arquitetura, tecnologias, qualidade e plano para a AWS |

## Usar neste computador

Precisa do Python 3.13.

```
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r src\requirements.txt -r requirements-dev.txt
.venv\Scripts\python.exe verificar.py
.venv\Scripts\python.exe local\servidor.py
```

O último comando abre o conector em `http://127.0.0.1:8000/mcp`, sem login e só com dados fictícios. No Claude Code: `claude mcp add --transport http izap http://127.0.0.1:8000/mcp`.

## Publicar na AWS

Gera custo, mesmo parado. Precisa do AWS CLI e do SAM CLI, com uma conta configurada.

1. `sam build -t infra/template.yaml` e `sam deploy --guided --capabilities CAPABILITY_IAM`. Os endereços de retorno OAuth vêm do ChatGPT e do Claude.
2. `python banco/aplicar.py CLUSTER_ARN SEGREDO_MESTRE_ARN SEGREDO_APP_ARN`, com os valores que o deploy mostrar.
3. `aws s3 cp src/mensagens.json s3://BUCKET_MENSAGENS/pt-BR.json`
4. Crie o usuário no Cognito e ligue o `sub` dele à empresa na tabela `izap.acesso`.
5. No ChatGPT ou no Claude, adicione o conector com o endereço, o ID e o segredo do cliente do Cognito. Confirme essa ligação antes de prometer prazo: ela ainda não foi testada.
