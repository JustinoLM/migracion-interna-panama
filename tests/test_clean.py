"""Tests de src/clean.py y de src/extract.py.

Usan tablas pequeñas inventadas para probar cada regla de limpieza de forma
aislada, más unas pocas comprobaciones sobre los Excel reales de data/raw
(totales publicados que conocemos de memoria: 769,437 y 714,803).
"""
import pandas as pd
import pytest

from src import clean, extract


# ---- Nombres geográficos --------------------------------------------------------------

@pytest.mark.parametrize("label, expected", [
    ("Panamá Oeste (1)", "panama_oeste"),       # marca de nota al pie
    ("Panamá \nOeste (1)", "panama_oeste"),     # salto de línea dentro de la celda (Cuadro 4)
    ("Panamá ", "panama"),                      # espacio sobrante (hojas de PIB)
    ("Colón  (2)", "colon"),
    ("Comarca Kuna Yala", "guna_yala"),         # nombre en los cuadros -> nombre oficial
    ("Kuna Yala", "guna_yala"),
    ("Comarca Emberá", "embera_wounaan"),
    ("Comarca Ngäbe Buglé", "ngabe_bugle"),
    ("Ngöbe Buglé", "ngabe_bugle"),             # cómo la escribe el archivo de límites de OCHA
    ("CHIRIQUÍ", "chiriqui"),
])
def test_geo_id_of_accepts_variants(label, expected):
    assert clean.geo_id_of(label) == expected


def test_geo_id_of_rejects_unknown_label():
    """Una comarca nueva no debe desaparecer en silencio (decisión 19 de PIPELINE.md)."""
    with pytest.raises(KeyError):
        clean.geo_id_of("Comarca Naso Tjër Di")


def test_panama_and_panama_oeste_stay_distinct():
    assert clean.geo_id_of("Panamá") != clean.geo_id_of("Panamá Oeste")


def test_geo_units_lists_the_names_seen_in_sources():
    clean.geo_id_of("Comarca Kuna Yala")
    units = clean.build_geo_units().set_index("geo_id")
    assert units.loc["guna_yala", "name"] == "Comarca Guna Yala"
    assert "Comarca Kuna Yala" in units.loc["guna_yala", "aliases"].split("|")


# ---- Orígenes y edades --------------------------------------------------------------------

def test_origin_types():
    assert clean._origin("Chiriquí") == ("chiriqui", "province")
    assert clean._origin("Comarca Ngäbe Buglé") == ("ngabe_bugle", "comarca")
    assert clean._origin("No declarada") == (None, "undeclared")
    assert clean._origin("Extranjero") == (None, "abroad")


def test_age_groups():
    assert clean._age_group("Menor de 10") == "0-9"
    assert clean._age_group("10 - 14") == "10-14"
    assert clean._age_group("75 y más") == "75+"
    assert clean._age_group("No declarada") == "undeclared"


def test_drop_same_unit_removes_zero_diagonal():
    df = pd.DataFrame({"origin_id": ["colon", "herrera"], "destination_id": ["colon", "colon"],
                       "migrants": [0, 7]})
    assert list(clean._drop_same_unit(df, "t")["origin_id"]) == ["herrera"]


def test_drop_same_unit_fails_if_diagonal_has_migrants():
    df = pd.DataFrame({"origin_id": ["colon"], "destination_id": ["colon"], "migrants": [4]})
    with pytest.raises(ValueError):
        clean._drop_same_unit(df, "t")


# ---- clean_od con una tabla mínima -----------------------------------------------------

def make_raw_od():
    """Mini Cuadro 2: destino Bocas del Toro, un grupo de edad, orígenes Chiriquí,
    Bocas del Toro (diagonal, 0), Extranjero y Total, con filas de hombres, mujeres y ambos sexos."""
    rows = []
    for sex, kind, values in [
        ("both", "age", {"Chiriquí": 10, "Bocas del Toro (1)": 0, "Extranjero": 3, "Total": 13}),
        ("male", "age", {"Chiriquí": 6, "Bocas del Toro (1)": 0, "Extranjero": 1, "Total": 7}),
        ("female", "age", {"Chiriquí": 4, "Bocas del Toro (1)": 0, "Extranjero": 2, "Total": 6}),
    ]:
        for origin, value in values.items():
            rows.append({"line": 1, "destination_label": "Bocas del Toro", "sex": sex, "kind": kind,
                         "age_label": "20 - 24", "origin_label": origin, "value": value})
    return pd.DataFrame(rows)


def test_clean_od_keeps_only_sex_detail_without_totals_or_diagonal():
    tidy, published = clean.clean_od(make_raw_od())
    assert sorted(tidy["sex"].unique()) == ["female", "male"]
    assert tidy["migrants"].sum() == 13                      # 6+1+4+2: nada contado dos veces
    assert "bocas_del_toro" not in set(tidy["origin_id"].dropna())  # diagonal eliminada
    assert set(tidy["origin_type"]) == {"province", "abroad"}


def test_clean_od_sends_totals_to_published():
    _, published = clean.clean_od(make_raw_od())
    totals = published[published["origin_type"] == "all"]
    assert set(totals["sex"]) == {"both", "male", "female"}
    assert published["value"].isin([13, 7, 6, 10, 3]).any()


# ---- clean_population ---------------------------------------------------------------------

def test_clean_population_panama_oeste_has_no_2010_rows_and_panama_is_flagged():
    raw = pd.DataFrame([
        {"label": "Panamá", "census_year": 2010, "sex": "male", "value": 100},
        {"label": "Panamá", "census_year": 2023, "sex": "male", "value": 80},
        {"label": "Panamá Oeste (1)", "census_year": 2010, "sex": "male", "value": None},
        {"label": "Panamá Oeste (1)", "census_year": 2023, "sex": "male", "value": 30},
    ])
    tidy, _ = clean.clean_population(raw)
    oeste = tidy[tidy["geo_id"] == "panama_oeste"]
    assert list(oeste["census_year"]) == [2023]
    panama = tidy[tidy["geo_id"] == "panama"].set_index("census_year")["data_note"]
    assert panama[2010] == "includes_panama_oeste"
    assert panama[2023] == ""


# ---- extract (sobre los Excel reales) ----------------------------------------------------

def test_num_conversions():
    assert extract._num("-") == 0
    assert extract._num("..") is None
    assert extract._num(None) is None
    assert extract._num(12.0) == 12.0
    with pytest.raises(ValueError):
        extract._num("abc")


def test_collapse_whitespace():
    assert extract._collapse("  Panamá \n Oeste  (1) ") == "Panamá Oeste (1)"


def test_read_od_national_total_is_769437():
    raw = extract.read_od()
    nat = raw[(raw["destination_label"] == "TOTAL") & (raw["kind"] == "destination_total")
              & (raw["origin_label"] == "Total")]
    assert nat["value"].iloc[0] == 769437


def test_read_activity_national_total_is_714803():
    raw = extract.read_activity()
    nat = raw[(raw["destination_label"] == "TOTAL") & (raw["kind"] == "destination_total")
              & (raw["origin_label"] == "Total")]
    assert nat["value"].iloc[0] == 714803


def test_read_activity_chiriqui_has_two_columns_and_comarcas_have_no_area():
    raw = extract.read_activity()
    areas = raw.groupby("origin_label")["origin_area"].agg(lambda s: set(s.dropna()))
    assert areas["Chiriquí"] == {"Urbana", "Rural"}
    assert areas["Comarca Ngäbe Buglé"] == set()


def test_read_population_panama_oeste_2010_is_missing():
    raw = extract.read_population()
    oeste = raw[(raw["label"] == "Panamá Oeste (1)") & (raw["census_year"] == 2010)]
    assert oeste["value"].isna().all()
    panama = raw[(raw["label"] == "Panamá") & (raw["census_year"] == 2010) & (raw["sex"] == "both")]
    assert panama["value"].iloc[0] == 1713070


def test_read_gdp_marks_preliminary_and_estimated_years():
    raw = extract.read_gdp()
    flags = raw.drop_duplicates("year").set_index("year")["flag"]
    assert flags[2023] == "P" and flags[2024] == "E" and pd.isna(flags[2018])
