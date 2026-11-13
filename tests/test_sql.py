"""Tests de las consultas de sql/ (se ejecutan con src/queries.py).

No comparan contra cifras escritas a mano: calculan lo mismo con pandas sobre los
CSV de data/processed/ y exigen el mismo resultado, más invariantes que deben
cumplirse siempre (por ejemplo, que el saldo migratorio sume cero).
"""
import pandas as pd
import pytest

from src.queries import ROOT, run_sql

PROCESSED = ROOT / "data" / "processed"


@pytest.fixture(scope="module")
def od():
    """migration_od.csv solo con orígenes province/comarca (migración entre unidades)."""
    df = pd.read_csv(PROCESSED / "migration_od.csv")
    return df[df["origin_type"].isin(["province", "comarca"])]


@pytest.fixture(scope="module")
def net():
    return run_sql("01_net_migration")


# ---- 01: migración neta ---------------------------------------------------------------

def test_net_migration_covers_the_13_units(net):
    assert len(net) == 13
    assert set(net["type"]) == {"province", "comarca"}


def test_net_migration_sums_to_zero(net):
    """Cada migrante interno sale de una unidad y entra a otra: el saldo total es 0."""
    assert net["net_migration"].sum() == 0
    assert net["inflow"].sum() == net["outflow"].sum()


def test_net_migration_matches_pandas(net, od):
    inflow = od.groupby("destination_id")["migrants"].sum()
    outflow = od.groupby("origin_id")["migrants"].sum()
    expected = (inflow - outflow).rename("net")
    got = net.set_index("geo_id")["net_migration"]
    assert (got == expected.reindex(got.index)).all()


def test_net_rate_formula(net):
    expected = (net["net_migration"] * 1000 / net["population_2023"]).round(2)
    assert (net["net_rate_per_1000"] == expected).all()


def test_abroad_arrivals_are_reported_but_not_in_the_balance(net):
    all_od = pd.read_csv(PROCESSED / "migration_od.csv")
    assert net["from_abroad"].sum() == all_od.loc[all_od["origin_type"] == "abroad", "migrants"].sum()
    # Si entraran al saldo, la suma ya no sería cero.
    assert net["net_migration"].sum() == 0


# ---- 02: flujos más grandes -------------------------------------------------------------

def test_top_flows_are_ten_sorted_descending():
    flows = run_sql("02_top_flows")
    assert len(flows) == 10
    assert flows["migrants"].is_monotonic_decreasing


def test_top_flows_match_pandas(od):
    flows = run_sql("02_top_flows")
    units = pd.read_csv(PROCESSED / "geo_units.csv").set_index("geo_id")["name"]
    expected = (od.groupby(["origin_id", "destination_id"])["migrants"].sum()
                .sort_values(ascending=False).head(10))
    assert list(flows["migrants"]) == list(expected.values)
    first_origin, first_destination = expected.index[0]
    assert flows.loc[0, "origin"] == units[first_origin]
    assert flows.loc[0, "destination"] == units[first_destination]


def test_top_flows_percentage_uses_interprovincial_total(od):
    flows = run_sql("02_top_flows")
    total = od["migrants"].sum()
    assert flows.loc[0, "pct_of_interprovincial"] == round(100 * flows.loc[0, "migrants"] / total, 2)


# ---- 03: perfil ---------------------------------------------------------------------------

def test_profile_percentages_sum_to_100_within_each_dimension():
    profile = run_sql("03_migrant_profile")
    sums = profile.groupby(["dimension", "sex"])["pct"].sum()
    assert ((sums - 100).abs() < 0.05).all()  # tolerancia: redondeo a 2 decimales


def test_profile_sex_and_age_count_everyone_in_cuadro_2(od):
    profile = run_sql("03_migrant_profile")
    for dimension in ("sex", "age_group"):
        total = profile.loc[profile["dimension"] == dimension, "migrants"].sum()
        assert total == od["migrants"].sum()


def test_profile_activity_counts_everyone_in_cuadro_4():
    profile = run_sql("03_migrant_profile")
    act = pd.read_csv(PROCESSED / "migration_activity.csv")
    expected = act[act["origin_type"].isin(["province", "comarca"])]["migrants"].sum()
    for dimension in ("origin_area", "activity_group", "activity_status"):
        assert profile.loc[profile["dimension"] == dimension, "migrants"].sum() == expected


def test_profile_comarca_migrants_have_no_urban_rural_split():
    profile = run_sql("03_migrant_profile")
    act = pd.read_csv(PROCESSED / "migration_activity.csv")
    comarca_total = act[act["origin_type"] == "comarca"]["migrants"].sum()
    area_all = profile[(profile["dimension"] == "origin_area") & (profile["category"] == "all")]
    assert area_all["migrants"].iloc[0] == comarca_total


# ---- 04: PIB vs migración -------------------------------------------------------------------

def test_gdp_vs_migration_has_exactly_the_10_provinces(net):
    gdp = run_sql("04_gdp_vs_migration")
    provinces = set(net.loc[net["type"] == "province", "geo_id"])
    assert set(gdp["geo_id"]) == provinces and len(gdp) == 10


def test_gdp_average_is_over_2018_2023():
    gdp = run_sql("04_gdp_vs_migration").set_index("geo_id")
    raw = pd.read_csv(PROCESSED / "gdp_province.csv")
    window = raw[raw["year"].between(2018, 2023)]
    expected = window.groupby("geo_id")["gdp_per_capita_chained"].mean().round(2)
    assert (gdp["n_years"] == 6).all()
    assert (gdp["avg_gdp_per_capita_chained"] == expected.reindex(gdp.index)).all()


def test_gdp_vs_migration_uses_the_same_balance_as_query_01(net):
    gdp = run_sql("04_gdp_vs_migration").set_index("geo_id")
    base = net.set_index("geo_id").loc[gdp.index]
    assert (gdp["net_migration"] == base["net_migration"]).all()
    assert (gdp["net_rate_per_1000"] == base["net_rate_per_1000"]).all()


def test_gdp_vs_migration_flags_provinces_that_include_a_comarca():
    gdp = run_sql("04_gdp_vs_migration").set_index("geo_id")
    flagged = set(gdp.index[gdp["includes_comarca"]])
    assert flagged == {"bocas_del_toro", "chiriqui", "veraguas", "colon", "darien"}


# ---- run_sql ------------------------------------------------------------------------------------

def test_run_sql_works_from_any_working_directory(tmp_path, monkeypatch):
    """El notebook se ejecuta desde notebooks/: las rutas relativas del SQL deben seguir funcionando."""
    monkeypatch.chdir(tmp_path)
    assert len(run_sql("01_net_migration")) == 13
