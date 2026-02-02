from pathlib import Path

# Directorio base del proyecto (Finanzas_personales)
BASE_DIR = Path(__file__).resolve().parent.parent

# Carpeta donde guardaremos la base de datos y otros ficheros
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Ruta completa al archivo SQLite
DB_PATH = DATA_DIR / "movimientos.db"

# Nombre de la tabla principal de movimientos
TABLE_MOVIMIENTOS = "movimientos"

# Nombre de la tabla de posiciones (cartera de valores/criptos)
TABLE_POSICIONES = "posiciones"
