# src/importers/caixabank_bankia.py

from typing import Any
import pandas as pd

from src.import_movimientos_limpios import _calcular_hash_unico


def _parse_euro(value: Any):
    """
    Convierte un valor tipo '3.007,03' o '-11.000,00' a float.
    - Si ya viene como int/float, se devuelve tal cual.
    - Devuelve None si no se puede interpretar.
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
        # '.' separador de miles, ',' decimal
        s = s.replace(".", "").replace(",", ".")
    else:
        # Por si viniera con '.' como decimal
        s = s.replace(",", ".")

    try:
        return float(s)
    except ValueError:
        return None


def _strip_accents_upper(s: str) -> str:
    """Quita acentos básicos y pasa a mayúsculas para comparar cabeceras."""
    s = s.upper()
    s = (
        s.replace("Á", "A")
        .replace("É", "E")
        .replace("Í", "I")
        .replace("Ó", "O")
        .replace("Ú", "U")
        .replace("Ü", "U")
    )
    return s


def cargar_movimientos_caixabank_bankia(origen, entidad: str, cuenta: str) -> pd.DataFrame:
    """
    Lee un extracto de CAIXABANK (Bankia) en formato Excel (.xls)
    y devuelve un DataFrame normalizado al modelo de la tabla `movimientos`.

    Formato esperado (cabecera de la tabla de datos):
        Fecha | Fecha valor | Movimiento | Más datos | Importe | Saldo

    Parámetros
    ----------
    origen : ruta o fichero subido (UploadedFile de Streamlit, etc.)
    entidad : valor a fijar en la columna `entidad`
    cuenta : valor a fijar en la columna `cuenta`
    """

    # 1) Leer Excel sin cabecera: las primeras filas son textos del informe
    df_raw = pd.read_excel(origen, header=None)

    # 2) Localizar fila de cabecera real de forma robusta
    #    Buscamos una fila que contenga TODAS las etiquetas:
    #    "FECHA", "FECHA VALOR", "MOVIMIENTO", "MAS DATOS", "IMPORTE", "SALDO"
    header_row_idx = None
    needed = ["FECHA", "FECHA VALOR", "MOVIMIENTO", "MAS DATOS", "IMPORTE", "SALDO"]

    for idx in df_raw.index:
        row_vals = ["" if pd.isna(v) else str(v).strip() for v in df_raw.iloc[idx].tolist()]
        row_norm = [_strip_accents_upper(v) for v in row_vals]

        # Comprobamos que cada etiqueta necesaria aparezca en alguna celda de la fila
        if all(any(h == cell for cell in row_norm) for h in needed):
            header_row_idx = idx
            break

    if header_row_idx is None:
        raise ValueError(
            "No se ha encontrado la fila de cabecera con "
            "'Fecha | Fecha valor | Movimiento | Más datos | Importe | Saldo' "
            "en el extracto de CAIXABANK/BANKIA."
        )

    # 3) Construir DataFrame con la cabecera correcta
    columnas = df_raw.iloc[header_row_idx].tolist()
    df = df_raw.iloc[header_row_idx + 1 :].copy()
    df.columns = columnas

    # Eliminar filas totalmente vacías
    df = df.dropna(how="all")

    # 4) Comprobar que están las columnas que esperamos con el nombre tal cual
    expected_cols = ["Fecha", "Fecha valor", "Movimiento", "Más datos", "Importe", "Saldo"]
    missing = [c for c in expected_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas esperadas en el extracto de Bankia: {missing}")

    # Filtrar filas sin fecha (por si hay restos de formato)
    df = df[df["Fecha"].notna()].copy()

    # 5) Normalización al modelo interno
    df_norm = pd.DataFrame()

    # Fecha (columna "Fecha"; ignoramos "Fecha valor" de momento)
    df_norm["fecha"] = pd.to_datetime(
        df["Fecha"],
        dayfirst=True,
        errors="coerce",
    ).dt.date

    # Descripción: Movimiento + " - " + Más datos
    df_norm["descripcion"] = (
        df["Movimiento"].astype(str).str.strip()
        + " - "
        + df["Más datos"].astype(str).str.strip()
    ).str.strip(" -")

    # Importe y saldo
    df_norm["importe"] = df["Importe"].apply(_parse_euro)
    df_norm["saldo"] = df["Saldo"].apply(_parse_euro)

    # Entidad y cuenta desde los parámetros
    df_norm["entidad"] = entidad
    df_norm["cuenta"] = cuenta

    # Campos que se rellenarán posteriormente con otra lógica
    df_norm["ticker"] = pd.NA
    df_norm["movimiento"] = pd.NA
    df_norm["categoria"] = pd.NA

    # tipo_operacion = Movimiento (NOMINA, TRASPASO, DEVOLUCION HACIENDA, ...)
    df_norm["tipo_operacion"] = df["Movimiento"].astype(str).str.strip()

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

    # 7) Eliminar posibles filas sin fecha parseada
    df_norm = df_norm[df_norm["fecha"].notna()].copy()

    return df_norm
