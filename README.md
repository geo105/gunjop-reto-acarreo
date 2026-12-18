# Una fórmula rota en el despacho borra 198 kt al mes e invierte el ranking de las palas

Reto técnico GUNJOP · Datos reales de 1 mes (15 ago – 14 sep 2026) de 6 camiones de acarreo en mina a tajo abierto: tablas `ciclos` (8 747 viajes) y `telemetria` (2,26 M registros).

**Reporte visual y herramienta operativa interactiva:** https://geo105.github.io/gunjop-reto-acarreo/ (fuente: [`docs/index.html`](docs/index.html)).

---

## En pocas palabras

- **El despacho no reporta la carga medida; aplica una fórmula rota:** el 100 % de los registros con dato en `ciclos.toneladas` proviene exactamente de **`toneladas = 234,954 − 0,10 × X`**, donde `234,954 t` (~259 toneladas cortas) es el factor nominal fijo del camión y `X` es la lectura inicial de carga al salir de la pala. Al **restarle** el 10 % de `X` al nominal fijo, el sistema comprime todos los viajes a ~211,5 t e **invierte la realidad**: mientras más carga un camión, menos tonelaje le acredita el despacho.
- **La brecha acumulada es de +197,8 mil toneladas (+10,8 %) en 31 días:** en los 8 655 viajes conciliables, el despacho reporta **1 833,1 kt** frente a **2 030,9 kt** medidas por los sensores a bordo (`toneladas_reales`, media **234,6 t** y mediana **236,4 t**, alineadas al nominal de 235 t y cumpliendo al 100 % la política 10/10/20).
- **El bug oculta el principal cuello de botella en campo (pala `FR01`, ripios):** en `FR01` la carga mediana real cae a **208,1 t** (39,8 % de viajes < 200 t) y el carguío tarda **9,9 min** (casi el doble que los **5,5 min** del resto de palas). Sin embargo, por el signo negativo de la fórmula, **en el despacho `FR01` aparece como la pala con mayor tonelaje por viaje de toda la mina (215,5 t vs 211,6 t)**.
- **El combustible valida físicamente al sensor:** integrando el caudalímetro en la ruta principal (excluyendo camiones con sensor de flujo caído y controlando por camión), el consumo sube significativamente con la carga del sensor (`+0,0134 L/t`, *t* = 3,01) y no con la del despacho.
- **Dos camiones operan con fallas silenciosas de instrumentación:** **`CA-03`** no tiene GPS/telemetría el **62 % del mes** (pese a hacer 1 567 viajes) y **`CA-04`** tiene el caudalímetro congelado en **`0,0 L/h` durante 19 días seguidos** (desde el 27 de agosto) aunque su GPS reporta con normalidad.

---

## Qué encontré

### 1. Ingeniería inversa de la columna `toneladas` del despacho
A primera vista, `toneladas` parece un factor casi constante (~211,5 t, desviación estándar 2,3 t), pero presenta una correlación de **−0,67** contra `toneladas_reales`. Un factor fijo no puede correlacionar negativamente con el sensor. Al inspeccionar la precisión decimal (los **8 697 registros no nulos** terminan sin excepción en `.xx4`), despejé la expresión exacta que genera la columna en toda la tabla (`error máximo = 0,000 t`):

$$\text{toneladas} = 234,954 - 0,10 \times X$$

- **`234,954 t` es la capacidad nominal configurada del camión** (`259 short tons × 0,90716 = 234,954 t`, camión clase 235 t), prácticamente idéntica a la **media real medida por los sensores en el mes (`234,57 t`, 99,84 % del nominal)**.
- **`X = 10 × (234,954 − toneladas)` es una lectura real de pesaje con resolución de `0,1 t`** (mediana `234,5 t`): coincide exactamente al décimo de tonelada con `toneladas_reales` en **1 207 viajes (13,9 %)** y tiene correlación **+0,76** con ella. Corresponde al pesaje estático inicial al cierre del carguío, mientras `toneladas_reales` registra el re-pesaje dinámico en marcha.
- **Tres consecuencias directas del bug en producción:**

| Corte | Despacho (`toneladas`) | Sensor (`toneladas_reales`) | Diferencia / Efecto |
|---|---:|---:|---|
| **Viajes conciliables (8 655)** | **1 833,1 kt** | **2 030,9 kt** | **+197,8 kt (+10,8 %)** no reflejadas en despacho (sensor > despacho en 95,5 % de viajes) |
| **Fallas de lectura inicial (`X = 0,0 t`, 30 viajes)** | **234,954 t fijos** | 0 t o re-pesaje | Asigna el **máximo tonelaje de toda la tabla** cuando falla el primer pesaje |
| **Viajes cargados con despacho `NULL` (34 viajes)** | `NULL` (0,0 kt) | **7,27 kt** | Viajes reales (concentrados hacia `CHANCADORA_OXI` y `CHANCADORA_SUL`) omitidos del despacho |

### 2. El problema operativo que la fórmula esconde: pala `FR01` (botadero de ripios)
Mientras las otras 8 palas mantienen medianas reales entre **233,8 y 239,0 t** (brecha de **+12,0 %** sobre el despacho), en **`FR01` (`BOTADERO_RIPIOS`, 510 viajes)** ocurre lo inverso:
- La mediana real es **208,1 t** (**−7,5 %** respecto a lo que acredita el despacho) y el **39,8 %** de los viajes sale con menos de **200 t**.
- El tiempo mediano de carguío es **9,9 min**, frente a **5,5 min** en el resto de equipos de carguío (casi el doble).
- **Por qué la operación no lo ve en sus reportes:** debido a `234,954 − 0,10 × X`, una carga baja de ~195 t produce `215,5 t` en el despacho, haciendo que `FR01` figure artificialmente con mayor tonelaje promedio por viaje que palas como `PH02` (`211,2 t` en despacho con `238,4 t` reales).
- **Matiz técnico (densidad vs operación):** el ripio lixiviado es más liviano que el mineral primario o desmonte fresco, por lo que parte del menor peso responde a llenado por límite de volumen de tolva. Si `FR01` pudiera cargar a la mediana del resto de la flota (`237,0 t`), equivaldría a un techo teórico de **~82 viajes menos al mes (≈ 28 horas-camión)**; esa cifra debe ajustarse por la densidad aparente real del ripio, pero los **9,9 min de carguío** confirman una pérdida operativa real en el frente.

### 3. Fallas silenciosas en sensores de telemetría (`CA-03` y `CA-04`)
- **`CA-03` (apagón de GPS/telemetría):** registra solo **284,1 h con señal de las 744 h del mes (~38 %)**, a pesar de ser el segundo camión con más ciclos completados (1 567 viajes).
- **`CA-04` (caudalímetro muerto con GPS activo):** tiene la mayor cobertura GPS de la flota (**717,8 h**, 1 641 viajes), pero desde el **27 de agosto** su sensor `caudal` cayó a **`0,0 L/h` durante 19 días consecutivos** (solo 218,9 h con flujo válido en el mes; 986 tramos cargados con 0 litros). Si se analiza combustible filtrando solo por cobertura GPS, `CA-04` contamina toda la flota.

---

## Por qué importa

1. **Sesgo del ~11 % en conciliación mina-planta y costos unitarios:** cualquier KPI calculado sobre `ciclos.toneladas` (cumplimiento del plan mensual, costo `$/t`, productividad `t/h`, factor de carga por flota) está distorsionado, y además **ordena al revés la productividad por pala**.
2. **Descarte de falsa alarma de sobrecarga (cumplimiento 10/10/20):** al recuperar el nominal real de **`234,954 t`**, evalué la flota bajo la política estándar de fabricantes **10/10/20**:
   - Media mensual: **234,57 t** (≤ 234,95 t nominal: **cumple**).
   - Viajes sobre 110 % nominal (> **258,5 t**): **1,01 %** — 88 de 8 689 viajes (límite ≤ 10 %: **cumple con holgura**).
   - Viajes sobre 120 % nominal (> **281,9 t**): **0,00 %** — máximo observado 270,6 t (límite 0 %: **cumple**).
   La flota **no** sufre sobrecarga estructural; el desvío está en el software de despacho, no en una descalibración masiva de los 6 camiones.
3. **Capacidad de acarreo retenida en `FR01` y puntos ciegos de mantenimiento:** corregir la visibilidad por turno en `FR01` ataca una demora real de +4,4 min por carguío, y reparar `CA-03`/`CA-04` recupera la trazabilidad energética del 33 % de la flota.

---

## Cómo lo verifiqué

1. **Verificación algebraica exacta:** comprobé en los 8 697 ciclos con `toneladas` no nulo que `max |toneladas − (234,954 − 0,10·X)| = 0,000 t` con `X` redondeado a `0,1 t`.
2. **Validación física independiente con combustible (`telemetria`):** integré el caudal instantáneo (`L/h`) por regla trapezoidal en cada tramo cargado (`sale_cargado → llega_descarga`) únicamente sobre intervalos `dt ≤ 60 s`, exigiendo cobertura > 80 % y **excluyendo ciclos con caudalímetro inoperativo (`l_carg ≤ 0,5 L`)**. En la ruta principal (`TAJO JUSTA → BOT-700-DES_RAM_S`, **n = 2 845 viajes limpios**), un modelo OLS con **efectos fijos por camión** (`litros ~ toneladas + km + minutos + camión`) confirma:
   - Con **`toneladas_reales` (sensor):** pendiente positiva y estadísticamente significativa (**`+0,0134 L/t`**, *t* = **3,01**, *p* = 0,0026). Por terciles de carga real la mediana sube de `1,104` a `1,164 L/km`.
   - Con **`toneladas` (despacho):** pendiente negativa (*t* = **−1,33**), coherente con la inversión `−0,10 × X`.
3. **Coherencia por material y estabilidad transversal:** los sensores reflejan menor peso en ripios lixiviados (`FR01`, mediana 208,1 t) y mayor peso en materiales densos (`Stock OXI 3`: 241,1 t; `Tajo Manto Magnetita`: 239,2 t). La brecha se sostiene en los 6 camiones (medianas reales entre 235,5 y 237,8 t), en ambos turnos (A y B) y durante los 31 días (+8 % a +14 % diario).

> **Nota sobre calibración absoluta fina:** la coincidencia entre la media de sensores (`234,57 t`), el nominal (`234,954 t`) y la respuesta en combustible demuestra que el sensor mide carga real y el despacho tiene un bug de fórmula. Para certificar la exactitud absoluta al ±1 %, el paso operativo estándar es contrastar una semana de viajes hacia `CHANCADORA_OXI` y `CHANCADORA_SUL` contra balanza de faja.

---

## Qué construí para actuar sobre ello

1. **Tablero y simulador operativo interactivo ([`docs/index.html`](docs/index.html), publicado en GitHub Pages):**
   - Pensado tanto para revisión gerencial como para el jefe de guardia / ingeniero de despacho.
   - Permite filtrar por **pala** y **turno (A/B)**, ajustar en vivo la **capacidad nominal** y el **umbral de subcarga** según tipo de material, verificar cumplimiento **10/10/20**, listar las guardias críticas con acción sugerida y **exportar la conciliación a CSV** en un clic.
   - **Privacidad garantizada:** solo embebe agregados precalculados (ningún registro individual crudo).
2. **Consultas SQL listas para producción ([`sql/conciliacion.sql`](sql/conciliacion.sql)):** probadas directamente sobre PostgreSQL (`acarreo_gramos`):
   - Consulta 1: auditoría matemática en vivo de `234,954 − 0,10 × X`, falsos `234,954 t` y viajes cargados con despacho `NULL`.
   - Consulta 2: vista de conciliación diaria por pala (despacho vs lectura inicial `X` recuperada vs sensor en marcha).
   - Consulta 3: alerta operativa por guardia (subcarga, excesos > 110 % nominal y mediana de minutos de carguío).
   - Consulta 4: monitor diario de salud de instrumentación por camión (detecta tanto apagones GPS en `CA-03` como caudalímetro congelado en cero en `CA-04`).
3. **Pipeline reproducible en Python (`analisis/`):**
   - `conexion.py` y `descargar.py`: túnel SSH con `.pgpass` temporal (`0600`) y credenciales aisladas en `.env`.
   - `perfil_ciclos.py`, `tonelaje.py`, `perfil_telemetria.py`, `verificar_combustible.py`, `cifras.py` y `reporte.py`.

Para reproducir todo localmente:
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

## Qué revisé y descarté como hallazgo principal

- **Sobrecarga estructural de la flota:** descartada al recuperar el nominal `234,954 t` y comprobar que solo 1,01 % de viajes supera el 110 % (258,5 t) y 0 % supera el 120 %.
- **Contador acumulado `combustible`:** descartado para medir consumo porque presenta reinicios y saltos masivos (en `CA-23` la suma de diferencias es `−581 mil L`; en `CA-01` y `CA-24` salta a `11,3 millones`). Se usó únicamente `caudal` integrado sobre `dt ≤ 60 s`.
- **Ralentí calculado como «% de filas con velocidad 0»:** inválido porque la frecuencia de muestreo varía entre camiones (mediana de `2 s` en `CA-01`/`CA-13`/`CA-23` vs `9–11 s` en `CA-03`/`CA-04`/`CA-24`). Ponderando correctamente por `dt`, el tiempo detenido es parejo entre camiones (~40–47 %) y el ralentí representa ~11,0 % del combustible del ciclo completo.
- **Modelado de pendientes con `cota`:** descartado porque falta en ~64 % de la telemetría (100 % nula en `CA-13` y `CA-23`) y contiene valores físicamente imposibles (`−1 926 m` a `2 385 m`). Por eso la regresión energética se controló dentro de una misma ruta origen-destino.
- **Ranking de carga por `operador` de camión:** descartado (159 conductores rotando en 6 camiones, y el tonelaje cargado lo define el operador de pala/cargador, no el chofer del camión).
- **Continuidad temporal y colas en chancadoras:** la secuencia de tiempos de `ciclos` está limpia (0 negativos, 0 solapes). Se observaron esperas de descarga en `CHANCADORA_SUL` (mediana 5,5 min; 54,7 % > 5 min) y `CHANCADORA_OXI` (mediana 3,5 min; 34,8 % > 5 min) frente a ~1,2 min en botaderos, pero se priorizó la distorsión de 198 kt/mes + `FR01` por tener impacto transversal sobre toda la operación.

Detalle sobre el flujo de trabajo con IA y las correcciones aplicadas: ver [`IA.md`](IA.md).
