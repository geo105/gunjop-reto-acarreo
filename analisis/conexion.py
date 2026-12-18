"""Conexión al servidor del reto (SSH) leyendo las credenciales de .env.

La contraseña solo vive en .env (ignorado por git) y nunca se imprime.
Uso:
    py analisis/conexion.py diag            -> qué motor de BD hay en el servidor
    py analisis/conexion.py sql "SELECT 1"              -> corre una consulta y muestra el resultado
    py analisis/conexion.py file sql/conciliacion.sql   -> ejecuta un archivo .sql completo
"""
import os
import sys
from pathlib import Path

import paramiko
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")

HOST = os.environ["GUNJOP_HOST"]
USER = os.environ["GUNJOP_USER"]
DB = os.environ.get("GUNJOP_DB", "acarreo_gramos")
PASS = os.environ.get("GUNJOP_PASS", "")


def cliente_ssh() -> paramiko.SSHClient:
    if not PASS:
        sys.exit("Falta GUNJOP_PASS en .env (complétalo tú; no se imprime nunca).")
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PASS, timeout=15,
              allow_agent=False, look_for_keys=False)
    return c


def correr(c: paramiko.SSHClient, cmd: str, stdin_text: str | None = None) -> str:
    stdin, stdout, stderr = c.exec_command(cmd, timeout=120)
    if stdin_text is not None:
        stdin.write(stdin_text)
        stdin.channel.shutdown_write()
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    if PASS:
        out, err = out.replace(PASS, "***"), err.replace(PASS, "***")
    return out + (("\n[stderr]\n" + err) if err.strip() else "")


def diag() -> None:
    c = cliente_ssh()
    try:
        print(correr(c, "whoami; hostname; uname -a; echo; "
                        "which psql mysql sqlite3 duckdb 2>/dev/null; echo; "
                        "(ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null) | head -20; echo; "
                        "ls -la ~ | head -40"))
    finally:
        c.close()


def sql(query: str) -> None:
    """Corre una consulta con psql en el servidor. La contraseña va por stdin a un
    archivo .pgpass temporal con permisos 600, nunca en la línea de comandos."""
    c = cliente_ssh()
    try:
        pgpass = f"localhost:*:{DB}:{USER}:{PASS}\n*:*:{DB}:{USER}:{PASS}\n"
        correr(c, "umask 077; cat > ~/.pgpass_reto", stdin_text=pgpass)
        cmd = (f"PGPASSFILE=~/.pgpass_reto psql -h localhost -U {USER} -d {DB} "
               f"-v ON_ERROR_STOP=1 -P pager=off -F $'\\t' -A")
        q = query.strip()
        if not q.endswith(";"):
            q += ";"
        print(correr(c, cmd, stdin_text=q + "\n"))
    finally:
        try:
            correr(c, "rm -f ~/.pgpass_reto")
        finally:
            c.close()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] == "diag":
        diag()
    elif sys.argv[1] == "sql":
        sql(sys.argv[2])
    elif sys.argv[1] == "file":
        sql(Path(sys.argv[2]).read_text(encoding="utf-8"))
