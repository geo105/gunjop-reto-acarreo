-- Consultas para correr directamente en la base acarreo_gramos (PostgreSQL).
-- Umbrales de carga: baja < 200 t, alta > 250 t (ajustar a la capacidad nominal del camión).

-- 1) Conciliación diaria por pala: despacho vs sensor de carga
SELECT date(llega_carguio)                                                   AS dia,
       pala,
       count(*)                                                              AS viajes,
       round(sum(toneladas)::numeric, 1)                                     AS t_despacho,
       round(sum(toneladas_reales)::numeric, 1)                              AS t_sensor,
       round(((sum(toneladas_reales) / nullif(sum(toneladas), 0)) - 1)::numeric * 100, 1) AS dif_pct,
       round(100.0 * avg((toneladas_reales < 200)::int), 1)                  AS pct_bajo_200,
       round(100.0 * avg((toneladas_reales > 250)::int), 1)                  AS pct_sobre_250
FROM ciclos
WHERE toneladas IS NOT NULL AND toneladas_reales > 0
GROUP BY 1, 2
ORDER BY 1, 2;

-- 2) Alerta por turno: viajes con carga baja, agrupados por pala y turno (para supervisión)
SELECT date(llega_carguio) AS dia, turno, pala,
       count(*) FILTER (WHERE toneladas_reales < 200)                AS viajes_bajo_200,
       count(*)                                                      AS viajes,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY toneladas_reales)::numeric, 1) AS mediana_t,
       round(avg(extract(epoch FROM sale_cargado - llega_carguio) / 60)::numeric, 1) AS min_carguio_prom
FROM ciclos
WHERE toneladas_reales > 0
GROUP BY 1, 2, 3
HAVING count(*) FILTER (WHERE toneladas_reales < 200) > 0
ORDER BY 1 DESC, viajes_bajo_200 DESC;

-- 3) Calidad de datos: viajes sin carga medida y el valor que les pone el despacho
SELECT round(toneladas::numeric, 3) AS t_despacho, count(*) AS viajes
FROM ciclos
WHERE toneladas_reales IS NULL OR toneladas_reales < 5
GROUP BY 1 ORDER BY 2 DESC;

-- 4) Calidad de datos: horas con telemetría por camión y día (huecos > 5 min no cuentan)
WITH t AS (
  SELECT camion, fecha_hora,
         extract(epoch FROM fecha_hora - lag(fecha_hora) OVER (PARTITION BY camion ORDER BY fecha_hora)) AS dt
  FROM telemetria)
SELECT camion, date(fecha_hora) AS dia, round((sum(dt) FILTER (WHERE dt <= 300) / 3600)::numeric, 1) AS horas_con_dato
FROM t GROUP BY 1, 2 ORDER BY 1, 2;
