# Flujo de datos: de la fuente original a los CSV procesados

Estado: **Fase 2** (extracción y limpieza). Se actualiza en cada fase que cambie el flujo (spec §3.1).

```
data/raw/*.xlsx|xls  --src/extract.py-->  DataFrames crudos  --src/clean.py-->  data/processed/*.csv
 (INEC, sin tocar)     lee, no limpia      etiquetas del INEC    nombres -> geo_id,    (tidy + geo_units
                                           totales incluidos     totales aparte         + published_totals)
```

Regenerar todo: `uv run python -m src.clean`. Los CSV de `data/processed/` nunca se editan a mano.

## 1. Seguir una fila: Cuadro 2 (matriz origen → destino)

Fuente: `data/raw/migration_od_cuadro2.xlsx`, hoja `Cuadro 2`. Cada fila del Excel es un
destino × (sexo o edad) y cada columna un origen.

**En el Excel**, fila 88 (línea núm. 73 del INEC), dentro del bloque de Bocas del Toro:

| Línea | Etiqueta (col. B) | Total | Bocas del Toro | Coclé | Colón | Chiriquí | … |
|---|---|---|---|---|---|---|---|
| 73 | `    20 - 24` | 833 | `-` | 5 | 9 | **126** | … |

La fila no dice a qué destino ni a qué sexo pertenece. Eso se sabe por la posición:

- La fila 64 (`Bocas del Toro`, línea 52) abre el bloque del destino.
- La fila 83 (`          Hombres`, línea 69) abre el sub-bloque de hombres, y la 88 cae dentro.
- La columna G dice `Chiriquí` en el encabezado (fila 5).

**`extract.read_od`** recorre las filas en orden y recuerda el último destino y el último sexo
vistos. La fila 88 produce una fila por columna, entre ellas:

```
line=73, destination_label="Bocas del Toro", sex="male", kind="age",
age_label="20 - 24", origin_label="Chiriquí", value=126
```

**`clean.clean_od`** hace tres cosas con esa fila:
1. `Bocas del Toro` → `bocas_del_toro`, `Chiriquí` → `chiriqui` (`geo_id_of`).
2. `20 - 24` → `20-24` (`_age_group`).
3. Como es una fila de edad, de un solo sexo, en una columna de origen real, es detalle y va a la tabla tidy.

**En `data/processed/migration_od.csv`:**

```
origin_id,origin_type,destination_id,sex,age_group,migrants
chiriqui,province,bocas_del_toro,male,20-24,126
```

Cuadre: la misma celda para mujeres es 149, y 126 + 149 = 275, que es lo que dice la fila 69
(línea 56, "ambos sexos") para Chiriquí → Bocas del Toro, 20-24. Esa fila de 275 **no** está en
`migration_od.csv`, porque contaría dos veces a los mismos migrantes; está en `published_totals.csv`.

## 2. Seguir una fila: Cuadro 4 (actividad y área)

Fuente: `data/raw/migration_activity_cuadro4.xlsx`, hoja `Cuadro 4`. El encabezado tiene dos niveles
(origen y área), así que Chiriquí ocupa dos columnas: J (Urbana) y K (Rural).

**En el Excel**, fila 90 (línea 54), bloque Bocas del Toro, sub-bloque `Hombres` (fila 86):

| Línea | Etiqueta | Total | … | Chiriquí Urbana (J) | Chiriquí Rural (K) |
|---|---|---|---|---|---|
| 54 | `    Ocupada` | 6506 | … | 818 | **866** |

**`extract.read_activity`** arrastra el nombre `Chiriquí` de la columna J a la K (en la K la celda
del nombre está vacía) y lee `Rural` de la fila 8. Genera `origin_label="Chiriquí"`,
`origin_area="Rural"`, `activity_label="Ocupada"`, `sex="male"`, `value=866`.

**`clean.clean_activity`:** `Ocupada` → `employed` (grupo `employed`), `Rural` → `rural`.

**En `data/processed/migration_activity.csv`:**

```
origin_id,origin_type,origin_area,destination_id,sex,activity_group,activity_status,migrants
chiriqui,province,rural,bocas_del_toro,male,employed,employed,866
```

## 3. Población y PIB, en breve

- **Población** (`population_cuadro1.xls`, fila de Panamá): 2010 total 1,713,070; 2023 total 1,439,575.
  `clean_population` deja una fila por sexo y año; las de Panamá 2010 llevan
  `data_note = includes_panama_oeste`. Panamá Oeste no tiene filas de 2010.
- **PIB** (`gdp_province_PROV_2024.xlsx`): Colón 2024, hoja `Cuadro 1` (encadenado) = 8,517.2738 millones
  de balboas, con el encabezado `2024 (E)`. `read_gdp` separa el año (2024) de la marca (E);
  `clean_gdp` pone `data_note = estimated`.

## 4. Decisiones de limpieza y su razón

| # | Decisión | Dónde | Razón |
|---|---|---|---|
| 1 | Se saltan las filas sin número de línea en la columna A | `extract._is_line_number` | Cuadros 2 y 4: filas vacías, notas al pie y los encabezados repetidos `X: (Continuación)` del salto de página no son datos. |
| 2 | La jerarquía destino > sexo > edad/actividad se reconstruye por etiqueta | `read_od`, `read_activity` | Los Cuadros 2 y 4 no tienen una columna de nivel; solo sangrías de espacios. |
| 3 | `-` se convierte en 0; `..` en "sin dato" | `extract._num` | Notas al pie de los Cuadros 2 y 4 (`-` = nulo o cero) y del Cuadro 1 (`..` = no aplicable). |
| 4 | El nombre del origen se arrastra a la segunda subcolumna | `read_activity` | Cuadro 4: la celda del nombre cubre dos columnas (Urbana, Rural) y solo la primera tiene texto. |
| 5 | Las comarcas, "No declarada" y "Extranjero" quedan con `origin_area = all` | `clean.AREAS` | Cuadro 4: esas columnas no tienen subcolumnas Urbana/Rural. |
| 6 | "No declarada" y "Extranjero" se conservan como orígenes, con `origin_id` vacío y `origin_type` `undeclared` o `abroad` | `clean._origin` | Sin ellas la suma de la matriz no cuadra con el total publicado (769,437 en el Cuadro 2). Los flujos interprovinciales se filtran después en SQL. |
| 7 | Las filas de totales y subtotales salen de las tablas tidy y van a `published_totals.csv` | `clean_od`, `clean_activity` | Si se dejan, cada migrante se cuenta varias veces. Hacen falta para validar (spec §6 y §7). |
| 8 | En tidy solo entran las filas por sexo (hombres y mujeres), no las de "ambos sexos" | `clean_od`, `clean_activity` | "Ambos sexos" es la suma de las otras dos. |
| 9 | Se eliminan las filas con origen igual al destino, tras comprobar que valen 0 | `clean._drop_same_unit` | Validación 5 del spec: un flujo interprovincial nunca tiene el mismo origen y destino. |
| 10 | Categorías de actividad que el INEC no imprime se tratan como 0, sin crear la fila | (sin código) | Cuadro 4: omite filas de ceros (por ejemplo "No declarada" en la mayoría de los destinos). Los subtotales cuadran contando esas filas como 0. En SQL, un `GROUP BY` no verá esas categorías. |
| 11 | Panamá Oeste no tiene filas de población 2010; Panamá 2010 lleva `includes_panama_oeste` | `clean_population` | Cuadro 1: Panamá Oeste se creó en 2013 (nota (1)); el `..` de 2010 significa "no aplicable". La población de Panamá en 2010 incluye su territorio. |
| 12 | La población 2023 se redondea a entero | `extract.read_population` | Cuadro 1: los valores vienen con ruido de decimales (159227.99999999948). |
| 13 | Los años `(P)` y `(E)` pasan a la columna `data_note` | `clean_gdp` | Notas al pie del PIB: 2023 es preliminar y 2024 estimado. |
| 14 | `includes_comarca` es `True` en cinco provincias | `clean.INCLUDES_COMARCA` | Notas (1), (2) y (3) del PIB: Bocas del Toro, Chiriquí y Veraguas incluyen la Comarca Ngäbe Buglé; Colón, Kuna Yala; Darién, Emberá. La pregunta 4 se responde solo con provincias (decisión de Justin). |
| 15 | El PIB se redondea a 4 decimales (millones) y 2 (per cápita) | `clean_gdp` | El Excel guarda 15 decimales; es ruido. |
| 16 | El total nacional del PIB se guarda aparte y no se calcula sumando provincias | `clean_gdp` | Nota del PIB encadenado: la suma de provincias difiere del total por la discrepancia estadística del encadenamiento. |
| 17 | Nombres de comarcas oficiales (`Comarca Guna Yala`, `Emberá-Wounaan`, `Ngäbe-Buglé`); los de las fuentes quedan como `aliases` | `clean.UNITS`, `EXTRA_ALIASES` | Pedido de Justin para Guna Yala; extendido a las otras dos y aprobado por Justin. |
| 18 | Las marcas de nota al pie "(1)" se quitan de los nombres | `clean._strip_footnote` | No son parte del nombre; si no, `Panamá Oeste (1)` y `Panamá Oeste` serían unidades distintas. |
| 19 | Una etiqueta geográfica desconocida detiene el proceso | `clean.geo_id_of` | Una comarca nueva (p. ej. Naso Tjër Di) no debe desaparecer en silencio. |
| 20 | El ID de cada unidad es un texto legible (`bocas_del_toro`), no un código numérico | `clean.UNITS` | Los cuadros usados no traen códigos del INEC; texto legible hace los CSV y las consultas fáciles de revisar. |

## 5. Qué falta (fases siguientes)

- Fase 3: `src/validate.py` y `tests/` leerán `published_totals.csv` y compararán contra las tablas tidy.
- Fase 4 en adelante: SQL, notebook y archivos para Tableau; este documento se amplía cuando existan.
