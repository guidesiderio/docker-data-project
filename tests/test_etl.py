import importlib.util
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

ROOT = Path(__file__).resolve().parents[1]

# O nome do arquivo começa com número, então "import" comum não funciona
spec = importlib.util.spec_from_file_location(
    "etl_load", ROOT / "etl" / "01_etl_clean_and_load.py"
)
etl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(etl)


@pytest.fixture(scope="module")
def vendas_limpas(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("etl")
    subprocess.run(
        [sys.executable, str(ROOT / "etl" / "00_generate_csv.py")],
        cwd=pasta,
        check=True,
        capture_output=True,
    )
    return etl.transform(etl.extract(pasta / etl.RAW_PATH))


def test_limpeza_mantem_linhas_e_receita(vendas_limpas):
    assert len(vendas_limpas) == 1960
    assert vendas_limpas["receita"].sum() == pytest.approx(755906.00, abs=0.001)
    assert (vendas_limpas["quantidade"] > 0).all()
    assert (vendas_limpas["preco_unit"] > 0).all()


def test_limpeza_preenche_uf_e_categoria(vendas_limpas):
    assert (vendas_limpas["uf"] == "NA").sum() == 10
    assert (vendas_limpas["categoria"] == "Desconhecida").sum() == 10
    assert not vendas_limpas.isna().any().any()


def test_url_aceita_caracteres_especiais(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "us@er/1")
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/w%40rd:x")
    monkeypatch.setenv("POSTGRES_DB", "vendas_db")
    monkeypatch.setenv("DB_HOST", "banco")
    monkeypatch.setenv("DB_PORT", "5433")

    url = etl.build_db_url()

    # Confere também a ida e volta pelo texto da URL
    for u in (url, make_url(url.render_as_string(hide_password=False))):
        assert u.drivername == "postgresql+psycopg2"
        assert u.username == "us@er/1"
        assert u.password == "p@ss/w%40rd:x"
        assert u.host == "banco"
        assert u.port == 5433
        assert u.database == "vendas_db"


@pytest.fixture
def engine_sqlite(tmp_path):
    """SQLite com o DDL de sql/. Como ele não tem TRUNCATE, usa DELETE no lugar."""
    engine = create_engine(f"sqlite:///{(tmp_path / 'vendas.db').as_posix()}")

    @event.listens_for(engine, "before_cursor_execute", retval=True)
    def troca_truncate(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("TRUNCATE TABLE vendas"):
            statement = "DELETE FROM vendas"
        return statement, parameters

    ddl = (ROOT / "sql" / "01_create_tables.sql").read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(ddl))
    yield engine
    engine.dispose()


def _vendas(quantidades):
    return pd.DataFrame(
        {
            "data_venda": pd.Timestamp("2025-01-01"),
            "categoria": "Casa",
            "produto": "Produto A",
            "quantidade": quantidades,
            "preco_unit": 19.9,
            "canal": "Site",
            "uf": "PI",
            "receita": 19.9,
        }
    )


def _quantidades(engine):
    with engine.connect() as conn:
        linhas = conn.execute(text("SELECT quantidade FROM vendas ORDER BY 1"))
        return list(linhas.scalars())


def test_carga_substitui_os_dados(engine_sqlite):
    etl.load(_vendas([1, 2]), engine_sqlite)
    etl.load(_vendas([3, 4, 5]), engine_sqlite)
    assert _quantidades(engine_sqlite) == [3, 4, 5]


def test_falha_na_carga_preserva_os_dados_antigos(engine_sqlite):
    etl.load(_vendas([1, 2]), engine_sqlite)
    with pytest.raises(IntegrityError):
        etl.load(_vendas([3, 0]), engine_sqlite)  # 0 viola o CHECK
    assert _quantidades(engine_sqlite) == [1, 2]
