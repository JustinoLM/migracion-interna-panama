"""Validaciones: comprueba que los CSV procesados cuadran con lo que publicó el INEC.

Flujo: data/processed/  ->  [validate.py]  ->  (pasa, o se detiene con un mensaje)
Se ejecuta al final de `src.clean.main` y también solo: `uv run python -m src.validate`.

Recibe: los CSV de data/processed/ (tablas tidy + published_totals.csv, que guarda
los totales y subtotales que se sacaron de las tablas tidy; ver clean.py).

Produce: una lista de fallos (`Failure`). Si hay alguno, `validate_all` lanza
`ValidationError` con un mensaje que dice qué cuadro, qué fila y cuál es la
diferencia (spec §7).

Las cinco validaciones del spec §7:
  1. La suma por destino coincide con el total publicado de cada provincia.
  2. La suma general coincide con el total nacional publicado.
  3. No hay valores negativos ni nulos en columnas numéricas.
  4. Todo geo_id existe en geo_units.csv.
  5. El origen y el destino de un flujo nunca son la misma unidad.
Además, como la misma lógica sirve gratis, se comparan también los totales por
origen, sexo, edad, actividad y área (todo lo que el INEC publica), y se cruzan los
Cuadros 2 y 4 entre sí.

Tolerancia: CERO en migrantes y población (son conteos enteros y el INEC publicó
exactamente esos totales). Única excepción: el PIB, cuyos CSV están redondeados a
4 decimales (ver `GDP_TOLERANCE`).
"""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"

# Nombre del cuadro del INEC al que corresponde cada tabla, para los mensajes de error.
CUADRO = {
    "migration_od": "Cuadro 2 (Censo 2023, Vol. III)",
    "migration_activity": "Cuadro 4 (Censo 2023, Vol. III)",
    "population": "Cuadro 1 (Censo 2010 y 2023, Resultados Finales Básicos)",
    "gdp_province": "PIB provincial 2018-24 (hoja 'Cuadro 19')",
}

# El PIB se guarda redondeado a 4 decimales (clean_gdp): cada provincia puede
# desviarse hasta 0.00005, y al sumar 10 provincias hasta 0.0005. Se permite 0.001.
GDP_TOLERANCE = 0.001

# Columnas numéricas de cada CSV: la validación 3 (sin negativos ni nulos) las revisa.
NUMERIC_COLUMNS = {
    "migration_od": ["migrants"],
    "migration_activity": ["migrants"],
    "population": ["census_year", "population"],
    "gdp_province": ["year", "gdp_current_musd", "gdp_chained_musd",
                     "gdp_per_capita_current", "gdp_per_capita_chained"],
    "published_totals": ["value"],
}

# Cuadro 4: cada total publicado de actividad es la suma de ciertas categorías
# "hoja" (las que están en migration_activity.csv). Por ejemplo, "Económicamente
# activa" = ocupada + desocupada (trabajaba antes + nunca ha trabajado).
CATEGORY_LEAVES = {
    "economically_active": ["employed", "unemployed_worked_before", "unemployed_never_worked"],
    "employed": ["employed"],
    "unemployed": ["unemployed_worked_before", "unemployed_never_worked"],
    "unemployed_worked_before": ["unemployed_worked_before"],
    "unemployed_never_worked": ["unemployed_never_worked"],
    "not_economically_active": ["retired", "student", "homemaker", "disabled", "other_inactive"],
    "retired": ["retired"],
    "student": ["student"],
    "homemaker": ["homemaker"],
    "disabled": ["disabled"],
    "other_inactive": ["other_inactive"],
    "undeclared": ["undeclared"],
}

# Cruce Cuadro 2 vs Cuadro 4: el Cuadro 4 solo cuenta migrantes de 10 años y más
# con edad declarada, así que equivale al Cuadro 2 sin estos dos grupos de edad.
AGES_NOT_IN_CUADRO_4 = ["0-9", "undeclared"]


@dataclass
class Failure:
    """Una validación que no pasó: qué tabla, qué comprobación, qué fila y cuánto difiere."""
    table: str
    check: str
    row: str
    expected: float
    actual: float

    def __str__(self):
        diff = self.actual - self.expected
        cuadro = CUADRO.get(self.table, self.table)
        return (f"[{self.table}] {cuadro} — {self.check}\n"
                f"    fila: {self.row}\n"
                f"    esperado (publicado): {self.expected:g}   obtenido: {self.actual:g}   "
                f"diferencia: {diff:+g}")


class ValidationError(Exception):
    """Se lanza cuando al menos una validación falla; el mensaje lista los fallos."""

    def __init__(self, failures):
        self.failures = failures
        shown = "\n".join(str(f) for f in failures[:20])
        extra = f"\n... y {len(failures) - 20} fallos más" if len(failures) > 20 else ""
        super().__init__(f"{len(failures)} validación(es) fallaron:\n{shown}{extra}")


def load_tables(directory=PROCESSED):
    """Lee los CSV procesados y devuelve un dict {nombre: DataFrame}.

    Existe para separar la lectura de las comprobaciones: las funciones `check_*`
    reciben DataFrames, así los tests pueden pasarles tablas alteradas a propósito.
    """
    directory = Path(directory)
    names = ["geo_units", "migration_od", "migration_activity", "population",
             "gdp_province", "published_totals"]
    return {name: pd.read_csv(directory / f"{name}.csv") for name in names}


def check_numeric(tables):
    """Validación 3: no hay valores negativos, nulos ni no numéricos en columnas numéricas.

    Entra: el dict de tablas. Sale: lista de fallos, uno por columna y tipo de problema.
    Existe porque un solo valor negativo o vacío arruina sumas y tasas sin avisar.
    """
    failures = []
    for name, columns in NUMERIC_COLUMNS.items():
        df = tables[name]
        for col in columns:
            # errors="coerce": un texto raro se vuelve NaN y cae como "nulo/no numérico".
            values = pd.to_numeric(df[col], errors="coerce")
            bad_null = int(values.isna().sum())
            bad_neg = int((values < 0).sum())
            if bad_null:
                first = int(values.index[values.isna()][0]) + 2  # +2: encabezado y base 1
                failures.append(Failure(name, f"columna '{col}' sin valores nulos",
                                        f"{bad_null} nulo(s); el primero en la línea {first} del CSV",
                                        0, bad_null))
            if bad_neg:
                first = int(values.index[values < 0][0]) + 2
                failures.append(Failure(name, f"columna '{col}' sin valores negativos",
                                        f"{bad_neg} negativo(s); el primero en la línea {first} del CSV",
                                        0, bad_neg))
    return failures


def check_geo_ids(tables):
    """Validación 4: todo geo_id usado existe en geo_units.csv, y es coherente con su tipo.

    Entra: el dict de tablas. Sale: lista de fallos.
    Además de la existencia, comprueba que `origin_id` esté vacío solo cuando el
    origen es "no declarado" o "extranjero" (no son unidades de geo_units), y que
    `origin_type` coincida con el tipo (province/comarca) de la unidad.
    """
    failures = []
    units = tables["geo_units"].set_index("geo_id")["type"]
    known = set(units.index)

    def unknown(table, column, series):
        bad = sorted(set(series.dropna()) - known)
        if bad:
            failures.append(Failure(table, f"todo '{column}' existe en geo_units.csv",
                                    f"valores desconocidos: {bad}", 0, len(bad)))

    for name in ("migration_od", "migration_activity"):
        df = tables[name]
        unknown(name, "destination_id", df["destination_id"])
        unknown(name, "origin_id", df["origin_id"])
        # origin_id vacío solo se permite para los dos orígenes que no son unidades.
        empty = df["origin_id"].isna()
        wrong = empty & ~df["origin_type"].isin(["undeclared", "abroad"])
        if wrong.any():
            failures.append(Failure(name, "origin_id vacío solo para undeclared/abroad",
                                    f"{int(wrong.sum())} fila(s) con origin_id vacío y origin_type "
                                    f"{sorted(set(df.loc[wrong, 'origin_type']))}", 0, int(wrong.sum())))
        # origin_type de una unidad real debe coincidir con el tipo del catálogo.
        real = df[~empty]
        mismatch = real["origin_type"] != real["origin_id"].map(units)
        if mismatch.any():
            failures.append(Failure(name, "origin_type coincide con el tipo en geo_units.csv",
                                    f"{int(mismatch.sum())} fila(s), p. ej. {real[mismatch].iloc[0].to_dict()}",
                                    0, int(mismatch.sum())))
    unknown("population", "geo_id", tables["population"]["geo_id"])
    unknown("gdp_province", "geo_id", tables["gdp_province"]["geo_id"])
    published = tables["published_totals"]
    unknown("published_totals", "unit_id",
            published.loc[published["unit_id"] != "NATIONAL", "unit_id"])
    return failures


def check_no_self_flows(tables):
    """Validación 5: ningún flujo tiene el mismo origen y destino.

    Entra: el dict de tablas. Sale: lista de fallos.
    Existe porque en una migración interprovincial quedarse en la misma provincia
    no cuenta; si aparece, algo se leyó mal. clean.py ya descarta esa diagonal tras
    comprobar que vale cero; esta validación garantiza que no se cuele en el CSV final.
    """
    failures = []
    for name in ("migration_od", "migration_activity"):
        df = tables[name]
        same = df["origin_id"].notna() & (df["origin_id"] == df["destination_id"])
        if same.any():
            first = df[same].iloc[0]
            failures.append(Failure(name, "origen distinto del destino",
                                    f"{int(same.sum())} fila(s); la primera: {first['origin_id']} -> "
                                    f"{first['destination_id']}", 0, int(same.sum())))
    return failures


def _expand_activity(tidy):
    """Repite cada fila de actividad una vez por cada subtotal publicado que la incluye.

    Existe porque el Cuadro 4 publica subtotales ("Económicamente activa") que son
    sumas de varias categorías "hoja". Con esta tabla expandida, un simple groupby
    por `category` da el valor que el INEC debería haber publicado.
    """
    pairs = pd.DataFrame(
        [(leaf, category) for category, leaves in CATEGORY_LEAVES.items() for leaf in leaves],
        columns=["activity_status", "category"])
    return tidy.merge(pairs, on="activity_status")


def _describe(keys, values, table):
    """Texto legible de una fila para el mensaje de error (destino, origen, sexo...)."""
    names = {"destination_id": "destino", "origin": "origen", "origin_area": "área",
             "sex": "sexo", "category": "categoría"}
    parts = [f"{names.get(k, k)}={v}" for k, v in zip(keys, values)]
    return ", ".join(parts) if parts else "total nacional"


def check_flow_totals(tables, table):
    """Validaciones 1 y 2, ampliadas: el detalle suma lo mismo que cada total publicado.

    Entra: el dict de tablas y el nombre de la tabla de flujos ('migration_od' o
    'migration_activity'). Sale: lista de fallos.

    Funciona así: published_totals.csv tiene filas de distinto "grano" (total
    nacional, por destino, por origen, por sexo, por edad o actividad, por área...).
    Se agrupan las filas publicadas por su grano; para cada grano se suma la tabla
    tidy con esas mismas claves y se compara contra el valor publicado. Una celda
    publicada que no existe en tidy se compara contra 0 (ocurre en la diagonal
    origen = destino, que el INEC publica como cero y clean.py eliminó).

    Tolerancia: cero.
    """
    tidy = tables[table].copy()
    tidy["origin"] = tidy["origin_id"].fillna(tidy["origin_type"])
    # Para totales por categoría (edad o actividad) se usa una versión de tidy con
    # la columna `category`. En actividad esa versión repite cada fila una vez por
    # subtotal, así que NUNCA debe usarse para totales sin categoría: contaría doble.
    if table == "migration_activity":
        tidy_cat = _expand_activity(tidy)
    else:
        tidy_cat = tidy.assign(category=tidy["age_group"])

    pub = tables["published_totals"]
    pub = pub[pub["table"] == table].copy()
    for col in ("origin_id", "origin_type", "origin_area", "sex", "category", "dimension"):
        pub[col] = pub[col].fillna("")
    pub["origin"] = pub["origin_id"].where(pub["origin_id"] != "", pub["origin_type"])
    pub = pub.rename(columns={"unit_id": "destination_id"})

    # Cada fila publicada tiene un "grano" según qué dimensiones restringe:
    pub["by_dest"] = pub["destination_id"] != "NATIONAL"      # NATIONAL = todos los destinos
    pub["by_origin"] = pub["origin"] != "all"                  # "all" = columna Total del INEC
    pub["by_area"] = pub["origin_area"].isin(["urban", "rural"])
    pub["by_sex"] = pub["sex"] != "both"                       # "both" = ambos sexos
    pub["by_cat"] = pub["dimension"] != "total"                # edad o actividad

    failures = []
    grain_cols = ["by_dest", "by_origin", "by_area", "by_sex", "by_cat"]
    for grain, rows in pub.groupby(grain_cols):
        by_dest, by_origin, by_area, by_sex, by_cat = grain
        keys = (["destination_id"] * by_dest + ["origin"] * by_origin
                + ["origin_area"] * by_area + ["sex"] * by_sex + ["category"] * by_cat)
        source = tidy_cat if by_cat else tidy
        if keys:
            computed = source.groupby(keys)["migrants"].sum().rename("actual")
            merged = rows.merge(computed, how="left", left_on=keys, right_index=True)
        else:
            merged = rows.assign(actual=source["migrants"].sum())
        # Celda publicada ausente en tidy (diagonal): el valor esperado debe ser 0.
        merged["actual"] = merged["actual"].fillna(0)
        bad = merged[merged["actual"] != merged["value"]]
        for _, row in bad.iterrows():
            where = _describe(keys, [row[k] for k in keys], table)
            line = row.get("source_line")
            if pd.notna(line) and line != "":
                where += f" (línea {int(line)} del cuadro del INEC)"
            failures.append(Failure(table, "la suma del detalle coincide con el total publicado",
                                    where, float(row["value"]), float(row["actual"])))
    return failures


def check_cross_tables(tables):
    """Cruza el Cuadro 2 con el Cuadro 4: deben contar a los mismos migrantes.

    Entra: el dict de tablas. Sale: lista de fallos.
    Existe porque son dos publicaciones independientes del mismo censo: si una de
    mis extracciones tuviera un error que cuadrara solo contra sus propios totales,
    el cruce lo delataría. El Cuadro 4 es el Cuadro 2 sin los menores de 10 años y
    sin la edad no declarada; se compara por destino y origen.
    """
    od = tables["migration_od"]
    act = tables["migration_activity"]
    od = od[~od["age_group"].isin(AGES_NOT_IN_CUADRO_4)].copy()
    keys = ["destination_id", "origin"]
    for df in (od, act):
        df["origin"] = df["origin_id"].fillna(df["origin_type"])
    left = od.groupby(keys)["migrants"].sum().rename("expected")
    right = act.groupby(keys)["migrants"].sum().rename("actual")
    both = pd.concat([left, right], axis=1).fillna(0)
    bad = both[both["expected"] != both["actual"]]
    return [Failure("migration_activity",
                    "el Cuadro 4 equivale al Cuadro 2 sin menores de 10 años ni edad no declarada",
                    f"destino={dest}, origen={origin}", float(r["expected"]), float(r["actual"]))
            for (dest, origin), r in bad.iterrows()]


def check_population(tables):
    """La población por sexo suma el total publicado de cada unidad y el nacional.

    Entra: el dict de tablas. Sale: lista de fallos.
    Tolerancia: cero (son conteos enteros del censo).
    """
    tidy = tables["population"]
    pub = tables["published_totals"]
    pub = pub[pub["table"] == "population"].copy()
    pub["sex"] = pub["sex"].fillna("")
    pub["year"] = pub["period"].astype(int)
    failures = []

    # Unidades: hombres + mujeres = total publicado (sexo "both") de cada unidad y censo.
    units = pub[pub["unit_id"] != "NATIONAL"]
    computed = tidy.groupby(["geo_id", "census_year"])["population"].sum()
    merged = units.merge(computed.rename("actual"), how="left",
                         left_on=["unit_id", "year"], right_index=True)
    # Un total publicado sin filas en tidy es un fallo (actual = 0), no un valor omitido.
    merged["actual"] = merged["actual"].fillna(0)
    for _, r in merged[merged["actual"] != merged["value"]].iterrows():
        failures.append(Failure("population", "hombres + mujeres = total publicado de la unidad",
                                f"unidad={r['unit_id']}, censo={r['year']}",
                                float(r["value"]), float(r["actual"])))

    # Nacional: por censo (ambos sexos) y por censo y sexo.
    nat = pub[pub["unit_id"] == "NATIONAL"]
    for _, r in nat.iterrows():
        sub = tidy[tidy["census_year"] == r["year"]]
        if r["sex"] != "both":
            sub = sub[sub["sex"] == r["sex"]]
        actual = float(sub["population"].sum())
        if actual != r["value"]:
            failures.append(Failure("population", "la suma de unidades = total nacional publicado",
                                    f"censo={r['year']}, sexo={r['sex']}", float(r["value"]), actual))
    return failures


def check_gdp(tables):
    """La suma del PIB corriente de las 10 provincias coincide con el total nacional.

    Entra: el dict de tablas. Sale: lista de fallos.
    Solo se valida el PIB a precios corrientes. En medidas encadenadas la suma de
    provincias NO tiene por qué dar el total (discrepancia estadística, nota al pie
    del PIB encadenado), así que comparar ahí daría falsos fallos.
    Tolerancia: `GDP_TOLERANCE`, solo por el redondeo de los CSV.
    """
    tidy = tables["gdp_province"]
    pub = tables["published_totals"]
    pub = pub[(pub["table"] == "gdp_province") & (pub["dimension"] == "gdp_current_musd")]
    sums = tidy.groupby("year")["gdp_current_musd"].sum()
    failures = []
    for _, r in pub.iterrows():
        actual = float(sums.get(int(r["period"]), 0))
        if abs(actual - float(r["value"])) > GDP_TOLERANCE:
            failures.append(Failure("gdp_province", "suma de provincias = PIB nacional a precios corrientes",
                                    f"año={r['period']}", float(r["value"]), actual))
    return failures


def validate_tables(tables):
    """Corre todas las validaciones sobre un dict de tablas y devuelve la lista de fallos.

    Existe aparte de `validate_all` para poder validar tablas en memoria (los tests
    las alteran a propósito sin escribir archivos).
    """
    failures = []
    failures += check_numeric(tables)
    failures += check_geo_ids(tables)
    failures += check_no_self_flows(tables)
    failures += check_flow_totals(tables, "migration_od")
    failures += check_flow_totals(tables, "migration_activity")
    failures += check_cross_tables(tables)
    failures += check_population(tables)
    failures += check_gdp(tables)
    return failures


def validate_all(directory=PROCESSED):
    """Carga los CSV de `directory` y valida todo; lanza ValidationError si algo falla.

    Existe como punto de entrada del pipeline: si lanza, el proceso se detiene con
    un mensaje que dice qué cuadro, qué fila y cuál es la diferencia (spec §7).
    """
    failures = validate_tables(load_tables(directory))
    if failures:
        raise ValidationError(failures)


if __name__ == "__main__":
    validate_all()
    print("Validaciones: todas pasaron")
