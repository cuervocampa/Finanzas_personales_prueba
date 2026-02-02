from typing import Any
import pandas as pd

from src.import_movimientos_limpios import _calcular_hash_unico


def _parse_euro(value: Any):
    """
    Convierte un valor tipo '3.007,03' o '-11.000,00' a float.
    - Soporta símbolo € (\u20ac) o EUR.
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

    # Limpieza de símbolos de moneda (Euro symbol unicode \u20ac)
    s = s.replace("\u20ac", "").replace("€", "").replace("EUR", "").replace("eur", "").strip()

    # Caso típico europeo con coma decimal
    if "," in s:
        # '.' separador de miles, ',' decimal
        s = s.replace(".", "").replace(",", ".")
    else:
        # Por si viniera con '.' como decimal o sin separadores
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
    Lee un extracto de CAIXABANK (Bankia) en formato Excel (.xls/xlsx)
    y devuelve un DataFrame normalizado al modelo de la tabla `movimientos`.

    Intenta localizar la cabecera buscando columnas clave como FECHA, IMPORTE, SALDO.
    Admite variaciones en nombres de columnas (ej. Movimiento vs Concepto).
    """

    # 1) Leer Excel sin cabecera
    # Usamos header=None para inspeccionar las filas
    try:
        df_raw = pd.read_excel(origen, header=None)
    except Exception as e:
        # Fallback por si fuese un CSV renombrado a xls o similar, aunque read_excel suele fallar claro.
        raise ValueError(f"Error al leer el archivo Excel: {e}")

    # 2) Localizar fila de cabecera real de forma robusta
    #    Buscamos una fila que contenga AL MENOS:
    #    "FECHA", "IMPORTE", "SALDO" (normalizados)
    header_row_idx = None
    min_required = ["FECHA", "IMPORTE", "SALDO"]

    for idx in df_raw.index:
        row_vals = ["" if pd.isna(v) else str(v).strip() for v in df_raw.iloc[idx].tolist()]
        row_norm = [_strip_accents_upper(v) for v in row_vals]

        # Comprobamos que cada etiqueta mínima necesaria aparezca en alguna celda de la fila
        if all(req in row_norm for req in min_required):
            header_row_idx = idx
            break

    if header_row_idx is None:
        # Generar preview para debug
        preview = df_raw.head(10).to_string(index=False)
        raise ValueError(
            "No se ha encontrado la fila de cabecera con 'Fecha', 'Importe', 'Saldo' "
            "en el extracto de CAIXABANK/BANKIA.\n"
            f"Primeras filas leídas:\n{preview}"
        )

    # 3) Construir DataFrame con la cabecera correcta
    columnas_orig = df_raw.iloc[header_row_idx].tolist()
    columnas_orig = [str(c).strip() for c in columnas_orig]
    
    df = df_raw.iloc[header_row_idx + 1 :].copy()
    df.columns = columnas_orig

    # Eliminar filas totalmente vacías
    df = df.dropna(how="all")

    # 4) Mapeo de columnas flexible
    # Definimos posibles nombres (normalizados) para cada columna destino
    mapping_candidates = {
        "Fecha": ["FECHA"],
        "Fecha valor": ["FECHA VALOR"],
        "Movimiento": ["MOVIMIENTO", "CONCEPTO", "DESCRIPCION", "OPERACION"],
        "Más datos": ["MAS DATOS", "DETALLE", "INFORMACION ADICIONAL", "DATOS", "REFERENCIA 1", "REFERENCIA 2"],
        "Importe": ["IMPORTE", "CANTIDAD", "MONTO"],
        "Saldo": ["SALDO"]
    }

    # Diccionario final de renombrado {NombreOriginal: NombreEstandar}
    rename_dict = {}
    
    # Auxiliar: columnas actuales normalizadas
    cols_norm_map = {c: _strip_accents_upper(c) for c in df.columns}
    
    # Para cada campo objetivo, buscamos si existe alguna columna candidata
    for target, candidates in mapping_candidates.items():
        found = False
        for original_col, normalized_col in cols_norm_map.items():
            if normalized_col in candidates:
                rename_dict[original_col] = target
                found = True
                break  # Encontramos la columna para este target
        
        # Si no encontramos columna para este target, no pasa nada si es opcional.
        # Las obligatorias las chequeamos después.

    df = df.rename(columns=rename_dict)

    # 5) Validaciones de columnas obligatorias
    required_final = ["Fecha", "Importe", "Saldo"]
    missing = [c for c in required_final if c not in df.columns]
    if missing:
        # Intentamos dar pista
        cols_detected = df.columns.tolist()
        raise ValueError(f"Faltan columnas obligatorias tras mapeo: {missing}. Columnas detectadas (renombradas): {cols_detected}")

    # Manejo de columnas de descripción: Movimiento + Más datos
    # Si falta 'Movimiento', quizás tenemos 'Más datos' o viceversa.
    if "Movimiento" not in df.columns and "Más datos" not in df.columns:
         raise ValueError("El archivo no tiene columna de descripción (Movimiento, Concepto, Más datos, etc).")
    
    # Asegurar existencia (rellenar con vacío si falta)
    if "Movimiento" not in df.columns:
        df["Movimiento"] = ""
    if "Más datos" not in df.columns:
        df["Más datos"] = ""
    if "Fecha valor" not in df.columns:
        df["Fecha valor"] = pd.NA

    # 6) Normalización
    df_norm = pd.DataFrame()

    # Fecha
    # Se eliminan filas sin fecha antes de procesar
    df = df[df["Fecha"].notna()].copy()
    
    # Convertimos a datetime
    try:
        df_norm["fecha"] = pd.to_datetime(
            df["Fecha"],
            dayfirst=True,
            errors="coerce",
        ).dt.date
    except Exception:
        # Fallback
        df_norm["fecha"] = pd.to_datetime(df["Fecha"], errors="coerce").dt.date

    # Construcción de descripcion
    # "Movimiento" - "Más datos"
    # Convertimos a string, strip y filtramos nan
    s_mov = df["Movimiento"].fillna("").astype(str).str.strip()
    s_mas = df["Más datos"].fillna("").astype(str).str.strip()
    
    # Lógica de unión: si ambos tienen texto, unir con guion. Si no, usar el que tenga.
    df_norm["descripcion"] = s_mov
    mask_both = (s_mov != "") & (s_mas != "")
    df_norm.loc[mask_both, "descripcion"] = s_mov[mask_both] + " - " + s_mas[mask_both]
    
    # Si mov está vacío pero mas tiene algo
    mask_only_mas = (s_mov == "") & (s_mas != "")
    df_norm.loc[mask_only_mas, "descripcion"] = s_mas[mask_only_mas]

    # Importe y saldo
    df_norm["importe"] = df["Importe"].apply(_parse_euro)
    df_norm["saldo"] = df["Saldo"].apply(_parse_euro)

    # Entidad y cuenta
    df_norm["entidad"] = entidad
    df_norm["cuenta"] = cuenta

    # Campos adicionales
    df_norm["ticker"] = pd.NA
    df_norm["movimiento"] = pd.NA
    df_norm["categoria"] = pd.NA

    # Usamos la columna "Movimiento" original como "tipo_operacion" aproximado
    # (o la descripción si Movimiento estaba vacío)
    df_norm["tipo_operacion"] = df["Movimiento"].fillna("").astype(str).str.strip()
    # Si estaba vacío, usamos descripcion truncada o similar, o lo dejamos vacío
    mask_op_vacia = df_norm["tipo_operacion"] == ""
    df_norm.loc[mask_op_vacia, "tipo_operacion"] = df_norm.loc[mask_op_vacia, "descripcion"].str[:50]

    # Derivados fecha
    fecha_dt = pd.to_datetime(df_norm["fecha"], errors="coerce")
    df_norm["anio"] = fecha_dt.dt.year
    df_norm["mes"] = fecha_dt.dt.month
    df_norm["dia_semana"] = fecha_dt.dt.weekday

    # Eliminar filas sin fecha válida
    df_norm = df_norm[df_norm["fecha"].notna()].copy()

    # Calcular hash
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

    return df_norm
