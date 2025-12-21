import pandas as pd
from typing import Union, IO

def cargar_cargador_indexados(
    origen: Union[str, IO[bytes]],
    entidad: str | None = None,
    cuenta: str | None = None,
) -> pd.DataFrame:
    """
    Importador genérico para valores/indexados basado en el fichero 'cargador_indexados.xlsx'.
    
    Columnas esperadas en el Excel:
      - fecha
      - cuenta
      - entidad
      - descripcion
      - importe
      - saldo
      - ticker
      - movimiento
      - categoria

    Si 'entidad' o 'cuenta' vienen vacíos en el Excel, se usan los parámetros pasados a la función.
    """
    # Aseguramos que si es un UploadedFile, el puntero está al principio
    if hasattr(origen, "seek"):
        origen.seek(0)

    df = pd.read_excel(origen)

    # Normalizar nombres de columnas (strip y lower si quisiéramos, pero aquí mantenemos nombres exactos o parecidos)
    # El fichero de ejemplo tiene: fecha, cuenta, entidad, descripcion, importe, saldo, ticker, movimiento, categoria
    # Hacemos un strip por si acaso
    df.columns = [str(c).strip() for c in df.columns]

    # Columnas requeridas mínimas para que funcione el sistema
    # (Aunque el excel trae todas, aseguramos que existan en el DF final)
    required_cols = [
        "fecha", "cuenta", "entidad", "descripcion", "importe", "saldo",
        "ticker", "movimiento", "categoria"
    ]
    
    # Verificar si faltan columnas importantes o crearlas vacías si no son críticas
    for col in required_cols:
        if col not in df.columns:
            df[col] = None

    # Conversión de tipos
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.date
    df["importe"] = pd.to_numeric(df["importe"], errors="coerce")
    df["saldo"] = pd.to_numeric(df["saldo"], errors="coerce")

    # Rellenar entidad/cuenta si vienen nulas en el excel, usando los argumentos
    if entidad:
        df["entidad"] = df["entidad"].fillna(entidad)
    if cuenta:
        df["cuenta"] = df["cuenta"].fillna(cuenta)

    # Filtrar filas vacías de fecha (por si hay totales o líneas en blanco)
    df = df[df["fecha"].notna()].copy()

    # Asegurar que devolvemos las columnas esperadas
    return df[required_cols]
