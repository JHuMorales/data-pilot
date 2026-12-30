"""Data preparation: read the raw sales file, clean it and save the result.

Input:  data/sales.csv
Output: data_processed/sales_cleaned.csv (separator ';', decimal ',')
"""

# (EN) Imports and constants
# (PT) Importações e constantes

from pathlib import Path

import pandas as pd

# (EN) Paths start from this file, so the code works no matter where the terminal is.
# (PT) Os caminhos partem deste arquivo, então o código funciona em qualquer pasta do terminal.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_FILE = PROJECT_ROOT / 'data' / 'sales.csv'
CLEANED_FILE = PROJECT_ROOT / 'data_processed' / 'sales_cleaned.csv'

# (EN) Without these columns we cannot tell if, when or for how much the order was sold.
# (PT) Sem estas colunas não dá para saber se, quando ou por quanto o pedido foi vendido.
REQUIRED_COLUMNS = ['data', 'quantidade', 'preco_unitario', 'status']

NOT_INFORMED = 'não informado'


# (EN) Load the raw data
# (PT) Carregar os dados brutos

def load_raw_sales():
    """Read the raw sales file."""
    return pd.read_csv(RAW_FILE)


# (EN) Fill missing values using another column
# (PT) Preencher valores ausentes usando outra coluna

def fill_from_key(df, column, key):
    """Fill the gaps in `column` with the value other rows have for the same `key`."""
    # (EN) Build a lookup table with one row per key. Example: product -> category.
    # (PT) Montar uma tabela de consulta com uma linha por chave. Exemplo: produto -> categoria.
    known_rows = df.dropna(subset=[key, column]).drop_duplicates(subset=key)
    lookup = known_rows.set_index(key)[column]
    return df[column].fillna(df[key].map(lookup))


# (EN) Clean the data
# (PT) Limpar os dados

def clean_sales(df):
    """Return a cleaned copy of the sales data, with the month and revenue columns."""
    df = df.copy()

    # (EN) Standardize the status: 'CONCLUIDO' and 'Concluido' become 'concluido'.
    # (PT) Padronizar o status: 'CONCLUIDO' e 'Concluido' viram 'concluido'.
    df['status'] = df['status'].str.strip().str.lower()

    # (EN) errors='coerce' turns invalid dates into NaT (Not a Time), the missing value for dates.
    # (PT) errors='coerce' transforma datas inválidas em NaT (Not a Time), o valor ausente das datas.
    df['data'] = pd.to_datetime(df['data'], errors='coerce')

    # (EN) Remove rows that are an exact copy of a previous row.
    # (PT) Remover linhas que são uma cópia exata de uma linha anterior.
    df = df.drop_duplicates()

    # (EN) Recover what the data itself can answer: each product has one category, each customer has one city.
    # (PT) Recuperar o que os próprios dados respondem: cada produto tem uma categoria, cada cliente tem uma cidade.
    df['categoria'] = fill_from_key(df, 'categoria', key='produto')
    df['cidade'] = fill_from_key(df, 'cidade', key='cliente_id')

    # (EN) What cannot be recovered gets a label. cliente_id stays empty, or the label would count as a customer.
    # (PT) O que não dá para recuperar recebe um rótulo. cliente_id fica vazio, ou o rótulo contaria como um cliente.
    label_columns = ['categoria', 'cidade', 'canal']
    df[label_columns] = df[label_columns].fillna(NOT_INFORMED)

    # (EN) Remove orders without essential data instead of guessing a price, a quantity, a date or a status.
    # (PT) Remover pedidos sem dados essenciais, em vez de chutar um preço, uma quantidade, uma data ou um status.
    df = df.dropna(subset=REQUIRED_COLUMNS)

    # (EN) Missing values had turned the quantity into decimals (2.0). Now it can be an integer again.
    # (PT) Os valores ausentes tinham transformado a quantidade em decimal (2.0). Agora ela pode voltar a ser inteira.
    df['quantidade'] = df['quantidade'].astype(int)

    # (EN) Feature engineering: month (YYYY-MM) and revenue of each row.
    # (PT) Engenharia de variáveis: mês (AAAA-MM) e receita de cada linha.
    df['mes'] = df['data'].dt.strftime('%Y-%m')
    df['receita'] = (df['quantidade'] * df['preco_unitario']).round(2)

    return df


# (EN) Save and read the cleaned file
# (PT) Salvar e ler o arquivo limpo

def save_cleaned_sales(df):
    """Save the cleaned data in the Brazilian format."""
    # (EN) Create the output folder if it does not exist.
    # (PT) Criar a pasta de saída, caso não exista.
    CLEANED_FILE.parent.mkdir(exist_ok=True)

    # (EN) index=False avoids an extra column of row numbers. 'utf-8-sig' keeps the accents right in Excel.
    # (PT) index=False evita uma coluna extra com o número das linhas. 'utf-8-sig' mantém os acentos corretos no Excel.
    df.to_csv(CLEANED_FILE, index=False, sep=';', decimal=',', encoding='utf-8-sig')


def load_cleaned_sales():
    """Read the cleaned file. The dashboard and the chat should both start here."""
    # (EN) Same separator, decimal and encoding used to save, or the prices would be read as text.
    # (PT) Mesmo separador, decimal e codificação usados para salvar, ou os preços seriam lidos como texto.
    return pd.read_csv(CLEANED_FILE, sep=';', decimal=',', encoding='utf-8-sig', parse_dates=['data'])


# (EN) Full pipeline: extract, transform and load (ETL)
# (PT) Pipeline completo: extrair, transformar e carregar (ETL)

def run_pipeline():
    """Read the raw file, clean it, save the result and print a short summary."""
    raw = load_raw_sales()
    cleaned = clean_sales(raw)
    save_cleaned_sales(cleaned)

    duplicated_rows = raw.duplicated().sum()
    print('Raw rows:', len(raw))
    print('Duplicated rows removed:', duplicated_rows)
    print('Rows without essential data removed:', len(raw) - duplicated_rows - len(cleaned))
    print('Cleaned rows:', len(cleaned))
    print('Saved to:', CLEANED_FILE.relative_to(PROJECT_ROOT))
