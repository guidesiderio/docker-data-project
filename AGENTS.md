# Docker Data Project

ETL de estudo: gera vendas sintéticas, limpa com Pandas e carrega na tabela `vendas` do PostgreSQL, tudo via Docker Compose.

## Comandos

- Pipeline completo: `docker compose up --build` (exige `.env` com `POSTGRES_DB`, `POSTGRES_USER` e `POSTGRES_PASSWORD`)
- Só o CSV bruto: `docker compose run --rm --build generate_raw`
- Só validar o Compose: `docker compose config --quiet` (sem `--quiet`, o comando imprime as senhas do `.env`)
- Testes: `pip install -r requirements-dev.txt` e `python -m pytest`. Não precisam de Docker nem de banco. Não há lint.
- Com o gerador atual, a carga correta tem 1.960 linhas e receita total de 755.906,00.

## Armadilhas

- Use `--build` depois de mudar `etl/` ou `requirements.txt`: o código é copiado para a imagem, só `data/` é montado.
- Mudar `sql/` ou as credenciais do `.env` não afeta um banco já criado, porque o PostgreSQL só os aplica com o volume `pg_data` vazio. Recriar com `docker compose down -v` apaga os dados; confirme antes.
- No notebook, a senha entra sem escape na URL do SQLAlchemy (o ETL já usa `URL.create`). Caracteres como `@`, `/` ou `%` podem quebrar a conexão.
- `TRUNCATE` e a carga usam a mesma transação: se a carga falhar, os dados antigos continuam na tabela.
- A UF `NA` é texto, não nulo. Ao reler o CSV limpo com Pandas, use `keep_default_na=False`.
- Mudar a semente ou a ordem dos sorteios em `etl/00_generate_csv.py` altera os dados e invalida as saídas salvas no notebook e os números do README.
- O notebook procura o `.env` na pasta acima do diretório atual, então execute-o a partir de `notebook/`. O Jupyter não está no `requirements.txt`.

## Publicação

O repositório não tem workflow: push na `main` não dispara CI nem deploy.
