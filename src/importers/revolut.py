from pathlib import Path
from typing import Union, IO
import csv

import pandas as pd

from src.import_movimientos_limpios import _calcular_hash_unico


def cargar_movimientos_revolut(
    origen: Union[Path, str, IO[bytes]],
    entidad: str,
    cuenta: str,
) -> pd.DataFrame:
    """
    Importador específico para extractos de Revolut.

    El fichero que has adjuntado es un Excel con UNA sola columna que contiene
    líneas CSV del tipo:

        Tipo,Producto,Fecha de inicio,Fecha de finalización,Descripción,Importe,Comisión,Divisa,Estado,Saldo
        Pago con tarjeta,Actual,2025-08-31 10:48:53,2025-09-01 03:34:06,El Horno De Babette,-4.45,0.00,EUR,COMPLETADO,54.04
        ...

    Esta función:
    - Lee ese Excel de una columna.
    - Separa las líneas CSV en columnas reales.
    - Mapea los campos al modelo estándar de la BBDD.
    """

    # 1) Leer el Excel (que en realidad contiene texto CSV en una sola columna)
    if isinstance(origen, (str, Path)):
        df_xls = pd.read_excel(origen, header=None)
    else:
        df_xls = pd.read_excel(origen, header=None)

    if df_xls.empty:
        return _empty_movimientos_df()

    # Tomamos la primera columna como líneas de texto
    series = df_xls.iloc[:, 0].dropna().astype(str)

    if series.empty:
        return _empty_movimientos_df()

    # Primera línea: cabecera CSV
    header_line = series.iloc[0]
    data_lines = series.iloc[1:]

    # Determinar nº de columnas a partir de la cabecera
    header_fields = next(csv.reader([header_line], delimiter=","))
    n_cols = len(header_fields)

    # Parsear las líneas de datos
    rows = []
    for line in data_lines:
        for row in csv.reader([line], delimiter=","):
            # ignorar líneas que no tengan todas las columnas
            if len(row) == n_cols:
                rows.append(row)

    if not rows:
        return _empty_movimientos_df()

    # Nombres esperados para las columnas de Revolut
    colnames_revolut = [
        "Tipo",
        "Producto",
        "Fecha_inicio",
        "Fecha_finalizacion",
        "Descripcion",
        "Importe",
        "Comision",
        "Divisa",
        "Estado",
        "Saldo",
    ]

    # Por si acaso el nº de columnas no fuese exactamente 10
    if n_cols == len(colnames_revolut):
        colnames = colnames_revolut
    else:
        colnames = header_fields

    df_raw = pd.DataFrame(rows, columns=colnames)

    # 2) Filtrar sólo movimientos COMPLETADOS (si existe la columna Estado)
    if "Estado" in df_raw.columns:
        df_raw = df_raw[df_raw["Estado"].astype(str).str.upper() == "COMPLETADO"]

    if df_raw.empty:
        return _empty_movimientos_df()

    # 3) Construir DataFrame con el modelo estándar

    # Fecha base a partir de Fecha_inicio
    fechas_dt = pd.to_datetime(df_raw["Fecha_inicio"], errors="coerce")
    df = pd.DataFrame()
    df["fecha"] = fechas_dt.dt.date  # datetime.date, como en el resto de importadores

    # Entidad y cuenta
    df["entidad"] = str(entidad)
    df["cuenta"] = str(cuenta)

    # Descripción
    df["descripcion"] = df_raw["Descripcion"].astype(str)

    # Importe y saldo
    df["importe"] = pd.to_numeric(df_raw["Importe"], errors="coerce")
    df["saldo"] = pd.to_numeric(df_raw["Saldo"], errors="coerce")

    # Campos que se rellenarán después con otra lógica global
    df["ticker"] = pd.NA
    df["categoria"] = pd.NA
    df["movimiento"] = pd.NA  # se rellenará en fases posteriores

    # Derivados de la fecha
    df["anio"] = fechas_dt.dt.year
    df["mes"] = fechas_dt.dt.month
    df["dia_semana"] = fechas_dt.dt.weekday  # lunes=0

    # Tipo de operación: coherente con el resto -> usamos directamente el "Tipo" de Revolut
    df["tipo_operacion"] = df_raw["Tipo"].astype(str).str.strip()

    # 4) Calcular hash_unico para detección de duplicados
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


def _empty_movimientos_df() -> pd.DataFrame:
    """
    Devuelve un DataFrame vacío con las columnas estándar esperadas
    por la tabla 'movimientos'.
    """
    return pd.DataFrame(
        columns=[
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
    )
