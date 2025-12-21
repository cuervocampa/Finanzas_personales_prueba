import hashlib
import unicodedata
from pathlib import Path
from typing import Union, IO

import pandas as pd

from .config import BASE_DIR, TABLE_MOVIMIENTOS
from .db import get_connection, init_db

# Ruta por defecto al Excel de ejemplo en la raíz del proyecto
EXCEL_PATH = BASE_DIR / "Movimientos_limpios.xlsx"


def _normalizar_texto(texto: str) -> str:
    """
    Normaliza la descripción para usarla en el hash:
    - Convierte a str
    - Quita acentos
    - Pasa a mayúsculas
    - Elimina espacios redundantes
    """
    if texto is None:
        return ""

    s = str(texto).strip()

    # Quitar acentos
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")

    # Mayúsculas
    s = s.upper()

    # Simplificar espacios
    s = " ".join(s.split())

    return s


def _calcular_hash_unico(
    fecha: str,
    cuenta: str,
    entidad: str,
    importe: float,
    saldo: float,
    descripcion: str,
) -> str:
    """
    Calcula un hash único para un movimiento, usando:
    - fecha
    - cuenta
    - entidad
    - importe
    - saldo
    - descripción normalizada

    De esta forma, dos movimientos idénticos en todo menos en el saldo
    (por ejemplo, dos cargos seguidos en el mismo comercio por el mismo importe)
    se consideran movimientos distintos.
    """
    base = (
        f"{fecha}|{cuenta}|{entidad}|"
        f"{importe:.2f}|{saldo:.2f}|{_normalizar_texto(descripcion)}"
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()



def cargar_excel_movimientos_limpios(
        origen: Union[Path, str, IO[bytes]] = EXCEL_PATH,
) -> pd.DataFrame:
    """
    Lee el Excel (desde ruta Path/str o desde un fichero en memoria, por ejemplo
    un UploadedFile de Streamlit) y lo convierte en un DataFrame con nombres
    de columnas estándar.
    """
    # Detectar si es ruta o fichero "file-like"
    if isinstance(origen, (str, Path)):
        path = Path(origen)
        if not path.exists():
            raise FileNotFoundError(f"No se encontró el archivo Excel en: {path}")
        df = pd.read_excel(path)
    else:
        # origen es un objeto tipo archivo (UploadedFile, BytesIO, etc.)
        df = pd.read_excel(origen)

    # Renombrar columnas al modelo estándar
    rename_map = {
        "Fecha": "fecha",
        "Cuenta": "cuenta",
        "Entidad": "entidad",
        "Descripción": "descripcion",
        "Importe": "importe",
        "Saldo": "saldo",
        "Ticker": "ticker",
        "Categoria movimiento": "categoria",
        # "Ingresos pasivos": lo ignoramos de momento
    }
    df = df.rename(columns=rename_map)

    # Convertir fecha a tipo datetime y extraer anio, mes, dia_semana
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date  # datetime.date
    df["anio"] = pd.to_datetime(df["fecha"]).dt.year
    df["mes"] = pd.to_datetime(df["fecha"]).dt.month
    df["dia_semana"] = pd.to_datetime(df["fecha"]).dt.weekday  # lunes=0

    # Pasar fecha a texto ISO 'YYYY-MM-DD'
    df["fecha"] = df["fecha"].astype(str)

    # Asegurar tipos básicos
    df["cuenta"] = df["cuenta"].astype(str)
    df["entidad"] = df["entidad"].astype(str)
    df["descripcion"] = df["descripcion"].astype(str)

    # Convertir a numérico, forzando NaN cuando no se pueda convertir
    df["importe"] = pd.to_numeric(df["importe"], errors="coerce")
    df["saldo"] = pd.to_numeric(df["saldo"], errors="coerce")

    # Campos que en este Excel no están, los dejamos como None
    df["movimiento"] = None  # tipo: cargo, abono, compra, etc.
    df["tipo_operacion"] = None  # tarjeta, transferencia, etc.

    # Calcular hash_unico
    df["hash_unico"] = df.apply(
        lambda row: _calcular_hash_unico(
            fecha=row["fecha"],
            cuenta=row["cuenta"],
            entidad=row["entidad"],
            importe=row["importe"] if pd.notna(row["importe"]) else 0.0,
            saldo=row["saldo"] if pd.notna(row["saldo"]) else 0.0,
            descripcion=row["descripcion"],
        ),
        axis=1,
    )

    return df


def _obtener_hash_existentes() -> set[str]:
    """
    Recupera todos los hash_unico ya presentes en la tabla movimientos.
    """
    with get_connection() as conn:
        cur = conn.execute(
            f"SELECT hash_unico FROM {TABLE_MOVIMIENTOS} WHERE hash_unico IS NOT NULL"
        )
        rows = cur.fetchall()

    return {row["hash_unico"] for row in rows}

def separar_nuevos_y_duplicados(df: pd.DataFrame):
    """
    Asegura campos derivados (anio, mes, dia_semana, tipo_operacion, hash_unico)
    y separa en movimientos nuevos vs duplicados según los hash ya presentes en BBDD.
    """
    df = df.copy()

    # --- Campos derivados de fecha ---
    if "fecha" in df.columns:
        # Convertimos a datetime
        fechas = pd.to_datetime(df["fecha"], errors="coerce")

        # Añadimos anio/mes/dia_semana si no existen
        if "anio" not in df.columns:
            df["anio"] = fechas.dt.year
        if "mes" not in df.columns:
            df["mes"] = fechas.dt.month
        if "dia_semana" not in df.columns:
            df["dia_semana"] = fechas.dt.dayofweek  # 0 = lunes

        # Fecha en formato ISO string para el hash
        fecha_iso = fechas.dt.strftime("%Y-%m-%d")
    else:
        # Por si acaso, columna fecha_iso vacía
        fecha_iso = pd.Series([""] * len(df), index=df.index)

    # --- tipo_operacion si no existe (deja None por defecto) ---
    if "tipo_operacion" not in df.columns:
        df["tipo_operacion"] = None

    # --- hash_unico: si no existe, lo calculamos usando _calcular_hash_unico ---
    if "hash_unico" not in df.columns:
        df["hash_unico"] = df.apply(
            lambda row: _calcular_hash_unico(
                fecha=fecha_iso.loc[row.name] or "",
                cuenta=str(row.get("cuenta") or ""),
                entidad=str(row.get("entidad") or ""),
                importe=float(row.get("importe") or 0.0),
                saldo=float(row.get("saldo") or 0.0),
                descripcion=str(row.get("descripcion") or ""),
            ),
            axis=1,
        )

    # Recuperar hashes ya existentes en la BBDD
    hashes_existentes = _obtener_hash_existentes()

    # Separar nuevos vs duplicados
    mask_nuevos = ~df["hash_unico"].isin(hashes_existentes)
    df_nuevos = df[mask_nuevos].copy()
    df_duplicados = df[~mask_nuevos].copy()

    return df_nuevos, df_duplicados



def insertar_movimientos_desde_excel():
    """
    Función principal de importación "offline":
    - Lee Movimientos_limpios.xlsx desde disco
    - Normaliza columnas y calcula hash_unico
    - Filtra filas sin importe
    - Detecta duplicados vs BBDD
    - Inserta únicamente los movimientos nuevos
    """
    print(f"Leyendo Excel desde: {EXCEL_PATH}")
    df = cargar_excel_movimientos_limpios(EXCEL_PATH)
    print(f"Total filas leídas del Excel: {len(df)}")

    # Filtrar filas con importe nulo (NaN), que no podemos insertar en la BBDD
    df_sin_importe = df[df["importe"].isna()]
    if not df_sin_importe.empty:
        print(f"Filas descartadas por no tener importe válido: {len(df_sin_importe)}")
        print(df_sin_importe[["fecha", "cuenta", "entidad", "descripcion"]].head())

    df = df[df["importe"].notna()].copy()
    print(f"Filas restantes tras descartar sin importe: {len(df)}")

    # Obtener hashes ya presentes en la BBDD
    hashes_existentes = _obtener_hash_existentes()
    print(f"Hash existentes en BBDD: {len(hashes_existentes)}")

    # Filtrar movimientos nuevos
    mask_nuevos = ~df["hash_unico"].isin(hashes_existentes)
    df_nuevos = df[mask_nuevos].copy()

    print(f"Movimientos nuevos a insertar: {len(df_nuevos)}")
    print(f"Movimientos considerados duplicados y no insertados: {len(df) - len(df_nuevos)}")

    if df_nuevos.empty:
        print("No hay movimientos nuevos que insertar.")
        return

    # Orden de columnas según la tabla en SQLite
    cols = [
        "fecha",
        "cuenta",
        "entidad",
        "descripcion",
        "importe",
        "saldo",
        "ticker",
        "movimiento",
        "categoria",
        "anio",
        "mes",
        "dia_semana",
        "tipo_operacion",
        "hash_unico",
    ]

    df_nuevos = df_nuevos[cols]

    placeholders = ", ".join(["?"] * len(cols))
    colnames_sql = ", ".join(cols)

    with get_connection() as conn:
        conn.executemany(
            f"""
            INSERT INTO {TABLE_MOVIMIENTOS}
            ({colnames_sql})
            VALUES ({placeholders})
            """,
            df_nuevos.itertuples(index=False, name=None),
        )

    print("Inserción completada.")


if __name__ == "__main__":
    # Permite ejecutar esta importación desde consola:
    #   python -m src.import_movimientos_limpios
    print("Inicializando base de datos (por si acaso)...")
    init_db()
    insertar_movimientos_desde_excel()
