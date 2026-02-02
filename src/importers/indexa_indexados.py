import pandas as pd
from typing import Union, IO


def _parse_monto_esp(valor) -> float | None:
    """
    Convierte valores numéricos en distintos formatos a float:

    - '124.163,84 €'  -> 124163.84   (formato español)
    - '1.234,00'      -> 1234.0
    - '1234.56'       -> 1234.56    (formato inglés / float convertido a str)
    - 1234.56         -> 1234.56    (ya es número)
    - '0,00 €' / ''   -> 0.0 / None
    """
    if valor is None:
        return None

    # Si ya es numérico, no lo toquemos
    if isinstance(valor, (int, float)):
        return float(valor)

    s = str(valor).strip()
    if s == "":
        return None

    # Eliminar símbolos típicos y espacios raros
    s = (
        s.replace("€", "")
        .replace("%", "")
        .replace("\u00A0", "")  # espacio no separable
        .strip()
    )
    if s == "":
        return None

    # Si hay coma, asumimos formato español: miles '.', decimales ','
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        # Sin coma: asumimos formato tipo inglés, miles con coma, decimales con punto
        s = s.replace(",", "")

    try:
        return float(s)
    except Exception:
        return None


def _buscar_columna(df: pd.DataFrame, prefijo: str) -> str:
    """
    Devuelve el nombre REAL de la columna cuyo texto empieza por `prefijo`.
    Lanza ValueError si no encuentra ninguna.
    """
    prefijo_norm = prefijo.lower()
    for c in df.columns:
        if str(c).strip().lower().startswith(prefijo_norm):
            return c
    raise ValueError(
        f"No se encontró ninguna columna que empiece por '{prefijo}'. "
        f"Columnas detectadas: {list(df.columns)}"
    )


def cargar_valores_indexa(
    origen: Union[str, IO[bytes]],
    entidad: str | None = None,
    cuenta: str | None = None,
) -> pd.DataFrame:
    """
    Importador de INDEXA - Indexados, a partir del fichero que exporta Indexa.

    Lógica de selección:
      - Tomar el ÚLTIMO día de cada mes presente en el extracto.
      - Tomar también todas las filas con 'Aportaciones netas del día (€)' != 0.
      - Unión de ambas condiciones, sin duplicados.

    Mapeo a BBDD:
      - entidad  = "INDEXA"
      - cuenta   = "Indexados"
      - fecha    = 'Fecha valor' (o 'Fecha')
      - importe  = 'Aportaciones netas del día (€)'
      - saldo    = 'EN EUROS (€)'
      - descripcion = "INDEXA - Indexados"
    """
    # Aseguramos que si es un UploadedFile, el puntero está al principio
    if hasattr(origen, "seek"):
        origen.seek(0)

    # Leemos como Excel (aunque el fichero se llame .csv, el contenido es binario)
    df_raw = pd.read_excel(origen)

    # Normalizamos nombres de columnas
    df_raw.columns = [str(c).strip() for c in df_raw.columns]

    # Buscamos las columnas relevantes por prefijo
    # Algunos CSV traen 'Fecha valor' y otros 'Fecha'
    try:
        col_fecha = _buscar_columna(df_raw, "Fecha valor")
    except ValueError:
        col_fecha = _buscar_columna(df_raw, "Fecha")

    col_saldo = _buscar_columna(df_raw, "EN EUROS")
    col_aport = _buscar_columna(df_raw, "Aportaciones netas del día")

    df = df_raw[[col_fecha, col_saldo, col_aport]].copy()

    # Fecha como datetime.date
    df["fecha"] = (
        pd.to_datetime(df[col_fecha], dayfirst=True, errors="coerce")
        .dt.date
    )

    # Parseo de importes (saldo y aportación del día)
    df["saldo"] = df[col_saldo].apply(_parse_monto_esp)
    df["importe"] = df[col_aport].apply(_parse_monto_esp)

    # Filtramos filas sin fecha válida
    df = df[df["fecha"].notna()].copy()

    # Ordenamos por fecha para asegurar orden cronológico
    df_sorted = df.sort_values("fecha").copy()

    # Agrupamos por mes (año-mes) para encontrar el ÚLTIMO DÍA de cada mes
    fechas_dt = pd.to_datetime(df_sorted["fecha"])
    df_sorted["year_month"] = fechas_dt.dt.to_period("M")

    # Serie con los índices del último día de cada mes
    idx_month_end_series = df_sorted.groupby("year_month")["fecha"].idxmax()
    idx_month_end = pd.Index(idx_month_end_series.values)

    # Filas con aportaciones netas del día > 0
    mask_aport = df_sorted["importe"].fillna(0.0) > 0.0
    idx_aport = pd.Index(df_sorted.index[mask_aport])

    # Unión de ambas condiciones (sin duplicados)
    idx_union = idx_month_end.union(idx_aport)

    # Seleccionamos esas filas
    df_sel = df_sorted.loc[idx_union].copy()
    
    # Eliminamos la columna auxiliar year_month
    df_sel = df_sel.drop(columns=["year_month"])
    
    # Ordenamos por fecha
    df_sel = df_sel.sort_values("fecha").copy()

    # Campos fijos de salida
    df_sel["entidad"] = "INDEXA"
    df_sel["cuenta"] = "Indexados"
    
    # Inicializamos categoria y descripción como None
    df_sel["categoria"] = None
    df_sel["descripcion"] = None
    
    # Para las filas con aportaciones (importe > 0)
    mask_aport_final = df_sel["importe"].fillna(0.0) > 0.0
    df_sel.loc[mask_aport_final, "descripcion"] = "Aportación"
    df_sel.loc[mask_aport_final, "categoria"] = "Traspasos internos"
    
    # Para las filas de fin de mes (importe = 0)
    mask_fin_mes = df_sel["importe"].fillna(0.0) == 0.0
    df_sel.loc[mask_fin_mes, "descripcion"] = "Saldo fin de mes"
    df_sel.loc[mask_fin_mes, "categoria"] = None

    columnas_salida = [
        "fecha",
        "entidad",
        "cuenta",
        "descripcion",
        "importe",
        "saldo",
        "categoria",
    ]
    for col in columnas_salida:
        if col not in df_sel.columns:
            df_sel[col] = None

    df_final = df_sel[columnas_salida].reset_index(drop=True)

    return df_final
