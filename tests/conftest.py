"""Fixtures compartidas por los tests.

`tables` entrega una copia nueva de los CSV procesados en cada test, para que
un test pueda alterarla a propósito (valores negativos, totales cambiados...)
sin afectar a los demás ni a los archivos de data/processed/.
"""
import pytest

from src import validate


@pytest.fixture
def tables():
    """Dict {nombre: DataFrame} con los CSV de data/processed/, recargado en cada test."""
    return validate.load_tables()
