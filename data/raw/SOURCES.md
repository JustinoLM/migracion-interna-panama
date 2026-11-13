# Fuentes de datos

Todas del Instituto Nacional de Estadística y Censo (INEC), Contraloría General de la República de Panamá. Los archivos están tal como se descargaron, sin modificar. Fecha de descarga: 2026-10-14. URLs base: `https://www.inec.gob.pa/archivos/` (los espacios del nombre van codificados como `%20`).

## 1. Matriz origen → destino (`migration_od.csv`)

- **Archivo:** `migration_od_cuadro2.xlsx` (Excel)
- **Título exacto:** Cuadro 2. MIGRANTES INTERPROVINCIALES EN LA REPÚBLICA, DURANTE EL PERÍODO 2018-23, POR PROVINCIA Y COMARCA INDÍGENA DE RESIDENCIA ANTERIOR, SEGÚN PROVINCIA, COMARCA INDÍGENA DE RESIDENCIA HABITUAL, SEXO Y GRUPOS DE EDAD: CENSOS 2023
- **URL:** https://www.inec.gob.pa/archivos/P0705547520240219093506Cuadro%202.xlsx (versión PDF: mismo nombre con `.pdf`)
- **Publicación:** Censos 2023, Volumen III: Migración, Fecundidad y Mortalidad (19-02-2024). https://www.inec.gob.pa/publicaciones/Default3.aspx?ID_PUBLICACION=1233&ID_CATEGORIA=19&ID_SUBCATEGORIA=71
- **Cobertura:** migración 2018-23, Censo 2023. Hoja única `Cuadro 2` (979 filas, 20 columnas). Total nacional publicado: 769,437 migrantes.
- **Notas:**
  - Las comarcas Kuna Yala, Emberá y Ngäbe Buglé aparecen separadas, tanto como origen como destino.
  - Las columnas de origen incluyen además `No declarada` y `Extranjero`, que no son provincias. Hay que decidir cómo tratarlas (la validación 5 y el alcance excluyen la migración internacional).
  - Panamá Oeste lleva nota (1): provincia creada por Ley 119 del 30 de diciembre de 2013.
  - `-` significa cantidad nula o cero.
  - Las filas incluyen totales y subtotales (TOTAL, por sexo) mezclados con los grupos de edad.

## 2. Perfil laboral y área de origen (`migration_activity.csv`)

- **Archivo:** `migration_activity_cuadro4.xlsx` (Excel)
- **Título exacto:** Cuadro 4. MIGRANTES INTERPROVINCIALES DE 10 Y MÁS AÑOS DE EDAD EN LA REPÚBLICA, DURANTE EL PERÍODO 2018-23, POR PROVINCIA, COMARCA INDÍGENA Y ÁREA DE RESIDENCIA ANTERIOR, SEGÚN PROVINCIA, COMARCA INDÍGENA DE RESIDENCIA HABITUAL, SEXO Y CONDICIÓN DE ACTIVIDAD: CENSOS 2023
- **URL:** https://www.inec.gob.pa/archivos/P053342420240219093658Cuadro%204.xlsx (versión PDF: mismo nombre con `.pdf`)
- **Publicación:** la misma que el cuadro 2 (Volumen III).
- **Cobertura:** migración 2018-23, Censo 2023, solo población de 10 años y más. Hoja única `Cuadro 4` (815 filas, 31 columnas). Total publicado: 714,803.
- **Notas:**
  - Las columnas de origen están divididas en Urbana y Rural para cada provincia y comarca.
  - Comarcas separadas, igual que en el cuadro 2. Mismas notas de Panamá Oeste y de `-`.
  - El total (714,803) es menor que el del cuadro 2 (769,437) porque excluye a menores de 10 años. Sirve como cruce de consistencia.

## 3. Población por provincia y comarca (`population.csv`)

- **Archivo:** `population_cuadro1.xls` (Excel antiguo, `.xls`)
- **Título exacto:** Cuadro 1. VIVIENDAS PARTICULARES OCUPADAS Y POBLACIÓN EN LA REPÚBLICA, POR SEXO, SEGÚN PROVINCIA Y COMARCA INDÍGENA: CENSOS 2010 Y 2023
- **URL:** https://www.inec.gob.pa/archivos/P0774740120231009161753CUADRO%201.xls (versión PDF: mismo nombre con `.pdf`)
- **Publicación:** Resultados Finales Básicos, XII Censo Nacional de Población y VIII de Vivienda 2023 (09-10-2023). https://www.inec.gob.pa/publicaciones/Default3.aspx?ID_PUBLICACION=1199&ID_CATEGORIA=19&ID_SUBCATEGORIA=71
- **Cobertura:** Censos 2010 y 2023. Hoja única `cuadro1`. Población 2023 total: 4,064,780 (cifra como aparece en la celda, con ruido de decimales de punto flotante, p. ej. 4064780.000000004).
- **Notas:**
  - Comarcas separadas (Kuna Yala, Emberá, Ngäbe Buglé).
  - Panamá Oeste: en 2010 aparece como `..` (dato no aplicable), porque la provincia se creó en 2013. Para 2010 → 2023 hay que combinar Panamá y Panamá Oeste (spec, sección 6).
  - El cuadro también trae viviendas ocupadas; solo se necesita la población.
  - Alternativas en la misma publicación, no descargadas: Cuadro 9 (población 1911-2023) y Cuadros 10 y 11 (hasta nivel de corregimiento).
  - No es una fuente distinta del Censo 2023 de migración: usa el mismo censo, pero es otra publicación (Resultados Finales Básicos).

## 4. PIB provincial 2018-24, año de referencia 2018 (`gdp_province.csv`)

- **Archivo principal:** `gdp_province_PROV_2024.xlsx` (Excel)
- **Título exacto:** CIFRAS ESTIMADAS DEL PRODUCTO INTERNO BRUTO PROVINCIAL (portada del libro de Excel, publicado por la Contraloría General de la República / INEC)
- **URL:** https://www.inec.gob.pa/archivos/P0705547520251118151630PROV_2024.xlsx
- **Fuente complementaria:** `gdp_province_informe_2018-24.pdf` (PDF, informe completo)
  - **Título exacto:** PRODUCTO INTERNO BRUTO PROVINCIAL A PRECIOS CORRIENTES Y EN MEDIDAS DE VOLUMEN ENCADENADAS CON AÑO DE REFERENCIA 2018 AÑOS 2018-24
  - **URL:** https://www.inec.gob.pa/archivos/P0705547520251118151612PRODUCTO%20INTERNO%20BRUTO%20PROVINCIAL%20A%20PRECIOS%20CORRIENTES%20Y%20EN%20MEDIDAS%20DE%20VOLUMEN%20ENCADENADAS%20CON%20A%C3%91O%20DE%20REFERENCIA%202018%20A%C3%91OS%202018-24.pdf
  - **Uso:** respaldo metodológico y de notas. Los datos se extraen del Excel, no del PDF.
  - **Notas:** 2023 es preliminar (P), 2024 es estimado (E). El PIB per cápita usa proyecciones de población basadas en el Censo 2010.
- **Publicación:** PIB Provincial, años 2018-24 (18-11-2025). https://www.inec.gob.pa/publicaciones/Default3.aspx?ID_PUBLICACION=1361&ID_CATEGORIA=4&ID_SUBCATEGORIA=76 (esta página también ofrece el mismo Excel en CSV y un PDF de comentarios; no se descargaron).
- **Cobertura:** 2018-24. El libro tiene 32 hojas: índice, PIB encadenado (Cuadro 1, con composición, variación y per cápita), un cuadro por provincia (por actividad económica) y la sección a precios corrientes.
- **Notas:**
  - **Cifras preliminares y estimadas:** 2023 es preliminar (P) y 2024 es estimada (E).
  - **Las comarcas NO están separadas.** Se incluyen en la provincia, según las notas del cuadro:

    | Provincia | Comarca incluida | Nota en la fuente |
    |---|---|---|
    | Bocas del Toro | Ngäbe Buglé | (1) |
    | Chiriquí | Ngäbe Buglé | (1) |
    | Veraguas | Ngäbe Buglé | (1) |
    | Colón | Kuna Yala | (2) |
    | Darién | Emberá | (3) |

    La Comarca Ngäbe Buglé está repartida entre tres provincias y la fuente no da el desglose. **Decisión:** la pregunta 4 (PIB vs. migración) se responde solo con las provincias. En `gdp_province.csv` se agrega la columna `includes_comarca` (true para estas cinco provincias).
  - PIB a precios de comprador, en medidas de volumen encadenadas con año de referencia 2018. La suma de las provincias no es igual al total por la discrepancia estadística del encadenamiento.
  - El per cápita se calcula con las proyecciones de población al 1 de julio de cada año, a partir de los Censos de 2010. No usa el Censo 2023, así que no coincide con la población de la fuente 3.
  - Panamá Oeste aparece como provincia propia en toda la serie.

## 5. Límites geográficos (solo para el mapa de Tableau)

- **Archivo:** `pan_admin_boundaries.shp.zip` (shapefile; trae los niveles 0 a 3, líneas y puntos)
- **Título exacto:** Panama administrative level 0-3 boundaries (COD-AB), SHP (dataset "Panama - Subnational Administrative Boundaries")
- **Publica:** OCHA Field Information Services Section (FISS), en HDX. Datos originales de GADM (www.gadm.org).
- **URL:** https://data.humdata.org/dataset/19b220b3-2802-432b-b93d-b1a2f2ee347a/resource/f31f539a-45fb-47fc-b7a6-d899085713b8/download/pan_admin_boundaries.shp.zip
- **Página del dataset:** https://data.humdata.org/dataset/cod-ab-pan
- **Descargado:** 2026-11-13 (6.9 MB). SHA-256: `067ac1c2d2507e44aab273d3021a78bb718049a92b9fab75d9a2e7ed449918d1`
- **Versión y fechas:** v01; válido desde 2021-10-20; revisado por OCHA el 30 de octubre de 2025.
- **Licencia:** Creative Commons Atribución para Organizaciones Intergubernamentales (CC BY-IGO). Requiere atribución: se citará en el README.
- **Por qué se agregó:** se probó en Tableau Public y no reconoce por nombre ninguna de las 13 provincias y comarcas de Panamá (sí reconoce el país). Spec §10.
- **Notas:**
  - Solo se usa el **nivel 1** (`pan_admin1`): 13 unidades (10 provincias y 3 comarcas), las mismas que usa el proyecto, con códigos `PA01` a `PA13`. Incluye Panamá Oeste. No trae Naso Tjër Di por separado.
  - Los códigos son de OCHA, no del INEC. Se usan para unir los datos con los polígonos: `units.csv` trae `admin1_pcode`.
  - Nombres distintos a los de los cuadros del INEC: `Kuna Yala`, `Emberá` y **`Ngöbe Buglé`** (con ö). Quedan como `aliases` en `geo_units.csv`.
  - Emberá consta de dos polígonos no contiguos, uno rodeado por Darién (nota de la ficha).
  - Son límites de GADM revisados por OCHA, no los límites oficiales del INEC ni del Instituto Geográfico Nacional Tommy Guardia.
  - La capa de nivel 1 se copió sin modificar a `data/tableau/geography/` (`src/tableau.py`).

## Nota: comarca Naso Tjër Di

Verificada el 2026-10-14. No aparece como unidad separada en ninguno de los cuadros descargados (cuadros 1, 2 y 4 del censo, ni el PIB). Tampoco en el Cuadro 11 de los Resultados Finales Básicos (población hasta corregimiento, censos 2000, 2010 y 2023), que se consultó solo para esta verificación y no se guardó en `data/raw/`. Ahí solo aparece **El Teribe**, un corregimiento del distrito de Changuinola (provincia de Bocas del Toro), con 1,808 habitantes en 2000 y 2,578 en 2010. En los cuadros usados, la población y los migrantes de esa zona quedan dentro de Bocas del Toro.
