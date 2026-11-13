"""Limpieza: convierte las tablas crudas de extract.py en CSVs tidy.

Flujo: data/raw/  ->  extract.py  ->  [clean.py]  ->  data/processed/  ->  (SQL, notebook, Tableau)

Recibe: los DataFrames crudos de extract.py (etiquetas tal como las escribe el
INEC, con totales y subtotales mezclados con el detalle).

Produce, en data/processed/:
  geo_units.csv           catálogo de unidades geográficas (geo_id, name, type, aliases)
  migration_od.csv        flujos origen -> destino por sexo y grupo de edad (Cuadro 2)
  migration_activity.csv  flujos por área de origen y condición de actividad (Cuadro 4)
  population.csv          población por unidad, censo y sexo (Cuadro 1 del censo)
  gdp_province.csv        PIB provincial por año (libro PROV_2024 del INEC)
  published_totals.csv    totales y subtotales publicados, que se sacan de las
                          tablas tidy pero se necesitan para validar (spec §6-7)

Al terminar de escribir los CSVs, `main` ejecuta src/validate.py: si algo no
cuadra con lo publicado, el proceso se detiene con un mensaje (spec §7).

Qué hace en esencia: (1) reemplaza nombres por `geo_id`; (2) separa el detalle de
los totales; (3) pasa los códigos del INEC a valores en inglés y snake_case.

Uso: uv run python -m src.clean
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd

from src import extract, validate

PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"

# Catálogo de unidades: (geo_id, nombre oficial, tipo). Son las 13 unidades que
# el censo separa: 10 provincias y 3 comarcas con rango de provincia.
# Ninguna otra comarca (p. ej. Naso Tjër Di) aparece separada en los cuadros
# usados (ver data/raw/SOURCES.md): si aparece una, geo_id_of falla a propósito.
UNITS = [
    ("bocas_del_toro", "Bocas del Toro", "province"),
    ("cocle", "Coclé", "province"),
    ("colon", "Colón", "province"),
    ("chiriqui", "Chiriquí", "province"),
    ("darien", "Darién", "province"),
    ("herrera", "Herrera", "province"),
    ("los_santos", "Los Santos", "province"),
    ("panama", "Panamá", "province"),
    ("panama_oeste", "Panamá Oeste", "province"),
    ("veraguas", "Veraguas", "province"),
    ("guna_yala", "Comarca Guna Yala", "comarca"),
    ("embera_wounaan", "Comarca Emberá-Wounaan", "comarca"),
    ("ngabe_bugle", "Comarca Ngäbe-Buglé", "comarca"),
]
UNIT_TYPE = {geo_id: kind for geo_id, _, kind in UNITS}

# Variantes de escritura que se aceptan como alias aunque no aparezcan en los
# cuadros descargados. Los cuadros del INEC escriben "Comarca Kuna Yala",
# "Comarca Emberá" y "Comarca Ngäbe Buglé"; el nombre oficial de `UNITS` es otro.
EXTRA_ALIASES = {
    "guna_yala": ["Kuna Yala", "Comarca Kuna Yala"],
    "embera_wounaan": ["Emberá", "Comarca Emberá"],
    # "Ngöbe Buglé" (con ö) es como la escribe el archivo de límites de OCHA
    # (data/raw/pan_admin_boundaries.shp.zip, capa admin1), no los cuadros del INEC.
    "ngabe_bugle": ["Ngäbe Buglé", "Comarca Ngäbe Buglé", "Ngöbe Buglé"],
}

# Libro de PIB, hojas 'Cuadro 1' y 'Cuadro 19': las notas (1), (2) y (3) dicen que
# el PIB de estas provincias incluye una comarca (Ngäbe Buglé en Bocas del Toro,
# Chiriquí y Veraguas; Kuna Yala en Colón; Emberá en Darién). Sirve para saber qué
# provincias no son comparables 1 a 1 con la migración por comarca.
INCLUDES_COMARCA = {"bocas_del_toro", "chiriqui", "veraguas", "colon", "darien"}

# Cuadros 2 y 4: además de las 13 unidades, la matriz trae dos columnas de origen
# que no son provincias. Se conservan para que las sumas cuadren con el total publicado.
ORIGIN_UNDECLARED, ORIGIN_ABROAD = "No declarada", "Extranjero"

# Cuadro 2: la etiqueta del INEC pasa a un valor corto; las demás ("10 - 14") solo
# cambian de formato.
AGE_GROUPS = {"Menor de 10": "0-9", "75 y más": "75+", "No declarada": "undeclared"}

# Cuadro 4: etiqueta del INEC -> (código de actividad, grupo). El grupo es None
# para los subtotales ("Económicamente activa", "Desocupada", "No económicamente
# activa"), que se sacan del detalle para no contar dos veces.
ACTIVITY = {
    "Económicamente activa": ("economically_active", None),
    "Ocupada": ("employed", "employed"),
    "Desocupada": ("unemployed", None),
    "Trabajaba antes": ("unemployed_worked_before", "unemployed"),
    "Nunca ha trabajado": ("unemployed_never_worked", "unemployed"),
    "No económicamente activa": ("not_economically_active", None),
    "Jubilado o pensionado": ("retired", "not_economically_active"),
    "Estudiante solamente": ("student", "not_economically_active"),
    "Ama de casa solamente o trabajador del hogar": ("homemaker", "not_economically_active"),
    "Incapacitado permanentemente para trabajar": ("disabled", "not_economically_active"),
    "Otros inactivos": ("other_inactive", "not_economically_active"),
    "No declarada": ("undeclared", "undeclared"),
}

# Cuadro 4: el área de origen solo existe para las provincias; las comarcas,
# "No declarada" y "Extranjero" no traen subcolumnas Urbana/Rural (valor None).
AREAS = {"Urbana": "urban", "Rural": "rural", None: "all"}

# Libro de PIB: (P) y (E) al pie de las hojas "Cuadro 1" y "Cuadro 19".
GDP_NOTES = {"P": "preliminary", "E": "estimated"}


def _strip_footnote(label):
    """Quita marcas de nota al pie como "(1)" de una etiqueta y colapsa espacios.

    Existe porque el INEC pega el número de nota al nombre ("Panamá Oeste (1)",
    "Colón  (2)"), y esa marca no es parte del nombre de la unidad.
    """
    return " ".join(re.sub(r"\(\d+\)", "", label).split())


def _key(label):
    """Clave de comparación de una etiqueta geográfica.

    Entra: etiqueta tal como aparece en una fuente. Sale: minúsculas, sin tildes,
    sin signos, sin la palabra "comarca" ni marcas de nota al pie.
    Existe para que "Comarca Kuna Yala", "Kuna Yala" y "Panamá Oeste (1)" caigan
    sobre el mismo `geo_id` sin escribir una regla por cada variante.
    """
    text = unicodedata.normalize("NFKD", _strip_footnote(label))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", text.casefold().replace("comarca", ""))


# Tabla de búsqueda clave -> geo_id. Se arma una vez con los nombres oficiales y
# los alias extra.
_KEY_TO_ID = {}
for _geo_id, _name, _ in UNITS:
    _KEY_TO_ID[_key(_name)] = _geo_id
    for _alias in EXTRA_ALIASES.get(_geo_id, []):
        _KEY_TO_ID[_key(_alias)] = _geo_id

# Variantes de escritura realmente vistas en las fuentes, por geo_id. Se llena
# mientras se limpian las tablas y alimenta la columna `aliases` de geo_units.csv.
_seen_labels = {geo_id: set() for geo_id in UNIT_TYPE}


def geo_id_of(label):
    """Devuelve el geo_id de una etiqueta de las fuentes y anota la variante vista.

    Falla con KeyError si la etiqueta no corresponde a ninguna unidad conocida:
    es preferible detenerse a que una unidad nueva (por ejemplo, una comarca
    nueva) desaparezca sin avisar de las tablas.
    """
    geo_id = _KEY_TO_ID.get(_key(label))
    if geo_id is None:
        raise KeyError(f"Etiqueta geográfica desconocida: {label!r}")
    _seen_labels[geo_id].add(_strip_footnote(label))
    return geo_id


def build_geo_units():
    """Construye geo_units.csv: una fila por unidad, con el nombre oficial y sus alias.

    Debe llamarse después de limpiar las demás tablas, porque los alias salen de
    las variantes que `geo_id_of` fue viendo. Existe porque todas las demás tablas
    usan `geo_id` y esta es la única que traduce de vuelta a nombres (spec §6).
    """
    rows = []
    for geo_id, name, kind in UNITS:
        aliases = (_seen_labels[geo_id] | set(EXTRA_ALIASES.get(geo_id, []))) - {name}
        rows.append({"geo_id": geo_id, "name": name, "type": kind,
                     "aliases": "|".join(sorted(aliases))})
    return pd.DataFrame(rows)


def _origin(label):
    """Devuelve (origin_id, origin_type) para una columna de origen de los Cuadros 2 y 4.

    `origin_id` es None para "No declarada" y "Extranjero", que no son unidades de
    `geo_units`; `origin_type` distingue los cuatro casos (province, comarca,
    undeclared, abroad). Así los flujos interprovinciales se filtran después en
    SQL sin perder las filas que hacen cuadrar el total.
    """
    if label == ORIGIN_UNDECLARED:
        return None, "undeclared"
    if label == ORIGIN_ABROAD:
        return None, "abroad"
    geo_id = geo_id_of(label)
    return geo_id, UNIT_TYPE[geo_id]


def _destination(label):
    """geo_id del destino, o "NATIONAL" para el bloque "TOTAL" de los Cuadros 2 y 4."""
    return "NATIONAL" if label == "TOTAL" else geo_id_of(label)


def _age_group(label):
    """Etiqueta de edad del Cuadro 2 -> valor corto ("Menor de 10" -> "0-9", "10 - 14" -> "10-14")."""
    return AGE_GROUPS.get(label) or label.replace(" - ", "-")


def _drop_same_unit(df, kind):
    """Elimina las filas con origen igual al destino, comprobando que valen cero.

    Existe por la validación 5 del spec (§7): en un flujo interprovincial, origen
    y destino nunca coinciden. Si la fuente trajera migrantes en la diagonal, algo
    estaría mal y es mejor detenerse que ocultarlo.
    """
    same = df["origin_id"].notna() & (df["origin_id"] == df["destination_id"])
    if (df.loc[same, "migrants"] != 0).any():
        raise ValueError(f"{kind}: hay migrantes con origen igual al destino")
    return df.loc[~same]


def _prepare_flows(raw):
    """Agrega origin_id, origin_type y destination_id a una tabla cruda de flujos.

    La columna "Total" (suma de todos los orígenes de los Cuadros 2 y 4) no es un
    origen: recibe origin_type "all" y se usa solo como total publicado.
    """
    raw = raw.copy()
    origins = {label: _origin(label) for label in raw["origin_label"].unique() if label != "Total"}
    raw["origin_id"] = raw["origin_label"].map(lambda x: None if x == "Total" else origins[x][0])
    raw["origin_type"] = raw["origin_label"].map(lambda x: "all" if x == "Total" else origins[x][1])
    raw["destination_id"] = raw["destination_label"].map(_destination)
    return raw


def clean_od(raw):
    """Limpia el Cuadro 2 (migrantes por origen, destino, sexo y edad).

    Entra: la tabla cruda de `extract.read_od`.
    Sale: (tidy, published). `tidy` tiene una fila por origen x destino x sexo x
    edad. `published` tiene las filas que se sacaron (totales por destino, por
    sexo, por edad y por origen) para validar después.
    Existe porque el cuadro mezcla detalle y totales en las mismas filas y
    columnas; en tidy cada migrante se cuenta una sola vez.
    """
    raw = _prepare_flows(raw)
    raw["age_group"] = raw["age_label"].map(lambda x: None if pd.isna(x) else _age_group(x))
    # Detalle = fila de edad dentro del sub-bloque de un sexo (Hombres/Mujeres),
    # en una columna de origen real, para un destino real. La fila de edad de
    # "ambos sexos" es la suma de las de hombres y mujeres: se deja fuera del
    # tidy para no duplicar, y se conserva como total publicado.
    detail = raw[(raw["kind"] == "age") & raw["sex"].isin(["male", "female"])
                 & (raw["origin_type"] != "all") & (raw["destination_id"] != "NATIONAL")]
    tidy = detail.rename(columns={"value": "migrants"})[
        ["origin_id", "origin_type", "destination_id", "sex", "age_group", "migrants"]
    ]
    tidy = _drop_same_unit(tidy, "migration_od")

    # Todo lo que no es detalle se guarda como total publicado: la columna "Total",
    # las filas de total por destino y por sexo, y las de "ambos sexos" por edad.
    published = raw[(raw["origin_type"] == "all") | (raw["kind"] != "age") | (raw["sex"] == "both")
                    ].copy()
    published = published[~published.index.isin(detail.index)]
    published["table"] = "migration_od"
    published["origin_area"] = ""  # el Cuadro 2 no tiene área
    published["dimension"] = published["kind"].map(lambda k: "age_group" if k == "age" else "total")
    published["category"] = published["age_group"].fillna("all")
    published["period"] = "2018-23"
    return tidy, published


def clean_activity(raw):
    """Limpia el Cuadro 4 (migrantes de 10+ años por origen/área y actividad).

    Entra: la tabla cruda de `extract.read_activity`.
    Sale: (tidy, published) con la misma lógica que `clean_od`. En tidy solo
    quedan las categorías de actividad "hoja" (employed, retired, ...); los
    subtotales ("Económicamente activa", "Desocupada", ...) van a `published`.
    Existe por la misma razón que `clean_od`.
    """
    raw = _prepare_flows(raw)
    raw["origin_area"] = raw["origin_area"].map(lambda x: AREAS[None if pd.isna(x) else x])
    codes = {k: v[0] for k, v in ACTIVITY.items()}
    groups = {k: v[1] for k, v in ACTIVITY.items()}
    raw["activity_status"] = raw["activity_label"].map(codes)
    raw["activity_group"] = raw["activity_label"].map(groups)
    # `activity_group` es nulo en los subtotales; así el filtro los excluye.
    # En el Cuadro 4, "Desocupada" se desglosa en "Trabajaba antes" y "Nunca ha
    # trabajado", y esas dos son las categorías hoja.
    detail = raw[(raw["kind"] == "activity") & raw["sex"].isin(["male", "female"])
                 & raw["activity_group"].notna() & (raw["origin_type"] != "all")
                 & (raw["destination_id"] != "NATIONAL")]
    tidy = detail.rename(columns={"value": "migrants"})[
        ["origin_id", "origin_type", "origin_area", "destination_id", "sex",
         "activity_group", "activity_status", "migrants"]
    ]
    tidy = _drop_same_unit(tidy, "migration_activity")

    published = raw[~raw.index.isin(detail.index)].copy()
    published["table"] = "migration_activity"
    published["dimension"] = published["kind"].map(lambda k: "activity" if k == "activity" else "total")
    published["category"] = published["activity_status"].fillna("all")
    published["period"] = "2018-23"
    return tidy, published


def _published_frame(df):
    """Lleva un DataFrame de totales publicados al esquema común de published_totals.csv.

    Existe porque cada tabla saca sus totales con columnas distintas; se unifican
    en un solo archivo para que validate.py lo lea de una vez. Las columnas que
    no aplican a una tabla quedan vacías.
    """
    cols = ["table", "unit_id", "origin_id", "origin_type", "origin_area", "sex",
            "dimension", "category", "period", "value", "source_line"]
    # `line` es el número de línea que el INEC imprime en la columna A de los
    # Cuadros 2 y 4. Se conserva para que validate.py pueda decir en qué fila
    # del cuadro original está la diferencia. Población y PIB no lo tienen.
    df = df.rename(columns={"destination_id": "unit_id", "line": "source_line"})
    for col in cols:
        if col not in df:
            df[col] = ""
    return df[cols].fillna("")


def clean_population(raw):
    """Limpia el Cuadro 1 del censo (población por unidad, sexo y censo).

    Entra: la tabla cruda de `extract.read_population`.
    Sale: (tidy, published). tidy: geo_id, census_year, sex, population, data_note.
    Existe para tener la base de las tasas por 1,000 habitantes (spec §8).
    """
    raw = raw.copy()
    raw["geo_id"] = raw["label"].map(lambda x: "NATIONAL" if x == "TOTAL" else geo_id_of(x))
    # Cuadro 1: Panamá Oeste trae ".." en 2010 porque la provincia se creó en 2013
    # (nota al pie (1)). Sin dato no hay fila: así no se inventa una población cero.
    raw = raw[raw["value"].notna()]
    detail = raw[raw["sex"].isin(["male", "female"]) & (raw["geo_id"] != "NATIONAL")].copy()
    # La población de Panamá en 2010 (1,713,070) incluye el territorio de lo que
    # hoy es Panamá Oeste: Panamá bajó a 1,439,575 en 2023 porque Oeste se separó
    # (653,665). Esta nota avisa que comparar Panamá 2010 con 2023 exige sumarlas.
    detail["data_note"] = ""
    detail.loc[(detail["geo_id"] == "panama") & (detail["census_year"] == 2010),
               "data_note"] = "includes_panama_oeste"
    tidy = detail.rename(columns={"value": "population"})[
        ["geo_id", "census_year", "sex", "population", "data_note"]
    ]
    tidy["population"] = tidy["population"].astype(int)
    published = raw.loc[~raw.index.isin(detail.index)].copy()
    published = published.rename(columns={"geo_id": "unit_id"})
    published["table"] = "population"
    published["dimension"] = "total"
    published["category"] = "all"
    published["period"] = published["census_year"].astype(str)
    return tidy, published


def clean_gdp(raw):
    """Limpia el PIB provincial: una fila por provincia y año con las cuatro medidas.

    Entra: la tabla cruda de `extract.read_gdp` (formato largo: una fila por
    provincia x año x medida).
    Sale: (tidy, published). tidy: geo_id, year, gdp_current_musd,
    gdp_chained_musd, gdp_per_capita_current, gdp_per_capita_chained,
    includes_comarca y data_note. Existe porque el SQL de la pregunta 4 necesita
    el PIB per cápita y el saldo migratorio en la misma fila (formato ancho).
    """
    raw = raw.copy()
    raw["geo_id"] = raw["label"].map(lambda x: "NATIONAL" if x == "NATIONAL" else geo_id_of(x))
    detail = raw[raw["geo_id"] != "NATIONAL"]
    tidy = detail.pivot(index=["geo_id", "year"], columns="measure", values="value").reset_index()
    tidy.columns.name = None
    # (P) = preliminar (2023) y (E) = estimado (2024): el INEC lo marca en el
    # encabezado del año; aquí pasa a una columna para no perderlo al sacar el texto.
    flags = detail.drop_duplicates("year").set_index("year")["flag"]
    tidy["data_note"] = tidy["year"].map(flags).map(lambda f: GDP_NOTES.get(f, ""))
    tidy["includes_comarca"] = tidy["geo_id"].isin(INCLUDES_COMARCA)
    # El Excel guarda 15 decimales; se redondea a la precisión útil
    # (diezmilésimas de millón de balboas y centavos de balboa).
    tidy["gdp_current_musd"] = tidy["gdp_current_musd"].round(4)
    tidy["gdp_chained_musd"] = tidy["gdp_chained_musd"].round(4)
    tidy["gdp_per_capita_current"] = tidy["gdp_per_capita_current"].round(2)
    tidy["gdp_per_capita_chained"] = tidy["gdp_per_capita_chained"].round(2)
    tidy = tidy[["geo_id", "year", "gdp_current_musd", "gdp_chained_musd",
                 "gdp_per_capita_current", "gdp_per_capita_chained",
                 "includes_comarca", "data_note"]]

    # El total de la república se guarda aparte. En medidas encadenadas no es la
    # suma de las provincias (discrepancia estadística, nota al pie de 'Cuadro 1').
    published = raw[raw["geo_id"] == "NATIONAL"].rename(
        columns={"geo_id": "unit_id", "measure": "dimension"})
    published["table"] = "gdp_province"
    published["category"] = "all"
    published["period"] = published["year"].astype(str)
    return tidy.sort_values(["geo_id", "year"]), published


def main():
    """Ejecuta el flujo completo raw -> processed y escribe los seis CSVs.

    Existe como punto de entrada único para poder regenerar todo desde cero con
    `uv run python -m src.clean`, y así los CSVs de processed nunca se editan a mano.
    """
    PROCESSED.mkdir(parents=True, exist_ok=True)
    od, od_pub = clean_od(extract.read_od())
    act, act_pub = clean_activity(extract.read_activity())
    pop, pop_pub = clean_population(extract.read_population())
    gdp, gdp_pub = clean_gdp(extract.read_gdp())
    geo = build_geo_units()  # va al final: usa los alias vistos arriba

    outputs = {
        "geo_units.csv": geo,
        "migration_od.csv": od.sort_values(["destination_id", "origin_type", "origin_id", "sex", "age_group"]),
        "migration_activity.csv": act.sort_values(
            ["destination_id", "origin_type", "origin_id", "origin_area", "sex", "activity_status"]),
        "population.csv": pop.sort_values(["geo_id", "census_year", "sex"]),
        "gdp_province.csv": gdp,
        "published_totals.csv": pd.concat(
            [_published_frame(f) for f in (od_pub, act_pub, pop_pub, gdp_pub)], ignore_index=True),
    }
    # Los totales mezclan enteros (migrantes) y decimales (PIB). Se escriben como
    # texto para que los enteros no salgan como "24693.0".
    totals = outputs["published_totals.csv"]
    totals["value"] = totals["value"].map(lambda v: str(int(v)) if float(v).is_integer() else str(v))
    for name, df in outputs.items():
        df.to_csv(PROCESSED / name, index=False)
        print(f"{name}: {len(df)} filas")

    validate.validate_all(PROCESSED)
    print("Validaciones: todas pasaron")


if __name__ == "__main__":
    main()
