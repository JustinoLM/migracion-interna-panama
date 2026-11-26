# Spec — Migración interna y concentración económica en Panamá

> Versión individual y rehecha desde cero de un proyecto grupal del Samsung Innovation Campus (2024): [Desigualdad-Economica-en-Panama](https://github.com/JustinoLM/Desigualdad-Economica-en-Panama). No reutiliza código ni datos procesados del proyecto original.

Nota de idioma: la prosa del proyecto (README, hallazgos, dashboard) está en español. Los identificadores de código y los nombres de columnas están en inglés, en `snake_case`.

---

## 1. Pregunta

**¿Hacia dónde se mueve la gente en Panamá, y se relaciona con la concentración económica entre provincias?**

Preguntas concretas:

1. ¿Qué provincias y comarcas ganan y cuáles pierden población por migración interna entre 2018 y 2023 (saldo neto y tasa por cada 1,000 habitantes)?
2. ¿El principal destino es la provincia de Panamá o Panamá Oeste? ¿Cuáles son los flujos origen → destino más grandes?
3. ¿Cuál es el perfil de quienes migran: grupo de edad, sexo, área de origen (urbana o rural) y condición de actividad (ocupado, desocupado, no económicamente activo)?
4. ¿Hay relación entre el saldo migratorio y el PIB per cápita de cada provincia? ¿Qué provincias se salen del patrón y por qué podría ser (por ejemplo, Colón)?

## 2. Alcance

**Dentro:**
- Migración interprovincial del Censo 2023 (período 2018-23).
- Población por provincia de los Censos 2010 y 2023.
- PIB provincial 2018-24 (precios corrientes, medidas encadenadas y per cápita).
- Análisis descriptivo, consultas SQL, notebook de análisis y dashboard en Tableau Public.

**Fuera:**
- Afirmaciones causales. Con unas 13 unidades geográficas, el análisis es descriptivo: se describen relaciones, no se prueban causas.
- Migración a nivel de distrito o corregimiento.
- Migración internacional.
- Ingreso de los hogares y encuestas de hogares (posible fase futura).
- Modelos predictivos.

## 3. Reparto de trabajo

Este proyecto evalúa criterio analítico, así que el reparto es explícito:

| Tarea | Responsable |
|---|---|
| Descarga, extracción y limpieza de datos | Claude Code, con revisión de Justin |
| Validaciones automáticas | Claude Code, con revisión de Justin |
| Consultas SQL base | Claude Code, con revisión de Justin |
| Notebook: gráficos exploratorios | Claude Code propone, Justin decide qué se queda |
| **Interpretación y redacción de hallazgos** | **Justin** |
| **Dashboard en Tableau Public** | **Justin** |
| README final | Justin, con apoyo de Claude Code en lo técnico |

## 3.1 Comprensión y documentación

El código debe poder explicarlo Justin en una entrevista, sin ayuda. Por eso:

- Documentación en español; los identificadores siguen en inglés.
- Cada módulo tiene un docstring: qué hace, qué recibe, qué produce y en qué parte del flujo raw → processed → tableau está.
- Cada función tiene un docstring: qué entra, qué sale y por qué existe.
- Los comentarios en línea explican el POR QUÉ, no el qué. Toda rareza de una fuente (filas que se saltan, celdas combinadas, valores omitidos, notas al pie, totales) se comenta con el número de cuadro del INEC al que corresponde.
- Las consultas SQL llevan un comentario al inicio con la pregunta que responden y cómo leer el resultado.
- `docs/PIPELINE.md` sigue una fila concreta desde la fuente original hasta su CSV final y lista cada decisión de limpieza con su razón. Se actualiza en cada fase que cambie el flujo.

Cierre de cada fase: al terminar, Claude Code hace 5 preguntas sobre lo construido en esa fase, del tipo que harían en una entrevista, sin dar las respuestas. Justin las responde sin mirar el código y Claude Code lo corrige. La fase no se commitea hasta que las 5 respuestas sean correctas.

## 4. Fuentes de datos

Todas del Instituto Nacional de Estadística y Censo (INEC), Contraloría General de la República. Se prefiere la versión en Excel de cada cuadro. Si solo existe en PDF, se extrae del PDF.

| Archivo de salida | Fuente | Contenido |
|---|---|---|
| `migration_od.csv` | Censo 2023, migrantes interprovinciales 2018-23 por provincia de residencia anterior, según residencia habitual, sexo y grupos de edad | Matriz origen → destino |
| `migration_activity.csv` | Censo 2023, migrantes interprovinciales de 10 y más años 2018-23, por residencia anterior y área, según residencia habitual, sexo y condición de actividad | Perfil laboral y área de origen |
| `population.csv` | Censos 2010 y 2023, población por provincia y comarca | Base para tasas por 1,000 habitantes |
| `gdp_province.csv` | PIB provincial 2018-24, año de referencia 2018 | PIB corriente, encadenado y per cápita |

Cada archivo descargado se guarda sin modificar en `data/raw/`. `data/raw/SOURCES.md` registra para cada uno: título exacto del cuadro, URL, fecha de descarga y notas (por ejemplo, cifras preliminares o estimadas).

## 5. Estructura del repositorio

```
migracion-interna-panama/
├── data/
│   ├── raw/            # Archivos originales del INEC, sin modificar + SOURCES.md
│   ├── processed/      # CSVs limpios en formato tidy
│   └── tableau/        # CSVs listos para Tableau (uniones ya hechas)
├── src/
│   ├── extract.py      # Lectura de Excel/PDF a DataFrames
│   ├── clean.py        # Normalización y formato tidy
│   └── validate.py     # Validaciones contra los totales publicados
├── sql/                # Consultas DuckDB, una por pregunta
├── notebooks/
│   └── analysis.ipynb
├── docs/
│   ├── SPEC.md
│   └── images/         # Capturas del dashboard
├── tests/              # Pruebas de validate.py y clean.py
├── README.md
├── LICENSE
└── pyproject.toml      # uv
```

## 6. Limpieza

- **Formato tidy:** una fila por observación. Por ejemplo, en `migration_od.csv`: `origin`, `destination`, `sex`, `age_group`, `migrants`.
- **Tabla de unidades geográficas (`data/processed/geo_units.csv`):** `geo_id`, `name` (nombre oficial), `type` (`province` o `comarca`) y `aliases` (variantes de escritura encontradas en las fuentes). Todas las demás tablas usan `geo_id`, no el nombre.
- **Panamá Oeste:** se creó en 2013, así que no existe en el Censo 2010. Las comparaciones 2010 → 2023 deben tratar Panamá y Panamá Oeste como un área combinada, o excluir esa comparación, y documentarlo.
- **Comarcas:** se incluyen como unidades propias cuando la fuente las separa. Si alguna fuente (por ejemplo, el PIB) no las separa, se documenta cómo se manejó.
- **Filas de totales y subtotales:** se eliminan de las tablas tidy, pero se usan en las validaciones.
- **Notas al pie** (preliminar, estimado, revisado) se conservan en una columna `data_note` cuando aplican.

## 7. Validaciones (`src/validate.py`)

Cada CSV procesado debe pasar, de forma automática:

1. La suma por destino coincide con el total publicado de cada provincia (tolerancia: diferencias de redondeo documentadas por el INEC).
2. La suma general coincide con el total nacional publicado.
3. No hay valores negativos ni nulos en columnas numéricas.
4. Todo `geo_id` existe en `geo_units.csv`.
5. El origen y el destino de un flujo nunca son la misma provincia.

`tests/` corre estas validaciones con pytest. Si una validación falla, el pipeline se detiene con un mensaje que dice qué cuadro, qué fila y cuál es la diferencia.

## 8. SQL (`sql/`, DuckDB)

Una consulta por pregunta, que lee directamente de `data/processed/`:

- `01_net_migration.sql`: entradas, salidas, saldo neto y tasa por 1,000 habitantes (población 2023) por unidad.
- `02_top_flows.sql`: los 10 flujos origen → destino más grandes.
- `03_migrant_profile.sql`: distribución por edad, sexo, área de origen y condición de actividad.
- `04_gdp_vs_migration.sql`: PIB per cápita promedio 2018-23 junto al saldo migratorio por provincia.

## 9. Notebook (`notebooks/analysis.ipynb`)

- Ejecuta las consultas de `sql/` y muestra los resultados.
- Un gráfico por pregunta como mínimo.
- Para la pregunta 4: diagrama de dispersión del PIB per cápita contra la tasa de migración neta, con cada punto etiquetado. Si se calcula una correlación, se reporta con su n y con la advertencia de que es descriptiva.
- Las celdas de conclusiones quedan vacías, con el encabezado "Hallazgo (Justin)". Claude Code no las redacta.

## 10. Datos para Tableau (`data/tableau/`)

- CSVs con las uniones ya hechas, nombres de columna legibles y una fila por unidad geográfica cuando aplique.
- Geografía: verificar si Tableau reconoce las provincias de Panamá por nombre. Si no las reconoce, o si faltan las comarcas, agregar una fuente geográfica pública (GeoJSON o shapefile) en `data/raw/` y registrarla en `SOURCES.md`.

## 11. Criterio de "done"

- [x] Las cuatro fuentes están en `data/raw/` con `SOURCES.md` completo.
- [x] Los CSVs procesados pasan todas las validaciones y los tests.
- [x] Las cuatro consultas SQL corren y sus resultados aparecen en el notebook.
- [x] Los hallazgos de las cuatro preguntas están escritos por Justin en el notebook y en el README.
- [x] El dashboard está publicado en Tableau Public y enlazado desde el README con una captura.
- [x] El README incluye una sección de limitaciones: análisis descriptivo, n pequeño, cifras preliminares y diferencias entre el PIB per cápita y el ingreso real de los hogares.
- [x] El código cumple la sección 3.1 y `docs/PIPELINE.md` está al día.
- [ ] El repositorio original tiene una nota en su README que enlaza a este proyecto. No se archiva porque el repositorio es del grupo.

## 12. Fases

1. **Datos:** localizar y descargar las cuatro fuentes y escribir `SOURCES.md`. Detenerse y mostrar a Justin qué se encontró (Excel o PDF, años, notas) antes de extraer.
2. **Extracción y limpieza**, con `geo_units.csv`.
3. **Validaciones y tests.**
4. **SQL y notebook** (sin hallazgos).
5. **Datos para Tableau.**
6. **Hallazgos, dashboard y README** (Justin).

Cada fase termina con las 5 preguntas de la sección 3.1 y una revisión de Justin antes del commit y de pasar a la siguiente.
