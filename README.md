# Data Pilot

Painel de vendas em Python que também conversa. Você pergunta em português, e um agente de IA escolhe qual função chamar para responder.

O Python calcula de acordo com os dados, a IA recebe as perguntas em linguagem natural e explica. O painel e o chat usam as mesmas funções, então partem dos mesmos números.

**Feito com:** Python, pandas, Streamlit, Plotly e modelos gratuitos do OpenRouter.

## Prints

**Painel**

![Cards e gráfico de receita por mês no painel do Data Pilot](docs/painel.png)

![Receita perdida e taxa de cancelamento por categoria](docs/painel2.png)

**Conversa**

Embaixo de cada resposta aparecem o modelo que respondeu, a ferramenta usada e o resultado calculado pelo Python.

![Chat respondendo qual categoria mais cancela](docs/conversa.png)

![Chat respondendo quanto foi vendido de março a junho de 2025](docs/conversa2.png)

## O que o app faz

O menu lateral tem duas páginas:

- **Painel:** receita, pedidos, ticket médio, unidades vendidas, clientes únicos e taxa de cancelamento, com filtro por categoria. Tem gráficos de receita mensal, variação mês a mês, cancelamentos e melhores clientes.
- **Conversa:** responde perguntas sobre as vendas. Cada resposta mostra a ferramenta usada, o resultado bruto e o modelo que respondeu, para que dê para conferir o número.

## Dados

Os dados são **fictícios**. O arquivo `data/sales.csv` foi criado para este projeto, com a mesma estrutura da planilha de vendas usada no desafio. São 500 linhas de pedidos de uma loja em 2025, com valores faltantes e linhas duplicadas de propósito.

A limpeza (`src/preprocess.py`) gera o `data_processed/sales_cleaned.csv`, com 473 linhas:

| Problema | O que o código faz |
|---|---|
| Status escrito de formas diferentes | Padroniza em letras minúsculas |
| 12 linhas duplicadas | Remove |
| 15 linhas sem data, quantidade, preço ou status | Remove, em vez de estimar um valor |
| Categoria ou cidade vazia | Recupera pelo produto ou pelo cliente |
| Canal vazio | Marca como "não informado" |

O arquivo limpo usa `;` como separador e vírgula como decimal.

## Como instalar e rodar

Você precisa do [Git](https://git-scm.com/) e do [uv](https://docs.astral.sh/uv/), que instala o Python e as bibliotecas do projeto. Se não tiver o uv, rode `pip install uv`.

**1. Baixe o projeto e instale as dependências**

```
git clone https://github.com/JHuMorales/data-pilot.git
cd data-pilot
uv sync
```

**2. Configure a chave do chat**

Crie uma chave em [openrouter.ai/keys](https://openrouter.ai/keys) e copie o arquivo de exemplo:

```
cp .env.example .env
```

Abra o `.env` e preencha:

```
OPENROUTER_API_KEY=sua-chave
OPENROUTER_MODEL=google/gemma-4-31b-it:free
```

O `.env` está no `.gitignore` e nunca deve ir para o GitHub. Sem a chave, o painel funciona, e só o chat fica desligado.

**3. Abra o app**

```
uv run streamlit run src/app.py
```

Para refazer a limpeza e ver as métricas principais no terminal, rode `uv run python main.py`.

## Como o chat funciona

1. O modelo recebe a pergunta e a descrição das ferramentas.
2. Ele responde com o nome da ferramenta e os parâmetros que quer usar.
3. O Python executa a função e devolve o resultado.
4. O modelo escreve a resposta com esse resultado.

O ciclo está em `src/llm.py`, sem framework de agentes. O modelo padrão é o Gemma 4 31B, gratuito no OpenRouter. Se ele falhar, o código tenta o `openrouter/free`.

### Ferramentas que o modelo pode chamar

| Ferramenta | Pergunta que responde | Parâmetros |
|---|---|---|
| `total_revenue` | Quanto foi vendido? | |
| `total_orders` | Quantas compras foram concluídas? | |
| `average_ticket` | Quanto cada pedido gerou, em média? | |
| `units_sold` | Quantas unidades saíram? | |
| `unique_customers` | Quantos compradores únicos? | |
| `cancellation_rate` | Qual o percentual de cancelamento? | |
| `lost_revenue` | Quanta receita foi perdida com cancelamentos? | |
| `cancellation_rate_by` | Qual canal, categoria ou cidade mais cancela? | `column`: canal, categoria ou cidade |
| `average_revenue_per_customer` | Quanto cada cliente gasta, em média? | |
| `top_customers` | Quem são os melhores clientes? | `limit`: quantos clientes mostrar (padrão: 10) |
| `monthly_change` | Quanto a receita variou de um mês para o outro? | |
| `revenue_by_period` | Quanto foi vendido entre duas datas? | `start_date` e `end_date`: AAAA-MM-DD |

Todas aceitam também o parâmetro opcional `categoria`.

### Perguntas para testar

As respostas abaixo foram calculadas pelo código a partir de `data/sales.csv`, sem filtro no painel. O texto do chat varia, mas o número deve ser o mesmo.

| Pergunta | Resposta correta |
|---|---|
| Qual foi a receita total? | R$ 365.551,42 |
| Qual é a receita da categoria Móveis? | R$ 58.718,41 |
| Qual canal mais cancela? | Aplicativo, com 16,67% |
| Quem é o meu melhor cliente? | CLI-008, com R$ 16.065,58 |
| Quanto vendemos de março a junho de 2025? | R$ 112.962,18 |

## Melhorias escolhidas

O desafio pedia uma melhoria. Fiz três, cada uma com métrica, gráfico e pergunta no chat:

| Melhoria | Métrica | Gráfico | Pergunta de exemplo |
|---|---|---|---|
| Cancelamentos | Receita perdida | Taxa por canal, categoria ou cidade | Qual canal mais cancela? |
| Melhores clientes | Receita média por cliente | 10 clientes que mais compraram | Quem são meus 5 melhores clientes? |
| Vendas por período | Variação sobre o mês anterior | Variação mês a mês | Quanto vendemos de março a junho? |

## Estrutura

```
├── .streamlit/config.toml            # cores e fontes do app
├── data/sales.csv                    # dados brutos
├── data_processed/sales_cleaned.csv  # dados limpos
├── docs/                             # prints do painel e da conversa
├── src/
│   ├── preprocess.py                 # limpeza dos dados
│   ├── metrics.py                    # uma função por pergunta
│   ├── llm.py                        # ferramentas e conversa com o modelo
│   ├── app.py                        # painel e chat no Streamlit
│   └── style.css                     # detalhes visuais do menu, dos cards e do chat
├── main.py                           # roda a limpeza e mostra as métricas
├── .env.example                      # modelo do arquivo de configuração
├── pyproject.toml                    # dependências
└── uv.lock                           # versões exatas das dependências
```

## Limitações

- O modelo é instruído a não inventar números, mas pode errar ao escrever a resposta. Por isso o chat mostra o resultado bruto da ferramenta.
- Sem créditos, o OpenRouter limita os modelos gratuitos a [50 requisições por dia](https://openrouter.ai/docs/faq). Cada pergunta com ferramenta usa pelo menos duas.
- As fontes vêm do Google Fonts. Sem internet, o app usa uma fonte padrão.
- Como os dados são fictícios, os resultados não dizem nada sobre uma loja real.
