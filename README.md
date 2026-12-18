# Una fórmula rota en el despacho borra 198 kt al mes e invierte el ranking de las palas

Reto técnico GUNJOP · Datos reales de 1 mes (15 ago – 14 sep 2026) de 6 camiones de acarreo en mina a tajo abierto: tablas `ciclos` (8 747 viajes) y `telemetria` (2,26 M registros).

**Reporte visual y herramienta operativa interactiva:** https://geo105.github.io/gunjop-reto-acarreo/ (fuente: [`docs/index.html`](docs/index.html)).

---

## En pocas palabras

- **El despacho no reporta la carga medida; aplica una fórmula invertida:** los 8 697 registros con dato en `ciclos.toneladas` siguen la expresión **`toneladas = 234,954 − 0,10 × X`**, que le **resta** a la constante fija `234,954 t` el 10 % de una variable de carga `X` (de resolución `0,1 t` y muy cercana al sensor). Al restar ese 10 %, el sistema comprime todos los viajes alrededor de ~211,5 t e **invierte la realidad**: mientras más carga un camión, menos tonelaje le acredita el despacho.
- **La brecha acumulada es de +197,8 mil toneladas (+10,8 %) en 31 días:** en los 8 655 viajes conciliables, el despacho reporta **1 833,1 kt** frente a **2 030,9 kt** medidas por los sensores a bordo (`toneladas_reales`, media **234,6 t** y mediana **236,4 t**).
- **El bug oculta el principal cuello de botella en campo (pala `FR01`, ripios):** en `FR01` la carga mediana real cae a **208,1 t** (39,8 % de viajes < 200 t) y el carguío tarda **9,8 min** (casi el doble que los **5,5 min** del resto de palas). Sin embargo, por el signo negativo de la fórmula, **en el despacho `FR01` sale primera en tonelaje por viaje de toda la mina (215,5 t vs 211,6 t)**.
- **El combustible valida físicamente al sensor:** integrando el caudalímetro en la ruta principal (excluyendo camiones con sensor de flujo caído y controlando por camión), el consumo sube significativamente con la carga del sensor (`+0,0134 L/t`, *t* = 3,01) y no con la del despacho.
- **Dos camiones operan con fallas silenciosas de instrumentación:** **`CA-03`** no tiene GPS/telemetría el **62 % del mes** (pese a hacer 1 567 viajes) y **`CA-04`** tiene el caudalímetro congelado en **`0,0 L/h` durante 19 días seguidos** (desde el 27 de agosto) aunque su GPS reporta con normalidad.

---

## Qué encontré

### 1. Estructura exacta de la columna `toneladas` del despacho
A primera vista, `toneladas` parece casi constante (~211,5 t, desviación estándar 2,3 t), pero presenta una correlación de **−0,67** contra `toneladas_reales` (−0,66 en viajes válidos). Un valor fijo no puede correlacionar negativamente con el sensor. Al despejar `X = 10 × (234,954 − toneladas)`, aparecen tres hechos verificables y **no circulares** en los datos:

$$\text{toneladas} = 234,954 - 0,10 \times X$$

1. **Resolución decimal exacta:** el **100 % de los 8 697 registros no nulos** de `toneladas` termina en `4` en el tercer decimal (`.xx4`), por lo que `X` siempre tiene exactamente **un decimal (`0,1 t`)**, la misma resolución del sensor `toneladas_reales`.
2. **Coincidencia con una columna independiente:** en los 8 655 viajes conciliables, `X` **coincide exactamente al décimo de tonelada con `toneladas_reales` en 1 201 viajes (13,9 %)** (1 207 incluyendo lecturas en cero), la mediana de `(X − toneladas_reales)` es **`0,0 t`** y su correlación (para `X > 0`) es **+0,76**.
3. **Hipótesis operativa sobre el origen de `234,954` y `X`:** aunque el esquema de la base no documenta la fórmula origen, la interpretación técnica más plausible es que `234,954 t` sea el factor nominal configurado en el sistema (~259 toneladas cortas usando `0,90716` como factor de conversión; `259 st` exactas son `234,961 t`) y que `X` corresponda a una primera lectura del sistema de pesaje a bordo (p. ej., al cierre del carguío) antes del valor final registrado en `toneladas_reales`, habiéndose restado por error `0,10 × X` (un descuento del 10 %) contra la constante `234,954` en vez de usar el pesaje neto. Esta hipótesis debe confirmarse revisando el código/configuración del ETL de despacho en mina.

| Corte | Despacho (`toneladas`) | Sensor (`toneladas_reales`) | Diferencia / Efecto |
|---|---:|---:|---|
| **Viajes conciliables (8 655)** | **1 833,1 kt** | **2 030,9 kt** | **+197,8 kt (+10,8 %)** no reflejadas en despacho (sensor > despacho en 95,5 % de viajes) |
| **Lecturas con `X = 0,0 t` (30 viajes)** | **234,954 t fijos** | 0 t o re-pesaje | La fórmula `234,954 − 0` asigna el **máximo de toda la tabla** cuando `X` vale cero |
| **Viajes cargados con despacho `NULL` (34 viajes)** | `NULL` (0,0 kt) | **7,27 kt** | Viajes reales (concentrados hacia `CHANCADORA_OXI` y `CHANCADORA_SUL`) omitidos del despacho |

### 2. El problema operativo que la fórmula esconde: pala `FR01` (botadero de ripios)
Mientras las otras 8 palas mantienen medianas reales entre **233,8 y 239,0 t** (brecha de **+12,0 %** sobre el despacho), en **`FR01` (`BOTADERO_RIPIOS`, 510 viajes conciliables / 516 totales)** ocurre lo inverso:
- La mediana real es **208,1 t** (**−7,5 %** respecto a lo que acredita el despacho) y el **39,8 %** de los viajes sale con menos de **200 t**.
- El tiempo mediano de carguío en `FR01` es **9,8 min**, frente a **5,5 min** en el resto de equipos de carguío (casi el doble).
- **Por qué la operación no lo ve en sus reportes:** debido a `234,954 − 0,10 × X`, una carga baja de ~195 t produce `215,5 t` en el despacho, haciendo que `FR01` figure primera en tonelaje promedio por viaje (`215,5 t` frente a `211,6 t` en el resto de palas).
- **Matiz técnico (densidad vs operación):** el ripio lixiviado es más liviano que el mineral primario o desmonte fresco, por lo que parte del menor peso responde a llenado por límite de volumen de tolva. Si `FR01` pudiera cargar a la mediana del resto de la flota (`237,0 t`), equivaldría a un techo teórico de **~82 viajes menos al mes (≈ 28 horas-camión)**; esa cifra debe ajustarse por la densidad aparente real del ripio, pero los **9,8 min de carguío** apuntan también a una restricción operativa real en el frente.

### 3. Fallas silenciosas en sensores de telemetría (`CA-03` y `CA-04`)
- **`CA-03` (apagón de GPS/telemetría):** registra solo **284,1 h con señal de las 744 h del mes (~38 %)**, a pesar de ser el segundo camión con más ciclos completados (1 567 viajes).
- **`CA-04` (caudalímetro muerto con GPS activo):** tiene la mayor cobertura GPS de la flota (**717,8 h**, 1 641 viajes), pero desde el **27 de agosto** su sensor `caudal` marcó `0,0 L/h` en el 99 % de las lecturas en marcha durante **19 días consecutivos** (solo 218,9 h con flujo válido en el mes; 986 tramos cargados con ≤ 0,5 L). Si se analiza combustible filtrando solo por cobertura GPS, `CA-04` sesga los resultados.

---

## Por qué importa

1. **Sesgo del ~11 % en conciliación mina-planta y costos unitarios:** todo indicador calculado con `ciclos.toneladas` (cumplimiento del plan mensual, costo `$/t`, productividad `t/h`) arrastra ese desvío y **ordena al revés el tonelaje por viaje de las palas**.
2. **Evaluación condicional de sobrecarga (política 10/10/20):** el 7,6 % de los viajes supera 250 t. **Si** se confirma con la ficha técnica de la flota que `234,954 t` (~235 t) es efectivamente la capacidad nominal del modelo de camión, la operación **cumpliría** la política estándar 10/10/20:
   - Media mensual: **234,57 t** (≤ 234,95 t).
   - Viajes sobre 110 % (> **258,5 t**): **1,01 %** (límite ≤ 10 %).
   - Viajes sobre 120 % (> **281,9 t**): **0,00 %**, máximo 270,6 t (límite 0 %).
   Si la capacidad nominal oficial fuera menor (p. ej., un camión nominal de 227 t / 250 st sin tolva liviana), sí existiría sobrecarga; por eso el simulador web deja la capacidad nominal como parámetro editable en vivo.
3. **Capacidad de acarreo retenida en `FR01` y mantenimiento de instrumentación:** corregir la visibilidad por turno en `FR01` ataca una demora real de +4,3 min por carguío, y reparar `CA-03`/`CA-04` recupera la trazabilidad de ubicación y combustible en dos de los seis camiones.

---

## Cómo lo verifiqué

1. **Comprobación algebraica contra columna independiente:** verifiqué en SQL y Python que los 8 697 valores terminan en `.xx4`, que `X = 10 × (234,954 − toneladas)` tiene siempre un decimal exacto y que iguala a `toneladas_reales` en 1 201 de 8 655 viajes válidos (13,9 %, correlación +0,76).
2. **Validación física independiente con combustible (`telemetria`):** integré el caudal instantáneo (`L/h`) por regla trapezoidal en cada tramo cargado (`sale_cargado → llega_descarga`) únicamente sobre intervalos `dt ≤ 60 s`, exigiendo cobertura > 80 % y **excluyendo ciclos con caudalímetro inoperativo (`l_carg ≤ 0,5 L`)**. En la ruta principal (`TAJO JUSTA → BOT-700-DES_RAM_S`, **n = 2 845 viajes limpios**), una regresión OLS con **efectos fijos por camión** (`litros ~ toneladas + km + minutos + camión`) muestra:
   - Con **`toneladas_reales` (sensor):** pendiente positiva y estadísticamente significativa (**`+0,0134 L/t`**, *t* = **3,01**, *p* = 0,0026). Por terciles de carga real la mediana sube de `1,104` a `1,164 L/km`.
   - Con **`toneladas` (despacho):** pendiente negativa (*t* = **−1,33**), coherente con el término `−0,10 × X`.
3. **Coherencia física por material y estabilidad transversal:** los sensores marcan menor peso en ripios lixiviados (`FR01`, mediana 208,1 t) y mayor peso en materiales densos (`Stock OXI 3`: 241,1 t; `Tajo Manto Magnetita`: 239,2 t). La brecha aparece en los 6 camiones (medianas reales entre 235,5 y 237,8 t), en ambos turnos y los 31 días (+8 % a +14 % diario).
4. **Límite de estos datos (calibración absoluta):** aunque el combustible confirma que el sensor responde a las variaciones reales de carga y la fórmula explica el sesgo del despacho, ninguna de las dos tablas permite certificar por sí sola un error sistemático fino (offset absoluto) de los sensores. Eso se cierra contrastando una semana de viajes a `CHANCADORA_OXI` y `CHANCADORA_SUL` contra la balanza de chancadora.

---

## Qué construí para actuar sobre ello

1. **Tablero y monitor operativo interactivo ([`docs/index.html`](docs/index.html), publicado en GitHub Pages):**
   - Permite a supervisión o despacho filtrar por **pala** y **turno (A/B)**, ajustar en vivo la **capacidad nominal del camión** y el **umbral de subcarga** por material, evaluar la regla **10/10/20**, identificar guardias críticas y **descargar la tabla en CSV**.
   - **Sin datos crudos:** solo embebe agregados precalculados (bines y resúmenes por guardia).
2. **Consultas SQL listas para producción ([`sql/conciliacion.sql`](sql/conciliacion.sql)):** ejecutadas directamente sobre `acarreo_gramos`:
   - Consulta 1: verificación en SQL de `.xx4`, coincidencias exactas `X = toneladas_reales`, viajes en `234,954 t` y viajes cargados con despacho `NULL`.
   - Consulta 2: conciliación diaria por pala (despacho vs `X` recuperada vs sensor).
   - Consulta 3: alerta operativa por guardia (subcarga, > 110 % nominal y mediana de carguío).
   - Consulta 4: salud diaria de instrumentación por camión (apagones GPS en `CA-03` y caudalímetro en cero en `CA-04`).
3. **Pipeline reproducible en Python (`analisis/`):**
   ```powershell
   pip install -r requirements.txt
   # Crear .env en la raíz con GUNJOP_HOST, GUNJOP_USER, GUNJOP_DB=acarreo_gramos y GUNJOP_PASS
   python analisis/descargar.py
   python analisis/perfil_ciclos.py
   python analisis/tonelaje.py
   python analisis/perfil_telemetria.py
   python analisis/verificar_combustible.py
   python analisis/cifras.py
   python analisis/reporte.py
   ```

---

## Preguntas para la operación

Los datos no bastan para cerrar el diagnóstico. Antes de cambiar el reporte oficial, esto es lo que le preguntaría a la mina:

1. **Sistema de despacho (ETL).** Ver la línea de configuración o el script donde se calcula `toneladas` y aparece 234,954. ¿Qué es exactamente la variable X que se multiplica por 0,10 y se resta? ¿Se quiso descontar un 10 % por humedad o por material pegado en la tolva (*carryback*) y, por error, se restó al factor fijo?
2. **Camión y referencia externa.** ¿Qué modelo exacto de camión y tolva usan, para conocer su capacidad nominal oficial en lugar de suponerla? ¿Qué tonelaje marcó la balanza de faja en `CHANCADORA_OXI` y `CHANCADORA_SUL` esos mismos días, para saber si los sensores de los camiones tienen un desfase sistemático?
3. **Frente `FR01` (ripios).** ¿Cuál es la densidad aparente del ripio que se carga ahí? ¿El camión ya sale lleno de volumen con ~208 t? ¿Qué pasa físicamente en esa cancha para que el carguío tarde 9,8 min contra 5,5 min en las demás palas: el tamaño del cargador frontal, una maniobra estrecha, material compactado?

## Qué haría con una semana más

- Cruzar una semana de descargas en chancadora contra el pesómetro de planta para calibrar cada uno de los 6 sensores antes de cambiar el reporte oficial.
- Montar una alerta automática diaria de salud de los sensores a bordo, que distinga un camión sin cobertura GPS de uno con el sensor congelado en cero mientras se mueve.
- Revisar la operación en `CHANCADORA_SUL`, donde más de la mitad de las descargas tarda más de 5 minutos.

---

## Qué revisé y descarté como hallazgo principal

- **Contador acumulado `combustible`:** tiene reinicios y saltos masivos (en `CA-23` la suma de diferencias es `−581 mil L`; en `CA-01` y `CA-24` salta a `11,3 millones`). Se usó únicamente `caudal` integrado sobre `dt ≤ 60 s`.
- **Ralentí como «% de filas con velocidad 0»:** el intervalo de muestreo varía entre camiones (`~2 s` en `CA-01`/`CA-13`/`CA-23` vs `~9–11 s` en `CA-03`/`CA-04`/`CA-24`). Ponderando correctamente por `dt`, el tiempo detenido es similar (~40–47 %) y el ralentí representa ~11 % del combustible del ciclo.
- **Modelado de pendientes con `cota`:** falta en ~64 % de la telemetría (100 % nula en `CA-13` y `CA-23`) y tiene valores imposibles (`−1 926 m` a `2 385 m`). Por eso el combustible se comparó dentro de una misma ruta fija.
- **Comparar carga por `operador` de camión:** hay 159 conductores para 6 camiones, y los pases de carguío dependen del operador de pala/cargador.
- **Continuidad temporal y colas en chancadoras:** los tiempos de `ciclos` no tienen negativos ni solapes. Sí existen colas de descarga en `CHANCADORA_SUL` (54,7 % de descargas > 5 min; mediana 5,5 min vs ~1,2 min en botaderos) y `CHANCADORA_OXI` (34,8 % > 5 min), que documenté como hallazgo secundario frente al problema estructural del tonelaje y `FR01`.

Transparencia sobre el uso de IA y auditoría cruzada: ver [`IA.md`](IA.md).
