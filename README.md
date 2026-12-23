# Docker Data Project

Pipeline de ETL de vendas que roda inteiro em Docker: gera um CSV sintético com erros propositais, limpa os dados com Pandas e carrega o resultado no PostgreSQL. É um projeto de estudo, útil para quem quer ver um fluxo de dados completo e pequeno, do arquivo bruto à análise.

## O que ele faz

1. **Gera** 2.000 vendas de 2025 em `data/raw/vendas_raw.csv`, das quais 60 têm defeito: 20 com quantidade zero, 20 com preço negativo, 10 sem categoria e 10 com UF em branco.
2. **Limpa** os dados:
   - remove linhas com quantidade ou preço menor ou igual a zero;
   - troca categoria nula por `Desconhecida`;
   - tira espaços da UF e troca UF vazia por `NA`;
   - calcula `receita` (quantidade × preço unitário).
3. **Carrega** as 1.960 linhas restantes na tabela `vendas` ([esquema](sql/01_create_tables.sql)) e salva uma cópia em `data/processed/vendas_clean.csv`.

O [notebook de análise](notebook/01_exploratory_analysis.ipynb) consulta essa tabela e mostra receita por mês, categoria, canal e UF. As tabelas e os gráficos já estão salvos nele e podem ser vistos sem rodar nada.

## Como rodar

Você precisa do Docker com Docker Compose e da porta 5432 livre.

```bash
git clone https://github.com/guidesiderio/docker-data-project.git
cd docker-data-project
```

Crie um arquivo `.env` na raiz. Estes valores servem só para uso local:

```env
POSTGRES_DB=postgres
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
```

Suba o banco e execute o pipeline:

```bash
docker compose up --build
```

O pipeline terminou quando aparecer `ETL concluído com sucesso (clean + load)`. O PostgreSQL continua no ar. Em outro terminal, confira a carga, que deve retornar 1960:

```bash
docker compose exec postgres psql -U postgres -d postgres -c "SELECT COUNT(*) FROM vendas;"
```

Para encerrar, use `docker compose down`. Com `docker compose down -v`, os dados do banco também são apagados.

### Notebook

Com o banco no ar e carregado, use um ambiente Python 3.12. O Jupyter não está no `requirements.txt` e precisa ser instalado junto:

```bash
pip install -r requirements.txt notebook
jupyter notebook notebook/01_exploratory_analysis.ipynb
```

O notebook lê as credenciais do `.env` e acessa o banco em `localhost:5432`.

## Testes

Os testes cobrem a limpeza, a URL do banco e a atomicidade da carga. Não precisam de Docker nem de PostgreSQL:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Para conferir a carga no banco, use a contagem acima e a seção de validação inicial do notebook.

## Limitações

- Os dados são sintéticos e sorteados ao acaso. Diferenças entre meses, categorias, canais ou UFs não representam um mercado real.
- A semente do sorteio é fixa, então cada execução gera os mesmos dados.
- Cada execução sobrescreve os CSVs e recarrega a tabela do zero, sem histórico nem carga incremental.
- Ao ler `vendas_clean.csv` com Pandas, use `keep_default_na=False`. Sem isso, a UF `NA` é interpretada como valor nulo.

## Licença

Distribuído sob a [licença MIT](LICENSE).
