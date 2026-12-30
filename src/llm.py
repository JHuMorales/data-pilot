"""Chat layer: send the question to OpenRouter and run the tool the model picks.

Python calculates, the model only explains.
"""

# (EN) Imports and constants
# (PT) Importações e constantes

import json
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from openai import AuthenticationError, OpenAI, OpenAIError, RateLimitError

import metrics

# (EN) Read the .env file, so the key never appears in the code.
# (PT) Ler o arquivo .env, para a chave nunca aparecer no código.
load_dotenv(Path(__file__).resolve().parent.parent / '.env')

# (EN) OpenRouter follows the OpenAI format, so the same library works by changing the address.
# (PT) O OpenRouter segue o formato da OpenAI, então a mesma biblioteca funciona trocando o endereço.
BASE_URL = 'https://openrouter.ai/api/v1'

# (EN) The backup is used only when the main model fails. It is a router that picks any free model available.
# (PT) O reserva só é usado quando o modelo principal falha. Ele é um roteador que escolhe um modelo gratuito disponível.
MODEL = os.getenv('OPENROUTER_MODEL') or 'google/gemma-4-31b-it:free'
BACKUP_MODEL = 'openrouter/free'

# (EN) Limit of model calls per question, so a confused model cannot loop forever.
# (PT) Limite de chamadas ao modelo por pergunta, para um modelo confuso não ficar em repetição infinita.
MAX_STEPS = 5


# (EN) Tools: what the model reads to decide which function to call
# (PT) Ferramentas: o que o modelo lê para decidir qual função chamar

def describe_tool(name, description, parameters=None, required=None):
    """Describe one function in the format the API expects."""
    # (EN) Every tool accepts an optional category, just like the filter of the dashboard.
    # (PT) Toda ferramenta aceita uma categoria opcional, igual ao filtro do painel.
    properties = {
        'categoria': {'type': 'string', 'description': 'Optional product category. Omit it to use all categories.'},
    }
    properties.update(parameters or {})
    return {
        'type': 'function',
        'function': {
            'name': name,
            'description': description,
            'parameters': {'type': 'object', 'properties': properties, 'required': required or []},
        },
    }


TOOLS = [
    describe_tool('total_revenue', 'Total revenue in R$ of the completed orders.'),
    describe_tool('total_orders', 'Number of completed orders.'),
    describe_tool('average_ticket', 'Average revenue in R$ per completed order (ticket médio).'),
    describe_tool('units_sold', 'Number of product units sold in the completed orders.'),
    describe_tool('unique_customers', 'Number of different customers with a completed order.'),
    describe_tool('cancellation_rate', 'Percentage of all orders that were cancelled.'),
    describe_tool('lost_revenue', 'Revenue in R$ lost to cancelled orders.'),
    describe_tool('average_revenue_per_customer', 'Average revenue in R$ per customer.'),
    describe_tool('monthly_change', 'Revenue in R$ of each month and its percentage change over the previous month.'),
    describe_tool(
        'cancellation_rate_by',
        'Cancellation rate (%) for each sales channel, category or city, highest first.',
        parameters={'column': {'type': 'string', 'enum': ['canal', 'categoria', 'cidade']}},
        required=['column'],
    ),
    describe_tool(
        'top_customers',
        'Customers that generated the most revenue in R$, highest first.',
        parameters={'limit': {'type': 'integer', 'description': 'How many customers to return. Default: 10.'}},
    ),
    describe_tool(
        'revenue_by_period',
        'Revenue in R$ of the completed orders between two dates, both included.',
        parameters={
            'start_date': {'type': 'string', 'description': 'First day, in the format YYYY-MM-DD.'},
            'end_date': {'type': 'string', 'description': 'Last day, in the format YYYY-MM-DD.'},
        },
        required=['start_date', 'end_date'],
    ),
]

# (EN) Name the model asks for -> function that runs. Only the functions listed here can be called.
# (PT) Nome que o modelo pede -> função que roda. Só as funções listadas aqui podem ser chamadas.
TOOL_FUNCTIONS = {
    'total_revenue': metrics.total_revenue,
    'total_orders': metrics.total_orders,
    'average_ticket': metrics.average_ticket,
    'units_sold': metrics.units_sold,
    'unique_customers': metrics.unique_customers,
    'cancellation_rate': metrics.cancellation_rate,
    'lost_revenue': metrics.lost_revenue,
    'average_revenue_per_customer': metrics.average_revenue_per_customer,
    'monthly_change': metrics.monthly_change,
    'cancellation_rate_by': metrics.cancellation_rate_by,
    'top_customers': metrics.top_customers,
    'revenue_by_period': metrics.revenue_by_period,
}


# (EN) Run the tool the model asked for
# (PT) Executar a ferramenta que o modelo pediu

def run_tool(df, name, arguments_text):
    """Run one tool and return its result as JSON text, the format the model can read."""
    # (EN) The model can get a name, a date or a parameter wrong. The error goes back to it, so it can try again.
    # (PT) O modelo pode errar um nome, uma data ou um parâmetro. O erro volta para ele, que pode tentar de novo.
    try:
        function = TOOL_FUNCTIONS[name]
        arguments = json.loads(arguments_text or '{}')

        category = arguments.pop('categoria', None)
        if category:
            options = sorted(df['categoria'].unique())
            if category not in options:
                raise ValueError(f'unknown category, the options are {options}')
            df = df[df['categoria'] == category]

        # (EN) ** unpacks the dictionary: each key becomes a named argument.
        # (PT) ** desempacota o dicionário: cada chave vira um argumento nomeado.
        result = function(df, **arguments)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        return json.dumps({'error': f'{type(error).__name__}: {error}'}, ensure_ascii=False)

    if isinstance(result, pd.DataFrame):
        return result.to_json(orient='records', force_ascii=False)
    return json.dumps({'result': result})


# (EN) Talk to the model
# (PT) Conversar com o modelo

class ChatError(Exception):
    """A problem with the chat, with a message ready to be shown on the screen."""


def has_api_key():
    """Tell if the OpenRouter key was configured in the .env file."""
    return bool(os.getenv('OPENROUTER_API_KEY'))


def build_instructions(df):
    """Return the rules the model must follow, with the period covered by the data."""
    first_day = df['data'].min().date()
    last_day = df['data'].max().date()
    return (
        'You are Data Pilot, an assistant that answers questions about the sales of a store. '
        'Always answer in Brazilian Portuguese, in a short and clear way. '
        'Every number must come from a tool: never calculate, estimate or invent one. '
        'If no tool can answer the question, say so and suggest what you can answer. '
        'Write money as R$ 1.234,56. '
        f'The data goes from {first_day} to {last_day}.'
    )


def call_model(client, model, messages):
    """Send the messages and the tools to one model and return the response."""
    try:
        response = client.chat.completions.create(model=model, messages=messages, tools=TOOLS)
    except AuthenticationError:
        raise ChatError('O OpenRouter recusou a chave. Confira o OPENROUTER_API_KEY no arquivo .env.')
    except RateLimitError:
        raise ChatError('O limite de uso dos modelos gratuitos foi atingido. Espere um pouco e tente de novo.')
    except OpenAIError as error:
        raise ChatError(f'O modelo não respondeu. Tente de novo. Detalhe: {error}')

    # (EN) A free model can fail and still send a response, but with no text and no tool request.
    # (PT) Um modelo gratuito pode falhar e mesmo assim enviar uma resposta, só que sem texto e sem pedido de ferramenta.
    if not response.choices:
        raise ChatError('O modelo devolveu uma resposta vazia. Tente de novo.')
    reply = response.choices[0].message
    if not reply.content and not reply.tool_calls:
        raise ChatError('O modelo devolveu uma resposta vazia. Tente de novo.')
    return response


def call_with_backup(client, messages):
    """Try the main model first and, if it fails, the backup."""
    try:
        return call_model(client, MODEL, messages)
    except ChatError as error:
        # (EN) Shown only in the terminal, so we know why the main model did not answer.
        # (PT) Mostrado só no terminal, para sabermos por que o modelo principal não respondeu.
        print(f'Main model failed, using the backup. Reason: {error}')
        return call_model(client, BACKUP_MODEL, messages)


def answer_question(df, history):
    """Answer the last question of the history. Return the text, the tools used and the model that answered."""
    # (EN) max_retries=0 because the backup model is already our second attempt.
    # (PT) max_retries=0 porque o modelo reserva já é a nossa segunda tentativa.
    client = OpenAI(base_url=BASE_URL, api_key=os.getenv('OPENROUTER_API_KEY'), timeout=60, max_retries=0)
    messages = [{'role': 'system', 'content': build_instructions(df)}] + history
    tools_used = []

    # (EN) The agent loop: the model asks for a tool, Python runs it, and the result goes back to the model.
    # (PT) O ciclo do agente: o modelo pede uma ferramenta, o Python executa, e o resultado volta para o modelo.
    for _ in range(MAX_STEPS):
        response = call_with_backup(client, messages)
        reply = response.choices[0].message

        # (EN) No tool requested means this is the final answer.
        # (PT) Nenhuma ferramenta pedida significa que esta é a resposta final.
        if not reply.tool_calls:
            return reply.content, tools_used, response.model

        messages.append(reply)
        for call in reply.tool_calls:
            result = run_tool(df, call.function.name, call.function.arguments)
            tools_used.append({'name': call.function.name, 'arguments': call.function.arguments, 'result': result})
            # (EN) tool_call_id tells the model which request this result belongs to.
            # (PT) tool_call_id diz ao modelo a qual pedido este resultado pertence.
            messages.append({'role': 'tool', 'tool_call_id': call.id, 'content': result})

    raise ChatError('O modelo não chegou a uma resposta. Tente reformular a pergunta.')
