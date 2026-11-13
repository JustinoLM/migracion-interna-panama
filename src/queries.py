"""Ejecuta las consultas de sql/ con DuckDB y devuelve DataFrames.

Flujo: data/processed/*.csv  ->  sql/*.sql  ->  [queries.py]  ->  notebook / tests

Recibe: el nombre de un archivo de sql/ (sin extensión), por ejemplo "01_net_migration".
Produce: un DataFrame con el resultado de esa consulta.

Existe para que el notebook y los tests ejecuten exactamente el mismo SQL que se
puede leer (y correr con la línea de comandos de DuckDB) sin copiarlo dentro de Python.
"""
import os
from contextlib import contextmanager
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"


@contextmanager
def _working_directory(path):
    """Cambia el directorio de trabajo y lo restaura al salir.

    Existe porque las consultas leen 'data/processed/...' con rutas relativas a la
    raíz del repositorio, y el notebook se ejecuta desde notebooks/.
    """
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


def run_sql(name):
    """Ejecuta sql/<name>.sql y devuelve el resultado como DataFrame.

    Entra: el nombre del archivo sin extensión. Sale: un DataFrame de pandas.
    """
    query = (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")
    with _working_directory(ROOT):
        return duckdb.sql(query).df()
