# src/importers/bankinter_evo.py

from typing import Any
import pandas as pd

from src.import_movimientos_limpios import _calcular_hash_unico


def _parse_euro(value: Any):
    """
    Convierte un valor tipo '3.007,03' o '-11.000,00' a float.
    - Si ya viene como int/float, se devuelve tal cual.
    - Devuelve None si no se puede interpretar.
    """
    if isinstance(value, (int, float)) and not pd.isna(value):
        return float(value)

    if pd.isna(value):
        return None

    s = str(value).strip()
    if not s:
        return None

    if "," in s:
        # Formato europeo: '.' miles, ',' decimal
        s = s.replace(".", "").replace(",", ".")
    else:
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


def cargar_movimientos_bankinter_evo(origen, entidad: str, cuenta: str) -> pd.DataFrame:
    """
    Lee un extracto de BANKINTER (Cuenta EVO) en formato Excel (.xlsx)
    y devuelve un DataFrame normalizado al modelo de la tabla `movimientos`.

    Formato esperado de cabecera de datos (ejemplo real):
        Fecha contable | Fecha valor | Descripción | Importe | Saldo | Divisa
    """

    # 1) Leer Excel sin cabecera: hay varias filas de título antes de la tabla
    df_raw = pd.read_excel(origen, header=None)

    # 2) Localizar fila de cabecera:
    #    buscamos una fila que contenga "FECHA CONTABLE" y "IMPORTE"
    #    (para evitar confundirse con "MOVIMIENTOS PENDIENTES" que tiene solo "Fecha")
    header_row_idx = None
    for idx in df_raw.index:
        row_vals = ["" if pd.isna(v) else str(v).strip() for v in df_raw.iloc[idx].tolist()]
        row_norm = [_strip_accents_upper(v) for v in row_vals]

        tiene_fecha_contable = any("FECHA CONTABLE" in cell for cell in row_norm)
        tiene_importe = any("IMPORTE" in cell for cell in row_norm)

        if tiene_fecha_contable and tiene_importe:
            header_row_idx = idx
            break

    if header_row_idx is None:
        # Fallback: intentar buscar solo FECHA e IMPORTE por si acaso cambia el formato
        # pero avisando o siendo la segunda opción
        for idx in df_raw.index:
            row_vals = ["" if pd.isna(v) else str(v).strip() for v in df_raw.iloc[idx].tolist()]
            row_norm = [_strip_accents_upper(v) for v in row_vals]
            
            # Evitamos el bloque de pendientes si detectamos "PENDIENTES" en la fila anterior o cerca
            # Pero más simple: busquemos "SALDO" que suele estar en la tabla firme y no en pendientes
            tiene_fecha = any("FECHA" in cell for cell in row_norm)
            tiene_importe = any("IMPORTE" in cell for cell in row_norm)
            tiene_saldo = any("SALDO" in cell for cell in row_norm)

            if tiene_fecha and tiene_importe and tiene_saldo:
                header_row_idx = idx
                break

    if header_row_idx is None:
        raise ValueError(
            "No se ha encontrado una fila de cabecera con 'FECHA CONTABLE' (o 'FECHA' + 'SALDO') e 'IMPORTE' "
            "en el extracto de BANKINTER/EVO."
        )

    # 3) Construir DataFrame con la cabecera correcta
    columnas = df_raw.iloc[header_row_idx].tolist()
    df = df_raw.iloc[header_row_idx + 1 :].copy()
    df.columns = columnas

    # Eliminar filas totalmente vacías
    df = df.dropna(how="all")

    # 4) Normalizar nombres de columnas para buscarlas por patrón
    col_map = {c: _strip_accents_upper(str(c).strip()) for c in df.columns}

    def find_col(patterns):
        for original, upper in col_map.items():
            if any(p in upper for p in patterns):
                return original
        raise ValueError(f"No se ha encontrado ninguna columna que contenga {patterns}.")

    # Fecha: en tu fichero la cabecera es "Fecha contable"
    try:
        fecha_col = find_col(["FECHA CONTABLE"])
    except ValueError:
        # fallback: cualquier "FECHA"
        fecha_col = find_col(["FECHA"])

    # Descripción / concepto: "Descripción"
    try:
        desc_col = find_col(["DESCRIPCION", "DESCRIPCIÓN", "CONCEPTO"])
    except ValueError:
        desc_col = find_col(["DETALLE", "MOVIMIENTO"])

    # Importe y saldo
    importe_col = find_col(["IMPORTE"])
    try:
        saldo_col = find_col(["SALDO"])
    except ValueError:
        saldo_col = None  # por si el extracto no trae saldo

    # Filtrar filas sin fecha (por si hay restos de formato)
    df = df[df[fecha_col].notna()].copy()

    # 5) Normalización al modelo interno
    df_norm = pd.DataFrame()

    # Fecha
    df_norm["fecha"] = pd.to_datetime(
        df[fecha_col],
        dayfirst=True,
        errors="coerce",
    ).dt.date

    # Descripción
    df_norm["descripcion"] = df[desc_col].astype(str).str.strip()

    # Importe
    df_norm["importe"] = df[importe_col].apply(_parse_euro)

    # Saldo (si existe columna, si no NaN)
    if saldo_col is not None:
        df_norm["saldo"] = df[saldo_col].apply(_parse_euro)
    else:
        df_norm["saldo"] = pd.NA

    # Entidad y cuenta desde los parámetros
    df_norm["entidad"] = entidad
    df_norm["cuenta"] = cuenta

    # Campos que se rellenarán posteriormente con otra lógica
    df_norm["ticker"] = pd.NA
    df_norm["movimiento"] = pd.NA
    df_norm["categoria"] = pd.NA

    # tipo_operacion: usamos la misma descripción (ya dará juego luego)
    df_norm["tipo_operacion"] = df_norm["descripcion"]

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
