-- PREGUNTA 3: ¿Cuál es el perfil de quienes migran: grupo de edad, sexo, área de
-- origen (urbana o rural) y condición de actividad?
--
-- CÓMO LEER EL RESULTADO (formato largo: una fila por categoría):
--   dimension   qué se está describiendo:
--                 sex, age_group, age_group_by_sex   (Cuadro 2, todas las edades)
--                 origin_area, activity_group, activity_status
--                                                    (Cuadro 4, solo 10 años y más)
--   category    el valor (p. ej. 'male', '20-24', 'urban', 'employed')
--   sex         'male'/'female' en age_group_by_sex; 'all' en las demás
--   migrants    personas
--   pct         porcentaje dentro de su dimensión (y dentro de su sexo, en
--               age_group_by_sex). Las categorías de una dimensión suman 100.
--   base        de qué cuadro sale y a quién cuenta
--
-- REGLAS:
--   * Solo migración entre provincias y comarcas (orígenes 'province'/'comarca').
--   * Las bases son distintas: edad y sexo cuentan a todos (Cuadro 2); área y
--     actividad solo a los de 10 años y más (Cuadro 4). Los porcentajes de
--     unas y otras no se pueden comparar directamente.
--   * origin_area 'all' = migrantes de comarcas, que el Cuadro 4 NO divide en
--     urbana y rural. No son rurales ni urbanos: son "sin desglose".
--   * Las categorías "no declarada" (age_group 'undeclared', activity 'undeclared')
--     se muestran; no se esconden.

WITH od AS (
    SELECT sex, age_group, SUM(migrants) AS migrants
    FROM read_csv('data/processed/migration_od.csv')
    WHERE origin_type IN ('province', 'comarca')
    GROUP BY sex, age_group
),
act AS (
    SELECT origin_area, activity_group, activity_status, SUM(migrants) AS migrants
    FROM read_csv('data/processed/migration_activity.csv')
    WHERE origin_type IN ('province', 'comarca')
    GROUP BY origin_area, activity_group, activity_status
),
profile AS (
    SELECT 'sex' AS dimension, sex AS category, 'all' AS sex,
           SUM(migrants) AS migrants, 'Cuadro 2 (todas las edades)' AS base
    FROM od GROUP BY sex
    UNION ALL
    SELECT 'age_group', age_group, 'all', SUM(migrants), 'Cuadro 2 (todas las edades)'
    FROM od GROUP BY age_group
    UNION ALL
    SELECT 'age_group_by_sex', age_group, sex, migrants, 'Cuadro 2 (todas las edades)'
    FROM od
    UNION ALL
    SELECT 'origin_area', origin_area, 'all', SUM(migrants), 'Cuadro 4 (10 años y más)'
    FROM act GROUP BY origin_area
    UNION ALL
    SELECT 'activity_group', activity_group, 'all', SUM(migrants), 'Cuadro 4 (10 años y más)'
    FROM act GROUP BY activity_group
    UNION ALL
    SELECT 'activity_status', activity_status, 'all', SUM(migrants), 'Cuadro 4 (10 años y más)'
    FROM act GROUP BY activity_status
)
SELECT
    dimension, category, sex, migrants,
    ROUND(100.0 * migrants / SUM(migrants) OVER (PARTITION BY dimension, sex), 2) AS pct,
    base
FROM profile
ORDER BY dimension, sex, category;
