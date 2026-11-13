-- PREGUNTA 4: ¿Hay relación entre el saldo migratorio y el PIB per cápita de cada
-- provincia? ¿Qué provincias se salen del patrón?
--
-- CÓMO LEER EL RESULTADO (una fila por provincia, 10 en total):
--   avg_gdp_per_capita_chained  promedio 2018-23 del PIB per cápita en medidas
--                               encadenadas (balboas de 2018), según el INEC.
--                               n_years = 6 años; el promedio incluye 2023, que es
--                               un dato preliminar (data_note en gdp_province.csv).
--   includes_comarca            true: el PIB de esa provincia incluye una comarca
--   net_migration, net_rate_per_1000, population_2023   igual que en
--                               01_net_migration.sql
--
-- REGLAS Y LIMITACIONES:
--   * Solo provincias: la pregunta 4 se responde sin comarcas (decisión del
--     proyecto), porque el PIB no las separa.
--   * Las provincias con includes_comarca = true tienen un PIB que incluye una
--     comarca, pero su saldo migratorio NO cuenta los flujos de esa comarca (son
--     de la comarca). Las dos medidas no cubren exactamente el mismo territorio.
--   * El PIB per cápita del INEC usa proyecciones de población basadas en el
--     Censo 2010; la tasa migratoria usa el Censo 2023. No miden con la misma
--     población.
--   * Con 10 provincias, cualquier relación es solo descriptiva.

WITH flows AS (
    SELECT origin_id, destination_id, SUM(migrants) AS migrants
    FROM read_csv('data/processed/migration_od.csv')
    WHERE origin_type IN ('province', 'comarca')
    GROUP BY origin_id, destination_id
),
net AS (
    -- mismo cálculo que 01_net_migration.sql (cada archivo SQL es independiente)
    SELECT u.geo_id,
           COALESCE((SELECT SUM(migrants) FROM flows WHERE destination_id = u.geo_id), 0)
         - COALESCE((SELECT SUM(migrants) FROM flows WHERE origin_id = u.geo_id), 0)
           AS net_migration
    FROM read_csv('data/processed/geo_units.csv') AS u
),
population AS (
    SELECT geo_id, SUM(population) AS population_2023
    FROM read_csv('data/processed/population.csv')
    WHERE census_year = 2023
    GROUP BY geo_id
),
gdp AS (
    SELECT geo_id,
           AVG(gdp_per_capita_chained)                     AS avg_gdp_per_capita_chained,
           COUNT(*)                                        AS n_years,
           BOOL_OR(includes_comarca)                       AS includes_comarca
    FROM read_csv('data/processed/gdp_province.csv')
    WHERE year BETWEEN 2018 AND 2023
    GROUP BY geo_id
)
SELECT
    u.geo_id,
    u.name,
    ROUND(g.avg_gdp_per_capita_chained, 2) AS avg_gdp_per_capita_chained,
    g.n_years,
    g.includes_comarca,
    n.net_migration,
    p.population_2023,
    ROUND(n.net_migration * 1000.0 / p.population_2023, 2) AS net_rate_per_1000
FROM read_csv('data/processed/geo_units.csv') AS u
JOIN gdp        AS g ON g.geo_id = u.geo_id
JOIN net        AS n ON n.geo_id = u.geo_id
JOIN population AS p ON p.geo_id = u.geo_id
WHERE u.type = 'province'
ORDER BY avg_gdp_per_capita_chained DESC;
