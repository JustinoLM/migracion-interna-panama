"""Tests de src/validate.py.

Dos tipos de prueba:
  - los datos reales deben pasar todas las validaciones;
  - una tabla alterada a propósito debe fallar, y el mensaje debe decir qué cuadro,
    qué fila y cuál es la diferencia (spec §7). Estas son las pruebas que importan:
    una validación que nunca ha fallado no demuestra que funcione.
"""
import pytest

from src import validate


def first_row(df, **conditions):
    """Índice de la primera fila de `df` que cumple todas las condiciones (columna=valor)."""
    mask = None
    for column, value in conditions.items():
        cond = df[column] == value
        mask = cond if mask is None else mask & cond
    return df.index[mask][0]


def test_real_data_passes(tables):
    assert validate.validate_tables(tables) == []


def test_validate_all_passes_on_processed_directory():
    validate.validate_all()  # no debe lanzar


# ---- Validación 3: negativos y nulos -------------------------------------------------

def test_negative_migrants_detected(tables):
    tables["migration_od"].loc[0, "migrants"] = -5
    failures = validate.check_numeric(tables)
    assert len(failures) == 1
    assert failures[0].table == "migration_od"
    assert "negativos" in failures[0].check


def test_null_migrants_detected(tables):
    tables["migration_activity"].loc[3, "migrants"] = None
    failures = validate.check_numeric(tables)
    assert any(f.table == "migration_activity" and "nulos" in f.check for f in failures)


def test_text_in_numeric_column_detected(tables):
    tables["population"]["population"] = tables["population"]["population"].astype(object)
    tables["population"].loc[0, "population"] = "abc"
    assert any(f.table == "population" for f in validate.check_numeric(tables))


# ---- Validación 4: geo_id -------------------------------------------------------------

def test_unknown_destination_detected(tables):
    tables["migration_od"].loc[0, "destination_id"] = "atlantida"
    failures = validate.check_geo_ids(tables)
    assert any("atlantida" in f.row for f in failures)


def test_unknown_geo_id_in_gdp_detected(tables):
    tables["gdp_province"].loc[0, "geo_id"] = "narnia"
    assert any(f.table == "gdp_province" for f in validate.check_geo_ids(tables))


def test_empty_origin_only_allowed_for_undeclared_and_abroad(tables):
    df = tables["migration_od"]
    idx = first_row(df, origin_type="province")
    df.loc[idx, "origin_id"] = None
    assert any("vacío" in f.check for f in validate.check_geo_ids(tables))


def test_origin_type_must_match_geo_units(tables):
    df = tables["migration_od"]
    idx = first_row(df, origin_type="comarca")
    df.loc[idx, "origin_type"] = "province"
    assert any("tipo" in f.check for f in validate.check_geo_ids(tables))


# ---- Validación 5: origen distinto del destino -----------------------------------------

def test_self_flow_detected(tables):
    df = tables["migration_od"]
    idx = first_row(df, origin_type="province")
    df.loc[idx, "origin_id"] = df.loc[idx, "destination_id"]
    failures = validate.check_no_self_flows(tables)
    assert len(failures) == 1 and failures[0].table == "migration_od"


# ---- Validaciones 1 y 2: sumas contra totales publicados -------------------------------

def test_changed_flow_breaks_destination_and_national_totals(tables):
    """Subir un solo valor en 1 debe delatarse en el total del destino Y en el nacional."""
    df = tables["migration_od"]
    idx = first_row(df, destination_id="chiriqui", origin_id="panama", sex="male", age_group="20-24")
    df.loc[idx, "migrants"] += 1
    failures = validate.check_flow_totals(tables, "migration_od")
    assert failures, "un cambio de +1 migrante debe detectarse"
    assert all(f.actual - f.expected == 1 for f in failures)
    rows = " | ".join(f.row for f in failures)
    assert "destino=chiriqui" in rows       # total del destino
    assert "total nacional" in rows         # validación 2


def test_failure_message_names_table_row_and_difference(tables):
    df = tables["migration_od"]
    idx = first_row(df, destination_id="chiriqui", origin_id="panama", sex="male", age_group="20-24")
    df.loc[idx, "migrants"] += 3
    message = str(validate.check_flow_totals(tables, "migration_od")[0])
    assert "Cuadro 2" in message
    assert "diferencia: +3" in message
    assert "línea" in message  # cita la línea del cuadro original


def test_activity_subtotal_mismatch_detected(tables):
    df = tables["migration_activity"]
    idx = first_row(df, destination_id="colon", activity_status="student", sex="female")
    df.loc[idx, "migrants"] += 2
    failures = validate.check_flow_totals(tables, "migration_activity")
    categories = " | ".join(f.row for f in failures)
    assert "categoría=not_economically_active" in categories  # subtotal que incluye a estudiantes
    assert "categoría=student" in categories


def test_removed_flow_detected(tables):
    df = tables["migration_activity"]
    tables["migration_activity"] = df.drop(index=df.index[0])
    assert validate.check_flow_totals(tables, "migration_activity")


def test_cross_tables_detects_difference(tables):
    df = tables["migration_od"]
    idx = first_row(df, destination_id="herrera", origin_id="panama", sex="male", age_group="30-34")
    df.loc[idx, "migrants"] += 1
    failures = validate.check_cross_tables(tables)
    assert len(failures) == 1
    assert "destino=herrera" in failures[0].row


# ---- Población y PIB ---------------------------------------------------------------------

def test_population_mismatch_detected(tables):
    df = tables["population"]
    idx = first_row(df, geo_id="veraguas", census_year=2023, sex="male")
    df.loc[idx, "population"] += 10
    failures = validate.check_population(tables)
    assert any("veraguas" in f.row for f in failures)
    assert any("nacional" in f.check for f in failures)


def test_gdp_tolerance_accepts_rounding_but_not_real_errors(tables):
    df = tables["gdp_province"]
    idx = first_row(df, geo_id="colon", year=2020)
    df.loc[idx, "gdp_current_musd"] += 0.0001   # ruido de redondeo
    assert validate.check_gdp(tables) == []
    df.loc[idx, "gdp_current_musd"] += 1        # error real
    assert validate.check_gdp(tables)


# ---- Comportamiento del pipeline ---------------------------------------------------------

def test_validate_all_raises_with_readable_message(tmp_path, tables):
    for name, df in tables.items():
        if name == "migration_od":
            df = df.copy()
            df.loc[0, "migrants"] = -1
        df.to_csv(tmp_path / f"{name}.csv", index=False)
    with pytest.raises(validate.ValidationError) as error:
        validate.validate_all(tmp_path)
    assert "validación(es) fallaron" in str(error.value)
    assert "migration_od" in str(error.value)
