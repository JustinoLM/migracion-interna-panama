"""Tests de src/tableau.py: los CSV de data/tableau/ deben coincidir con las consultas y los datos procesados.

Se comprueba, sobre todo, que las uniones no pierdan ni dupliquen filas (un error clásico:
una unión mal hecha duplica unidades y Tableau suma el doble sin avisar).
"""
import re
import zipfile

import pandas as pd
import pytest

from src import tableau
from src.queries import run_sql


@pytest.fixture(scope="module")
def built():
    """Los cuatro DataFrames que escribiría tableau.main()."""
    return {
        "units": tableau.build_units(),
        "flows": tableau.build_flows(),
        "profile": tableau.build_migrant_profile(),
        "gdp": tableau.build_gdp_province_yearly(),
    }


def test_all_columns_are_snake_case_english(built):
    for name, df in built.items():
        for column in df.columns:
            assert re.fullmatch(r"[a-z][a-z0-9_]*", column), f"{name}: '{column}' no es snake_case"


# ---- units --------------------------------------------------------------------------------

def test_units_has_one_row_per_unit(built):
    units = built["units"]
    assert len(units) == 13
    assert units["geo_id"].is_unique and units["unit_name"].is_unique
    assert set(units["unit_type"]) == {"province", "comarca"}


def test_units_net_migration_sums_to_zero_and_matches_query_01(built):
    units = built["units"].set_index("geo_id")
    assert units["net_migration"].sum() == 0
    query = run_sql("01_net_migration").set_index("geo_id")
    assert (units["net_migration"] == query["net_migration"].reindex(units.index)).all()
    assert (units["net_rate_per_1000"] == query["net_rate_per_1000"].reindex(units.index)).all()


def test_units_gdp_is_empty_for_comarcas_and_present_for_provinces(built):
    units = built["units"]
    comarcas = units[units["unit_type"] == "comarca"]
    provinces = units[units["unit_type"] == "province"]
    assert comarcas["avg_gdp_per_capita_chained"].isna().all()
    assert comarcas["includes_comarca"].isna().all()
    assert provinces["avg_gdp_per_capita_chained"].notna().all()
    assert provinces["includes_comarca"].notna().all()


def test_units_has_no_other_missing_values(built):
    units = built["units"].drop(columns=["avg_gdp_per_capita_chained", "includes_comarca"])
    assert not units.isna().any().any()


def test_comarca_has_official_and_short_name(built):
    guna = built["units"].set_index("geo_id").loc["guna_yala"]
    assert guna["unit_name"] == "Comarca Guna Yala"
    assert guna["unit_name_short"] == "Guna Yala"
    assert guna["country"] == "Panama"


# ---- flows ----------------------------------------------------------------------------------

def test_flows_is_the_complete_matrix_without_diagonal(built):
    flows = built["flows"]
    assert len(flows) == 13 * 12
    assert not (flows["origin_id"] == flows["destination_id"]).any()
    assert not flows.duplicated(["origin_id", "destination_id"]).any()


def test_flows_total_equals_interprovincial_migrants(built):
    od = pd.read_csv(tableau.PROCESSED / "migration_od.csv")
    expected = od[od["origin_type"].isin(["province", "comarca"])]["migrants"].sum()
    assert built["flows"]["migrants"].sum() == expected


def test_flows_agree_with_units_inflow_and_outflow(built):
    flows, units = built["flows"], built["units"].set_index("geo_id")
    inflow = flows.groupby("destination_id")["migrants"].sum().rename_axis("geo_id")
    outflow = flows.groupby("origin_id")["migrants"].sum().rename_axis("geo_id")
    assert (inflow.reindex(units.index) == units["inflow"]).all()
    assert (outflow.reindex(units.index) == units["outflow"]).all()


def test_flows_names_are_filled_everywhere(built):
    assert not built["flows"].isna().any().any()


# ---- profile and GDP ----------------------------------------------------------------------------

def test_profile_equals_query_03(built):
    query = run_sql("03_migrant_profile")
    assert len(built["profile"]) == len(query)
    assert built["profile"]["migrants"].sum() == query["migrants"].sum()


def test_gdp_yearly_covers_10_provinces_and_7_years(built):
    gdp = built["gdp"]
    assert len(gdp) == 70
    assert gdp["geo_id"].nunique() == 10 and gdp["year"].nunique() == 7
    assert not gdp.duplicated(["geo_id", "year"]).any()
    assert set(gdp.loc[gdp["year"] == 2023, "data_note"]) == {"preliminary"}
    assert set(gdp.loc[gdp["year"] == 2024, "data_note"]) == {"estimated"}


def test_written_files_match_the_builders(built, tmp_path, monkeypatch):
    """main() escribe los mismos datos que los constructores (y lee de vuelta sin cambios)."""
    monkeypatch.setattr(tableau, "TABLEAU", tmp_path)
    tableau.main()
    written = pd.read_csv(tmp_path / "units.csv")
    assert list(written["geo_id"]) == list(built["units"]["geo_id"])
    assert written["net_migration"].sum() == 0


# ---- límites geográficos (OCHA) -----------------------------------------------------------------

def test_units_have_a_unique_boundary_code_each(built):
    units = built["units"]
    assert units["admin1_pcode"].notna().all()
    assert units["admin1_pcode"].is_unique
    assert set(units["admin1_pcode"]) == {f"PA{n:02d}" for n in range(1, 14)}


def test_boundary_names_map_to_the_right_unit(built):
    """El nombre de OCHA y nuestro geo_id deben apuntar a la misma unidad (aunque se escriban distinto)."""
    units = built["units"].set_index("geo_id")
    assert units.loc["guna_yala", "boundary_name"] == "Kuna Yala"
    assert units.loc["ngabe_bugle", "boundary_name"] == "Ngöbe Buglé"
    assert units.loc["panama", "admin1_pcode"] != units.loc["panama_oeste", "admin1_pcode"]


class _FakeRecord:
    def __init__(self, name, code):
        self._data = {"adm1_name": name, "adm1_pcode": code}

    def as_dict(self):
        return self._data


def _fake_reader(records):
    """Un lector de shapefile falso que devuelve los registros indicados."""
    class FakeReader:
        def __init__(self, **kwargs):
            pass

        def records(self):
            return records
    return FakeReader


def test_read_admin1_codes_fails_if_a_unit_is_missing(monkeypatch):
    """Si el archivo de límites trae solo 12 unidades, el proceso se detiene (ninguna unidad queda sin polígono)."""
    names = ["Bocas del Toro", "Chiriquí", "Coclé", "Colón", "Darién", "Emberá", "Herrera",
             "Kuna Yala", "Los Santos", "Ngöbe Buglé", "Panamá Oeste", "Panamá"]  # falta Veraguas
    records = [_FakeRecord(name, f"PA{i:02d}") for i, name in enumerate(names, start=1)]
    monkeypatch.setattr(tableau.shapefile, "Reader", _fake_reader(records))
    with pytest.raises(ValueError):
        tableau.read_admin1_codes()


def test_read_admin1_codes_fails_on_an_unknown_name(monkeypatch):
    """Una unidad nueva en el archivo de límites (p. ej. una comarca nueva) no debe pasar en silencio."""
    records = [_FakeRecord("Comarca Naso Tjër Di", "PA14")]
    monkeypatch.setattr(tableau.shapefile, "Reader", _fake_reader(records))
    with pytest.raises(KeyError):
        tableau.read_admin1_codes()


def test_admin1_layer_is_copied_unchanged(tmp_path):
    tableau.write_admin1_layer(tmp_path)
    with zipfile.ZipFile(tableau.BOUNDARIES_ZIP) as archive:
        for name in tableau.ADMIN1_FILES:
            assert (tmp_path / name).read_bytes() == archive.read(name)


def test_written_layer_matches_units_csv_codes(built, tmp_path, monkeypatch):
    import shapefile
    monkeypatch.setattr(tableau, "TABLEAU", tmp_path)
    tableau.main()
    reader = shapefile.Reader(str(tmp_path / "geography" / "pan_admin1"))
    layer_codes = {record["adm1_pcode"] for record in reader.records()}
    assert layer_codes == set(pd.read_csv(tmp_path / "units.csv")["admin1_pcode"])
