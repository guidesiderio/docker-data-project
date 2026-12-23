import os
import pandas as pd
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine


# =========================
# Funções utilitárias
# =========================
def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Variável de ambiente '{name}' não definida. "
            "Defina no seu .env (não versionado) e/ou exporte no terminal."
        )
    return value


# =========================
# Caminhos
# =========================
RAW_PATH = Path("./data/raw/vendas_raw.csv")
PROCESSED_DIR = Path("./data/processed")
OUTPUT_PATH = PROCESSED_DIR / "vendas_clean.csv"


# =========================
# Configuração do banco (SEM defaults sensíveis)
# =========================
def build_db_url() -> URL:
    port = os.getenv("DB_PORT", "5432")
    # URL.create recebe os valores crus, então @, / e % são aceitos na senha
    return URL.create(
        "postgresql+psycopg2",
        username=require_env("POSTGRES_USER"),
        password=require_env("POSTGRES_PASSWORD"),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(port) if port else None,
        database=require_env("POSTGRES_DB"),
    )


# =========================
# 1) EXTRACT
# =========================
def extract(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["data_venda"])


# =========================
# 2) TRANSFORM
# =========================
def transform(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["categoria"] = df["categoria"].fillna("Desconhecida")

    df["uf"] = df["uf"].astype(str).str.strip()
    df.loc[df["uf"] == "", "uf"] = "NA"

    df = df[(df["quantidade"] > 0) & (df["preco_unit"] > 0)].copy()

    df["receita"] = (df["quantidade"] * df["preco_unit"]).round(2)
    return df.sort_values("data_venda")


# =========================
# 3) LOAD
# =========================
def load(df: pd.DataFrame, engine: Engine) -> None:
    # Pressupõe que a tabela 'vendas' já existe (DDL versionado em /sql)
    # Mesma transação: se a carga falhar, o TRUNCATE é desfeito
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE vendas RESTART IDENTITY;"))
        df.to_sql("vendas", conn, if_exists="append", index=False)


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    engine = create_engine(build_db_url())

    df = transform(extract(RAW_PATH))

    # Exportar dataset limpo
    df.to_csv(OUTPUT_PATH, index=False)

    load(df, engine)

    print("ETL concluído com sucesso (clean + load)")
    print(f"Linhas carregadas: {len(df)}")
    print(f"CSV limpo salvo em: {OUTPUT_PATH.resolve()}")


if __name__ == "__main__":
    main()
