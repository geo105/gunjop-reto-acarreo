# Uso de IA

Trabajé con **Claude (Anthropic)** como asistente, conectado a mi PC. La IA escribió y ejecutó la mayor parte del código bajo mi supervisión. Abajo detallo qué aportó, qué errores tuvo y qué revisé o decidí yo.

## Qué me dio la IA

- **Conexión.** Detectó que el servidor solo tiene SSH abierto y PostgreSQL en `localhost`. Escribió `conexion.py`, que entra por SSH (paramiko) y le pasa la contraseña a `psql` mediante un `.pgpass` temporal con permisos 600, que se borra al terminar. La contraseña la puse yo en `.env`; la IA no la escribió ni la vio.
- **Descarga y perfil** de las dos tablas: nulos, duplicados, categorías y tiempos de ciclo.
- **La hipótesis principal.** Al perfilar `toneladas` contra `toneladas_reales`, notó que el despacho es casi constante (~211,5 t) y que el sensor está un 10,8 % arriba. También notó la excepción de FR01.
- **La verificación con combustible.** Integró el caudal en el tramo cargado de cada viaje y corrió una regresión por ruta. La idea de usar el combustible como fuente independiente salió de la IA.
- **El reporte HTML** (`reporte.py`), las consultas SQL y los borradores de este README e IA.md.

## Errores de la IA que se corrigieron

- **Fechas.** Las leyó como texto: `parse_dates` no reconoció formatos mezclados con y sin milisegundos. Se corrigió con `format="ISO8601"`.
- **Cobertura de telemetría.** Dividió nanosegundos entre `timedelta64`, lo que hizo fallar el cálculo. Se corrigió.
- **Contador de combustible.** Al principio intentó usar el contador acumulado `combustible` para el consumo. Al revisarlo aparecieron reinicios y saltos, así que se cambió por el caudal integrado.
- **Ralentí.** Calculó el ralentí como porcentaje de muestras. Como el muestreo es irregular entre camiones, ese indicador no es válido y se descartó.
- **Operadores.** Propuso comparar operadores en FR01, pero la columna `operador` corresponde al conductor del camión, no al operador de la pala, así que no se usó.

## Qué revisé y decidí yo

<!-- George: completa esta sección con lo que tú revisaste, cuestionaste o cambiaste. Algunas ideas de qué verificar antes de enviar:
     - abrir docs/index.html y revisar que cada cifra coincida con el README;
     - correr tú mismo una consulta de sql/conciliacion.sql en el servidor;
     - decidir si te quedas con el umbral de 250 t o lo cambias;
     - pensar qué preguntarías a la mina sobre la capacidad nominal del camión. -->

- Mantener las credenciales y los datos crudos fuera del repositorio (`.env` y `data/` en `.gitignore`).
- …
