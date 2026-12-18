# Uso de IA: flujo de trabajo y auditoría cruzada

Para resolver este reto utilicé un flujo de **desarrollo asistido y auditoría cruzada entre dos modelos de IA** (**Claude** de Anthropic y **Gemini** de Google), en lugar de quedarme a ciegas con la primera respuesta de un solo modelo. El código fue escrito principalmente por las herramientas bajo mi dirección, revisión cruzada y validación final sobre los datos y el servidor.

Abajo detallo con total transparencia qué aportó cada etapa, qué errores tuvieron ambos modelos y qué decidí, corregí o verifiqué yo.

---

## 1. Primera iteración con Claude (construcción inicial y errores que dejó)

**Qué generó Claude en la primera versión:**
- **Conexión y descarga segura (`conexion.py`, `descargar.py`):** detectó que el servidor solo exponía SSH con PostgreSQL en `localhost`, implementó la conexión por `paramiko` usando un `.pgpass` temporal con permisos `0600` (borrado al salir) y descargó `ciclos` y `telemetria` comprimidos. La contraseña la coloqué yo en `.env` (excluido en `.gitignore`).
- **Perfilado y hallazgo agregado:** identificó la brecha global de **+10,8 %** (+197,8 kt en el mes) entre `toneladas` (~211,5 t) y `toneladas_reales` (~236,4 t), notó la excepción inversa en `FR01` (−7,5 % y carguío de 9,8 min), propuso e implementó la verificación independiente integrando el `caudal` de combustible por ruta, y armó la primera versión de `sql/conciliacion.sql` y del reporte Plotly.
- **Autocorrecciones durante esa primera sesión:** formato mixto ISO8601 en fechas, descarte del odómetro acumulado `combustible` por reinicios, descarte del ralentí por conteo simple de muestras (muestreo irregular entre camiones) y descarte de comparar choferes (`operador`) en carguío.

**Errores importantes que quedaron sin detectar en esa primera versión de Claude:**
1. **No investigó la correlación `−0,67`:** describió `toneladas` como «un factor casi fijo (~211 t)» pese a imprimir que correlacionaba `−0,67` con el sensor (describió el síntoma, pero no buscó la fórmula que lo generaba).
2. **Caudalímetro muerto de `CA-04` incluido en la regresión:** filtró solo por cobertura de tiempo GPS (`cob_carg > 0,8`), metiendo **473 viajes con `0 litros`** en la ruta principal (986 en total) correspondientes a los 19 días en que el sensor `caudal` de `CA-04` estuvo muerto en `0,0 L/h` desde el 27 de agosto.
3. **Fuga de datos crudos en `docs/index.html`:** al usar `go.Histogram` con los vectores completos en Plotly, el HTML público guardó codificados en binario (`bdata`) los **8 655 valores individuales por viaje**, contradiciendo mi criterio de publicar únicamente resultados agregados.
4. **Detalles de código y alcance:** dejó caracteres UTF-8 corruptos (*mojibake*) en dos scripts, encadenamiento `&&` incompatible con Windows PowerShell en las instrucciones, y un reporte puramente estático donde cambiar umbrales requería editar Python.

---

## 2. Auditoría independiente con Gemini (qué destapó y qué excesos hubo que corregirle)

Al revisar la primera entrega y no estar conforme con puntos sueltos ni con posibles riesgos antes de postular, pedí una **auditoría completa del repositorio y de los datos locales con Gemini**, y luego **contrasté los argumentos de Gemini de vuelta con Claude**.

**Hallazgos reales que destapó la auditoría de Gemini:**
- **La fórmula exacta detrás de `toneladas`:** `toneladas = 234,954 − 0,10 × X`, donde el 100 % de los 8 697 valores termina en `4` en el tercer decimal, `X` siempre tiene resolución exacta de `0,1 t`, coincide al décimo con `toneladas_reales` en 1 201 viajes válidos (13,9 %) y correlaciona `+0,76`. Esto explicó por qué `FR01` (la pala que menos carga) sale **primera en tonelaje por viaje en el despacho** (`215,5 t` vs `211,6 t`), por qué 30 viajes con `X = 0` reciben `234,954 t` y que hay 34 viajes con carga real (`7,27 kt`) y despacho `NULL`.
- **Detección del caudalímetro muerto en `CA-04` y limpieza del modelo:** identificó la caída a `0,0 L/h` desde el 27 de agosto, filtró `l_carg > 0,5 L` e incorporó efectos fijos por camión en el OLS (`+0,0134 L/t`, *t* = 3,01), además de añadir la alerta de caudalímetro en cero a `sql/conciliacion.sql` y el mapa de calor diario de sensores.
- **Corrección de privacidad y construcción del monitor interactivo:** reemplazó los vectores crudos `bdata` por bines pre-agregados en Python (sin viajes individuales en el HTML) e integró en `docs/index.html` el simulador operativo por guardia/pala con descarga CSV.

**Excesos de la primera redacción de Gemini que corregimos al contrastar:**
1. **Separar hechos demostrados de hipótesis operativas:** Gemini presentó `234,954 t` como «la capacidad nominal demostrada del camión» (259 toneladas cortas son `234,961 t` exactas; `234,954` requiere usar `0,90716` como factor) y a `X` como «pesaje estático al cierre del carguío». Ambos son hipótesis muy plausibles, pero no están etiquetadas en la base; por lo tanto, el cumplimiento de la política **10/10/20** se corrigió para presentarlo como **condicional** a confirmar la capacidad nominal oficial del equipo.
2. **Eliminar argumentación circular («error 0,000 t»):** como `X` se despeja desde `toneladas`, decir que `234,954 − 0,10 × X` tiene error cero es circular. Se reemplazó por la evidencia real no circular: el tercer decimal fijo en `4`, la resolución exacta de `0,1 t` y el 13,9 % de coincidencias exactas contra la columna independiente `toneladas_reales`.
3. **Precisión en `FR01` y autoría en `IA.md`:** se ajustó la mediana de carguío de `FR01` calculada sobre todos sus ciclos (`9,8 min`), y se corrigió el borrador previo de `IA.md` donde Gemini me atribuía en primera persona haber derivado y programado manualmente cambios que en realidad provinieron de su propia auditoría.

---

## 3. Qué decidí, verifiqué y aporté yo

- **Seguridad y alcance.** Guardé las credenciales solo en `.env` (fuera de git). Antes de publicar, pregunté a GUNJOP si el repositorio debía ser público y me comprometí a no subir datos crudos; por eso, cuando la auditoría mostró que el HTML guardaba los 8 655 valores por viaje, aprobé corregirlo.
- **No me quedé con la primera versión.** Le pedí a Claude que revisara si el hallazgo respondía de verdad a la consigna; de esa revisión salió el matiz de densidad en `FR01`. Después encargué una auditoría independiente a Gemini y llevé sus resultados de vuelta a Claude para contrastarlos. Así salieron tanto los errores de la primera versión como las afirmaciones exageradas de la auditoría (capacidad nominal dada como hecho, argumento circular, 9,9 min).
- **Pensado para el usuario final.** GUNJOP pidió algo que entendieran ellos y el usuario final, así que pedí un resumen en lenguaje simple al inicio del README y del reporte.
- **Verificación propia en el servidor (17 dic).**
  - Corrí la consulta de coincidencias: de 8 655 viajes con despacho y sensor, en 1 201 el valor `X = 10 × (234,954 − toneladas)` es igual al sensor al décimo de tonelada.
  - Comprobé la fórmula a mano en un viaje al azar: CA24, pala EX04, `toneladas` = 211,834 → 234,954 − 211,834 = 23,12 → × 10 = **231,2 t**, igual a `toneladas_reales` = 231,2 t. En otros viajes X y el sensor difieren (por ejemplo, 249,9 contra 261,6 t), lo que es coherente con que sean dos lecturas distintas de la carga.
  - Corrí `sql/conciliacion.sql` completo y confirmé la alerta del caudalímetro de CA-04 en los 19 días del 27 de agosto al 14 de septiembre.
- **Preguntas y siguientes pasos.** Las preguntas para la operación y el plan de una semana que están en el README son míos: qué pediría ver del sistema de despacho, la balanza de chancadora como referencia externa y lo que habría que revisar en campo en `FR01` y `CHANCADORA_SUL`.

---

## 4. Cómo fue trabajar con dos IAs

Primero obtuve los datos con Claude y revisamos juntos lo que mostraban; esa fue la primera versión. Después, al leerla, había cosas que no me cuadraban: hice mis observaciones, las discutí con Gemini y cambiamos partes del análisis. Luego le pasé esos cambios a Claude: algunos los validamos y otros los descartamos. Al final cada uno dio su punto de vista (Claude, Gemini y yo) hasta que coincidimos en lo que quedó.

Me sorprendió lo bien que funcionó coordinar a los dos agentes y lo grande que es su capacidad para proponer soluciones, hacer auditorías y ayudar a redactar y corregir fallos en los reportes finales. También me quedó claro que cada uno, por separado, se equivocó en cosas que el otro sí vio (secciones 1 y 2), así que contrastarlos y verificar yo mismo contra los datos fue necesario.
