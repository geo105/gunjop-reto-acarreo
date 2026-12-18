# El despacho no está midiendo las toneladas que mueven los camiones

Reto técnico GUNJOP · Datos: 1 mes (15 ago – 14 sep 2026) de 6 camiones de acarreo, tablas `ciclos` (8 747 viajes) y `telemetria` (2,26 M registros).

**Reporte visual:** https://geo105.github.io/gunjop-reto-acarreo/ (fuente: [`docs/index.html`](docs/index.html)).

## En pocas palabras

- El despacho anota casi la misma carga en todos los viajes (unas 211 t). **No la mide.**
- El sensor de carga de cada camión dice que un viaje típico lleva unas **236 t**.
- En un mes son **unas 198 mil toneladas (+10,8 %)** que no aparecen en el reporte de producción, o bien seis sensores descalibrados en la misma dirección. Con estos datos no se puede saber cuál de los dos números es el correcto. Se resuelve comparando una semana contra la balanza de chancadora.
- El combustible, que es una fuente independiente, sube cuando el sensor marca más carga y no cuando el despacho marca más. Eso indica que el sensor sí refleja la carga.
- En el frente de ripios (pala FR01) pasa lo contrario: los camiones salen con menos carga y el carguío tarda casi el doble.

## Qué encontré

El valor de `toneladas` que registra el despacho **no es una medición: es un factor casi fijo**. El 90 % de los viajes tiene entre 209,7 y 214,6 t (desviación estándar 2,2 t). En cambio, los sensores de carga de los camiones (`toneladas_reales`) marcan una mediana de **236,4 t**.

| | kt en el mes |
|---|---|
| Lo que reporta el despacho | **1 833,1** |
| Lo que miden los sensores de carga | **2 030,9** |
| Diferencia | **+197,8 kt (+10,8 %)** |

- En el **95,5 %** de los viajes el sensor marca más que el despacho.
- La brecha es pareja en todo: los 6 camiones (medianas de 235,5 a 237,8 t), los dos turnos y todos los días (la diferencia diaria va de +8 % a +14 %). No es un sensor malo ni un evento puntual.
- **Hay una excepción, y va al revés: la pala FR01 (botadero de ripios).** Ahí el despacho acredita más de lo que se carga (**−7,5 %**). La mediana real es 208 t, el **40 %** de sus 510 viajes sale con menos de 200 t y el carguío tarda 9,8 min, contra unos 5,5 min en las demás palas. Una parte puede ser normal, porque el ripio es más liviano y el camión se llena de volumen antes de llegar al peso. Pero el carguío casi dos veces más largo apunta también a un problema en el frente. Si esos camiones llegaran a la carga típica del resto de la flota, serían unos **82 viajes menos al mes (≈ 28 horas-camión)**. Es un techo: hay que ajustarlo con la densidad real del ripio.

## Por qué importa

- **Hay dos números de producción y no coinciden.** Todo lo que se calcule con el tonelaje del despacho (productividad por pala o por camión, avance del plan, costo por tonelada, conciliación con planta) arrastra un sesgo de ~11 %. Además, el sesgo no es igual en todas las palas, así que también distorsiona la comparación entre ellas.
- **Si el sensor tiene razón**, la mina mueve ~200 kt más al mes de lo que reporta, y **el 7,6 % de los viajes pasa de 250 t**: puede haber sobrecarga, con su costo en llantas, estructura y seguridad. Para saberlo falta la capacidad nominal del modelo de camión, que no está en los datos.
- **Si el despacho tiene razón**, los sensores de los 6 camiones están descalibrados en la misma dirección, y nadie lo sabe.
- En cualquiera de los dos casos, **en FR01 probablemente se pierde capacidad de acarreo**: los camiones salen con menos carga y esperan más en el carguío. Cuánto se pierde depende de la densidad del ripio, que no está en los datos.

## Cómo lo verifiqué

1. **El despacho no responde a la carga.** Su valor casi no varía y su correlación con el sensor es negativa (−0,67). Cuando el sensor marca 0 o no tiene dato, el despacho igual registra un valor, a veces un fijo de 234,954 t.
2. **El sensor sí responde a la carga, y lo compruebo con una fuente independiente: el combustible de la telemetría.** Para cada viaje integré el caudal de combustible en el tramo cargado (`sale_cargado → llega_descarga`) y lo dividí por la distancia GPS del mismo tramo. En la ruta principal (Tajo Justa → BOT-700-DES_RAM_S, 3 272 viajes con telemetría completa):
   - El consumo sube con la carga del sensor (regresión litros ~ toneladas + km + minutos: coeficiente +0,019 L/t, t = 4,1). Por terciles de carga sale 1,00 → 1,09 → 1,11 L/km.
   - Con la carga del despacho, el mismo modelo da un coeficiente negativo (t = −2,3). Es decir, el despacho no explica el consumo.
3. **Coherencia física.** La carga del sensor cambia con el material como se espera. En ripios (FR01) es menor y en los stocks de óxidos y magnetita es mayor, mientras que el despacho le pone a todos casi lo mismo.
4. **Consistencia.** Revisé la brecha por camión, turno, día, semana y pala, y en todos los cortes se mantiene.

Lo que estos datos **no** pueden decir es cuál de los dos números es el correcto en valor absoluto. Eso se confirma con la balanza de chancadora (ver «Qué hacer»).

## Qué hacer

1. **Conciliar antes de corregir.** Comparar una semana de toneladas del sensor contra la balanza de chancadora (destinos `CHANCADORA_OXI` y `CHANCADORA_SUL`). Si coinciden, reemplazar el factor fijo del despacho por la carga medida, o al menos usar un factor por pala y material. Si no coinciden, recalibrar los sensores.
2. **FR01.** Fijar una meta de carga para el frente de ripios y seguirla por turno. La consulta 2 de [`sql/conciliacion.sql`](sql/conciliacion.sql) da, por día, turno y pala, los viajes con menos de 200 t.
3. **Sobrecarga.** Con la capacidad nominal real del camión, aplicar la política del fabricante (por ejemplo, 10/10/20). El umbral está como parámetro en el reporte.
4. **Datos.** Corregir los problemas de la tabla de abajo.

## Qué construí

- [`sql/conciliacion.sql`](sql/conciliacion.sql): consultas que se corren tal cual en `acarreo_gramos`.
  1. Conciliación diaria por pala.
  2. Alerta de carga baja por turno.
  3. Viajes sin carga medida.
  4. Horas con telemetría por camión.
- [`analisis/reporte.py`](analisis/reporte.py): regenera `docs/index.html` con los datos que haya. Los umbrales se configuran arriba del archivo.
- Scripts de análisis reproducibles, que se corren en este orden:
  1. `descargar.py`
  2. `perfil_ciclos.py`
  3. `tonelaje.py`
  4. `perfil_telemetria.py`
  5. `verificar_combustible.py`
  6. `cifras.py`
  7. `reporte.py`

Para correrlo:
```
pip install -r requirements.txt
# crear .env con GUNJOP_HOST, GUNJOP_USER, GUNJOP_DB y GUNJOP_PASS (no se sube al repositorio)
cd analisis
py descargar.py && py perfil_ciclos.py && py perfil_telemetria.py && py verificar_combustible.py && py reporte.py
```
Los datos crudos (`data/`) y las credenciales (`.env`) no están en el repositorio.

## Qué descarté

- **Consumo con el contador acumulado `combustible`.** Tiene reinicios y saltos (por ejemplo, en CA-23 la suma de diferencias es negativa: −581 mil), así que lo reemplacé por el caudal integrado.
- **Ralentí como «% de muestras con velocidad 0».** El muestreo es irregular (cada 2 s en algunos camiones y cada 30 s en otros), así que ese porcentaje no equivale a tiempo. No lo usé como hallazgo.
- **Pendientes con `cota`.** Falta en ~64 % de los registros y tiene valores imposibles (−1926 m, 2385 m).
- **Comparar operadores de camión.** Son 159 nombres para 6 camiones, y la carga la decide la pala, no el conductor. No es un buen indicador del operador.
- **Errores de tiempo en los ciclos.** Los revisé (negativos, solapes, huecos) y la tabla está limpia: el fin de un ciclo coincide con la llegada del siguiente, y solo hay 86 huecos de más de 1 h, que corresponden a paradas.

## Problemas de datos encontrados

| Problema | Efecto |
|---|---|
| CA-03 tiene telemetría solo ~38 % del mes (284 de 744 h), aunque es de los camiones que más viajes hacen | Queda fuera de cualquier análisis con telemetría |
| Contador de combustible con reinicios | No sirve para medir consumo |
| `CA03` en `ciclos` vs `CA-03` en `telemetria` | Los cruces fallan si no se normaliza |
| Frentes con varios nombres (`MJ-764_C1` / `MJ-764-C1`) | Los totales por frente quedan partidos |
| Despacho con 234,954 t fijo cuando el sensor no tiene dato | Viajes sin carga medida entran con tonelaje inventado |
| `cota` faltante o imposible | No se puede calcular pendiente |

Uso de IA: ver [IA.md](IA.md).
