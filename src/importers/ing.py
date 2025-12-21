# src/importers/ing.py

from typing import Any
import pandas as pd

from src.import_movimientos_limpios import _calcular_hash_unico


def _parse_euro(value: Any):
    """
    Convierte un valor tipo '1.481,34' o '-60,81' a float.
    Si ya viene como int/float, se devuelve tal cual.
    Devuelve None si no se puede interpretar.
    """
    # Ya es numérico: no lo toques
    if isinstance(value, (int, float)) and not pd.isna(value):
        return float(value)

    if pd.isna(value):
        return None

    s = str(value).strip()
    if not s:
        return None

    # Caso típico europeo con coma decimal
    if "," in s:
        # Asumimos '.' como separador de miles
        s = s.replace(".", "").replace(",", ".")
    else:
        # Por si viene con '.' como decimal
        s = s.replace(",", ".")

    try:
        return float(s)
    except ValueError:
        return None


def cargar_movimientos_ing(origen, entidad: str, cuenta: str) -> pd.DataFrame:
    """
    Lee un extracto de ING (nómina, naranja o broker) en formato Excel
    y devuelve un DataFrame normalizado al modelo de la tabla `movimientos`.

    Parámetros
    ----------
    origen : ruta o fichero subido (UploadedFile de Streamlit, etc.)
    entidad : nombre de la entidad a fijar en la columna `entidad`
    cuenta : nombre de la cuenta a fijar en la columna `cuenta`
    """

    # 1) Leer el Excel sin asumir cabecera (las primeras filas son texto "Movimientos de la Cuenta...")
    df_raw = pd.read_excel(origen, header=None)

    # 2) Localizar la fila que contiene los nombres de columnas ("F. VALOR", "CATEGORÍA", etc.)
    header_row_idx = None
    for idx in df_raw.index:
        first_cell = str(df_raw.iloc[idx, 0]).strip()
        if first_cell == "F. VALOR":
            header_row_idx = idx
            break

    if header_row_idx is None:
        raise ValueError(
            "No se ha encontrado la fila de cabecera con 'F. VALOR' en el extracto de ING."
        )

    # 3) Construir DataFrame con la cabecera correcta
    columnas = df_raw.iloc[header_row_idx].tolist()
    df = df_raw.iloc[header_row_idx + 1 :].copy()
    df.columns = columnas

    # Eliminar filas totalmente vacías
    df = df.dropna(how="all")

    # 4) Comprobar que están las columnas que esperamos
    expected_cols = [
        "F. VALOR",
        "CATEGORÍA",
        "SUBCATEGORÍA",
        "DESCRIPCIÓN",
        "IMPORTE (€)",
        "SALDO (€)",
    ]
    missing = [c for c in expected_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas esperadas en el extracto de ING: {missing}")

    # Filtrar filas sin fecha (por si hay restos de formato)
    df = df[df["F. VALOR"].notna()].copy()

    # 5) Normalización al modelo interno
    df_norm = pd.DataFrame()

    # Fecha: dejamos que pandas se encargue tanto si viene como texto como si viene como datetime/xldate
    df_norm["fecha"] = pd.to_datetime(
        df["F. VALOR"],
        dayfirst=True,
        errors="coerce",
    ).dt.date

    # Descripción (de momento sólo la columna DESCRIPCIÓN)
    df_norm["descripcion"] = df["DESCRIPCIÓN"].astype(str).str.strip()

    # Importe y saldo (usando _parse_euro que respeta floats)
    df_norm["importe"] = df["IMPORTE (€)"].apply(_parse_euro)
    df_norm["saldo"] = df["SALDO (€)"].apply(_parse_euro)

    # Entidad y cuenta desde los parámetros
    df_norm["entidad"] = entidad
    df_norm["cuenta"] = cuenta

    # Campos que dejaremos sin rellenar (se completarán más adelante con otra lógica)
    df_norm["ticker"] = pd.NA
    df_norm["movimiento"] = pd.NA
    df_norm["categoria"] = pd.NA

    # tipo_operacion = CATEGORÍA + SUBCATEGORÍA
    cat = df["CATEGORÍA"].fillna("").astype(str).str.strip()
    subcat = df["SUBCATEGORÍA"].fillna("").astype(str).str.strip()
    df_norm["tipo_operacion"] = (cat + " | " + subcat).str.strip(" |")

    # Derivados de fecha
    fecha_dt = pd.to_datetime(df_norm["fecha"], errors="coerce")
    df_norm["anio"] = fecha_dt.dt.year
    df_norm["mes"] = fecha_dt.dt.month
    df_norm["dia_semana"] = fecha_dt.dt.weekday  # 0 = lunes

    # 6) Calcular hash_unico usando la función común
    df_norm["hash_unico"] = df_norm.apply(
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

    # 7) Limpiar posibles filas sin fecha (por si alguna no se ha parseado bien)
    df_norm = df_norm[df_norm["fecha"].notna()].copy()

    return df_norm
