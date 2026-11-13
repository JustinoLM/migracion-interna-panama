-- PREGUNTA 1: ¿Qué provincias y comarcas ganan y cuáles pierden población por
-- migración interna entre 2018 y 2023?
--
-- CÓMO LEER EL RESULTADO (una fila por unidad, 13 en total):
--   inflow            personas que llegaron desde otra provincia o comarca
--   outflow           personas que salieron hacia otra provincia o comarca
--   net_migration     inflow - outflow (saldo neto; positivo = gana población)
--   population_2023   población del Censo 2023 (denominador de la tasa)
--   net_rate_per_1000 saldo neto por cada 1,000 habitantes de 2023. Es la tasa de
--                     TODO el período 2018-23, no una tasa anual.
--   from_abroad       llegadas desde el extranjero. Es solo informativa: NO entra
--                     en el saldo, porque no es migración interna.
--
-- REGLAS (ver docs/PIPELINE.md):
--   * Solo orígenes 'province' y 'comarca'. Los orígenes 'undeclared' (919
--     personas, sin provincia conocida) y 'abroad' no se pueden asignar a ningún
--     flujo entre unidades, así que no entran al saldo.
--   * Como cada migrante interno sale de una unidad y entra a otra, la suma del
--     saldo neto de las 13 unidades es exactamente 0.
--   * Las comarcas pequeñas (p. ej. Emberá-Wounaan, ~12 mil habitantes) tienen
--     tasas muy sensibles a pocos migrantes.
--
-- Se ejecuta desde la raíz del repositorio (las rutas son relativas a ella).

WITH flows AS (
    -- Un solo número por par origen -> destino (suma de sexos y edades).
    SELECT origin_id, destination_id, SUM(migrants) AS migrants
    FROM read_csv('data/processed/migration_od.csv')
    WHERE origin_type IN ('province', 'comarca')
    GROUP BY origin_id, destination_id
),
inflow AS (
    SELECT destination_id AS geo_id, SUM(migrants) AS inflow
    FROM flows GROUP BY destination_id
),
outflow AS (
    SELECT origin_id AS geo_id, SUM(migrants) AS outflow
    FROM flows GROUP BY origin_id
),
abroad AS (
    SELECT destination_id AS geo_id, SUM(migrants) AS from_abroad
    FROM read_csv('data/processed/migration_od.csv')
    WHERE origin_type = 'abroad'
    GROUP BY destination_id
),
population AS (
    -- hombres + mujeres del Censo 2023
    SELECT geo_id, SUM(population) AS population_2023
    FROM read_csv('data/processed/population.csv')
    WHERE census_year = 2023
    GROUP BY geo_id
)
SELECT
    u.geo_id,
    u.name,
    u.type,
    COALESCE(i.inflow, 0)                          AS inflow,
    COALESCE(o.outflow, 0)                         AS outflow,
    COALESCE(i.inflow, 0) - COALESCE(o.outflow, 0) AS net_migration,
    p.population_2023,
    ROUND((COALESCE(i.inflow, 0) - COALESCE(o.outflow, 0)) * 1000.0 / p.population_2023, 2)
                                                   AS net_rate_per_1000,
    COALESCE(a.from_abroad, 0)                     AS from_abroad
FROM read_csv('data/processed/geo_units.csv') AS u
LEFT JOIN inflow     AS i ON i.geo_id = u.geo_id
LEFT JOIN outflow    AS o ON o.geo_id = u.geo_id
LEFT JOIN abroad     AS a ON a.geo_id = u.geo_id
LEFT JOIN population AS p ON p.geo_id = u.geo_id
ORDER BY net_rate_per_1000 DESC;
