"""Descarga las tablas ciclos y telemetria a data/ (CSV comprimido, ignorado por git)."""
import sys
import time
from pathlib import Path

from conexion import cliente_ssh, correr, DB, USER, PASS, RAIZ

TABLAS = {
    "ciclos": "SELECT * FROM ciclos ORDER BY llega_carguio",
    "telemetria": "SELECT * FROM telemetria ORDER BY camion, fecha_hora",
}


def main(nombres):
    salida = RAIZ / "data"
    salida.mkdir(exist_ok=True)
    c = cliente_ssh()
    try:
        correr(c, "umask 077; cat > ~/.pgpass_reto",
               stdin_text=f"localhost:*:{DB}:{USER}:{PASS}\n")
        for n in nombres:
            t0 = time.time()
            q = TABLAS[n]
            cmd = (f"PGPASSFILE=~/.pgpass_reto psql -h localhost -U {USER} -d {DB} "
                   f"-c \"\\copy ({q}) TO STDOUT WITH CSV HEADER\" | gzip -6")
            stdin, stdout, stderr = c.exec_command(cmd, timeout=1800)
            destino = salida / f"{n}.csv.gz"
            with open(destino, "wb") as f:
                while True:
                    chunk = stdout.channel.recv(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            err = stderr.read().decode("utf-8", "replace").strip()
            print(n, destino.stat().st_size, "bytes", f"{time.time()-t0:.0f}s", err[:300])
    finally:
        try:
            correr(c, "rm -f ~/.pgpass_reto")
        finally:
            c.close()


if __name__ == "__main__":
    main(sys.argv[1:] or list(TABLAS))
