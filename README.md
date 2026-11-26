# Migración interna y concentración económica en Panamá

¿Hacia dónde se mueve la gente en Panamá, y se relaciona con la concentración económica entre provincias?

Análisis **descriptivo** de la migración interna entre provincias y comarcas (Censo 2023, período 2018-23) y su relación con el PIB provincial, con datos del Instituto Nacional de Estadística y Censo (INEC) de Panamá. Incluye el pipeline de datos (descarga, limpieza, validaciones), consultas SQL, un notebook de análisis y los datos para un dashboard en Tableau Public.

> Versión individual y rehecha desde cero de un proyecto grupal del Samsung Innovation Campus (2024): [Desigualdad-Economica-en-Panama](https://github.com/JustinoLM/Desigualdad-Economica-en-Panama). No reutiliza código ni datos procesados del proyecto original.

Preguntas que responde:

1. ¿Qué provincias y comarcas ganan y cuáles pierden población por migración interna entre 2018 y 2023 (saldo neto y tasa por cada 1,000 habitantes)?
2. ¿El principal destino es la provincia de Panamá o Panamá Oeste? ¿Cuáles son los flujos origen → destino más grandes?
3. ¿Cuál es el perfil de quienes migran: grupo de edad, sexo, área de origen (urbana o rural) y condición de actividad?
4. ¿Hay relación entre el saldo migratorio y el PIB per cápita de cada provincia? ¿Qué provincias se salen del patrón?

## Dashboard

**[Ver la story interactiva en Tableau Public](https://public.tableau.com/app/profile/jugawike/viz/MigracininternayconcentracineconmicaenPanam/Story1)**: cuatro dashboards, uno por pregunta (saldo migratorio, destinos y flujos, perfil de los migrantes, PIB per cápita).

[![Punto 1 de la story: saldo migratorio por provincia y comarca](docs/images/dashboard.png)](https://public.tableau.com/app/profile/jugawike/viz/MigracininternayconcentracineconmicaenPanam/Story1)

Los datos de la story salen de [`data/tableau/`](data/tableau/) (se regeneran con `uv run python -m src.tableau`). Los límites del mapa son de OCHA / GADM (CC BY-IGO).

## Hallazgos

Lo más importante, en tres cifras:

- **Panamá Oeste es la única de las 13 unidades que gana población** (+156,549). Las otras 12 pierden.
- **Panamá → Panamá Oeste es el flujo más grande del país:** 152,101 personas, el 23 % de toda la migración interna (655,366). Es casi cuatro veces el segundo (Panamá Oeste → Panamá, 38,519).
- **Las dos provincias con mayor PIB per cápita, Colón y Panamá, pierden población** (−4,529 y −43,353).

### 1. Saldo migratorio

Panamá Oeste es la única unidad que gana población (+156,549 personas, +239.5 por 1,000 habitantes); las otras 12 pierden. En números absolutos, la que más pierde es la provincia de Panamá (−43,353), seguida de la comarca Ngäbe-Buglé (−35,865) y Veraguas (−30,438). Por cada 1,000 habitantes, la que más pierde es Guna Yala (−262.5).

### 2. Destinos y flujos principales

Panamá Oeste es el principal destino (220,206 migrantes, frente a 190,658 de Panamá), pero casi el 70 % viene de Panamá. En cambio, quienes llegan a Panamá proceden de orígenes mucho más diversos. El flujo Panamá → Panamá Oeste (152,101) es el mayor del país, el 23 % de toda la migración interna y casi cuatro veces el segundo.

### 3. Perfil de los migrantes

Entre los migrantes de 10 y más años, la mayoría parte de zonas urbanas (68 %). Por condición de actividad, el 49 % está ocupado, el 47 % es no económicamente activo y el 5 % está desocupado, lo que da una tasa de desempleo implícita de 8.5 % (desocupados sobre ocupados más desocupados). No hay gran disparidad de género al migrar (51 % mujeres, 49 % hombres).

### 4. Migración y PIB per cápita

No se puede demostrar una relación directa entre el saldo migratorio y el PIB per cápita (R² = 0.04 con 10 provincias). Panamá Oeste es el outlier más importante por su distancia a la recta, y Colón destaca por tener el PIB per cápita más alto. Las dos provincias con mayor PIB per cápita, Colón y Panamá, pierden población, mientras que Panamá Oeste, con un PIB per cápita bastante menor, es la única que gana.

## Limitaciones

**Alcance del análisis**

- **Es descriptivo, no causal.** Muestra qué provincias ganan o pierden población y cómo se distribuyen los flujos. No prueba por qué se mueve la gente. Las explicaciones del notebook (por ejemplo, la de vivienda y empleo en Panamá y Panamá Oeste) son hipótesis: los datos no incluyen empleo, salarios ni precios de vivienda.
- **Muestra muy pequeña.** Son 13 unidades (10 provincias y 3 comarcas) y solo 10 en la comparación con el PIB. Con n = 10, la correlación es frágil: al quitar una provincia, Pearson va de 0.06 a 0.39, y el R² de la recta es 0.04. Un solo punto cambia el resultado.
- **Provincias, no personas.** Los datos están agregados por provincia y comarca. Lo que se observa en una provincia no se puede atribuir a cada persona que vive en ella.

**Migración**

- **Solo migración entre provincias y comarcas.** No incluye los traslados dentro de una misma provincia. Las llegadas del extranjero y los orígenes "no declarada" se muestran aparte y no entran en el saldo neto.
- **Un período acumulado, no una serie anual.** El censo registra la residencia anterior de quienes se mudaron durante 2018-23. La tabla no da el año del traslado, así que la tasa por 1,000 habitantes es de todo el período y no de un año. Se calcula sobre la población del Censo 2023.
- **Las comarcas pequeñas distorsionan la tasa.** Con pocos habitantes (Emberá-Wounaan tiene unos 12 mil), unos cientos de migrantes mueven mucho la tasa. Hay que leerla junto al saldo absoluto.
- **No se puede cruzar edad con área de origen.** La edad solo está en el Cuadro 2 y el área (urbana o rural) solo en el Cuadro 4, y el INEC no publica el cruce.
- **Bases distintas en el perfil.** La edad y el sexo cubren todas las edades; el área de origen y la condición de actividad cubren solo a los de 10 años y más. Sus porcentajes no son comparables directamente.
- **Las comarcas no se dividen en urbano y rural** (el Cuadro 4 no las desglosa) y se muestran como "sin desglose".

**PIB**

- **El PIB per cápita no es el ingreso de los hogares.** Mide el valor que se produce en la provincia, no lo que ganan quienes viven en ella. Por eso Colón (Zona Libre) y Panamá (servicios y sedes corporativas) tienen un PIB per cápita alto sin que sus residentes sean necesariamente los más ricos.
- **El PIB y la migración no usan la misma población.** El PIB per cápita del INEC se calcula con proyecciones basadas en el Censo 2010; la tasa migratoria usa el Censo 2023. Las dos cifras no miden con el mismo denominador. No se recalculó el PIB per cápita con el Censo 2023.
- **Cifras preliminares.** El PIB de 2023 es preliminar y el promedio 2018-23 lo incluye. El de 2024 es estimado y no se usa.
- **Cinco provincias incluyen una comarca en su PIB** (Bocas del Toro, Chiriquí, Veraguas, Colón y Darién), pero su saldo migratorio no cuenta los flujos de esa comarca. Las comarcas no tienen PIB propio y quedan fuera de la comparación. La comarca Naso Tjër Di no aparece separada en ninguna tabla y está dentro de Bocas del Toro.
- **Medidas encadenadas.** La suma del PIB de las provincias no es igual al total nacional por la discrepancia estadística del encadenamiento. Por eso no se compara con el total.

**Mapa**

- **Límites no oficiales.** Vienen de GADM revisados por OCHA, no del INEC ni del Instituto Geográfico Nacional Tommy Guardia.
- **Sesgo visual del mapa.** Una comarca o provincia grande pesa más a la vista que una pequeña con una tasa mayor. Por eso el dashboard acompaña el mapa con barras de la tasa y del saldo.

Las decisiones de limpieza que afectan estos puntos están documentadas en [`docs/PIPELINE.md`](docs/PIPELINE.md) y las fuentes en [`data/raw/SOURCES.md`](data/raw/SOURCES.md).

## Datos

Todos los datos de migración, población y PIB son del Instituto Nacional de Estadística y Censo (INEC), Contraloría General de la República de Panamá. Los archivos originales están en [`data/raw/`](data/raw/), sin modificar. [`data/raw/SOURCES.md`](data/raw/SOURCES.md) registra para cada uno el título exacto del cuadro, la URL, la fecha de descarga y sus notas.

| Datos | Fuente | Años |
|---|---|---|
| Matriz origen → destino de migrantes interprovinciales | INEC, Censo 2023, Volumen III, Cuadro 2 | 2018-23 |
| Migrantes de 10 y más años por área de origen y condición de actividad | INEC, Censo 2023, Volumen III, Cuadro 4 | 2018-23 |
| Población por provincia y comarca | INEC, Resultados Finales Básicos, Cuadro 1 | Censos 2010 y 2023 |
| PIB provincial (corriente, encadenado y per cápita) | INEC, PIB provincial, año de referencia 2018 | 2018-24 (2023 preliminar, 2024 estimado) |
| Límites de provincias y comarcas (solo para el mapa) | OCHA / HDX, a partir de GADM | v01 (2021, revisado 2025) |

## Cómo reproducirlo

Requisitos: [uv](https://docs.astral.sh/uv/) (instala Python y las dependencias; el proyecto pide Python 3.11 o superior).

```bash
# Instalar dependencias
uv sync

# Regenerar los CSV de data/processed/ desde data/raw/ (termina ejecutando las validaciones)
uv run python -m src.clean

# Solo validar los CSV procesados contra los totales publicados por el INEC
uv run python -m src.validate

# Correr los tests
uv run pytest

# Regenerar los archivos para Tableau en data/tableau/
uv run python -m src.tableau
```

Abrir el notebook para leerlo o editarlo:

```bash
uv run jupyter lab notebooks/analysis.ipynb
```

Volver a ejecutarlo completo y guardar las salidas:

```bash
uv run jupyter nbconvert --to notebook --execute --inplace notebooks/analysis.ipynb
```

Ejecutar una consulta de [`sql/`](sql/) desde Python:

```bash
uv run python -c "from src.queries import run_sql; print(run_sql('01_net_migration'))"
```

## Cómo está organizado

```
data/
  raw/         Archivos originales del INEC y de OCHA, sin modificar, + SOURCES.md
  processed/   CSV limpios en formato tidy + geo_units.csv + published_totals.csv
  tableau/     CSV ya unidos para Tableau + la capa de límites (geography/)
src/
  extract.py   Lee los Excel del INEC a tablas, sin limpiar
  clean.py     Normaliza nombres (geo_id), separa totales del detalle, genera los CSV tidy
  validate.py  Compara el detalle con los totales publicados por el INEC
  queries.py   Ejecuta las consultas de sql/ con DuckDB
  tableau.py   Arma los CSV de data/tableau/
sql/           Una consulta por pregunta (DuckDB)
notebooks/     analysis.ipynb
tests/         Pruebas de extract, clean, validate, SQL, notebook y Tableau
docs/          SPEC.md (especificación) y PIPELINE.md (flujo y decisiones de limpieza)
```

El flujo de datos:

```
data/raw  -->  extract.py  -->  clean.py  -->  data/processed  -->  validate.py
                                                    |
                  sql/*.sql (DuckDB) <--------------+-->  tableau.py  -->  data/tableau
                        |
                  notebooks/analysis.ipynb
```

Para seguir una fila concreta desde el Excel original hasta su CSV final, y ver cada decisión de limpieza con su razón, lee [`docs/PIPELINE.md`](docs/PIPELINE.md).

## Validaciones

Cada ejecución de `src.clean` comprueba que:

1. La suma por destino coincide con el total publicado de cada provincia (tolerancia cero).
2. La suma general coincide con el total nacional publicado.
3. No hay valores negativos ni nulos en columnas numéricas.
4. Todo `geo_id` existe en `geo_units.csv`.
5. El origen y el destino de un flujo nunca son la misma unidad.

Además, cruza el Cuadro 2 con el Cuadro 4 y compara todos los totales y subtotales que el INEC publica. Si algo no cuadra, el proceso se detiene con un mensaje que dice qué cuadro, qué fila y cuál es la diferencia.

## Licencia y atribuciones

- Código: licencia [MIT](LICENSE). La licencia cubre solo el código de este repositorio, no los datos del INEC ni los límites de OCHA, que conservan las condiciones de sus fuentes.
- Datos de población, migración y PIB: INEC, Contraloría General de la República de Panamá.
- Límites de provincias y comarcas: OCHA Field Information Services Section (FISS) / [HDX](https://data.humdata.org/dataset/cod-ab-pan), a partir de [GADM](https://gadm.org). Licencia [CC BY-IGO](https://creativecommons.org/licenses/by/3.0/igo/).
