-- PREGUNTA 2: ¿El principal destino es la provincia de Panamá o Panamá Oeste?
-- ¿Cuáles son los flujos origen -> destino más grandes?
--
-- CÓMO LEER EL RESULTADO (10 filas, de mayor a menor):
--   origin, destination     nombres oficiales (de geo_units.csv)
--   migrants                personas que cambiaron de residencia 2018-23
--   pct_of_interprovincial  qué porcentaje es del total de migración entre
--                           provincias y comarcas (655,366 personas)
--
-- REGLAS:
--   * Solo flujos entre provincias y comarcas (no extranjero ni "no declarada").
--   * Un flujo es un par DIRIGIDO: "Chiriquí -> Panamá" y "Panamá -> Chiriquí"
--     son dos filas distintas.
--   * Para ver cuál unidad recibe más en total, usar la columna inflow de
--     01_net_migration.sql; esta consulta ordena pares, no destinos.
--   * En caso de empate en migrantes se ordena por nombre, para que el resultado
--     siempre sea el mismo.

WITH flows AS (
    SELECT origin_id, destination_id, SUM(migrants) AS migrants
    FROM read_csv('data/processed/migration_od.csv')
    WHERE origin_type IN ('province', 'comarca')
    GROUP BY origin_id, destination_id
),
total AS (
    SELECT SUM(migrants) AS total_migrants FROM flows
)
SELECT
    o.name AS origin,
    d.name AS destination,
    f.migrants,
    ROUND(100.0 * f.migrants / t.total_migrants, 2) AS pct_of_interprovincial
FROM flows AS f
CROSS JOIN total AS t
JOIN read_csv('data/processed/geo_units.csv') AS o ON o.geo_id = f.origin_id
JOIN read_csv('data/processed/geo_units.csv') AS d ON d.geo_id = f.destination_id
ORDER BY f.migrants DESC, origin, destination
LIMIT 10;
