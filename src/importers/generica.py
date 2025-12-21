# src/importers/generica.py
import pandas as pd
from typing import Union, IO


def _parse_monto_esp(serie: pd.Series) -> pd.Series:
    """
    Convierte una serie de importes con formato español
    (puntos de miles, coma decimal) o ya numérica, a float.
    """
    if serie.empty:
        return pd.to_numeric(serie, errors="coerce")

    # Si ya es numérica, devolvemos tal cual (con coerción por seguridad)
    if pd.api.types.is_numeric_dtype(serie):
        return pd.to_numeric(serie, errors="coerce")

    def _conv(x):
        if pd.isna(x):
            return None
        s = str(x).strip()
        if s == "":
            return None
        # Quitar puntos de miles y cambiar coma por punto
        s = s.replace(".", "").replace(",", ".")
        try:
            return float(s)
        except Exception:
            return None

    return serie.apply(_conv).astype(float)


def cargar_movimientos_generica(
    origen: Union[str, IO[bytes]],
    entidad: str | None = None,
    cuenta: str | None = None,
) -> pd.DataFrame:
    """
    Carga movimientos desde un Excel genérico con cabeceras estándar.

    Sólo se usa la hoja 'Movimientos'. Las columnas esperadas son:
      - fecha
      - cuenta
      - entidad
      - descripcion
      - importe
      - saldo
      - ticker
      - movimiento
      - categoria

    La entidad, la cuenta y la categoría se toman del propio archivo.
    Los parámetros 'entidad' y 'cuenta' se ignoran a propósito.
    """
    # Leemos siempre la hoja 'Movimientos'
    df = pd.read_excel(origen, sheet_name="Movimientos")

    # Normalizar nombres de columnas a minúsculas y sin espacios
    df.columns = [str(c).strip().lower() for c in df.columns]

    columnas_esperadas = [
        "fecha",
        "cuenta",
        "entidad",
        "descripcion",
        "importe",
        "saldo",
        "ticker",
        "movimiento",
        "categoria",
    ]

    faltan = [c for c in columnas_esperadas if c not in df.columns]
    if faltan:
        raise ValueError(
            "El Excel genérico no tiene todas las columnas esperadas. "
            f"Faltan: {', '.join(faltan)}"
        )

    df = df[columnas_esperadas].copy()

    # Convertir fecha a datetime.date
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.date

    # Limpiar importes y saldos
    df["importe"] = _parse_monto_esp(df["importe"])
    df["saldo"] = _parse_monto_esp(df["saldo"])

    # Asegurar tipo string en campos de texto
    for col in ["cuenta", "entidad", "descripcion", "ticker", "movimiento", "categoria"]:
        df[col] = df[col].astype("string").where(df[col].notna(), None)

    # Filtramos filas sin fecha o sin descripción
    df = df[df["fecha"].notna()]
    df = df[df["descripcion"].notna()]

    return df
