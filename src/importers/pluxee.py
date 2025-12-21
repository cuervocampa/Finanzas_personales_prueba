# src/importers/pluxee.py

import pandas as pd
from src.import_movimientos_limpios import _calcular_hash_unico

def cargar_movimientos_pluxee(origen, entidad: str, cuenta: str) -> pd.DataFrame:
    """
    Lee un extracto de PLUXEE en formato Excel y devuelve un DataFrame normalizado.
    
    Estructura esperada:
    - Fila de cabecera contiene "Fecha", "Descripción", "Importe" en las primeras columnas.
    """
    
    # 1) Leer el Excel sin cabecera para buscarla dinámicamente
    df_raw = pd.read_excel(origen, header=None)
    
    # 2) Localizar la fila de cabecera
    header_row_idx = None
    for idx in df_raw.index:
        first_cell = str(df_raw.iloc[idx, 0]).strip()
        if first_cell == "Fecha":
            header_row_idx = idx
            break
            
    if header_row_idx is None:
        raise ValueError("No se ha encontrado la fila de cabecera con 'Fecha' en el extracto de PLUXEE.")
        
    # 3) Construir DataFrame con la cabecera correcta
    columnas = df_raw.iloc[header_row_idx].tolist()
    # Limpiar nombres de columnas (quitar espacios, nans)
    columnas = [str(c).strip() if pd.notna(c) else f"col_{i}" for i, c in enumerate(columnas)]
    
    df = df_raw.iloc[header_row_idx + 1 :].copy()
    df.columns = columnas
    
    # Eliminar filas totalmente vacías
    df = df.dropna(how="all")
    
    # 4) Comprobar columnas esperadas
    expected_cols = ["Fecha", "Descripción", "Importe"]
    missing = [c for c in expected_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas esperadas en el extracto de PLUXEE: {missing}")
        
    # 5) Normalización
    df_norm = pd.DataFrame()
    
    # Fecha
    df_norm["fecha"] = pd.to_datetime(df["Fecha"], dayfirst=True, errors="coerce").dt.date
    
    # Descripción
    df_norm["descripcion"] = df["Descripción"].astype(str).str.strip()
    
    # Importe
    # Asumimos que viene como número, pero por si acaso limpiamos
    def parse_float(x):
        if isinstance(x, (int, float)):
            return float(x)
        try:
            return float(str(x).replace(".", "").replace(",", "."))
        except:
            return 0.0
            
    df_norm["importe"] = df["Importe"].apply(parse_float)
    
    # Entidad y Cuenta
    df_norm["entidad"] = entidad
    df_norm["cuenta"] = "Pluxee"
    
    # Campos vacíos
    df_norm["saldo"] = pd.NA
    df_norm["ticker"] = pd.NA
    df_norm["movimiento"] = pd.NA
    
    # Categoría automática
    # Negativos -> Hostelería, Positivos -> Nómina
    def asignar_categoria(importe):
        if pd.isna(importe):
            return pd.NA
        if importe < 0:
            return "Hostelería"
        else:
            return "Nómina"
            
    df_norm["categoria"] = df_norm["importe"].apply(asignar_categoria)
    
    # Tipo operación (opcional, lo dejamos vacío)
    df_norm["tipo_operacion"] = pd.NA
    
    # Derivados de fecha
    fecha_dt = pd.to_datetime(df_norm["fecha"], errors="coerce")
    df_norm["anio"] = fecha_dt.dt.year
    df_norm["mes"] = fecha_dt.dt.month
    df_norm["dia_semana"] = fecha_dt.dt.weekday
    
    # 6) Hash único
    df_norm["hash_unico"] = df_norm.apply(
        lambda row: _calcular_hash_unico(
            fecha=row["fecha"],
            cuenta=row["cuenta"],
            entidad=row["entidad"],
            importe=row["importe"] if pd.notna(row["importe"]) else 0.0,
            saldo=0.0, # No tenemos saldo
            descripcion=row["descripcion"],
        ),
        axis=1,
    )
    
    # Limpiar filas sin fecha válida
    df_norm = df_norm[df_norm["fecha"].notna()].copy()
    
    return df_norm
