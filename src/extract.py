"""Extracción: lee los Excel originales del INEC y los convierte en DataFrames.

Flujo: data/raw/ (Excel del INEC)  ->  [extract.py]  ->  clean.py  ->  data/processed/

Recibe: los archivos de data/raw/ (rutas definidas abajo; ver data/raw/SOURCES.md
para el título exacto y la URL de cada uno).

Produce: un DataFrame "crudo" por fuente. Crudo significa:
  - las etiquetas geográficas están tal como las escribe el INEC (con espacios
    colapsados, pero con sus marcas de nota al pie como "(1)");
  - NO se descartan totales ni subtotales: cada fila lleva un campo `kind` que
    dice si es total, subtotal o detalle, para que clean.py decida qué hacer;
  - los valores numéricos ya son números (el "-" del INEC se vuelve 0).

Separar "leer" de "limpiar" permite revisar aquí, y solo aquí, las rarezas de
formato de cada cuadro, y que clean.py trabaje con tablas regulares.
"""
import re
from pathlib import Path

import openpyxl
import pandas as pd
import xlrd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

OD_FILE = RAW / "migration_od_cuadro2.xlsx"
ACTIVITY_FILE = RAW / "migration_activity_cuadro4.xlsx"
POPULATION_FILE = RAW / "population_cuadro1.xls"
GDP_FILE = RAW / "gdp_province_PROV_2024.xlsx"

# Cuadros 2 y 4 del Censo 2023: dentro de cada destino, las filas "Hombres" y
# "Mujeres" abren un sub-bloque con el desglose de ese sexo.
SEX_LABELS = {"Hombres": "male", "Mujeres": "female"}

# Cuadro 2: las filas de edad son "Menor de 10", "10 - 14", ..., "75 y más" y
# "No declarada". Cualquier otra etiqueta sin sangría es un destino.
AGE_LABEL = re.compile(r"^(Menor de 10|\d{2} - \d{2}|75 y más|No declarada)$")

# Cuadro 4: etiquetas de condición de actividad, incluidos los subtotales
# ("Económicamente activa", "Desocupada", "No económicamente activa").
ACTIVITY_LABELS = {
    "Económicamente activa",
    "Ocupada",
    "Desocupada",
    "Trabajaba antes",
    "Nunca ha trabajado",
    "No económicamente activa",
    "Jubilado o pensionado",
    "Estudiante solamente",
    "Ama de casa solamente o trabajador del hogar",
    "Incapacitado permanentemente para trabajar",
    "Otros inactivos",
    "No declarada",
}


def _collapse(text):
    """Devuelve el texto con espacios y saltos de línea colapsados a un espacio.

    Existe porque el INEC parte etiquetas largas en varias líneas dentro de la
    celda (p. ej. "Panamá \\nOeste (1)" en el encabezado del Cuadro 4) y usa
    sangrías de espacios para marcar niveles (p. ej. "    Ocupada").
    """
    return " ".join(str(text).split())


def _num(value):
    """Convierte una celda numérica del INEC a número.

    Entra: el valor de la celda. Sale: número, o None si la celda no trae dato.
    Existe porque el INEC usa texto en lugar de números en dos casos: "-" es
    "cantidad nula o cero" (nota al pie de los Cuadros 2 y 4) y ".." es "dato
    no aplicable" (nota del Cuadro 1, para Panamá Oeste en 2010).
    """
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if value == "-":
            return 0
        if value in ("", ".."):
            return None
        raise ValueError(f"Valor no numérico inesperado: {value!r}")
    return value


def _is_line_number(value):
    """True si la celda es un número de línea del INEC (columna A de los Cuadros 2 y 4).

    Existe porque los cuadros numeran cada fila de datos en la columna A. Las
    filas que no tienen número (vacías, encabezados repetidos "(Continuación)",
    notas al pie) no son datos y se saltan.
    """
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def read_od(path=OD_FILE):
    """Lee el Cuadro 2 (migrantes por destino y origen, sexo y edad).

    Entra: ruta del Excel del Cuadro 2 (Censo 2023, Volumen III).
    Sale: DataFrame con una fila por celda del cuadro y columnas line,
    destination_label, sex ('both'|'male'|'female'), kind ('destination_total'|
    'sex_total'|'age'), age_label, origin_label y value.
    Existe porque el cuadro es una matriz con tres niveles de filas mezclados
    (destino > sexo > edad) y hay que desenredarlos antes de poder usarlo.
    """
    ws = openpyxl.load_workbook(path, data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    # Fila 5 de Excel = nombres de origen. Las filas 1-4 son título y encabezados
    # combinados (el título está repetido en dos celdas combinadas).
    header = rows[4]
    # Columnas 3 en adelante son los orígenes; la columna 2 es "Total" (suma de
    # todos los orígenes, incluidos "No declarada" y "Extranjero").
    origins = {i: _collapse(h) for i, h in enumerate(header) if i >= 3 and h}
    origins[2] = "Total"

    records, destination, sex = [], None, "both"
    for row in rows[6:]:  # las filas 1-6 de Excel son título y encabezados
        line, label = row[0], row[1]
        if not _is_line_number(line) or label is None:
            continue  # Cuadro 2: filas en blanco entre bloques y notas al pie
        label = _collapse(label)
        age_label = None
        # El cuadro no tiene una columna de "nivel": la jerarquía solo se ve en la
        # sangría y en el texto. Por eso se clasifica por etiqueta.
        if label in SEX_LABELS:
            sex, kind = SEX_LABELS[label], "sex_total"
        elif AGE_LABEL.match(label):
            kind, age_label = "age", label
        else:
            # Un destino abre su propio bloque; "TOTAL" es el bloque nacional.
            # Cada bloque empieza en "ambos sexos" hasta que aparece "Hombres".
            destination, sex, kind = label, "both", "destination_total"
        for col, origin in origins.items():
            value = _num(row[col])
            if value is None:
                raise ValueError(f"Celda vacía en cuadro 2, línea {line}, origen {origin}")
            records.append(
                {
                    "line": int(line),
                    "destination_label": destination,
                    "sex": sex,
                    "kind": kind,
                    "age_label": age_label,
                    "origin_label": origin,
                    "value": int(value),
                }
            )
    return pd.DataFrame(records)


def read_activity(path=ACTIVITY_FILE):
    """Lee el Cuadro 4 (migrantes de 10 y más años por condición de actividad).

    Entra: ruta del Excel del Cuadro 4 (Censo 2023, Volumen III).
    Sale: DataFrame con una fila por celda: line, destination_label, sex, kind
    ('destination_total'|'sex_total'|'activity'), activity_label, origin_label,
    origin_area ('Urbana'|'Rural'|None) y value.
    Existe porque este cuadro tiene encabezados en dos niveles (origen y área)
    que hay que combinar, y porque las comarcas no se dividen por área.
    """
    ws = openpyxl.load_workbook(path, data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    # Filas 7 y 8 de Excel = origen y área. El nombre del origen está en la
    # primera de sus dos columnas (Urbana/Rural) y la segunda queda vacía: se
    # arrastra el último nombre visto (celdas combinadas del Cuadro 4).
    names_row, area_row = rows[6], rows[7]
    origins, current = {}, None
    for i in range(3, 28):  # columnas D a AB: 10 provincias x 2 áreas, 3 comarcas, no declarada, extranjero
        if names_row[i]:
            current = _collapse(names_row[i])
        # Las 3 comarcas, "No declarada" y "Extranjero" no tienen subcolumna de
        # área: area_row está vacío ahí y el área queda en None.
        area = _collapse(area_row[i]) if area_row[i] else None
        origins[i] = (current, area)
    origins[2] = ("Total", None)  # columna C: total de todos los orígenes

    records, destination, sex = [], None, "both"
    for row in rows[9:]:  # las filas 1-9 de Excel son título y encabezados
        line, label = row[0], row[1]
        if not _is_line_number(line) or label is None:
            continue  # Cuadro 4: filas vacías, "X: (Continuación)" del salto de página y notas al pie
        label = _collapse(label)
        activity_label = None
        if label in SEX_LABELS:
            sex, kind = SEX_LABELS[label], "sex_total"
        elif label in ACTIVITY_LABELS:
            kind, activity_label = "activity", label
        else:
            # Cuadro 4: la etiqueta "TOTAL" viene con sangría de ~23 espacios;
            # _collapse la normaliza. Es el bloque nacional.
            destination, sex, kind = label, "both", "destination_total"
        for col, (origin, area) in origins.items():
            value = _num(row[col])
            if value is None:
                raise ValueError(f"Celda vacía en cuadro 4, línea {line}, columna {col}")
            records.append(
                {
                    "line": int(line),
                    "destination_label": destination,
                    "sex": sex,
                    "kind": kind,
                    "activity_label": activity_label,
                    "origin_label": origin,
                    "origin_area": area,
                    "value": int(value),
                }
            )
    return pd.DataFrame(records)


def read_population(path=POPULATION_FILE):
    """Lee el Cuadro 1 de los Resultados Finales Básicos (población 2010 y 2023).

    Entra: ruta del .xls (formato Excel antiguo, por eso se usa xlrd).
    Sale: DataFrame con label, census_year, sex ('both'|'male'|'female') y value.
    Existe porque es la base de las tasas por 1,000 habitantes y de la
    comparación 2010 -> 2023.
    """
    sheet = xlrd.open_workbook(path).sheet_by_index(0)
    # Posición de cada columna de población (A=etiqueta; B-D viviendas; E-G
    # población 2010; H-J población 2023; K-M diferencias). Viviendas y
    # diferencias no se usan en este proyecto.
    columns = [(4, 2010, "both"), (5, 2010, "male"), (6, 2010, "female"),
               (7, 2023, "both"), (8, 2023, "male"), (9, 2023, "female")]
    records = []
    for r in range(7, sheet.nrows):  # las filas 1-7 son título y encabezados; la 8ª es "TOTAL"
        label = _collapse(sheet.cell_value(r, 0))
        # Cuadro 1: las notas al pie ("(1) Provincia creada...", ".. Dato no
        # aplicable") están en la columna A debajo de la tabla; se saltan.
        if not label or label.startswith(("(", "..")):
            continue
        for col, year, sex in columns:
            value = _num(sheet.cell_value(r, col))
            records.append(
                {
                    "label": label,
                    "census_year": year,
                    "sex": sex,
                    # Cuadro 1: Panamá Oeste trae ".." en 2010 (no existía). Aquí
                    # queda como None y clean.py descarta esas filas.
                    # Los valores de 2023 vienen como 159227.99999999948 (el INEC
                    # los calculó con fórmulas): se redondean a entero.
                    "value": None if value is None else int(round(value)),
                }
            )
    return pd.DataFrame(records)


_YEAR_HEADER = re.compile(r"^(\d{4})(?: \((P|E)\))?$")


def _read_gdp_sheet(ws, measures):
    """Recorre una hoja de PIB y devuelve sus valores por provincia y año.

    Entra: la hoja y un dict {'gdp': nombre, 'pc': nombre} con cómo llamar a
    las dos secciones útiles de la hoja (PIB en millones y PIB per cápita).
    Sale: lista de dicts con label, year, flag ('P'|'E'|None), measure, value.
    Existe porque las hojas de PIB apilan 4 tablas una debajo de otra (PIB,
    composición %, variación %, per cápita) y solo dos nos interesan; se
    distinguen por el título de cada tabla, no por la posición.
    """
    records, state, years = [], None, None
    for row in ws.iter_rows(values_only=True):
        label = _collapse(row[0]) if row[0] is not None else ""
        cells = [c for c in row[1:] if c is not None]
        numeric = [c for c in cells if isinstance(c, (int, float))]
        # Fila de años: etiqueta vacía y 7 celdas como "2018"..."2023 (P)", "2024 (E)".
        header = [_YEAR_HEADER.match(_collapse(c)) for c in cells] if not label else []
        if header and all(header) and len(header) == 7:
            # (P) = cifras preliminares (2023) y (E) = estimadas (2024), según
            # las notas al pie de las hojas de PIB.
            years = [(int(m.group(1)), m.group(2)) for m in header]
            continue
        # Título de tabla: empieza con "PRODUCTO INTERNO BRUTO" y no trae números.
        # Se distingue la tabla per cápita por "PER C" (con o sin tilde).
        if label.startswith("PRODUCTO INTERNO BRUTO") and not numeric:
            state = "pc" if "PER C" in label else "gdp"
            continue
        # Composición % y variación % no se usan: se apagan hasta el próximo título.
        if label.startswith(("COMPOSICIÓN", "VARIACIÓN")):
            state = None
            continue
        if state is None or not label or len(numeric) != 7:
            continue  # notas al pie y filas vacías
        # La fila de total nacional también empieza con "PRODUCTO INTERNO BRUTO"
        # (pero con números). Se renombra para distinguirla de las provincias.
        if label.startswith("PRODUCTO INTERNO BRUTO"):
            label = "NATIONAL"
        for (year, flag), value in zip(years, numeric):
            records.append(
                {"label": label, "year": year, "flag": flag,
                 "measure": measures[state], "value": float(value)}
            )
    return records


def read_gdp(path=GDP_FILE):
    """Lee el PIB provincial: encadenado (hoja 'Cuadro 1') y corriente ('Cuadro 19').

    Entra: ruta del libro PROV_2024.xlsx (32 hojas).
    Sale: DataFrame con label, year, flag, measure y value. Las medidas son
    gdp_chained_musd, gdp_per_capita_chained, gdp_current_musd y
    gdp_per_capita_current. Incluye la fila 'NATIONAL' (total de la república).
    Existe porque el libro tiene muchas hojas (una por provincia y por año con
    detalle por actividad económica) y solo dos tienen el PIB total por provincia.
    """
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    # Hoja 'Cuadro 1' del libro de PIB (no confundir con el Cuadro 1 del censo):
    # medidas de volumen encadenadas, año de referencia 2018.
    records = _read_gdp_sheet(
        wb["Cuadro 1"], {"gdp": "gdp_chained_musd", "pc": "gdp_per_capita_chained"}
    )
    # Hoja 'Cuadro 19': precios corrientes.
    records += _read_gdp_sheet(
        wb["Cuadro 19-PIB-Corriente 2018-24"],
        {"gdp": "gdp_current_musd", "pc": "gdp_per_capita_current"},
    )
    return pd.DataFrame(records)
