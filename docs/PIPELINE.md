# Flujo de datos: de la fuente original a los CSV procesados

Estado: **Fase 5** (extracción, limpieza, validaciones, SQL, notebook y datos para Tableau). Se actualiza en cada fase que cambie el flujo (spec §3.1).

```
data/raw/*.xlsx|xls  --src/extract.py-->  DataFrames crudos  --src/clean.py-->  data/processed/*.csv  --src/validate.py-->  pasa / se detiene
 (INEC, sin tocar)     lee, no limpia      etiquetas del INEC    nombres -> geo_id,    (tidy + geo_units      compara el detalle con
                                           totales incluidos     totales aparte         + published_totals)    los totales publicados
                                                                                              |
                                                                  sql/*.sql (DuckDB) <--------+--> src/queries.py --> notebooks/analysis.ipynb
                                                                                              +--> src/tableau.py --> data/tableau/*.csv --> Tableau Public
```

Regenerar todo: `uv run python -m src.clean` (termina ejecutando las validaciones). Solo validar: `uv run python -m src.validate`. Regenerar los CSV para Tableau: `uv run python -m src.tableau`. Tests: `uv run pytest`. Las consultas se pueden ejecutar con `run_sql("01_net_migration")` (`src/queries.py`). Los CSV de `data/processed/` nunca se editan a mano.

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

## 5. Validaciones (Fase 3)

`src/validate.py` lee los CSV de `data/processed/` y compara el detalle con los totales de
`published_totals.csv`. Si algo no cuadra se lanza `ValidationError` con el cuadro, la fila (y la
línea del cuadro original del INEC) y la diferencia. `clean.main` la ejecuta al final, así que el
proceso se detiene si algo falla.

| Validación del spec §7 | Función | Qué compara |
|---|---|---|
| 1. Suma por destino = total publicado | `check_flow_totals` | `SUM(migrants)` por `destination_id` contra la fila de total de cada destino del Cuadro 2 y del Cuadro 4. |
| 2. Suma general = total nacional | `check_flow_totals` | `SUM(migrants)` contra 769,437 (Cuadro 2) y 714,803 (Cuadro 4). |
| 3. Sin negativos ni nulos | `check_numeric` | Todas las columnas numéricas de los seis CSV. |
| 4. Todo `geo_id` existe | `check_geo_ids` | Destinos, orígenes, población, PIB y totales contra `geo_units.csv`. Además: `origin_id` vacío solo para `undeclared`/`abroad`, y `origin_type` coherente con el tipo de la unidad. |
| 5. Origen ≠ destino | `check_no_self_flows` | Ninguna fila de flujo con el mismo `origin_id` y `destination_id`. |

Comprobaciones adicionales (salen de la misma lógica):

- **Todos los totales publicados, no solo los dos del spec.** `check_flow_totals` agrupa las filas de
  `published_totals.csv` según qué restringen (destino, origen, área, sexo, edad o actividad) y compara
  cada una con la suma de tidy con las mismas claves: unas 12,000 comparaciones por corrida.
- **Cruce Cuadro 2 ↔ Cuadro 4** (`check_cross_tables`): el Cuadro 4 es el Cuadro 2 sin menores de 10
  años y sin edad no declarada; coincide exactamente por destino y origen. Es una prueba independiente,
  porque son dos publicaciones distintas del mismo censo.
- **Población** (`check_population`): hombres + mujeres = total de cada unidad y total nacional.
- **PIB corriente** (`check_gdp`): la suma de las 10 provincias = total nacional, con tolerancia 0.001.

| # | Decisión | Dónde | Razón |
|---|---|---|---|
| 21 | Tolerancia cero en migrantes y población | `validate` | Son conteos enteros y el INEC publicó totales exactos; cualquier diferencia es un error de extracción. |
| 22 | Tolerancia 0.001 millones en el PIB corriente | `validate.GDP_TOLERANCE` | Los CSV redondean a 4 decimales; sumar 10 provincias puede desviarse hasta 0.0005. La diferencia real observada es 0.00017. |
| 23 | El PIB encadenado no se valida contra el total nacional | `validate.check_gdp` | Nota del PIB encadenado: la suma de provincias difiere del total (discrepancia estadística), así que comparar daría falsos fallos. |
| 24 | Una celda publicada que no está en tidy se compara contra 0 | `check_flow_totals` | La diagonal origen = destino (publicada como cero) se eliminó de tidy a propósito (decisión 9). |
| 25 | Los totales por categoría de actividad usan una tabla expandida | `validate._expand_activity` | Cuadro 4: "Económicamente activa" suma varias categorías hoja. Esa tabla repite filas, así que no puede usarse para totales sin categoría (contaría doble; fue un error real durante el desarrollo). |
| 26 | `published_totals.csv` guarda la línea del INEC (`source_line`) | `clean._published_frame` | Para que un fallo diga en qué línea del Cuadro 2 o 4 está la diferencia. Población y PIB no tienen esa línea. |

## 6. Tests

`tests/test_validate.py` prueba dos cosas: que los datos reales pasen, y que una tabla alterada a
propósito falle con un mensaje útil (un negativo, un nulo, un `geo_id` inventado, un flujo con origen
igual al destino, un migrante de más, un subtotal roto). Una validación que nunca ha fallado no
demuestra que funcione. `tests/test_clean.py` prueba cada regla de limpieza con tablas mínimas y
comprueba contra los Excel reales los totales conocidos (769,437 y 714,803).

## 7. SQL y notebook (Fase 4)

Cada consulta de `sql/` lee directamente los CSV de `data/processed/` con DuckDB (`read_csv`), con rutas
relativas a la raíz del repositorio. `src/queries.py::run_sql` las ejecuta desde cualquier directorio
(el notebook corre desde `notebooks/`). Cada archivo empieza con la pregunta que responde y cómo leer el resultado.

| Archivo | Pregunta | Qué devuelve |
|---|---|---|
| `01_net_migration.sql` | 1 | Por unidad (13): llegadas, salidas, saldo neto, población 2023, tasa por 1,000 habitantes y llegadas desde el extranjero (informativa). |
| `02_top_flows.sql` | 2 | Los 10 pares origen → destino más grandes, con su % del total interprovincial. |
| `03_migrant_profile.sql` | 3 | Formato largo (dimension, category, sex, migrants, pct, base): sexo, edad, edad por sexo, área de origen, grupo y detalle de actividad. |
| `04_gdp_vs_migration.sql` | 4 | Por provincia (10): PIB per cápita encadenado promedio 2018-23, `includes_comarca`, saldo neto y tasa. |

`notebooks/analysis.ipynb` ejecuta las cuatro consultas y dibuja un gráfico por pregunta con seaborn.
Las celdas "Hallazgos" las escribió Justin en la Fase 6 (spec §3 y §9); el código no las redacta. Se guardó ejecutado, con salidas.

| # | Decisión | Dónde | Razón |
|---|---|---|---|
| 27 | El saldo neto solo cuenta orígenes `province` y `comarca`; `abroad` va en una columna aparte e informativa | `01`, `02`, `03`, `04` | La migración internacional está fuera del alcance (spec §2). "No declarada" (919 personas) no se puede asignar a ningún flujo entre unidades. Resultado verificable: el saldo de las 13 unidades suma exactamente 0. |
| 28 | La tasa es saldo ÷ población 2023 × 1,000 y es de todo el período 2018-23, no anual | `01`, `04` | Spec §8. El denominador es la población al final del período (decisión de Justin). |
| 29 | La pregunta 4 usa el PIB per cápita **encadenado** | `04` | Precios constantes de 2018: promediar 2018-23 en precios corrientes mezclaría inflación (decisión de Justin). El promedio incluye 2023, que es preliminar. |
| 30 | La pregunta 4 usa solo las 10 provincias | `04` | El PIB no separa las comarcas (decisión de Justin). |
| 31 | No se recalcula el PIB per cápita con la población del Censo 2023 | (sin código) | Se evaluó: solo sería posible para 2023 y para 7 provincias, porque tres provincias incluyen a Ngäbe Buglé (212,084 personas) y la fuente no dice cuántas son de cada una. Se prefirió usar el per cápita del INEC y avisar que usa proyecciones basadas en el Censo 2010 (decisión de Justin). |
| 32 | La correlación se reporta con las 10 provincias (Pearson y Spearman) y quitando una provincia a la vez | notebook, P4 | Con n = 10 un punto puede decidir el resultado. Quitar una a la vez no obliga a elegir a mano qué provincia sale (decisión de Justin). Es descriptivo. |
| 33 | En el perfil, edad y sexo salen del Cuadro 2 (todas las edades) y área y actividad del Cuadro 4 (10+) | `03` | Son bases distintas y sus porcentajes no son comparables directamente; la columna `base` lo dice. |
| 34 | `origin_area = 'all'` en el perfil son migrantes de comarcas ("sin desglose"), no una suma de urbana y rural | `03`, notebook | Cuadro 4: las comarcas no se dividen por área (decisión 5). |
| 35 | Las categorías "no declarada" se muestran | `03` | Esconderlas haría que los porcentajes parecieran sumar otra base. |
| 36 | Cada archivo SQL es independiente: `04` repite el cálculo del saldo de `01` | `04` | DuckDB no tiene "include"; un test (`test_gdp_vs_migration_uses_the_same_balance_as_query_01`) comprueba que dan lo mismo. |

Tests: `tests/test_sql.py` compara cada consulta con un cálculo equivalente en pandas más invariantes (saldo = 0,
porcentajes = 100, 10 provincias). `tests/test_notebook.py` comprueba que no haya errores en las salidas guardadas,
que haya un gráfico por pregunta y que las celdas de hallazgo estén vacías.

## 8. Datos para Tableau (Fase 5)

`src/tableau.py` arma cuatro CSV en `data/tableau/` a partir de `data/processed/` y de las consultas de `sql/`
(no recalcula nada: el saldo, la tasa y el perfil son los mismos del notebook). Encabezados en `snake_case`, en inglés.

| Archivo | Una fila por… | Filas | Contenido |
|---|---|---|---|
| `units.csv` | unidad geográfica | 13 | Nombre oficial y corto, tipo, país, código de los límites (`admin1_pcode`), llegadas, salidas, saldo neto, población 2023, tasa por 1,000, llegadas desde el extranjero y, en provincias, PIB per cápita promedio 2018-23 y `includes_comarca`. |
| `flows.csv` | par origen → destino | 156 | Matriz completa 13 × 12 entre provincias y comarcas, con ceros incluidos. |
| `migrant_profile.csv` | categoría del perfil | 66 | La salida de `03_migrant_profile.sql`. |
| `gdp_province_yearly.csv` | provincia y año | 70 | PIB corriente, encadenado y per cápita 2018-24, con `data_note` y `includes_comarca`. |

| # | Decisión | Dónde | Razón |
|---|---|---|---|
| 37 | Las comarcas tienen vacío (no 0) el PIB per cápita y `includes_comarca` | `build_units` | El PIB no las separa (decisión 30). Un 0 sería un dato falso. |
| 38 | `flows.csv` incluye los pares con 0 migrantes y excluye la diagonal | `build_flows` | Matriz completa: Tableau no tiene que adivinar si un par "falta" o vale cero. La diagonal no es un flujo (validación 5). |
| 39 | Cada unidad lleva `unit_name` (oficial) y `unit_name_short` (sin "Comarca") y `country` | `_units` | Tableau reconoce nombres geográficos, no ids, y puede reconocer uno y no el otro. `country` evita confundir "Colón" o "Chiriquí" con otros lugares. |
| 40 | Las cifras salen de las consultas de `sql/` | `tableau.py` | Una sola definición de "saldo" y "tasa" para el notebook y el dashboard. |
| 41 | Encabezados en inglés `snake_case` | todos | Decisión de Justin: igual que el resto del proyecto. |
| 42 | Los conteos de personas se escriben como enteros | `build_units`, `build_migrant_profile` | DuckDB los devuelve como decimales (`21339.0`) tras un `LEFT JOIN`. |

**Geografía (spec §10).** Resultado de la prueba de Justin en Tableau Public: **no reconoce por nombre ninguna** de las
13 unidades (sí reconoce el país). Se agregó la fuente 5 de `SOURCES.md`: los límites de nivel 1 de OCHA (shapefile,
13 unidades, códigos `PA01`-`PA13`). Se unen los datos con los polígonos por el **código**, no por el nombre.
`src/tableau.py` lee los códigos del zip de `data/raw/` y copia la capa de nivel 1 a `data/tableau/geography/`.

| # | Decisión | Dónde | Razón |
|---|---|---|---|
| 43 | Unir datos y mapa por `admin1_pcode`, no por nombre | `read_admin1_codes` | El código es único, estable y definido por la fuente; el nombre depende de la ortografía y una unión por texto fallaría en silencio, dejando una unidad sin polígono. |
| 44 | Si el archivo de límites no trae las 13 unidades distintas, o trae un nombre desconocido, el proceso se detiene | `read_admin1_codes` | Mejor un error que una unidad sin polígono en el dashboard. |
| 45 | "Ngöbe Buglé" (con ö) se agrega como alias de la Comarca Ngäbe-Buglé | `clean.EXTRA_ALIASES` | Es la forma que usa OCHA, distinta de los cuadros del INEC. Criterio de Justin: variantes entre fuentes van como alias. |
| 46 | La capa de nivel 1 se copia sin modificar a `data/tableau/geography/` | `write_admin1_layer` | Tableau abre el `.shp` directamente, no el zip con 4 niveles. El original sigue intacto en `data/raw/`. |

Cómo usarlo en Tableau Public: conectar `data/tableau/geography/pan_admin1.shp` (archivo espacial), agregar `units.csv` y unir
`adm1_pcode` = `admin1_pcode`.

Tests: `tests/test_tableau.py` comprueba que las uniones no pierdan ni dupliquen filas (13 unidades, 156 pares, 70 filas
de PIB), que el saldo sume 0, que los 13 códigos de límites sean únicos y coincidan con la capa copiada, que las entradas y salidas de `flows.csv` coincidan con `units.csv` y que las columnas sean `snake_case`.

## 9. Qué falta (fases siguientes)

- Fase 6: hallazgos, dashboard y README (Justin).
