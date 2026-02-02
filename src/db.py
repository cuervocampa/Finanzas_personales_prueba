import sqlite3
from contextlib import contextmanager

from .config import DB_PATH, TABLE_MOVIMIENTOS, TABLE_POSICIONES


@contextmanager
def get_connection():
    """
    Context manager para obtener una conexión SQLite con commit/rollback automáticos.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # para poder acceder a columnas por nombre
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """
    Crea las tablas principales si no existen.
    """
    ddl_movimientos = f"""
    CREATE TABLE IF NOT EXISTS {TABLE_MOVIMIENTOS} (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha TEXT NOT NULL,
        cuenta TEXT NOT NULL,
        entidad TEXT NOT NULL,
        descripcion TEXT NOT NULL,
        importe REAL NOT NULL,
        saldo REAL,
        ticker TEXT,
        movimiento TEXT,
        categoria TEXT,
        anio INTEGER,
        mes INTEGER,
        dia_semana INTEGER,
        tipo_operacion TEXT,
        hash_unico TEXT
    );
    """

    ddl_posiciones = f"""
    CREATE TABLE IF NOT EXISTS {TABLE_POSICIONES} (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticker TEXT NOT NULL,
        tipo TEXT NOT NULL,
        mercado TEXT,
        broker_exchange TEXT,
        nombre TEXT,
        moneda TEXT,
        operacion INTEGER,
        cantidad REAL NOT NULL,
        fecha_compra TEXT NOT NULL,
        valor_compra REAL NOT NULL,
        fecha_venta TEXT,
        valor_venta REAL,
        hash_unico TEXT UNIQUE
    );
    """

    with get_connection() as conn:
        conn.executescript(ddl_movimientos)
        conn.executescript(ddl_posiciones)


if __name__ == "__main__":
    # Permite inicializar la base de datos ejecutando:
    #   python -m src.db
    init_db()
    print(f"Base de datos inicializada en: {DB_PATH}")
