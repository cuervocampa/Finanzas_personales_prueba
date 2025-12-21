# src/categorizador.py

import unicodedata
import pandas as pd

from src.db import get_connection, init_db


def _normalize_text(s) -> str:
    """Normaliza descripciones para comparar: minúsculas, sin tildes, sin espacios dobles."""
    if s is None or pd.isna(s):
        return ""
    s = str(s).strip().lower()
    # quitar tildes
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    # colapsar espacios
    return " ".join(s.split())


def _cargar_historial_categorizado() -> pd.DataFrame:
    """Carga de la BBDD todos los movimientos que ya tienen categoría."""
    init_db()
    with get_connection() as conn:
        df = pd.read_sql_query(
            """
            SELECT entidad, cuenta, descripcion, categoria
            FROM movimientos
            WHERE categoria IS NOT NULL AND categoria <> ''
            """,
            conn,
        )

    if df.empty:
        return df

    df["entidad_norm"] = df["entidad"].astype(str).str.strip().str.upper()
    df["desc_norm"] = df["descripcion"].apply(_normalize_text)
    return df


def _mapa_historial_mas_frecuente() -> pd.DataFrame:
    """
    A partir del historial categorizado, construye un mapa:
        (entidad_norm, desc_norm) -> categoría más frecuente
    """
    df_hist = _cargar_historial_categorizado()
    if df_hist.empty:
        return df_hist  # DataFrame vacío

    counts = (
        df_hist.groupby(["entidad_norm", "desc_norm", "categoria"])
        .size()
        .reset_index(name="n")
    )

    # Para cada (entidad_norm, desc_norm) nos quedamos con la categoría con mayor frecuencia
    counts = counts.sort_values(
        ["entidad_norm", "desc_norm", "n"],
        ascending=[True, True, False],
    )
    df_map = counts.drop_duplicates(
        ["entidad_norm", "desc_norm"], keep="first"
    )[
        ["entidad_norm", "desc_norm", "categoria"]
    ]

    df_map = df_map.rename(columns={"categoria": "categoria_hist"})
    return df_map


def _sugerencia_por_reglas(descripcion: str, tipo_operacion: str | None = None) -> str | None:
    """
    Sugerencia de categoría por reglas simples de palabras clave.
    No es nada definitivo: se puede ampliar/ajustar a tu gusto.
    """
    base = (descripcion or "") + " " + (tipo_operacion or "")
    t = base.lower()

    # Ejemplos de reglas, ajustables:
    if "dividendo" in t:
        return "Dividendos"

    if "nomina" in t or "nómina" in t:
        return "Nómina"

    if any(x in t for x in ["mercadona", "ahorramas", "alcampo", "carrefour"]):
        return "Supermercados y alimentación"

    if "traspaso" in t and "entre cuentas" in t:
        return "Traspaso interno"

    if "comision" in t or "comisión" in t:
        return "Comisiones"

    if "intereses" in t and "a tu favor" in t:
        return "Intereses a favor"

    if "pago con tarjeta" in t:
        return "Pago con tarjeta"

    # Sin regla aplicable
    return None


def sugerir_categorias(df: pd.DataFrame) -> pd.DataFrame:
    """
    Motor principal de sugerencias.

    Entrada:
      - df: DataFrame con movimientos NUEVOS ya normalizados (entidad, cuenta, descripcion, tipo_operacion, ...)

    Salida:
      - El mismo DataFrame, con:
          - columna 'categoria' rellenada donde estaba vacía
          - columna 'origen_sugerencia' = 'historial', 'regla' o NaN
    """
    if df.empty:
        return df

    df = df.copy()

    # Asegurar columna 'categoria'
    if "categoria" not in df.columns:
        df["categoria"] = pd.NA

    # Añadimos columna de origen
    df["origen_sugerencia"] = pd.NA

    # ---------------------------
    # 1) Sugerencia por HISTORIAL
    # ---------------------------
    # Normalizamos para unir
    df["entidad_norm"] = df["entidad"].astype(str).str.strip().str.upper()
    df["desc_norm"] = df["descripcion"].apply(_normalize_text)

    df_map = _mapa_historial_mas_frecuente()

    if not df_map.empty:
        df = df.merge(
            df_map,
            on=["entidad_norm", "desc_norm"],
            how="left",
        )

        # Rellenamos categoría con el historial donde esté vacío
        mask_hist = df["categoria"].isna() & df["categoria_hist"].notna()
        df.loc[mask_hist, "categoria"] = df.loc[mask_hist, "categoria_hist"]
        df.loc[mask_hist, "origen_sugerencia"] = "historial"
    else:
        df["categoria_hist"] = pd.NA  # para que el drop no falle

    # ------------------------
    # 2) Sugerencia por REGLAS
    # ------------------------
    mask_sin_cat = df["categoria"].isna()
    if mask_sin_cat.any():
        sub = df[mask_sin_cat].copy()
        sugerencias = []

        for _, row in sub.iterrows():
            desc = row.get("descripcion", "")
            tipo_op = row.get("tipo_operacion", None)
            sugerencia = _sugerencia_por_reglas(desc, tipo_op)
            sugerencias.append(sugerencia)

        sub["categoria_regla"] = sugerencias

        # Volvemos a integrar en df
        df.loc[mask_sin_cat, "categoria_regla"] = sub["categoria_regla"]

        mask_regla = df["categoria"].isna() & df["categoria_regla"].notna()
        df.loc[mask_regla, "categoria"] = df.loc[mask_regla, "categoria_regla"]
        df.loc[mask_regla, "origen_sugerencia"] = "regla"
    else:
        df["categoria_regla"] = pd.NA

    # Limpiar columnas auxiliares
    df = df.drop(
        columns=["entidad_norm", "desc_norm", "categoria_hist", "categoria_regla"],
        errors="ignore",
    )

    return df
