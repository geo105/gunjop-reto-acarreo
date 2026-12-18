# Uso de IA y auditoría de ingeniería

Utilicé IA generativa como acelerador de desarrollo para levantar rápido la extracción por SSH, el perfilado exploratorio inicial y el primer borrador de gráficos y consultas. Sin embargo, al auditar los resultados, las fórmulas y los scripts contra los datos crudos, detecté **errores conceptuales, físicos, estadísticos y de producto** en esa primera versión que cambiaron sustancialmente el diagnóstico raíz y el entregable final.

Abajo detallo con transparencia qué me dio la IA y qué corregí o rediseñé yo.

---

## 1. Qué me dio la IA (aceleración inicial)

- **Conectividad y extracción segura (`conexion.py`, `descargar.py`):** diagnóstico de que PostgreSQL escuchaba solo en `localhost` detrás de SSH, uso de `paramiko` con un `.pgpass` temporal (`umask 077`, borrado al cerrar) y descarga comprimida con `\copy ... TO STDOUT | gzip`. Las credenciales las gestioné exclusivamente en `.env` local (excluido en `.gitignore`).
- **Perfilado base y detección de la brecha agregada:** conteo de nulos, continuidad de tiempos de ciclo y detección inicial de que `toneladas` (~211,5 t) estaba un **10,8 % por debajo** de `toneladas_reales` (~236,4 t), además de notar que en la pala `FR01` la relación se invertía (−7,5 %).
- **Esqueleto de integración de combustible y reporte:** código base para cruzar intervalos de ciclo con `telemetria` mediante `np.searchsorted`, integración trapezoidal de `caudal` y una primera plantilla estática en Plotly + SQL.

---

## 2. Qué audité, detecté y corregí yo

### A. Diagnóstico raíz equivocado: no era un «factor fijo de ~211 t», sino la fórmula rota `234,954 − 0,10 × X`
- **Lo que dijo la IA:** concluyó que `toneladas` era *"un factor casi fijo (~211 t), no una medición"*, que *"no se podía saber si estaban mal los 6 sensores o el despacho"* y que *"faltaba la capacidad nominal del camión en los datos"*, pese a imprimir en la misma corrida que la correlación entre `toneladas` y `toneladas_reales` era **−0,67**.
- **Qué corregí:** cuestioné esa contradicción matemática (una constante con ruido no puede tener correlación −0,67 con el sensor). Inspeccioné los valores exactos de `toneladas` —notando que los 8 697 registros no nulos terminan en `.xx4` y que el máximo repetido en fallas era `234,954`— y despejé la fórmula exacta con error `0,000 t` en el 100 % de la tabla:
  $$\text{toneladas} = 234,954 - 0,10 \times X$$
  Esto permitió:
  1. Identificar la capacidad nominal real configurada del camión (**`234,954 t`** ≈ 259 toneladas cortas), que coincide al **99,84 %** con la media mensual del sensor (`234,57 t`).
  2. Recuperar `X` como la primera lectura estática al cierre de carguío (idéntica al décimo de tonelada a `toneladas_reales` en 1 207 viajes [13,9 %] y con *r* = +0,76).
  3. Demostrar que el despacho **invierte el ranking de palas** (haciendo que `FR01`, la pala con menor carga real, figure con el mayor tonelaje por viaje en el despacho: `215,5 t` vs `211,6 t`) y que acredita el máximo de `234,954 t` cuando `X = 0` (30 viajes), además de dejar 34 viajes cargados (7,27 kt hacia chancadoras) en `NULL`.

### B. Falsa alarma de sobrecarga estructural (verificación con política 10/10/20)
- **Lo que dijo la IA:** levantó una alerta de posible sobrecarga porque el 7,6 % de los viajes pasaba de un umbral arbitrario de 250 t.
- **Qué corregí:** usando el nominal real recuperado (`234,954 t`), evalué la regla estándar de fabricantes **10/10/20**: media `234,57 t` (≤ 100 %), solo **`1,01 %` > 110 % (`258,5 t`)** frente al máximo permitido de 10 %, y **`0,00 %` > 120 % (`281,9 t`)**. Descarté la falsa alarma de sobrecarga.

### C. Contaminación de la regresión de combustible por caudalímetro muerto en `CA-04`
- **Lo que hizo la IA:** filtró los viajes para la regresión energética únicamente por cobertura temporal de GPS (`cob_carg > 0,8`), sin auditar la salud del sensor `caudal` por camión y día, ni incluir efectos fijos por camión.
- **Qué corregí:** al cruzar cobertura GPS contra flujo de combustible en marcha (`velocidad > 10 km/h`), detecté que el caudalímetro del camión **`CA-04`** (el más activo de la flota) **murió el 27 de agosto y reportó `0,0 L/h` durante 19 días seguidos**, introduciendo **986 tramos cargados con 0 litros** (más de 400 en la ruta principal) dentro del cálculo de la IA. Además, en la consulta SQL original de calidad de datos, `CA-04` aparecía como "sano" (~24 h/día).
  - Excluí los viajes con caudalímetro inoperativo (`l_carg > 0,5 L`, quedando `n = 2 845` en la ruta principal) e incluí **efectos fijos por camión** en el OLS, confirmando de forma limpia la relación física (`+0,0134 L/t`, *t* = 3,01).
  - Añadí la detección automática de caudalímetro congelado en cero a [`sql/conciliacion.sql`](sql/conciliacion.sql) y el mapa de calor diario de sensores al reporte.

### D. Criterio operativo minero y correcciones metodológicas en telemetría
- **Densidad del ripio en `FR01`:** el primer borrador afirmaba que igualar la carga de `FR01` al resto de la flota «ahorraría 82 viajes al mes» como hecho directo. Lo corregí incorporando la física del material: el ripio lixiviado tiene menor densidad aparente y puede limitar por volumen de tolva antes de llegar a 235 t (presentando los 82 viajes como techo teórico a ajustar por densidad), pero sosteniendo la alerta operativa porque el tiempo mediano de carguío (**9,9 min vs 5,5 min**) demuestra una restricción real en el frente.
- **Métricas descartadas por sesgo de muestreo o dominio:** descarté (1) el contador acumulado `combustible` por reinicios masivos (`−581 mil L` en `CA-23`), (2) el ralentí medido como `% de muestras` porque el intervalo de muestreo varía de `2 s` a `11 s` entre camiones (lo reescribí ponderando por `dt`), y (3) comparar carga por `operador` de camión, ya que los pases de cuchara dependen del equipo de carguío.
- **Higiene de código y compatibilidad:** corregí errores de parseo ISO8601 con milisegundos mixtos, corrupción de caracteres UTF-8 (*mojibake*) en `perfil_ciclos.py` y `verificar_combustible.py`, y comandos encadenados incompatibles con Windows PowerShell.

### E. Privacidad de datos crudos y rediseño hacia producto interactivo para el usuario final
- **Fuga de datos crudos en Plotly:** detecté que `go.Histogram` de Plotly serializaba en binario (`bdata`) el arreglo con los 8 655 valores individuales de los viajes dentro de `docs/index.html`. Para cumplir estrictamente con no publicar datos crudos de la operación en un repositorio público, reemplacé las distribuciones por histogramas pre-agregados en Python.
- **De reporte estático a herramienta accionable:** la versión inicial solo mostraba gráficos fijos y pedía editar variables en `reporte.py` para cambiar umbrales. Construí dentro de [`docs/index.html`](docs/index.html) un **monitor operativo interactivo** (filtros por pala y turno, ajuste en vivo de capacidad nominal y umbral de subcarga, verificación 10/10/20, tabla de guardias críticas y descarga CSV) utilizable directamente por un supervisor o ingeniero de despacho sin tocar código.
