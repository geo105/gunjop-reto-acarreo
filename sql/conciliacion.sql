-- Consultas operativas para ejecutar directamente en PostgreSQL (base: acarreo_gramos).
-- Parámetros de referencia:
--   Constante hallada en la fórmula de despacho = 234.954 t (hipótesis: capacidad nominal ~259 short tons; confirmar con ficha técnica)
--   Política 10/10/20 condicional a nominal 234.954 t: 110% = 258.45 t | 120% = 281.94 t
--   Alerta operativa de subcarga = 200.0 t (ajustar en FR01 según densidad in-situ del ripio)

-- 1) Evidencia no circular de la fórmula en despacho: toneladas = 234.954 - 0.10 * X
--    Comprueba que el 100% termina en 4 en el tercer decimal (X siempre tiene 1 decimal exacto)
--    y mide cuántas veces X coincide exactamente al décimo de tonelada con la columna independiente toneladas_reales.
SELECT count(*) FILTER (WHERE toneladas IS NOT NULL)                                         AS con_despacho,
       count(*) FILTER (WHERE toneladas IS NOT NULL
                          AND mod(round(toneladas::numeric * 1000)::bigint, 10) = 4)         AS terminan_en_4_milesimas,
       count(*) FILTER (WHERE toneladas IS NOT NULL AND toneladas_reales > 0
                          AND round(((234.954 - toneladas) * 10)::numeric, 1)
                            = round(toneladas_reales::numeric, 1))                           AS exactos_x_igual_sensor_validos,
       count(*) FILTER (WHERE round(toneladas::numeric, 3) = 234.954)                        AS viajes_con_falso_235t,
       count(*) FILTER (WHERE toneladas IS NULL AND toneladas_reales > 0)                    AS viajes_reales_sin_despacho,
       round(sum(toneladas_reales) FILTER (WHERE toneladas IS NULL AND toneladas_reales > 0)::numeric / 1000, 2) AS kt_sin_despacho
FROM ciclos;

-- 2) Conciliación diaria por pala: despacho vs pesaje inicial recuperado (X) vs sensor en marcha
SELECT date(llega_carguio)                                                                   AS dia,
       pala,
       count(*)                                                                              AS viajes_totales,
       count(*) FILTER (WHERE toneladas IS NOT NULL AND toneladas_reales > 0)                AS viajes_conciliables,
       round(sum(toneladas) FILTER (WHERE toneladas IS NOT NULL AND toneladas_reales > 0)::numeric, 1) AS t_despacho,
       round(sum((234.954 - toneladas) * 10) FILTER (WHERE toneladas IS NOT NULL AND toneladas_reales > 0)::numeric, 1) AS t_lectura_inicial_x,
       round(sum(toneladas_reales) FILTER (WHERE toneladas IS NOT NULL AND toneladas_reales > 0)::numeric, 1) AS t_sensor_final,
       round(((sum(toneladas_reales) FILTER (WHERE toneladas IS NOT NULL AND toneladas_reales > 0)
             / nullif(sum(toneladas) FILTER (WHERE toneladas IS NOT NULL AND toneladas_reales > 0), 0)) - 1)::numeric * 100, 1) AS brecha_pct,
       count(*) FILTER (WHERE toneladas IS NULL OR toneladas_reales IS NULL OR toneladas_reales = 0) AS viajes_anomalos
FROM ciclos
GROUP BY 1, 2
ORDER BY 1, 2;

-- 3) Control operativo por guardia (día, turno y pala): subcarga, política 10/10/20 y demora de carguío
SELECT date(llega_carguio)                                                                   AS dia,
       turno,
       pala,
       carguio,
       count(*)                                                                              AS viajes,
       count(*) FILTER (WHERE toneladas_reales < 200.0)                                      AS viajes_bajo_200t,
       round(100.0 * avg((toneladas_reales < 200.0)::int), 1)                                AS pct_bajo_200t,
       count(*) FILTER (WHERE toneladas_reales > 258.45)                                     AS viajes_sobre_110pct,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY toneladas_reales)::numeric, 1)      AS mediana_real_t,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM sale_cargado - llega_carguio) / 60.0)::numeric, 1) AS min_carguio_med
FROM ciclos
WHERE toneladas_reales > 0
GROUP BY 1, 2, 3, 4
HAVING count(*) FILTER (WHERE toneladas_reales < 200.0) >= 3
    OR count(*) FILTER (WHERE toneladas_reales > 258.45) >= 2
ORDER BY 1 DESC, viajes_bajo_200t DESC;

-- 4) Salud de instrumentación por camión y día: cobertura GPS + estado del caudalímetro en marcha
--    Detecta tanto apagones de telemetría (CA-03) como sensores de caudal congelados en 0 (CA-04 desde 27-ago).
WITH t AS (
  SELECT camion,
         fecha_hora,
         velocidad,
         caudal,
         extract(epoch FROM fecha_hora - lag(fecha_hora) OVER (PARTITION BY camion ORDER BY fecha_hora)) AS dt
  FROM telemetria
)
SELECT camion,
       date(fecha_hora)                                                                      AS dia,
       round((sum(dt) FILTER (WHERE dt > 0 AND dt <= 300) / 3600.0)::numeric, 1)             AS horas_gps_activo,
       round(100.0 * avg((caudal > 0.5)::int) FILTER (WHERE velocidad > 10.0), 0)            AS pct_caudal_activo_en_marcha,
       CASE
         WHEN coalesce(sum(dt) FILTER (WHERE dt > 0 AND dt <= 300) / 3600.0, 0) < 12 THEN 'ALERTA_GPS_TELEMETRIA'
         WHEN coalesce(avg((caudal > 0.5)::int) FILTER (WHERE velocidad > 10.0), 0) < 0.10 THEN 'ALERTA_CAUDALIMETRO_EN_CERO'
         ELSE 'OK'
       END                                                                                   AS estado_instrumentacion
FROM t
GROUP BY 1, 2
ORDER BY 1, 2;
