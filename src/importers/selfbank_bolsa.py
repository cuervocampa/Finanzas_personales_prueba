# src/importers/selfbank_bolsa.py

from typing import Any
import io
import pandas as pd

from src.import_movimientos_limpios import _calcular_hash_unico


def _leer_selfbank_csv(origen) -> pd.DataFrame:
    """
    Lee el CSV completo de Selfbank, localiza la línea con
    'Fecha movimiento' y a partir de ahí construye un DataFrame
    con las columnas correctas, usando ';' como separador y
    formato numérico europeo (coma decimal, punto miles).
    """

    # 1) Leer todo el archivo como texto
    if hasattr(origen, "read"):
        raw = origen.read()
        try:
            text = raw.decode("latin-1")
        except AttributeError:
            # ya es str
            text = raw
        # Volvemos el puntero al inicio por si Streamlit lo necesita después
        try:
            origen.seek(0)
        except Exception:
            pass
    else:
        # origen es una ruta en disco
        with open(origen, "r", encoding="latin-1") as f:
            text = f.read()

    lines = text.splitlines()

    # 2) Buscar la línea de cabecera de la tabla
    header_idx = None
    for i, line in enumerate(lines):
        if "Fecha movimiento" in line:
            header_idx = i
            break

    if header_idx is None:
        raise ValueError(
            "No se ha encontrado la cabecera 'Fecha movimiento' en el CSV de Selfbank."
        )

    # 3) Leemos directamente con pandas saltando las líneas previas
    # Si origen es un objeto tipo archivo, hay que rebobinarlo
    if hasattr(origen, "seek"):
        origen.seek(0)

    df = pd.read_csv(
        origen,
        sep=";",
        header=0,
        skiprows=header_idx,
        decimal=",",      # coma = decimal
        thousands=".",    # punto = miles
        encoding="latin-1",
        index_col=False,
    )

    # 4) Eliminamos columnas vacías (por si hay ';' al final de la cabecera)
    df = df.loc[:, ~df.columns.str.contains('^Unnamed')]

    return df


def cargar_movimientos_selfbank_bolsa(origen, entidad: str, cuenta: str) -> pd.DataFrame:
    """
    Importador de SELFBANK - Cuenta bolsa (CSV).

    Mapea el CSV al modelo interno de la tabla `movimientos`:

    - fecha           <- Fecha movimiento
    - descripcion     <- Movimiento + " - " + Valor
    - importe         <- Importe total
    - saldo           <- Saldo
    - entidad / cuenta según parámetros de entrada
    - ticker / movimiento / categoria: se dejan en blanco (NaN)
    - tipo_operacion  <- Movimiento
    - anio / mes / dia_semana según fecha
    - hash_unico      usando fecha + cuenta + entidad + importe + saldo + descripcion
    """

    # 1) DataFrame bruto desde el CSV
    df = _leer_selfbank_csv(origen)

    # 2) Comprobamos que están las columnas esperadas
    expected_cols = [
        "Fecha movimiento",
        "Fecha valor",
        "Movimiento",
        "Valor",
        "Cantidad",
        "Precio",
        "Importe Bruto",
        "Comisión",
        "Canon",
        "Impuestos",
        "Importe total",
        "Plusvalía/Minusvalía",
        "Saldo",
    ]
    missing = [c for c in expected_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas en el CSV de Selfbank: {missing}")

    # 3) Filtramos posibles filas sin fecha de movimiento
    df = df[df["Fecha movimiento"].notna()].copy()

    # 4) Construimos el DataFrame normalizado
    df_norm = pd.DataFrame()

    # Fecha
    df_norm["fecha"] = pd.to_datetime(
        df["Fecha movimiento"], dayfirst=True, errors="coerce"
    ).dt.date

    # Descripción: Movimiento + " - " + Valor
    df_norm["descripcion"] = (
        df["Movimiento"].astype(str).str.strip()
        + " - "
        + df["Valor"].astype(str).str.strip()
    ).str.strip(" -")

    # Importe y saldo: directamente desde las columnas ya parseadas a float
    df_norm["importe"] = df["Importe total"]
    df_norm["saldo"] = df["Saldo"]

    # Entidad y cuenta
    df_norm["entidad"] = entidad
    df_norm["cuenta"] = cuenta

    # Campos que rellenarás después con otra lógica
    df_norm["ticker"] = pd.NA
    df_norm["movimiento"] = pd.NA
    df_norm["categoria"] = pd.NA

    # tipo_operacion = Movimiento (Dividendo, Compra, etc.)
    df_norm["tipo_operacion"] = df["Movimiento"].astype(str).str.strip()

    # Derivados de la fecha
    fecha_dt = pd.to_datetime(df_norm["fecha"], errors="coerce")
    df_norm["anio"] = fecha_dt.dt.year
    df_norm["mes"] = fecha_dt.dt.month
    df_norm["dia_semana"] = fecha_dt.dt.weekday  # 0 = lunes

    # 5) Hash único
    df_norm["hash_unico"] = df_norm.apply(
        lambda row: _calcular_hash_unico(
            fecha=row["fecha"],
            cuenta=row["cuenta"],
            entidad=row["entidad"],
            importe=float(row["importe"]) if pd.notna(row["importe"]) else 0.0,
            saldo=float(row["saldo"]) if pd.notna(row["saldo"]) else 0.0,
            descripcion=row["descripcion"],
        ),
        axis=1,
    )

    # 6) Limpiamos filas sin fecha o sin importe (si quieres conservar importes 0, quita lo del importe)
    df_norm = df_norm[df_norm["fecha"].notna()].copy()

    return df_norm
