"""Project entry point: run the data pipeline and print the metrics.

Run from the project root: uv run python main.py
"""

from src.metrics import (
    average_ticket,
    cancellation_rate,
    total_orders,
    total_revenue,
    unique_customers,
    units_sold,
)
from src.preprocess import load_cleaned_sales, run_pipeline


def main():
    # (EN) Create the cleaned file
    # (PT) Criar o arquivo limpo
    run_pipeline()

    # (EN) Read the file that was just saved, the same way the dashboard and the chat will do
    # (PT) Ler o arquivo que acabou de ser salvo, do mesmo jeito que o painel e o chat vão fazer
    df = load_cleaned_sales()

    print()
    print('Revenue (R$):', total_revenue(df))
    print('Completed orders:', total_orders(df))
    print('Average ticket (R$):', average_ticket(df))
    print('Units sold:', units_sold(df))
    print('Unique customers:', unique_customers(df))
    print('Cancellation rate (%):', cancellation_rate(df))


if __name__ == '__main__':
    main()
