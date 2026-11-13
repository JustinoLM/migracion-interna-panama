"""Datos para Tableau: arma CSVs con las uniones ya hechas a partir de data/processed/.

Flujo: data/processed/*.csv  ->  sql/*.sql (vía queries.py) + pandas  ->  [tableau.py]  ->  data/tableau/*.csv

Recibe: los CSV de data/processed/ (y las consultas de sql/, que ya definen qué
es "saldo neto", "tasa" y "perfil": aquí no se vuelven a calcular).

Produce, en data/tableau/ (encabezados en snake_case, en inglés):
  units.csv               una fila por unidad geográfica (13): migración neta, población,
                          el código de unidad de los límites (admin1_pcode) y, para las
                          provincias, el PIB per cápita promedio 2018-23
  flows.csv               una fila por par origen -> destino entre provincias y comarcas
  migrant_profile.csv     perfil de los migrantes (la salida de 03_migrant_profile.sql)
  gdp_province_yearly.csv una fila por provincia y año: PIB corriente, encadenado y per cápita
  geography/pan_admin1.*  los polígonos de las 13 unidades (shapefile de OCHA, copiado sin
                          modificar), para dibujar el mapa en Tableau uniendo por admin1_pcode

Por qué existe: Tableau trabaja mejor con tablas ya unidas y con una fila por
elemento del mapa o del gráfico. Así Justin no tiene que hacer uniones ni
cálculos dentro de Tableau, y las cifras del dashboard salen de las mismas
consultas que el notebook.

Uso: uv run python -m src.tableau
"""
import io
import zipfile
from pathlib import Path

import pandas as pd
import shapefile  # pyshp: lee el .dbf del shapefile sin necesitar librerías de GIS

from src.clean import geo_id_of
from src.queries import run_sql

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
TABLEAU = ROOT / "data" / "tableau"

# Tableau necesita saber de qué país es cada nombre para ubicarlo en el mapa
# (hay otras "Colón" y "Chiriquí" en el mundo).
COUNTRY = "Panama"

# Límites administrativos de OCHA (ver data/raw/SOURCES.md, fuente 5). El zip trae
# los niveles 0 a 3; el nivel 1 (provincias y comarcas) es el que coincide con nuestras 13 unidades.
BOUNDARIES_ZIP = ROOT / "data" / "raw" / "pan_admin_boundaries.shp.zip"
ADMIN1_FILES = ["pan_admin1.shp", "pan_admin1.shx", "pan_admin1.dbf", "pan_admin1.prj", "pan_admin1.cpg"]

# Orígenes que cuentan como migración entre unidades (spec §2: la migración
# internacional está fuera del alcance). Es el mismo filtro de las consultas de sql/.
INTERNAL_ORIGINS = ["province", "comarca"]


def _units():
    """Catálogo de unidades con nombre oficial, nombre corto y país.

    Sale: DataFrame con geo_id, unit_name, unit_name_short, unit_type, country.
    Existe porque Tableau reconoce nombres geográficos, no ids: se incluyen el
    nombre oficial ("Comarca Guna Yala") y uno corto sin la palabra "Comarca"
    ("Guna Yala"), porque el geocodificador de Tableau puede reconocer uno y no el otro.
    """
    geo = pd.read_csv(PROCESSED / "geo_units.csv")
    return pd.DataFrame({
        "geo_id": geo["geo_id"],
        "unit_name": geo["name"],
        "unit_name_short": geo["name"].str.replace("Comarca ", "", regex=False),
        "unit_type": geo["type"],
        "country": COUNTRY,
    })


def read_admin1_codes(zip_path=BOUNDARIES_ZIP):
    """Lee los códigos y nombres de las 13 unidades del archivo de límites de OCHA.

    Entra: la ruta del zip de OCHA. Sale: DataFrame con geo_id, admin1_pcode (p. ej. "PA08")
    y boundary_name (cómo escribe OCHA el nombre, p. ej. "Kuna Yala").
    Existe porque Tableau Public no reconoce las provincias de Panamá por nombre: hay que
    unir los datos con los polígonos por un código. El código (PA01...PA13) es de OCHA,
    no del INEC, y es más seguro que el nombre porque no depende de la ortografía.
    Falla si el archivo no trae exactamente las 13 unidades, o si un nombre no se puede
    traducir a nuestro geo_id: es mejor detenerse que dejar una unidad sin polígono.
    """
    with zipfile.ZipFile(zip_path) as archive:
        reader = shapefile.Reader(
            shp=io.BytesIO(archive.read("pan_admin1.shp")),
            shx=io.BytesIO(archive.read("pan_admin1.shx")),
            dbf=io.BytesIO(archive.read("pan_admin1.dbf")))
        records = [record.as_dict() for record in reader.records()]
    codes = pd.DataFrame({
        "geo_id": [geo_id_of(r["adm1_name"]) for r in records],  # el nombre de OCHA -> nuestro geo_id
        "admin1_pcode": [r["adm1_pcode"] for r in records],
        "boundary_name": [r["adm1_name"] for r in records],
    })
    if len(codes) != 13 or codes["geo_id"].duplicated().any() or codes["admin1_pcode"].duplicated().any():
        raise ValueError("El archivo de límites no trae las 13 unidades distintas esperadas")
    return codes


def write_admin1_layer(directory, zip_path=BOUNDARIES_ZIP):
    """Copia los 5 archivos de la capa de nivel 1 (provincias y comarcas) a `directory`.

    Entra: carpeta destino y ruta del zip. Sale: nada; escribe pan_admin1.shp/.shx/.dbf/.prj/.cpg.
    Existe porque Tableau abre el .shp directamente, no el zip con los 4 niveles. Los
    bytes se copian sin tocar: es la misma capa de OCHA, solo separada del resto.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        for name in ADMIN1_FILES:
            (directory / name).write_bytes(archive.read(name))


def build_units():
    """units.csv: una fila por unidad, con migración neta y (en provincias) PIB per cápita.

    Sale: DataFrame de 13 filas. Une los códigos del archivo de límites, la consulta 01
    (migración neta, todas las unidades) y la 04 (PIB per cápita, solo provincias). Las comarcas quedan con el PIB vacío:
    el PIB no las separa (decisión del proyecto, ver data/raw/SOURCES.md), y un
    valor vacío es la forma honesta de decirlo; un 0 sería un dato falso.
    """
    net = run_sql("01_net_migration").drop(columns=["name", "type"])
    gdp = run_sql("04_gdp_vs_migration")[["geo_id", "avg_gdp_per_capita_chained", "includes_comarca"]]
    units = (_units()
             .merge(read_admin1_codes(), on="geo_id", how="left")
             .merge(net, on="geo_id", how="left")
             .merge(gdp, on="geo_id", how="left"))
    # `includes_comarca` es nulo en las comarcas (no aplica); se deja como booleano
    # con vacíos para que Tableau lo muestre vacío y no como "falso".
    units["includes_comarca"] = units["includes_comarca"].astype("boolean")
    # Los conteos de personas son enteros; DuckDB los devuelve como decimales
    # ("21339.0") cuando la consulta tiene LEFT JOIN, y en Tableau se verían raros.
    for col in ("inflow", "outflow", "net_migration", "population_2023", "from_abroad"):
        units[col] = units[col].astype(int)
    return units


def _with_names(flows):
    """Agrega nombre oficial, nombre corto y tipo, tanto del origen como del destino.

    Entra: tabla con origin_id, destination_id y migrants. Sale: la misma tabla
    con las columnas de nombre y el país. Existe porque Tableau dibuja nombres,
    no ids, y porque el nombre corto ("Guna Yala") ayuda a que Tableau reconozca
    la unidad en el mapa.
    """
    units = _units()
    origin = units.rename(columns={
        "geo_id": "origin_id", "unit_name": "origin_name",
        "unit_name_short": "origin_name_short", "unit_type": "origin_type"})
    destination = units.drop(columns="country").rename(columns={
        "geo_id": "destination_id", "unit_name": "destination_name",
        "unit_name_short": "destination_name_short", "unit_type": "destination_type"})
    flows = flows.merge(origin, on="origin_id").merge(destination, on="destination_id")
    columns = ["origin_id", "origin_name", "origin_name_short", "origin_type",
               "destination_id", "destination_name", "destination_name_short", "destination_type",
               "country", "migrants"]
    return flows[columns].sort_values(["origin_id", "destination_id"]).reset_index(drop=True)


def build_flows():
    """flows.csv: una fila por par origen -> destino entre provincias y comarcas.

    Sale: DataFrame con 156 filas (13 unidades x 12 posibles destinos distintos).
    Existe para dibujar flujos o una matriz origen-destino en Tableau.
    Se incluyen los pares con cero migrantes: así la matriz está completa y
    Tableau no tiene que adivinar si un par "falta" o vale cero.
    """
    od = pd.read_csv(PROCESSED / "migration_od.csv")
    od = od[od["origin_type"].isin(INTERNAL_ORIGINS)]
    pairs = od.groupby(["origin_id", "destination_id"], as_index=False)["migrants"].sum()

    # Todos los pares posibles de unidades distintas. La diagonal (origen = destino)
    # no existe: no es un flujo (validación 5) y clean.py ya la eliminó.
    ids = _units()["geo_id"]
    possible = pd.MultiIndex.from_product([ids, ids], names=["origin_id", "destination_id"])
    possible = possible[possible.get_level_values(0) != possible.get_level_values(1)].to_frame(index=False)
    flows = possible.merge(pairs, on=["origin_id", "destination_id"], how="left")
    flows["migrants"] = flows["migrants"].fillna(0).astype(int)
    return _with_names(flows)


def build_migrant_profile():
    """migrant_profile.csv: el perfil de los migrantes, tal como lo devuelve la consulta 03.

    Sale: DataFrame en formato largo (dimension, category, sex, migrants, pct, base).
    Existe para que los gráficos del dashboard usen exactamente los mismos
    porcentajes que el notebook; la columna `base` recuerda que edad y sexo
    cuentan a todos (Cuadro 2) y área y actividad solo a los de 10+ años (Cuadro 4).
    """
    profile = run_sql("03_migrant_profile")
    profile["migrants"] = profile["migrants"].astype(int)  # conteo de personas, no decimal
    return profile


def build_gdp_province_yearly():
    """gdp_province_yearly.csv: PIB por provincia y año, con nombre y la nota de la fuente.

    Sale: DataFrame de 70 filas (10 provincias x 7 años, 2018-24).
    Existe para series de tiempo en Tableau. `data_note` conserva "preliminary" (2023)
    y "estimated" (2024), y `includes_comarca` avisa qué provincias incluyen una comarca.
    """
    gdp = pd.read_csv(PROCESSED / "gdp_province.csv")
    names = _units()[["geo_id", "unit_name", "unit_name_short", "country"]]
    out = gdp.merge(names, on="geo_id", how="left")
    columns = ["geo_id", "unit_name", "unit_name_short", "country", "year",
               "gdp_current_musd", "gdp_chained_musd",
               "gdp_per_capita_current", "gdp_per_capita_chained",
               "includes_comarca", "data_note"]
    return out[columns].sort_values(["geo_id", "year"]).reset_index(drop=True)


def main():
    """Escribe los cuatro CSV en data/tableau/ y muestra cuántas filas tiene cada uno.

    Existe como punto de entrada único: los archivos de data/tableau/ nunca se
    editan a mano, siempre se regeneran con `uv run python -m src.tableau`.
    """
    TABLEAU.mkdir(parents=True, exist_ok=True)
    outputs = {
        "units.csv": build_units(),
        "flows.csv": build_flows(),
        "migrant_profile.csv": build_migrant_profile(),
        "gdp_province_yearly.csv": build_gdp_province_yearly(),
    }
    for name, df in outputs.items():
        df.to_csv(TABLEAU / name, index=False, encoding="utf-8")
        print(f"{name}: {len(df)} filas")
    write_admin1_layer(TABLEAU / "geography")
    print("geography/pan_admin1.*: capa de nivel 1 copiada")


if __name__ == "__main__":
    main()
