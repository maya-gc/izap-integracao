# iZap Caixa: protótipo

Um lojista pergunta como o split payment muda o caixa dele e recebe um quadro simples de antes e depois. O detalhe vai para um Excel que ele manda ao contador. Todos os dados são fictícios.

```
Você no terminal  ->  IA (Claude, Qwen ou demo)  ->  ferramentas da iZap  ->  quadro simples + Excel
ChatGPT / Claude  ->  servidor_mcp.py            ->  as mesmas ferramentas
```

A IA só conversa e escolhe a ferramenta. As contas ficam em `calculo.py`.

## Começar no Windows

1. Dê dois cliques em `instalar.bat`. Ele cria a pasta `.venv` aqui dentro, instala tudo nela e roda os testes. Precisa de internet e do Python 3.10 ou mais novo.
2. Dê dois cliques em `iniciar.bat` e digite um número de 1 a 4, ou escreva sua pergunta.

Atualizou o código? Rode o `instalar.bat` de novo.

Sem chave e sem o modelo Qwen padrão, ele abre no modo `demo`. Esse modo não usa IA nem internet: reconhece palavras-chave e dá respostas prontas. Para forçar, rode `iniciar.bat --ia demo` no terminal.

Para o Claude Code instalar e conferir tudo, use o texto de `PROMPT_CLAUDE_CODE.md`.

## Usar com IA

**Qwen no seu computador:** com o Ollama aberto, rode:

```
ollama pull qwen2.5:3b
iniciar.bat --ia ollama
```

Para outro modelo: `iniciar.bat --ia ollama --modelo qwen3:4b`. O modelo precisa aceitar ferramentas ("tools"). Modelos pequenos às vezes escolhem a ferramenta errada, então confira se o quadro certo apareceu. O Ollama guarda os modelos na pasta dele, fora deste projeto.

**Claude dentro do Claude Code:** depois de instalar, rode o comando abaixo nesta pasta, abra o Claude Code e aprove o servidor `izap-caixa`. Aí é só pedir o diagnóstico na conversa. Não precisa de chave de API.

```
claude mcp add izap-caixa --scope project -- .venv\Scripts\python.exe servidor_mcp.py --stdio
```

**Claude no terminal:** copie `.env.example` como `.env`, coloque sua chave de https://platform.claude.com e rode `iniciar.bat --ia claude`. O uso da API é pago.

## Roteiro para mostrar ao Ivan

1. Digite `1`. O caixa da distribuidora fica negativo com split, e a cobrança resolve.
2. Digite `3`. Mostra quem cobrar e uma mensagem pronta.
3. Digite `4`. Abra o Excel e mostre a primeira aba.
4. Digite `/empresa` e depois `1`. Para a clínica, nada muda agora.

O Excel vai para a pasta `relatorios`. Para outro lugar, use `--pasta CAMINHO`. Na aba Premissas, mude uma célula amarela e os números recalculam.

## Demonstração para apresentar

Abra `demo/izap-demo.html` com dois cliques. É uma simulação da conversa no ChatGPT ou no Claude, no computador e no celular. Funciona sem internet e o Excel baixado é o do projeto.

- Seta para a direita ou Page Down (passador de slides): avança. Durante uma resposta, mostra o resto na hora.
- `H`: esconde a barra de cima. `Esc`: fecha a prévia do Excel.
- No celular: envie o arquivo para o aparelho e abra no navegador. A conversa ocupa a tela toda.

As respostas são prontas, sem IA, e os números vêm do projeto. Mudou os dados ou as contas? Rode `.venv\Scripts\python.exe gerar_demo.py`. A tela fica em `demo/modelo.html`.

## Ligar ao ChatGPT

```
servidor-chatgpt.bat
ngrok http 8000 --host-header=localhost:8000
```

Nas configurações do ChatGPT, adicione um conector com o endereço que o ngrok mostrar, mais `/mcp`. Essa opção pode exigir o modo de desenvolvedor e depende do seu plano. O servidor não tem login: use só com estes dados e feche o ngrok ao terminar.

Neste teste, o Excel é salvo no computador que roda o servidor. Na versão real, a iZap precisa devolver um link para baixar o arquivo.

## Testes automáticos

`.venv\Scripts\python.exe testes.py` confere os dados, as contas, o Excel, as telas, a conversa e o servidor MCP. Não usa internet nem precisa de chave. O `instalar.bat` também roda esses testes.

## Simplificações

- O valor da venda já inclui IBS e CBS, com alíquota total de 10,5% em 2027.
- As vendas futuras repetem a média das últimas 12 semanas.
- O split vale para vendas a empresas por Pix ou boleto, a partir de 05/07/2027. Essa data é da simulação, não oficial.
- Na projeção, o split separa o imposto inteiro e o crédito das compras fica para o mês seguinte. É o pior caso.
- "Dinheiro do imposto que gira no caixa" é uma média diária. A projeção pode mostrar diferença maior porque soma o crédito parado.
- O imposto vence no último dia útil do mês seguinte, sem considerar feriados.
- A cobrança recupera 70% dos atrasados em quatro semanas. É uma hipótese.

Um contador precisa validar essas regras antes de qualquer uso real.

## Arquivos

| Arquivo | Função |
| --- | --- |
| `cli.py` | Menu e conversa no terminal |
| `tela.py` | Quadros que o lojista vê |
| `ia.py` | Conexão com Claude e Qwen, e modo demo |
| `ferramentas.py` | O que a IA pode chamar |
| `calculo.py` | Antes e depois e projeção |
| `relatorio.py` | Excel |
| `servidor_mcp.py` | Conexão com ChatGPT ou Claude |
| `gerar_dados.py` | Cria os dados fictícios |
| `testes.py` | Confere as contas, o Excel e a conversa |
| `exemplo/` | Um relatório pronto, para ver sem rodar nada |
| `relatorios/` | Onde os relatórios são salvos |
| `CLAUDE.md` | Regras do projeto para o Claude Code |
| `PROMPT_CLAUDE_CODE.md` | Prompts curtos para conferir e mudar o projeto |
| `PROMPT.md` | Pedido completo desta versão |
