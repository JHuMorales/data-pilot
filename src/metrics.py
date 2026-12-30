"""Business metrics: one function per question.

Every function receives the cleaned sales data, so the dashboard and the chat get the same numbers.
"""

# (EN) Imports
# (PT) Importações

import pandas as pd


# (EN) Base filter
# (PT) Filtro base

def completed_orders(df):
    """Return only the completed orders."""
    return df[df['status'] == 'concluido']


# (EN) How much was sold?
# (PT) Quanto foi vendido?

def total_revenue(df):
    """Return the revenue of the completed orders."""
    return round(float(completed_orders(df)['receita'].sum()), 2)


# (EN) How many purchases were completed?
# (PT) Quantas compras foram concluídas?

def total_orders(df):
    """Return the number of completed orders."""
    return int(completed_orders(df)['pedido_id'].nunique())


# (EN) How much did each order bring in, on average?
# (PT) Quanto cada pedido gerou, em média?

def average_ticket(df):
    """Return the average revenue per completed order."""
    orders = total_orders(df)
    # (EN) A filter can leave no orders, and dividing by zero would break the app.
    # (PT) Um filtro pode não deixar nenhum pedido, e dividir por zero quebraria o app.
    if orders == 0:
        return 0.0
    return round(total_revenue(df) / orders, 2)


# (EN) How many units were sold?
# (PT) Quantas unidades saíram?

def units_sold(df):
    """Return the number of units in the completed orders."""
    return int(completed_orders(df)['quantidade'].sum())


# (EN) How many different customers bought?
# (PT) Quantos compradores únicos?

def unique_customers(df):
    """Return the number of different customers with a completed order."""
    # (EN) nunique() ignores orders without a customer id.
    # (PT) nunique() ignora os pedidos sem identificação do cliente.
    return int(completed_orders(df)['cliente_id'].nunique())


# (EN) What percentage of the orders was cancelled?
# (PT) Qual o percentual de cancelamento?

def cancellation_rate(df):
    """Return the percentage of orders that were cancelled (0 to 100)."""
    # (EN) The only metric that uses all orders, because it compares the cancelled ones with the total.
    # (PT) A única métrica que usa todos os pedidos, porque compara os cancelados com o total.
    all_orders = df['pedido_id'].nunique()
    if all_orders == 0:
        return 0.0
    cancelled = df[df['status'] == 'cancelado']['pedido_id'].nunique()
    return round(cancelled / all_orders * 100, 2)


# (EN) How much was sold in each month? (data for the monthly chart)
# (PT) Quanto foi vendido em cada mês? (dados do gráfico mensal)

def revenue_by_month(df):
    """Return a table with the revenue of the completed orders in each month."""
    # (EN) groupby already returns the months in order.
    # (PT) O groupby já devolve os meses em ordem.
    return completed_orders(df).groupby('mes', as_index=False)['receita'].sum().round(2)


# (EN) How much revenue was lost to cancellations?
# (PT) Quanta receita foi perdida com cancelamentos?

def lost_revenue(df):
    """Return the revenue of the cancelled orders."""
    return round(float(df[df['status'] == 'cancelado']['receita'].sum()), 2)


# (EN) Which channel, category or city cancels the most?
# (PT) Qual canal, categoria ou cidade mais cancela?

def cancellation_rate_by(df, column):
    """Return a table with the cancellation rate for each value of `column`, highest first."""
    # (EN) True counts as 1, so the sum of this column is the number of cancelled orders.
    # (PT) True vale 1, então a soma desta coluna é o número de pedidos cancelados.
    df = df.assign(cancelado=df['status'] == 'cancelado')

    table = df.groupby(column, as_index=False).agg(
        pedidos=('pedido_id', 'nunique'),
        cancelados=('cancelado', 'sum'),
    )
    table['taxa_cancelamento'] = (table['cancelados'] / table['pedidos'] * 100).round(2)
    return table.sort_values('taxa_cancelamento', ascending=False)


# (EN) How much does each customer spend, on average?
# (PT) Quanto cada cliente gasta, em média?

def average_revenue_per_customer(df):
    """Return the average revenue per customer, using only orders with a customer id."""
    # (EN) Orders without a customer id would add revenue without adding a customer, and inflate the average.
    # (PT) Pedidos sem identificação somariam receita sem somar um cliente, e inflariam a média.
    identified = df.dropna(subset=['cliente_id'])
    customers = unique_customers(identified)
    if customers == 0:
        return 0.0
    return round(total_revenue(identified) / customers, 2)


# (EN) Who are the best customers?
# (PT) Quem são os melhores clientes?

def top_customers(df, limit=10):
    """Return a table with the customers that generated the most revenue, highest first."""
    revenue = completed_orders(df).groupby('cliente_id', as_index=False)['receita'].sum().round(2)
    return revenue.sort_values('receita', ascending=False).head(limit)


# (EN) How much did revenue change from one month to the next?
# (PT) Quanto a receita variou de um mês para o outro?

def monthly_change(df):
    """Return the revenue of each month and its percentage change over the previous month."""
    table = revenue_by_month(df)
    # (EN) pct_change() compares each row with the previous one. The first month has no previous month, so it is empty.
    # (PT) pct_change() compara cada linha com a anterior. O primeiro mês não tem mês anterior, então fica vazio.
    table['variacao'] = (table['receita'].pct_change() * 100).round(2)
    return table


# (EN) How much was sold between two dates?
# (PT) Quanto foi vendido entre duas datas?

def revenue_by_period(df, start_date, end_date):
    """Return the revenue of the completed orders between two dates (YYYY-MM-DD), both included."""
    # (EN) Swapped dates would return zero, which looks like a real answer.
    # (PT) Datas trocadas devolveriam zero, o que parece uma resposta de verdade.
    if pd.Timestamp(start_date) > pd.Timestamp(end_date):
        raise ValueError('start_date must not be after end_date')

    in_period = df['data'].between(pd.Timestamp(start_date), pd.Timestamp(end_date))
    return total_revenue(df[in_period])
