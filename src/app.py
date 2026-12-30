"""Streamlit interface: sales dashboard and chat with the data.

Run from the project root: uv run streamlit run src/app.py
"""

# (EN) Imports and constants
# (PT) Importações e constantes

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import llm
import metrics
from preprocess import CLEANED_FILE, load_cleaned_sales, run_pipeline

# (EN) Chart colors. Falls are orange, not red: green and red look alike to many color-blind people.
# (PT) Cores dos gráficos. As quedas são laranja, e não vermelhas: verde e vermelho se confundem para muitos daltônicos.
GREEN = '#10a56a'
LIGHT_GREEN = 'rgba(16, 165, 106, 0.15)'
ORANGE = '#e76624'

# (EN) Extra style of the page, applied on top of the theme.
# (PT) Estilo extra da página, aplicado por cima do tema.
STYLE_FILE = Path(__file__).resolve().parent / 'style.css'

# (EN) Icons of the chat, one for each role.
# (PT) Ícones da conversa, um para cada papel.
AVATARS = {'user': ':material/person:', 'assistant': ':material/monitoring:'}

# (EN) Text shown on the screen -> column of the data.
# (PT) Texto mostrado na tela -> coluna dos dados.
CANCELLATION_GROUPS = {'Canal': 'canal', 'Categoria': 'categoria', 'Cidade': 'cidade'}


# (EN) Formatting: Python calculates, these functions only change how it looks
# (PT) Formatação: o Python calcula, estas funções só mudam a aparência

def format_number(value, decimals=0):
    """Format a number in the Brazilian style: 1.234,56."""
    # (EN) Python writes 1,234.56. The '_' is a temporary mark to swap the comma and the dot.
    # (PT) O Python escreve 1,234.56. O '_' é uma marca temporária para trocar a vírgula e o ponto.
    text = f'{value:,.{decimals}f}'
    return text.replace(',', '_').replace('.', ',').replace('_', '.')


def format_brl(value):
    """Format a number as Brazilian currency."""
    return 'R$ ' + format_number(value, 2)


def show_chart(fig):
    """Apply the same look to every chart and show it."""
    # (EN) separators=',.' makes Plotly write numbers in the Brazilian style too.
    # (PT) separators=',.' faz o Plotly também escrever os números no padrão brasileiro.
    fig.update_layout(
        separators=',.',
        xaxis_title=None,
        yaxis_title=None,
        height=380,
        margin={'t': 60, 'b': 20},
        barcornerradius=4,
    )
    with st.container(border=True):
        st.plotly_chart(fig)


# (EN) Main cards
# (PT) Cards principais

def show_main_cards(df):
    col1, col2, col3 = st.columns(3)
    col1.metric('Receita total', format_brl(metrics.total_revenue(df)), border=True)
    col2.metric('Pedidos concluídos', format_number(metrics.total_orders(df)), border=True)
    col3.metric('Ticket médio', format_brl(metrics.average_ticket(df)), border=True)

    col4, col5, col6 = st.columns(3)
    col4.metric('Unidades vendidas', format_number(metrics.units_sold(df)), border=True)
    col5.metric('Clientes únicos', format_number(metrics.unique_customers(df)), border=True)
    col6.metric('Taxa de cancelamento', format_number(metrics.cancellation_rate(df), 1) + '%', border=True)


# (EN) Monthly sales and sales by period
# (PT) Vendas por mês e por período

def show_sales_over_time(df, first_day, last_day):
    st.header('Vendas no tempo')

    table = metrics.monthly_change(df)

    fig = px.line(table, x='mes', y='receita', markers=True, title='Receita por mês (R$)')
    fig.update_traces(
        line_color=GREEN,
        fill='tozeroy',
        fillcolor=LIGHT_GREEN,
        hovertemplate='%{x|%m/%Y}<br>R$ %{y:,.2f}<extra></extra>',
    )
    # (EN) Some days of space on each side, so the first and the last month are not cut.
    # (PT) Alguns dias de espaço em cada lado, para o primeiro e o último mês não ficarem cortados.
    months = pd.to_datetime(table['mes'])
    space = pd.Timedelta(days=12)
    fig.update_xaxes(dtick='M1', tickformat='%m/%Y', range=[months.min() - space, months.max() + space])
    # (EN) Start at zero, so a small drop does not look like a big one.
    # (PT) Começar do zero, para uma queda pequena não parecer grande.
    fig.update_yaxes(rangemode='tozero', tickformat=',.0f')
    show_chart(fig)

    # (EN) The first month has no previous month to compare with, so it leaves this chart.
    # (PT) O primeiro mês não tem mês anterior para comparar, então sai deste gráfico.
    changes = table.dropna(subset=['variacao'])
    colors = [GREEN if change >= 0 else ORANGE for change in changes['variacao']]

    fig = px.bar(changes, x='mes', y='variacao', title='Variação da receita sobre o mês anterior (%)')
    fig.update_traces(
        marker_color=colors,
        texttemplate='%{y:+.0f}%',
        textposition='outside',
        cliponaxis=False,
        hovertemplate='%{x|%m/%Y}<br>%{y:+.1f}%<extra></extra>',
    )
    fig.update_xaxes(dtick='M1', tickformat='%m/%Y')
    fig.update_yaxes(ticksuffix='%')
    show_chart(fig)

    # (EN) Revenue between two dates chosen by the user.
    # (PT) Receita entre duas datas escolhidas pelo usuário.
    col1, col2, col3 = st.columns(3)
    start_date = col1.date_input('De', first_day, first_day, last_day, format='DD/MM/YYYY')
    end_date = col2.date_input('Até', last_day, first_day, last_day, format='DD/MM/YYYY')

    if start_date > end_date:
        st.warning('A data inicial não pode ser depois da data final.')
    else:
        col3.metric('Receita no período', format_brl(metrics.revenue_by_period(df, start_date, end_date)), border=True)


# (EN) Cancellations
# (PT) Cancelamentos

def show_cancellations(df):
    st.header('Cancelamentos')
    st.metric('Receita perdida', format_brl(metrics.lost_revenue(df)), border=True)

    group = st.selectbox('Ver a taxa por', list(CANCELLATION_GROUPS))
    column = CANCELLATION_GROUPS[group]
    table = metrics.cancellation_rate_by(df, column)

    fig = px.bar(
        table, x='taxa_cancelamento', y=column, orientation='h',
        custom_data=['cancelados', 'pedidos'],
        title=f'Taxa de cancelamento por {group.lower()} (%)',
    )
    fig.update_traces(
        marker_color=GREEN,
        texttemplate='%{x:.1f}%',
        textposition='outside',
        cliponaxis=False,
        hovertemplate='%{y}<br>%{x:.1f}%: %{customdata[0]} de %{customdata[1]} pedidos<extra></extra>',
    )
    # (EN) Each bar already shows its value, so the axis would only repeat it.
    # (PT) Cada barra já mostra o seu valor, então o eixo só repetiria a informação.
    fig.update_xaxes(visible=False)
    # (EN) Plotly draws from bottom to top. Reversing puts the highest rate on top.
    # (PT) O Plotly desenha de baixo para cima. Inverter coloca a maior taxa no topo.
    fig.update_yaxes(autorange='reversed')
    show_chart(fig)


# (EN) Best customers
# (PT) Melhores clientes

def show_customers(df):
    st.header('Melhores clientes')
    st.metric('Receita média por cliente', format_brl(metrics.average_revenue_per_customer(df)), border=True)

    table = metrics.top_customers(df, limit=10)

    fig = px.bar(table, x='receita', y='cliente_id', orientation='h', title='10 clientes que mais compraram (R$)')
    fig.update_traces(
        marker_color=GREEN,
        texttemplate='%{x:,.0f}',
        textposition='outside',
        cliponaxis=False,
        hovertemplate='%{y}<br>R$ %{x:,.2f}<extra></extra>',
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(autorange='reversed')
    show_chart(fig)


# (EN) Dashboard menu
# (PT) Menu do painel

def show_dashboard():
    df = load_cleaned_sales()

    # (EN) Taken before the filter, so changing the category does not reset the chosen dates.
    # (PT) Calculadas antes do filtro, para que trocar a categoria não apague as datas escolhidas.
    first_day = df['data'].min().date()
    last_day = df['data'].max().date()

    # (EN) Filter before drawing, so the cards and all the charts follow the chosen categories.
    # (PT) Filtrar antes de desenhar, para os cards e todos os gráficos seguirem as categorias escolhidas.
    categories = st.sidebar.multiselect('Categorias', sorted(df['categoria'].unique()), placeholder='Todas')
    if categories:
        df = df[df['categoria'].isin(categories)]

    show_main_cards(df)
    show_sales_over_time(df, first_day, last_day)
    show_cancellations(df)
    show_customers(df)


# (EN) Chat menu
# (PT) Menu da conversa

def show_message(message):
    """Show one message of the chat and, for the answers, the tools behind it."""
    with st.chat_message(message['role'], avatar=AVATARS[message['role']]):
        # (EN) Streamlit reads text between two $ as a math formula, so 'R$' must be escaped.
        # (PT) O Streamlit lê o texto entre dois $ como fórmula matemática, então o 'R$' precisa de escape.
        st.markdown(message['content'].replace('\\$', '$').replace('$', '\\$'))

        if message['role'] == 'assistant':
            st.caption(f"Modelo: {message['model']}")
            if not message['tools']:
                st.caption('Nenhuma ferramenta foi usada nesta resposta.')
            for tool in message['tools']:
                with st.expander(f"Ferramenta usada: {tool['name']}"):
                    st.code(f"{tool['arguments']}\n{tool['result']}", language='json', wrap_lines=True)


def show_chat():
    df = load_cleaned_sales()
    st.header('Conversa com os dados')

    if not llm.has_api_key():
        st.info('Para conversar, copie o .env.example para .env, coloque a sua chave do OpenRouter e reinicie o app.')
        return

    # (EN) Streamlit runs the whole file again at each interaction. session_state keeps the chat between runs.
    # (PT) O Streamlit roda o arquivo inteiro de novo a cada interação. O session_state guarda a conversa entre elas.
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    for message in st.session_state.messages:
        show_message(message)

    text = st.chat_input('Exemplo: qual canal mais cancela?')
    if not text:
        return

    question = {'role': 'user', 'content': text}
    show_message(question)

    # (EN) The model only needs the role and the text of the last messages, not the tool details.
    # (PT) O modelo só precisa do papel e do texto das últimas mensagens, não dos detalhes das ferramentas.
    recent = st.session_state.messages[-10:] + [question]
    history = [{'role': message['role'], 'content': message['content']} for message in recent]

    try:
        with st.spinner('Consultando os dados...'):
            content, tools, model = llm.answer_question(df, history)
    except llm.ChatError as error:
        st.error(str(error))
        return

    answer = {'role': 'assistant', 'content': content, 'tools': tools, 'model': model}
    show_message(answer)
    # (EN) Save only after a successful answer, so a failed question does not confuse the next one.
    # (PT) Salvar só depois de uma resposta com sucesso, para uma falha não confundir a próxima pergunta.
    st.session_state.messages += [question, answer]


# (EN) Page
# (PT) Página

st.set_page_config(page_title='Data Pilot', layout='wide')
st.html(STYLE_FILE)

# (EN) On the first run the cleaned file may not exist yet, so create it.
# (PT) Na primeira execução o arquivo limpo pode não existir ainda, então ele é criado.
if not CLEANED_FILE.exists():
    run_pipeline()

# (EN) Each page is a function. st.navigation draws the menu and returns the page the user chose.
# (PT) Cada página é uma função. O st.navigation desenha o menu e devolve a página que o usuário escolheu.
page = st.navigation([
    st.Page(show_dashboard, title='Painel', icon=':material/space_dashboard:', default=True),
    st.Page(show_chat, title='Conversa', icon=':material/forum:', url_path='conversa'),
])

st.title('Data Pilot')
page.run()
