import streamlit as st
import pandas as pd
import numpy as np
import io
import plotly.express as px
import plotly.graph_objects as go
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode, JsCode
from datetime import date

from src.db import get_connection, init_db
from src.config import TABLE_MOVIMIENTOS
from src.styles import get_monarch_css, COLORS, get_section_header_html, get_kpi_card_html, apply_chart_theme, format_currency, vertical_space
from src.portfolio import get_posiciones_from_db, calculate_period_pnl


st.set_page_config(
    page_title="Resumen Mensual | Finanzas", 
    layout="wide",
    page_icon="📊",
    initial_sidebar_state="expanded"
)

# Aplicar estilos globales Monarch Money
st.markdown(get_monarch_css(), unsafe_allow_html=True)


# -----------------------------
# Configuración de bloques/líneas
# -----------------------------

# Cuentas de efectivo que queremos en el bloque "Efectivo"
# (algunas pueden no existir todavía en la BBDD; se quedarán en blanco)
CUENTAS_EFECTIVO = {
    "ING – Cuenta nómina": ("ING", "Cuenta nómina"),
    "ING – Cuenta naranja": ("ING", "Cuenta naranja"),
    "ING – Broker ING": ("ING", "Broker ING"),
    "CAIXABANK – Bankia": ("CAIXABANK", "Bankia"),
    "BANKINTER – Cuenta EVO": ("BANKINTER", "Cuenta EVO"),
    "REVOLUT – Revolut JCC": ("REVOLUT", "Revolut JCC"),
    "SELFBANK – Cuenta bolsa": ("SELFBANK", "Cuenta bolsa"),
    # Cuentas aún no conectadas a la BBDD (se mostrarán vacías por ahora)
    "TRADE_REPUBLIC - Trade republic": ("TRADE_REPUBLIC", "Trade republic"),
    "COINBASE - Coinbase": ("COINBASE", "Coinbase"),
    "IB - Interactive Brokers": ("IB", "Interactive Brokers"),
    "MYINVESTOR - Cuenta efectivo": ("MY", "Mynvestor"),
}

# Cuentas de valores para el bloque "Valores"
CUENTAS_VALORES = {
    "INDEXA - Indexados": ("INDEXA", "Indexados"),
    "INBESTME - Indexados": ("INBESTME", "Indexados"),
    "SELFBANK - Valores": ("SELFBANK", "VALORES"),
    "ING - Valores": ("ING", "VALORES"),
    "IB - Valores": ("IB", "VALORES"),
    "MYINVESTOR - Valores": ("MY", "VALORES"),
    "BILLETERA - Criptos": ("BILLETERA", "Cripto"),
    "COINBASE - Criptos": ("COINBASE", "Cripto"),
}

# Categorías para el bloque de gastos diarios
# (Se han quitado Nómina, Hipoteca, Intereses a favor)
CATEGORIAS_GASTOS_DIARIOS = [
    "Alimentación",
    "COIMCE",
    "Comisiones",
    "Comunidad",
    "Cultura",
    "Deporte",
    "Droguería",
    "Electricidad",
    "Hogar",
    "Hostelería",
    "Hotel Oviedo",
    "Impuestos",
    "Internet y teléfono",
    "Ocio",
    "Otros",
    "Retirada cajero",
    "Ropa",
    "Salud",
    "Seguros",
    "Subscripciones",
    "Transporte",
    "Vacaciones",
    "Viáticos",
]

# Categorías para el bloque de gastos extraordinarios
# Agrupación: Gastos financieros (contiene Hipoteca)
CATEGORIAS_GASTOS_FINANCIEROS = [
    "Hipoteca",
]

# Agrupación: Gastos extraordinarios (otros gastos no recurrentes)
CATEGORIAS_OTROS_GASTOS_EXTRA = [
    "Otros gastos extraordinarios",
]

# Nombres de categorías para "Otros ingresos" (ajusta si en tu BBDD se llaman distinto)
CATS_OTROS_INGRESOS = ["Devoluciones IRPF", "Otros ingresos"]


# -----------------------------
# Carga de datos
# -----------------------------
#@st.cache_data
def cargar_movimientos() -> pd.DataFrame:
    """Carga los movimientos desde la BBDD."""
    init_db()
    with get_connection() as conn:
        df = pd.read_sql_query(
            f"""
            SELECT fecha, entidad, cuenta, descripcion, categoria, movimiento,
                   importe, saldo
            FROM {TABLE_MOVIMIENTOS}
            """,
            conn,
            parse_dates=["fecha"],
        )
    return df


def construir_rango_periodos(start_ts: pd.Timestamp, end_ts: pd.Timestamp, freq: str):
    """
    Devuelve el rango de periodos (PeriodIndex) y las etiquetas de columna.
    freq: 'M' para mensual, 'Y' para anual (o 'A' en UI, pero usaremos 'Y' internamente para pandas).
    """
    if start_ts is None or end_ts is None:
        return pd.PeriodIndex([], freq=freq), []

    # Aseguramos orden
    if end_ts < start_ts:
        start_ts, end_ts = end_ts, start_ts

    p_ini = start_ts.to_period(freq)
    p_fin = end_ts.to_period(freq)
    
    periodos = pd.period_range(p_ini, p_fin, freq=freq)
    
    if freq == "M":
        # Fin de mes para etiqueta
        fechas_ts = periodos.to_timestamp(how="end")
        col_labels = [ts.strftime("%Y-%m-%d") for ts in fechas_ts]
    else:
        # Año simple
        col_labels = [str(p.year) for p in periodos]
        
    return periodos, col_labels


# -----------------------------
# Cálculos de bloques
# -----------------------------
def calcular_bloque_efectivo(df: pd.DataFrame, periodos, col_labels, freq="M"):
    """Devuelve una lista de filas (dict) para el bloque Efectivo.

    Para cada cuenta:
      - Si freq='M': forward-fill mensual del saldo.
      - Si freq='Y': tomamos el último saldo del año.
    """
    filas = []

    # Fila de título de bloque
    fila_titulo = {"bloque": "Efectivo", "linea": "Efectivo"}
    for col in col_labels:
        fila_titulo[col] = np.nan
    filas.append(fila_titulo)

    if not df.empty:
        df_saldos = df.copy()
        # Para saldos, necesitamos la granularidad fina (fecha) para encontrar el último
        df_saldos = df_saldos.sort_values("fecha")
        
        # Columna periodo en el df original para agrupar
        df_saldos["periodo"] = df_saldos["fecha"].dt.to_period(freq)

        # Último saldo disponible de cada (entidad, cuenta, periodo)
        # Esto nos da el saldo a cierre de ese periodo (mes o año)
        df_ultimos = (
            df_saldos.groupby(["entidad", "cuenta", "periodo"], as_index=False)
            .last()[["entidad", "cuenta", "periodo", "saldo"]]
        )
    else:
        df_ultimos = pd.DataFrame(columns=["entidad", "cuenta", "periodo", "saldo"])

    for etiqueta, (entidad, cuenta) in CUENTAS_EFECTIVO.items():
        fila = {"bloque": "Efectivo", "linea": etiqueta}
        for col in col_labels:
            fila[col] = np.nan

        # Normalizamos mayúsculas para asegurar match
        ent_upper = entidad.upper()
        cta_upper = cuenta.upper()
        
        if not df_ultimos.empty:
            df_cta = df_ultimos[
                (df_ultimos["entidad"].str.upper() == ent_upper) & 
                (df_ultimos["cuenta"].str.upper() == cta_upper)
            ]
        else:
            df_cta = pd.DataFrame()
        
        if not df_cta.empty:
            # Aseguramos unicidad por periodo
            df_cta = df_cta.groupby("periodo", as_index=False)["saldo"].last()

            s = df_cta.set_index("periodo")["saldo"].sort_index()
            
            # Reindexamos al rango completo desde el primer dato disponible para asegurar ffill correcto
            if not s.empty:
                min_p_data = s.index.min()
                start_p_req = periodos[0]
                
                # Si hay datos anteriores al rango solicitado, creamos un rango puente
                if min_p_data < start_p_req:
                    full_range = pd.period_range(start=min_p_data, end=periodos[-1], freq=freq)
                    s_full = s.reindex(full_range, method="ffill")
                    # Ahora recortamos al rango solicitado
                    s_final = s_full.reindex(periodos) # Ya tiene valores, no necesita ffill aquí
                else:
                    # Los datos empiezan dentro o después del rango solicitado
                    s_final = s.reindex(periodos, method="ffill")
            else:
                s_final = pd.Series(index=periodos, dtype=float)

            for p, col in zip(periodos, col_labels):
                valor = s_final.get(p, np.nan)
                fila[col] = float(valor) if pd.notna(valor) else np.nan

        filas.append(fila)

    # Fila "Total efectivo"
    fila_total = {"bloque": "Efectivo", "linea": "Total efectivo"}
    for col in col_labels:
        suma = 0.0
        for f in filas:
            # Saltamos la fila de título (que tiene NaN)
            if f["linea"] == "Efectivo": continue
            val = f.get(col, np.nan)
            if pd.notna(val):
                suma += val
        fila_total[col] = suma
    filas.append(fila_total)

    return filas


def calcular_bloque_valores(df: pd.DataFrame, periodos, col_labels, freq="M"):
    """Devuelve una lista de filas (dict) para el bloque Valores."""
    filas = []

    # Fila de título de bloque
    fila_titulo = {"bloque": "Valores", "linea": "Valores"}
    for col in col_labels:
        fila_titulo[col] = np.nan
    filas.append(fila_titulo)

    if not df.empty:
        df_saldos = df.copy()
        df_saldos = df_saldos.sort_values("fecha")
        df_saldos["periodo"] = df_saldos["fecha"].dt.to_period(freq)

        # Último saldo disponible de cada (entidad, cuenta, periodo)
        # LOGICA DIFERENCIADA:
        # - Para cuentas "Indexados" (case-insensitive): tomar último saldo sin filtrar por movimiento
        # - Para otras cuentas de VALORES: filtrar solo filas donde movimiento="Saldo"
        #   (evita coger filas de Compra/Venta que pueden tener saldo 0 o incorrecto)
        
        # Primero, separamos los datos según el tipo de cuenta
        if "cuenta" in df_saldos.columns:
            # Crear máscara para cuentas "Indexados" (case-insensitive)
            mask_indexados = df_saldos["cuenta"].astype(str).str.upper().str.contains("INDEXADOS", na=False)
            
            df_indexados = df_saldos[mask_indexados].copy()
            df_otros = df_saldos[~mask_indexados].copy()
            
            # Para Indexados: usar todos los registros (sin filtrar por movimiento)
            df_indexados_validos = df_indexados
            
            # Para otros (VALORES): filtrar por movimiento="Saldo"
            if not df_otros.empty and "movimiento" in df_otros.columns:
                mask_saldo = df_otros["movimiento"].astype(str).str.upper() == "SALDO"
                df_otros_validos = df_otros[mask_saldo].copy()
                
                if df_otros_validos.empty:
                    # Fallback: si no hay "Saldo", usar todo
                    df_otros_validos = df_otros
            else:
                df_otros_validos = df_otros
            
            # Combinar ambos DataFrames
            df_saldos_validos = pd.concat([df_indexados_validos, df_otros_validos], ignore_index=True)
        else:
            # Si no hay columna "cuenta", usar todo sin filtrar
            df_saldos_validos = df_saldos
             
        df_ultimos = (
            df_saldos_validos.groupby(["entidad", "cuenta", "periodo"], as_index=False)
            .last()[["entidad", "cuenta", "periodo", "saldo"]]
        )
    else:
        df_ultimos = pd.DataFrame(columns=["entidad", "cuenta", "periodo", "saldo"])

    for etiqueta, (entidad, cuenta) in CUENTAS_VALORES.items():
        fila = {"bloque": "Valores", "linea": etiqueta}
        for col in col_labels:
            fila[col] = np.nan

        # Normalizamos mayúsculas para asegurar match
        ent_upper = entidad.upper()
        cta_upper = cuenta.upper()
        
        # Filtramos usando upper también en el DF por si acaso
        if not df_ultimos.empty:
            df_cta = df_ultimos[
                (df_ultimos["entidad"].str.upper() == ent_upper) & 
                (df_ultimos["cuenta"].str.upper() == cta_upper)
            ]
        else:
            df_cta = pd.DataFrame()
        
        if not df_cta.empty:
            # Aseguramos unicidad por periodo (por si hay duplicados por mayúsculas/minúsculas)
            df_cta = df_cta.groupby("periodo", as_index=False)["saldo"].last()
            
            s = df_cta.set_index("periodo")["saldo"].sort_index()
            
            # Reindexamos al rango completo desde el primer dato disponible para asegurar ffill correcto
            if not s.empty:
                min_p_data = s.index.min()
                start_p_req = periodos[0]
                
                if min_p_data < start_p_req:
                    full_range = pd.period_range(start=min_p_data, end=periodos[-1], freq=freq)
                    s_full = s.reindex(full_range, method="ffill")
                    s_final = s_full.reindex(periodos)
                else:
                    s_final = s.reindex(periodos, method="ffill")
            else:
                s_final = pd.Series(index=periodos, dtype=float)

            for p, col in zip(periodos, col_labels):
                valor = s_final.get(p, np.nan)
                fila[col] = float(valor) if pd.notna(valor) else np.nan

        filas.append(fila)

    # Fila "Total Valores"
    fila_total = {"bloque": "Valores", "linea": "Total Valores"}
    for col in col_labels:
        suma = 0.0
        for f in filas:
            if f["linea"] == "Valores": continue
            val = f.get(col, np.nan)
            if pd.notna(val):
                suma += val
        fila_total[col] = suma
    filas.append(fila_total)

    return filas


def calcular_bloque_ingresos(df: pd.DataFrame, periodos, col_labels, freq="M"):
    """Devuelve filas para el bloque de Ingresos (suma por periodo)."""
    filas = []

    fila_titulo = {"bloque": "Ingresos", "linea": "Ingresos"}
    for col in col_labels:
        fila_titulo[col] = np.nan
    filas.append(fila_titulo)

    if not df.empty:
        df2 = df.copy()
        df2["periodo"] = df2["fecha"].dt.to_period(freq)
    else:
        df2 = pd.DataFrame(columns=["fecha", "importe", "periodo", "entidad", "cuenta", "categoria"])

    def fila_ingresos_por_cuenta(etiqueta, entidad, cuenta, cat_nomina="Nómina"):
        if df2.empty:
            s = pd.Series()
        else:
            mask = (
                (df2["entidad"] == entidad)
                & (df2["cuenta"] == cuenta)
                & (df2["categoria"] == cat_nomina)
            )
            df_filt = df2[mask]
            s = df_filt.groupby("periodo")["importe"].sum() if not df_filt.empty else pd.Series()
        
        fila = {"bloque": "Ingresos", "linea": etiqueta}
        for p, col in zip(periodos, col_labels):
            valor = s.get(p, 0.0)
            fila[col] = float(valor)
        return fila

    # a) JCC -> (ING – Cuenta nómina) + (PLUXEE - Pluxee)
    # 1. ING
    fila_ing_jcc = fila_ingresos_por_cuenta("JCC_ING", "ING", "Cuenta nómina")
    # 2. PLUXEE
    fila_pluxee_jcc = fila_ingresos_por_cuenta("JCC_PLUXEE", "PLUXEE", "Pluxee")
    
    # Sumar ambas en una sola fila "JCC"
    fila_jcc = {"bloque": "Ingresos", "linea": "JCC"}
    for col in col_labels:
        val_ing = fila_ing_jcc.get(col, 0.0)
        val_pluxee = fila_pluxee_jcc.get(col, 0.0)
        fila_jcc[col] = val_ing + val_pluxee
        
    filas.append(fila_jcc)

    # b) EMLL -> CAIXABANK – Bankia
    filas.append(fila_ingresos_por_cuenta("EMLL", "CAIXABANK", "Bankia"))

    # c) Otros ingresos
    if not df2.empty:
        mask_otros = (
            ((df2["entidad"] == "ING") & (df2["cuenta"] == "Cuenta nómina"))
            | ((df2["entidad"] == "CAIXABANK") & (df2["cuenta"] == "Bankia"))
        ) & (df2["categoria"].isin(CATS_OTROS_INGRESOS))

        df_otros = df2[mask_otros]
        s_otros = (
            df_otros.groupby("periodo")["importe"].sum() if not df_otros.empty else pd.Series()
        )
    else:
        s_otros = pd.Series()

    fila_otros = {"bloque": "Ingresos", "linea": "Otros ingresos"}
    for p, col in zip(periodos, col_labels):
        valor = s_otros.get(p, 0.0)
        fila_otros[col] = float(valor)
    filas.append(fila_otros)

    # Fila "Total ingresos"
    fila_total = {"bloque": "Ingresos", "linea": "Total ingresos"}
    for col in col_labels:
        suma = 0.0
        for f in filas:
            if f["linea"] == "Ingresos": continue
            val = f.get(col, 0.0)
            if pd.notna(val):
                suma += val
        fila_total[col] = suma
    filas.append(fila_total)

    return filas


def calcular_bloque_gastos_diarios(df: pd.DataFrame, periodos, col_labels, freq="M"):
    """Devuelve filas para el bloque de Gastos diarios (suma por periodo)."""
    filas = []

    fila_titulo = {"bloque": "Gastos diarios", "linea": "Gastos diarios"}
    for col in col_labels:
        fila_titulo[col] = np.nan
    filas.append(fila_titulo)

    if not df.empty:
        df2 = df.copy()
        df2["periodo"] = df2["fecha"].dt.to_period(freq)
    else:
        df2 = pd.DataFrame(columns=["fecha", "importe", "periodo", "categoria"])

    filas_categorias = []

    for categoria in CATEGORIAS_GASTOS_DIARIOS:
        if not df2.empty:
            df_cat = df2[df2["categoria"] == categoria]
            s = df_cat.groupby("periodo")["importe"].sum() if not df_cat.empty else pd.Series()
        else:
            s = pd.Series()

        fila = {"bloque": "Gastos diarios", "linea": categoria}
        for p, col in zip(periodos, col_labels):
            valor = s.get(p, 0.0)
            fila[col] = float(valor)
        filas.append(fila)
        filas_categorias.append(fila)

    # Fila "Total gastos diarios"
    fila_total = {"bloque": "Gastos diarios", "linea": "Total gastos diarios"}
    for col in col_labels:
        suma = 0.0
        for fila_cat in filas_categorias:
            valor = fila_cat.get(col, 0.0)
            if pd.notna(valor):
                suma += float(valor)
        fila_total[col] = suma
    filas.append(fila_total)

    return filas


def calcular_bloque_gastos_extra(df: pd.DataFrame, periodos, col_labels, freq="M"):
    """Devuelve filas para los bloques de Gastos financieros y Gastos extraordinarios (suma por periodo)."""
    filas = []

    if not df.empty:
        df2 = df.copy()
        df2["periodo"] = df2["fecha"].dt.to_period(freq)
    else:
        df2 = pd.DataFrame(columns=["fecha", "importe", "periodo", "categoria"])

    # ============================================
    # BLOQUE 1: GASTOS FINANCIEROS (contiene Hipoteca)
    # ============================================
    fila_titulo_fin = {"bloque": "Gastos financieros", "linea": "Gastos financieros"}
    for col in col_labels:
        fila_titulo_fin[col] = np.nan
    filas.append(fila_titulo_fin)

    filas_financieros = []
    for categoria in CATEGORIAS_GASTOS_FINANCIEROS:
        if not df2.empty:
            df_cat = df2[df2["categoria"] == categoria]
            s = df_cat.groupby("periodo")["importe"].sum() if not df_cat.empty else pd.Series()
        else:
            s = pd.Series()

        fila = {"bloque": "Gastos financieros", "linea": categoria}
        for p, col in zip(periodos, col_labels):
            valor = s.get(p, 0.0)
            fila[col] = float(valor)
        filas.append(fila)
        filas_financieros.append(fila)

    # Fila "Total gastos financieros"
    fila_total_fin = {"bloque": "Gastos financieros", "linea": "Total gastos financieros"}
    for col in col_labels:
        suma = 0.0
        for fila_cat in filas_financieros:
            valor = fila_cat.get(col, 0.0)
            if pd.notna(valor):
                suma += float(valor)
        fila_total_fin[col] = suma
    filas.append(fila_total_fin)

    # ============================================
    # BLOQUE 2: GASTOS EXTRAORDINARIOS (otros gastos no recurrentes)
    # ============================================
    fila_titulo_extra = {"bloque": "Gastos extraordinarios", "linea": "Gastos extraordinarios"}
    for col in col_labels:
        fila_titulo_extra[col] = np.nan
    filas.append(fila_titulo_extra)

    filas_extraordinarios = []
    for categoria in CATEGORIAS_OTROS_GASTOS_EXTRA:
        if not df2.empty:
            df_cat = df2[df2["categoria"] == categoria]
            s = df_cat.groupby("periodo")["importe"].sum() if not df_cat.empty else pd.Series()
        else:
            s = pd.Series()

        fila = {"bloque": "Gastos extraordinarios", "linea": categoria}
        for p, col in zip(periodos, col_labels):
            valor = s.get(p, 0.0)
            fila[col] = float(valor)
        filas.append(fila)
        filas_extraordinarios.append(fila)

    # Fila "Total gastos extraordinarios"
    fila_total_extra = {"bloque": "Gastos extraordinarios", "linea": "Total gastos extraordinarios"}
    for col in col_labels:
        suma = 0.0
        for fila_cat in filas_extraordinarios:
            valor = fila_cat.get(col, 0.0)
            if pd.notna(valor):
                suma += float(valor)
        fila_total_extra[col] = suma
    filas.append(fila_total_extra)

    return filas


def calcular_bloque_ingresos_pasivos(df: pd.DataFrame, periodos, col_labels, freq="M"):
    """Devuelve filas para el bloque de Ingresos pasivos (Dividendos, Intereses)."""
    filas = []

    fila_titulo = {"bloque": "Ingresos pasivos", "linea": "Ingresos pasivos"}
    for col in col_labels:
        fila_titulo[col] = np.nan
    filas.append(fila_titulo)

    if not df.empty:
        df2 = df.copy()
        df2["periodo"] = df2["fecha"].dt.to_period(freq)
    else:
        df2 = pd.DataFrame(columns=["fecha", "importe", "periodo", "categoria", "movimiento"])

    # Conceptos solicitados
    conceptos = ["Dividendos", "Intereses"]

    for concepto in conceptos:
        if not df2.empty:
            # Filtramos por la columna 'movimiento'
            mask = df2["movimiento"] == concepto
            s = df2[mask].groupby("periodo")["importe"].sum() if not df2[mask].empty else pd.Series()
        else:
            s = pd.Series()

        fila = {"bloque": "Ingresos pasivos", "linea": concepto}
        for p, col in zip(periodos, col_labels):
            valor = s.get(p, 0.0)
            fila[col] = float(valor)
        filas.append(fila)

    # Fila "Total ingresos pasivos"
    fila_total = {"bloque": "Ingresos pasivos", "linea": "Total ingresos pasivos"}
    for col in col_labels:
        suma = 0.0
        for f in filas:
            if f["linea"] == "Ingresos pasivos": continue
            val = f.get(col, 0.0)
            if pd.notna(val):
                suma += val
        fila_total[col] = suma
    filas.append(fila_total)

    return filas


def calcular_bloque_metricas(filas_previas: list, col_labels):
    """
    Calcula métricas del periodo:
      - Tasa ahorro (%)
      - % Ingresos pasivos
      - Gastos fijos
      - Gastos variables
      - Gastos extraordinarios (financieros + otros extraordinarios)
      - Gastos totales (fijos + variables + extraordinarios)
    """
    filas = []
    fila_titulo = {"bloque": "Métricas periodo", "linea": "Métricas periodo"}
    for col in col_labels: fila_titulo[col] = np.nan
    filas.append(fila_titulo)
    
    cats_fijos = ["Comunidad", "Impuestos", "Internet y teléfono", "Seguros", "Electricidad"]

    # Helpers
    def get_val(linea_name, col):
        for f in filas_previas:
            if f["linea"] == linea_name:
                return f.get(col, 0.0)
        return 0.0
        
    def sum_lines(lineas_names, col):
        s = 0.0
        for f in filas_previas:
            if f["linea"] in lineas_names:
                val = f.get(col, 0.0)
                if pd.notna(val): s += val
        return s

    fila_ahorro_sueldo = {"bloque": "Métricas periodo", "linea": "Ahorro sobre sueldo"}
    fila_ahorro_liquido = {"bloque": "Métricas periodo", "linea": "Total ahorro líquido"}
    fila_tasa = {"bloque": "Métricas periodo", "linea": "Tasa ahorro (%)"}
    fila_pct_pasivos = {"bloque": "Métricas periodo", "linea": "% Ingresos pasivos"}
    fila_fijos = {"bloque": "Métricas periodo", "linea": "Gastos fijos"}
    fila_variables = {"bloque": "Métricas periodo", "linea": "Gastos variables"}
    fila_extraordinarios = {"bloque": "Métricas periodo", "linea": "Gastos extraordinarios"}
    fila_totales = {"bloque": "Métricas periodo", "linea": "Gastos totales"}

    for col in col_labels:
        ingresos = get_val("Total ingresos", col)
        gastos_diarios = get_val("Total gastos diarios", col)
        gastos_financieros = get_val("Total gastos financieros", col)
        gastos_extra = get_val("Total gastos extraordinarios", col)
        ingresos_pasivos = get_val("Total ingresos pasivos", col)
        
        # Gastos extraordinarios totales = financieros + otros extraordinarios
        gastos_extraordinarios_total = gastos_financieros + gastos_extra
        fila_extraordinarios[col] = gastos_extraordinarios_total
        
        # Ahorro sobre sueldo: Ingresos - Gastos (gastos son negativos, así que sumamos)
        ahorro_sueldo = ingresos + gastos_diarios + gastos_extraordinarios_total
        fila_ahorro_sueldo[col] = ahorro_sueldo
        
        # Total ahorro líquido: Ahorro sobre sueldo + Ingresos pasivos
        ahorro_liquido = ahorro_sueldo + ingresos_pasivos
        fila_ahorro_liquido[col] = ahorro_liquido

        # Gastos fijos
        fijos = sum_lines(cats_fijos, col)
        fila_fijos[col] = fijos
        
        # Gastos variables
        variables = gastos_diarios - fijos
        fila_variables[col] = variables
        
        # Gastos totales = fijos + variables + extraordinarios
        # Nota: fijos y variables son negativos, extraordinarios también
        gastos_totales = fijos + variables + gastos_extraordinarios_total
        fila_totales[col] = gastos_totales
        
        # Tasa ahorro: (1 - (-Total gastos) / Total Ingresos) * 100
        # Nota: gastos son negativos en la BBDD
        if ingresos != 0:
            tasa = 1 - ((-gastos_diarios - gastos_extraordinarios_total) / ingresos)
        else:
            tasa = 0.0
        fila_tasa[col] = tasa * 100
        
        # % Ingresos pasivos: (Total ingresos pasivos / (Total ingresos + Total ingresos pasivos)) * 100
        total_ing = ingresos + ingresos_pasivos
        if total_ing != 0:
            pct_pas = ingresos_pasivos / total_ing
        else:
            pct_pas = 0.0
        fila_pct_pasivos[col] = pct_pas * 100

    filas.extend([
        fila_ahorro_sueldo,
        fila_ahorro_liquido,
        fila_tasa, 
        fila_pct_pasivos, 
        fila_fijos, 
        fila_variables,
        fila_extraordinarios,
        fila_totales
    ])
    return filas


def calcular_bloque_resumen_patrimonial(filas_previas: list, col_labels, df_mov: pd.DataFrame, periodos, freq="M"):
    """
    Calcula el bloque 'Resumen por periodo' basándose en los datos ya calculados.
    Estructura:
      - Cuentas de efectivo (Total efectivo)
      - Fondos (Indexa + Inbestme)
      - Valores (Selfbank + ING + IB)
      - Criptos (Billetera + Coinbase)
      - Hipoteca (Suma del concepto hipoteca - Gasto)
      - Activos líquidos (Efectivo + Fondos + Valores + Criptos) -> SIN Hipoteca
      - Deudas (Saldo de categoria "Deuda" en la BBDD)
      - Incremento patrimonio periodo
      - Total patrimonio (Activos - Deudas)
    """
    filas = []
    
    # Fila de título
    fila_titulo = {"bloque": "Resumen por periodo", "linea": "Resumen por periodo"}
    for col in col_labels: fila_titulo[col] = np.nan
    filas.append(fila_titulo)

    # Helper para buscar valor en filas previas
    def get_val(linea_name, col):
        for f in filas_previas:
            if f["linea"] == linea_name:
                return f.get(col, 0.0)
        return 0.0

    # Helper para sumar varias líneas (SOLO del bloque "Valores")
    def sum_lines(lineas_names, col):
        s = 0.0
        for f in filas_previas:
            # IMPORTANTE: Solo sumar del bloque "Valores", no de "PyG Inversiones"
            # para evitar duplicar valores cuando los nombres de línea coinciden
            if f.get("bloque") == "Valores" and f["linea"] in lineas_names:
                val = f.get(col, 0.0)
                if pd.notna(val): s += val
        return s

    # Definición de grupos
    gr_fondos = ["INDEXA - Indexados", "INBESTME - Indexados"]
    gr_valores = ["SELFBANK - Valores", "ING - Valores", "IB - Valores"]
    gr_criptos = ["BILLETERA - Criptos", "COINBASE - Criptos"]

    # Construimos las filas
    fila_efectivo = {"bloque": "Resumen por periodo", "linea": "Cuentas de efectivo"}
    fila_fondos = {"bloque": "Resumen por periodo", "linea": "Fondos"}
    fila_valores = {"bloque": "Resumen por periodo", "linea": "Valores"}
    fila_criptos = {"bloque": "Resumen por periodo", "linea": "Criptos"}
    fila_hipoteca_gasto = {"bloque": "Resumen por periodo", "linea": "Hipoteca"}
    fila_activos = {"bloque": "Resumen por periodo", "linea": "Activos líquidos"}
    fila_deudas = {"bloque": "Resumen por periodo", "linea": "Deudas"}
    fila_patrimonio = {"bloque": "Resumen por periodo", "linea": "Total patrimonio"}
    fila_incremento = {"bloque": "Resumen por periodo", "linea": "Incremento patrimonio periodo"}

    for col in col_labels:
        # 1. Cuentas de efectivo
        val_efectivo = get_val("Total efectivo", col)
        fila_efectivo[col] = val_efectivo

        # 2. Fondos
        val_fondos = sum_lines(gr_fondos, col)
        fila_fondos[col] = val_fondos

        # 3. Valores
        val_valores = sum_lines(gr_valores, col)
        fila_valores[col] = val_valores

        # 4. Criptos
        val_criptos = sum_lines(gr_criptos, col)
        fila_criptos[col] = val_criptos

        # 5. Hipoteca (Gasto)
        val_hipoteca = get_val("Hipoteca", col)
        fila_hipoteca_gasto[col] = val_hipoteca

        # 6. Activos líquidos (SIN Hipoteca)
        val_activos = val_efectivo + val_fondos + val_valores + val_criptos
        fila_activos[col] = val_activos

    # 7. Deudas (Último importe donde categoria = "Deuda")
    # Calculamos las deudas desde la BBDD
    if not df_mov.empty:
        # Filtro case-insensitive para categoria
        df_deudas = df_mov[df_mov["categoria"].str.upper() == "DEUDA"].copy()
        df_deudas = df_deudas.sort_values("fecha")
        df_deudas["periodo"] = df_deudas["fecha"].dt.to_period(freq)
        
        # Último importe disponible de cada periodo
        df_deudas_ultimos = (
            df_deudas.groupby(["periodo"], as_index=False)
            .last()[["periodo", "importe"]]
        )
        
        if not df_deudas_ultimos.empty:
            s_deudas = df_deudas_ultimos.set_index("periodo")["importe"].sort_index()
            
            # Forward-fill robusto usando rango completo si es necesario
            min_p_data = s_deudas.index.min()
            start_p_req = periodos[0]
            
            if min_p_data < start_p_req:
                full_range = pd.period_range(start=min_p_data, end=periodos[-1], freq=freq)
                s_deudas_full = s_deudas.reindex(full_range, method="ffill")
                s_deudas_final = s_deudas_full.reindex(periodos)
            else:
                s_deudas_final = s_deudas.reindex(periodos, method="ffill")
            
            for p, col in zip(periodos, col_labels):
                valor = s_deudas_final.get(p, 0.0)
                fila_deudas[col] = float(valor) if pd.notna(valor) else 0.0
        else:
            for col in col_labels:
                fila_deudas[col] = 0.0
    else:
        for col in col_labels:
            fila_deudas[col] = 0.0

    # 8. Total patrimonio
    # Activos - Deudas
    for col in col_labels:
        val_activos = fila_activos[col]
        val_deudas = fila_deudas[col]
        fila_patrimonio[col] = val_activos - val_deudas

    # 9. Incremento patrimonio periodo
    # Diferencia con el anterior
    
    for i, col in enumerate(col_labels):
        current_val = fila_patrimonio[col]
        if i == 0:
            fila_incremento[col] = np.nan
        else:
            prev_col = col_labels[i-1]
            prev_val = fila_patrimonio[prev_col]
            fila_incremento[col] = current_val - prev_val

    filas.extend([
        fila_efectivo,
        fila_fondos,
        fila_valores,
        fila_criptos,
        fila_hipoteca_gasto,
        fila_activos,
        fila_deudas,
        fila_incremento,
        fila_patrimonio
    ])

    return filas


# -----------------------------
# Grupos de inversión para PyG
# -----------------------------
# CAMBIO: Ahora se desglosa por ENTIDAD individual en lugar de por tipo de cuenta
GRUPOS_INVERSION = {
    "INDEXA - Indexados": [("INDEXA", "INDEXADOS")],
    "INBESTME - Indexados": [("INBESTME", "INDEXADOS")],
    "SELFBANK - Valores": [("SELFBANK", "VALORES"), ("SELFBANK", "Cuenta bolsa")],
    "ING - Valores": [("ING", "VALORES"), ("ING", "Broker ING")],
    "IB - Valores": [("IB", "VALORES"), ("IB", "Interactive Brokers")],
    "MYINVESTOR - Valores": [("MY", "VALORES"), ("MY", "Mynvestor")],
    "BILLETERA - Criptos": [("BILLETERA", "Cripto")],
    "COINBASE - Criptos": [("COINBASE", "Cripto"), ("COINBASE", "Coinbase")],
}

def calcular_bloque_pyg_inversiones(df: pd.DataFrame, periodos, col_labels, freq="M"):
    """
    Calcula el bloque PyG Inversiones.
    
    Formula diferenciada por tipo:
    - Indexados: PyG = V_final - V_inicial - Flujos_Netos (Aportaciones/Retiradas)
    - Valores/Criptos: PyG = (V_final - V_inicial) - Compras + Ventas
      * Se asume que 'Compra' y 'Venta' tienen importe positivo en la BBDD.
    """
    filas = []

    # Fila de título
    fila_titulo = {"bloque": "PyG Inversiones", "linea": "PyG Inversiones"}
    for col in col_labels: fila_titulo[col] = np.nan
    filas.append(fila_titulo)

    if df.empty:
        # Retornar vacio si no hay datos
        for grupo in GRUPOS_INVERSION.keys():
            f = {"bloque": "PyG Inversiones", "linea": grupo}
            for col in col_labels: f[col] = 0.0
            filas.append(f)
        
        # Total
        f_total = {"bloque": "PyG Inversiones", "linea": "Total PyG Inversiones"}
        for col in col_labels: f_total[col] = 0.0
        filas.append(f_total)
        return filas

    # Preparamos DF
    df_inv = df.copy()
    df_inv["periodo"] = df_inv["fecha"].dt.to_period(freq)
    # Normalizar nombres para evitar duplicados por mayusculas/minusculas
    df_inv["entidad"] = df_inv["entidad"].astype(str).str.upper().str.strip()
    df_inv["cuenta"] = df_inv["cuenta"].astype(str).str.upper().str.strip()
    
    # Necesitamos saldos a cierre de cada periodo para V_final y V_inicial
    # LOGICA DE FILTRADO DE SALDOS (Igual que en calcular_bloque_valores):
    # - Indexados: Usamos todos los registros (o lo que haya)
    # - Valores/Criptos: Solo usamos filas donde movimiento="Saldo"
    
    df_saldos_source = df_inv.copy()
    
    # Separar Indexados de Otros
    mask_indexados = df_saldos_source["cuenta"].str.contains("INDEXADOS", na=False)
    df_idx = df_saldos_source[mask_indexados].copy()
    df_others = df_saldos_source[~mask_indexados].copy()
    
    # Filtrar Otros para que solo tengan movimiento="Saldo"
    if not df_others.empty:
        mask_saldo = df_others["movimiento"].astype(str).str.upper() == "SALDO"
        df_others = df_others[mask_saldo]
        
    # Recombinar
    df_saldos_filtered = pd.concat([df_idx, df_others], ignore_index=True)
    
    df_saldos = (
        df_saldos_filtered.sort_values("fecha")
        .groupby(["entidad", "cuenta", "periodo"], as_index=False)["saldo"]
        .last()
    )
    
    # Flujos GENERALES (Net Flows: Aportaciones - Retiradas)
    # EXCLUIR movimientos internos que no son capital flow (compra/venta activos, dividendos, etc)
    # Palabras clave a EXCLUIR para calcular "Net New Money":
    non_flow_keywords = ["COMPRA", "VENTA", "DIVIDENDO", "INTERES", "VALORACI", "SALDO", "CUSTODIA", "COMISION", "IMPUESTO", "CANJE", "CUPON"]
    
    def is_non_flow(mov_str):
        m = str(mov_str).upper()
        return any(k in m for k in non_flow_keywords)
        
    mask_non_flow = df_inv["movimiento"].apply(is_non_flow)
    df_flujos_source = df_inv[~mask_non_flow]

    df_flujos = (
        df_flujos_source.groupby(["entidad", "cuenta", "periodo"], as_index=False)["importe"]
        .sum()
    )

    # Compras (para Valores/Criptos legacy logic - aunque ahora usaremos flujos principalmente)
    # Filtramos por movimiento="Compra" (case insensitive por si acaso)
    mask_compras = df_inv["movimiento"].astype(str).str.upper() == "COMPRA"
    df_compras = (
        df_inv[mask_compras]
        .groupby(["entidad", "cuenta", "periodo"], as_index=False)["importe"]
        .sum()
    )

    # Ventas (para Valores/Criptos legacy logic)
    mask_ventas = df_inv["movimiento"].astype(str).str.upper() == "VENTA"
    df_ventas = (
        df_inv[mask_ventas]
        .groupby(["entidad", "cuenta", "periodo"], as_index=False)["importe"]
        .sum()
    )
    
    # Identificar todas las cuentas únicas en los grupos
    # NOTA: Ahora GRUPOS_INVERSION contiene tuplas directamente
    all_accounts = []
    for cuentas_tuplas in GRUPOS_INVERSION.values():
        for tupla in cuentas_tuplas:
            all_accounts.append(tupla)
    
    # Rango completo para reindexar
    full_period_range = periodos 
    
    cache_saldos = {}   # (ent, cta) -> Series con index periodos
    cache_flujos = {}   # (ent, cta) -> Series con index periodos
    cache_compras = {}  # (ent, cta) -> Series con index periodos
    cache_ventas = {}   # (ent, cta) -> Series con index periodos
    
    for ent, cta in set(all_accounts):
        # Normalizar a mayúsculas para compatibilidad con df que ya está en upper
        ent_upper = str(ent).upper()
        cta_upper = str(cta).upper()
        
        # Saldos
        mask_s = (df_saldos["entidad"] == ent_upper) & (df_saldos["cuenta"] == cta_upper)
        df_s = df_saldos[mask_s].set_index("periodo")["saldo"].sort_index()
        if not df_s.empty:
            min_p = min(df_s.index.min(), full_period_range[0])
            max_p = full_period_range[-1]
            rng_cover = pd.period_range(min_p, max_p, freq=freq)
            s_ffilled = df_s.reindex(rng_cover, method="ffill").fillna(0.0)
            cache_saldos[(ent, cta)] = s_ffilled.reindex(full_period_range).fillna(0.0)
        else:
            cache_saldos[(ent, cta)] = pd.Series(0.0, index=full_period_range)
            
        # Flujos (Net New Money filtered)
        mask_f = (df_flujos["entidad"] == ent_upper) & (df_flujos["cuenta"] == cta_upper)
        df_f = df_flujos[mask_f].set_index("periodo")["importe"].sort_index()
        cache_flujos[(ent, cta)] = df_f.reindex(full_period_range, fill_value=0.0)

        # Compras
        mask_c = (df_compras["entidad"] == ent_upper) & (df_compras["cuenta"] == cta_upper)
        df_c = df_compras[mask_c].set_index("periodo")["importe"].sort_index()
        cache_compras[(ent, cta)] = df_c.reindex(full_period_range, fill_value=0.0)

        # Ventas
        mask_v = (df_ventas["entidad"] == ent_upper) & (df_ventas["cuenta"] == cta_upper)
        df_v = df_ventas[mask_v].set_index("periodo")["importe"].sort_index()
        cache_ventas[(ent, cta)] = df_v.reindex(full_period_range, fill_value=0.0)

    # Calcular PyG por grupo (ahora cada grupo es una entidad individual)
    for nombre_entidad, cuentas_tuplas in GRUPOS_INVERSION.items():
        fila = {"bloque": "PyG Inversiones", "linea": nombre_entidad}
        
        # Determinar lógica de cálculo por tipo:
        # - INDEXADOS y CRIPTOS: usan Flujos Netos (PyG = V_final - V_inicial - Flujos)
        # - VALORES: usan Compras/Ventas separadas (PyG = V_final - V_inicial - Compras + Ventas)
        #   PERO si agrupamos cuenta efectivo + valores, SIEMPRE usamos lógica de Flujos Netos (Aportaciones).
        
        es_indexado = any("INDEXADOS" in cta.upper() for (ent, cta) in cuentas_tuplas)
        es_cripto = any("CRIPTO" in cta.upper() for (ent, cta) in cuentas_tuplas)
        
        # Brokers con cuenta efectivo + valores
        ent_upper = nombre_entidad.upper()
        es_broker_completo = any(x in ent_upper for x in ["MYINVESTOR", "IB", "ING", "SELFBANK"])
        
        usa_flujos = es_indexado or es_cripto or es_broker_completo
        
        # target_tuples ya son las tuplas directamente
        target_tuples = cuentas_tuplas
        
        for i, p in enumerate(periodos):
            col = col_labels[i]
            
            if i == 0:
                # Primer periodo del rango: no tenemos anterior para calcular variación
                fila[col] = np.nan
                continue
            
            p_actual = p
            p_anterior = periodos[i-1]
            
            pyg_total = 0.0
            for ent, cta in target_tuples:
                s_saldos = cache_saldos.get((ent, cta))
                
                v_final = s_saldos.get(p_actual, 0.0)
                v_inicial = s_saldos.get(p_anterior, 0.0)
                
                # Calcular PyG del periodo
                if usa_flujos:
                    # Para Indexados y Criptos: PyG = (V_final - V_inicial) - Flujos_Netos
                    # Flujos_Netos = suma de todos los importes (positivos = entradas, negativos = salidas)
                    s_flujos = cache_flujos.get((ent, cta))
                    flujo = s_flujos.get(p_actual, 0.0)
                    pyg = (v_final - v_inicial) - flujo
                else:
                    # Para Valores: PyG = (V_final - V_inicial) - Compras + Ventas
                    s_compras = cache_compras.get((ent, cta))
                    s_ventas = cache_ventas.get((ent, cta))
                    
                    compra = s_compras.get(p_actual, 0.0)
                    venta = s_ventas.get(p_actual, 0.0)
                    
                    pyg = (v_final - v_inicial) - compra + venta
                
                pyg_total += pyg
            
            fila[col] = pyg_total
            
        filas.append(fila)

    # Fila Total
    fila_total = {"bloque": "PyG Inversiones", "linea": "Total PyG Inversiones"}
    for col in col_labels:
        suma = 0.0
        for f in filas:
            if f["linea"] == "PyG Inversiones": continue # Skip titulo
            val = f.get(col, np.nan)
            if pd.notna(val): suma += val
        fila_total[col] = suma
    filas.append(fila_total)

    return filas

def calcular_bloque_pyg_desde_cartera(df_mov: pd.DataFrame, periodos, col_labels, freq="M"):
    """
    Calcula el bloque PyG Inversiones combinando:
    - VALORES y CRIPTOS: desde la tabla de posiciones (Cartera_JCC)
    - INDEXADOS: desde movimientos (lógica de flujos)
    
    Agrupa por broker_exchange para mostrar el desglose.
    """
    filas = []
    
    # Fila de título
    fila_titulo = {"bloque": "PyG Inversiones", "linea": "PyG Inversiones"}
    for col in col_labels: 
        fila_titulo[col] = np.nan
    filas.append(fila_titulo)
    
    # =========================================================================
    # PARTE 1: INDEXADOS (desde movimientos, lógica de flujos)
    # =========================================================================
    GRUPOS_INDEXADOS = {
        "INDEXA - Indexados": [("INDEXA", "INDEXADOS")],
        "INBESTME - Indexados": [("INBESTME", "INDEXADOS")],
    }
    
    if not df_mov.empty:
        df_inv = df_mov.copy()
        df_inv["periodo"] = df_inv["fecha"].dt.to_period(freq)
        df_inv["entidad"] = df_inv["entidad"].astype(str).str.upper().str.strip()
        df_inv["cuenta"] = df_inv["cuenta"].astype(str).str.upper().str.strip()
        
        # Filtrar solo cuentas de indexados
        mask_idx = df_inv["cuenta"].str.contains("INDEXADOS", na=False)
        df_idx = df_inv[mask_idx].copy()
        
        if not df_idx.empty:
            # Saldos
            df_saldos = (
                df_idx.sort_values("fecha")
                .groupby(["entidad", "cuenta", "periodo"], as_index=False)["saldo"]
                .last()
            )
            
            # Flujos (todos los importes)
            df_flujos = (
                df_idx.groupby(["entidad", "cuenta", "periodo"], as_index=False)["importe"]
                .sum()
            )
            
            # Cache por cuenta
            cache_saldos_idx = {}
            cache_flujos_idx = {}
            
            all_idx_accounts = []
            for cuentas in GRUPOS_INDEXADOS.values():
                all_idx_accounts.extend(cuentas)
            
            for ent, cta in set(all_idx_accounts):
                ent_upper = str(ent).upper()
                cta_upper = str(cta).upper()
                
                # Saldos
                mask_s = (df_saldos["entidad"] == ent_upper) & (df_saldos["cuenta"] == cta_upper)
                df_s = df_saldos[mask_s].set_index("periodo")["saldo"].sort_index()
                if not df_s.empty:
                    min_p = min(df_s.index.min(), periodos[0])
                    max_p = periodos[-1]
                    rng = pd.period_range(min_p, max_p, freq=freq)
                    s_ff = df_s.reindex(rng, method="ffill").fillna(0.0)
                    cache_saldos_idx[(ent, cta)] = s_ff.reindex(periodos).fillna(0.0)
                else:
                    cache_saldos_idx[(ent, cta)] = pd.Series(0.0, index=periodos)
                
                # Flujos
                mask_f = (df_flujos["entidad"] == ent_upper) & (df_flujos["cuenta"] == cta_upper)
                df_f = df_flujos[mask_f].set_index("periodo")["importe"].sort_index()
                cache_flujos_idx[(ent, cta)] = df_f.reindex(periodos, fill_value=0.0)
            
            # Calcular PyG para cada grupo de indexados
            for nombre_grupo, cuentas_tuplas in GRUPOS_INDEXADOS.items():
                fila = {"bloque": "PyG Inversiones", "linea": nombre_grupo}
                
                for i, p in enumerate(periodos):
                    col = col_labels[i]
                    
                    if i == 0:
                        fila[col] = np.nan
                        continue
                    
                    p_actual = p
                    p_anterior = periodos[i-1]
                    
                    pyg_total = 0.0
                    for ent, cta in cuentas_tuplas:
                        s_saldos = cache_saldos_idx.get((ent, cta))
                        s_flujos = cache_flujos_idx.get((ent, cta))
                        
                        if s_saldos is None:
                            continue
                        
                        v_final = s_saldos.get(p_actual, 0.0)
                        v_inicial = s_saldos.get(p_anterior, 0.0)
                        flujo = s_flujos.get(p_actual, 0.0) if s_flujos is not None else 0.0
                        
                        # PyG = (V_final - V_inicial) - Flujos
                        pyg = (v_final - v_inicial) - flujo
                        pyg_total += pyg
                    
                    fila[col] = pyg_total
                
                filas.append(fila)
    
    # =========================================================================
    # PARTE 2: VALORES Y CRIPTOS (desde tabla de posiciones)
    # =========================================================================
    df_posiciones = get_posiciones_from_db()
    
    if not df_posiciones.empty:
        # Agrupar por broker_exchange
        brokers = df_posiciones['broker_exchange'].dropna().unique()
        
        for broker in sorted(brokers):
            fila = {"bloque": "PyG Inversiones", "linea": f"{broker} - Cartera"}
            df_broker = df_posiciones[df_posiciones['broker_exchange'] == broker]
            
            for i, p in enumerate(periodos):
                col = col_labels[i]
                
                if i == 0:
                    fila[col] = np.nan
                    continue
                
                p_actual = p
                p_anterior = periodos[i-1]
                
                # Convertir periodos a fechas
                if freq == "M":
                    period_end = p_actual.to_timestamp(how="end").date()
                    period_start = p_anterior.to_timestamp(how="end").date()
                else:  # freq == "Y"
                    period_end = date(p_actual.year, 12, 31)
                    period_start = date(p_anterior.year, 12, 31)
                
                # Calcular PyG del periodo para todas las posiciones de este broker
                pyg_periodo = 0.0
                for _, row in df_broker.iterrows():
                    try:
                        pyg = calculate_period_pnl(row, period_start, period_end)
                        pyg_periodo += pyg
                    except Exception:
                        pass
                
                fila[col] = pyg_periodo
            
            filas.append(fila)
    
    # =========================================================================
    # FILA TOTAL
    # =========================================================================
    fila_total = {"bloque": "PyG Inversiones", "linea": "Total PyG Inversiones"}
    for col in col_labels:
        suma = 0.0
        for f in filas:
            if f["linea"] == "PyG Inversiones": 
                continue
            val = f.get(col, np.nan)
            if pd.notna(val): 
                suma += val
        fila_total[col] = suma
    filas.append(fila_total)
    
    return filas

def construir_resumen(
    df_mov: pd.DataFrame, start_ts: pd.Timestamp, end_ts: pd.Timestamp, freq: str
) -> pd.DataFrame:
    """
    Construye el DataFrame final con todos los bloques.
    """
    if df_mov.empty:
        # Aunque esté vacío, intentamos generar la estructura si tenemos fechas
        pass

    # Construimos rango de periodos solicitado por el usuario
    periodos_usuario, col_labels_usuario = construir_rango_periodos(start_ts, end_ts, freq)
    
    # Expandimos el rango para incluir un periodo anterior (para calcular incremento del primer mes)
    if len(periodos_usuario) > 0:
        primer_periodo = periodos_usuario[0]
        # Calculamos el periodo anterior
        if freq == "M":
            periodo_anterior = primer_periodo - 1  # Un mes antes
        else:  # freq == "Y"
            periodo_anterior = primer_periodo - 1  # Un año antes
        
        # Creamos el rango expandido
        periodos_expandido = pd.PeriodIndex([periodo_anterior] + list(periodos_usuario), freq=freq)
        
        # Etiquetas para el rango expandido
        if freq == "M":
            fechas_ts = periodos_expandido.to_timestamp(how="end")
            col_labels_expandido = [ts.strftime("%Y-%m-%d") for ts in fechas_ts]
        else:
            col_labels_expandido = [str(p.year) for p in periodos_expandido]
    else:
        # Si no hay periodos, usamos el rango vacío
        periodos_expandido = periodos_usuario
        col_labels_expandido = col_labels_usuario
    
    # 1. Efectivo (con rango expandido)
    filas_efectivo = calcular_bloque_efectivo(df_mov, periodos_expandido, col_labels_expandido, freq)
    
    # 2. Valores (con rango expandido)
    filas_valores = calcular_bloque_valores(df_mov, periodos_expandido, col_labels_expandido, freq)

    # 3. Ingresos (con rango expandido)
    filas_ingresos = calcular_bloque_ingresos(df_mov, periodos_expandido, col_labels_expandido, freq)

    # 3b. Ingresos pasivos (con rango expandido)
    filas_ingresos_pasivos = calcular_bloque_ingresos_pasivos(df_mov, periodos_expandido, col_labels_expandido, freq)

    # 4. Gastos diarios (con rango expandido)
    filas_gastos_diarios = calcular_bloque_gastos_diarios(df_mov, periodos_expandido, col_labels_expandido, freq)

    # 5. Gastos extraordinarios (con rango expandido)
    filas_gastos_extra = calcular_bloque_gastos_extra(df_mov, periodos_expandido, col_labels_expandido, freq)
    
    # 6. PyG Inversiones
    # Prioridad: usar tabla de posiciones si hay datos, sino usar lógica de movimientos
    df_posiciones_check = get_posiciones_from_db()
    if not df_posiciones_check.empty:
        # Usar nueva lógica basada en Cartera_JCC
        filas_pyg_inversiones = calcular_bloque_pyg_desde_cartera(df_mov, periodos_expandido, col_labels_expandido, freq)
    else:
        # Fallback: lógica antigua basada en movimientos
        filas_pyg_inversiones = calcular_bloque_pyg_inversiones(df_mov, periodos_expandido, col_labels_expandido, freq)

    # Unimos todo para poder calcular el resumen patrimonial y métricas
    todas_filas = (
        filas_efectivo 
        + filas_valores 
        + filas_ingresos 
        + filas_ingresos_pasivos
        + filas_gastos_diarios 
        + filas_gastos_extra
        + filas_pyg_inversiones
    )

    # 6. Resumen por periodo (Patrimonial) (con rango expandido)
    filas_resumen = calcular_bloque_resumen_patrimonial(todas_filas, col_labels_expandido, df_mov, periodos_expandido, freq)

    # 7. Métricas periodo (con rango expandido)
    filas_metricas = calcular_bloque_metricas(todas_filas, col_labels_expandido)

    filas_finales = todas_filas + filas_resumen + filas_metricas

    # Convertir a DataFrame
    df_resumen = pd.DataFrame(filas_finales)
    
    # Filtrar para mostrar solo las columnas solicitadas por el usuario (eliminar el periodo anterior)
    if len(periodos_usuario) > 0:
        # Asegurar orden de columnas: bloque, linea, [periodos usuario...]
        cols_ordenadas = ["bloque", "linea"] + col_labels_usuario
        # Filtrar solo las que existan
        cols_existentes = [c for c in cols_ordenadas if c in df_resumen.columns]
        df_resumen = df_resumen[cols_existentes]
    else:
        # Si no hay periodos, mantener la estructura básica
        cols_ordenadas = ["bloque", "linea"]
        cols_existentes = [c for c in cols_ordenadas if c in df_resumen.columns]
        df_resumen = df_resumen[cols_existentes]
    
    return df_resumen


def main():
    st.title("Resumen Mensualizado")
    ts_now = pd.Timestamp.now()

    # Cargar datos
    df_mov = cargar_movimientos()

    # Fecha mínima global para el selector "Todo"
    if not df_mov.empty:
        min_fecha_global = df_mov["fecha"].min()
    else:
        min_fecha_global = pd.Timestamp("2020-01-01")

    today_date = ts_now.date()
    
    OPT_YTD = "YTD"
    OPT_1Y = "Último año"
    OPT_6M = "Últimos 6 meses"
    OPT_ALL = "Todo"
    
    opciones_rango = [OPT_YTD, OPT_1Y, OPT_6M, OPT_ALL]

    # Checkbox para modo anualizado (ADDICIONAL)
    ver_anualizado = st.checkbox("Añadir columnas anualizadas (2020 - Actualidad)", value=True)

    # Callback para actualizar fechas según el preset
    def actualizar_fechas():
        seleccion = st.session_state.get("selector_rango_resumen", OPT_YTD)
        
        # Por defecto
        new_start = pd.Timestamp(ts_now.year, 1, 1)
        new_end = ts_now

        if seleccion == OPT_YTD:
            new_start = pd.Timestamp(ts_now.year, 1, 1)
        elif seleccion == OPT_1Y:
            new_start = ts_now - pd.DateOffset(years=1)
        elif seleccion == OPT_6M:
            new_start = ts_now - pd.DateOffset(months=6)
        elif seleccion == OPT_ALL:
            new_start = min_fecha_global
            # new_end se mantiene en hoy
        
        st.session_state["fechas_resumen_input"] = (new_start.date(), new_end.date())

    # Init state fechas
    if "fechas_resumen_input" not in st.session_state:
        ini_def = pd.Timestamp(ts_now.year, 1, 1).date()
        st.session_state["fechas_resumen_input"] = (ini_def, today_date)

    col_r1, col_r2, col_r3 = st.columns([1, 1, 2])
    
    with col_r1:
        st.selectbox(
            "Rango predefinido",
            opciones_rango,
            index=0,
            key="selector_rango_resumen",
            on_change=actualizar_fechas
        )

    with col_r2:
        # Selector de frecuencia
        frecuencia_label = st.selectbox(
            "Frecuencia",
            ["Mensual", "Anual"],
            index=0
        )
        freq_pandas = "M" if frecuencia_label == "Mensual" else "Y"
    
    with col_r3:
        rango_fechas = st.date_input(
            "Rango de fechas a mostrar",
            key="fechas_resumen_input"
        )

    # Procesar salida de date_input
    if isinstance(rango_fechas, (list, tuple)):
        if len(rango_fechas) == 2:
            fecha_inicio, fecha_fin = rango_fechas
        elif len(rango_fechas) == 1:
            fecha_inicio = rango_fechas[0]
            fecha_fin = fecha_inicio
        else:
            fecha_inicio = today_date
            fecha_fin = today_date
    else:
        fecha_inicio = rango_fechas
        fecha_fin = rango_fechas

    if fecha_inicio is None: fecha_inicio = today_date
    if fecha_fin is None: fecha_fin = today_date

    start_ts = pd.to_datetime(fecha_inicio)
    end_ts = pd.to_datetime(fecha_fin)

    # 1. CALCULO PRINCIPAL (SELECCIÓN USUARIO)
    # No filtramos por fecha de inicio para asegurar que tenemos todo el histórico
    # necesario para calcular saldos (forward-fill desde el último movimiento)
    if not df_mov.empty:
        df_mov_rango = df_mov[
            (df_mov["fecha"] <= end_ts)
        ].copy()
    else:
        df_mov_rango = pd.DataFrame()

    # Construimos resumen SIEMPRE
    df_resumen = construir_resumen(df_mov_rango, start_ts, end_ts, freq_pandas)

    # 2. CALCULO ANUALIZADO (SI ACTIVO)
    if ver_anualizado:
        start_ts_anual = pd.Timestamp("2020-01-01")
        end_ts_anual = ts_now
        
        if not df_mov.empty:
            # Igual para el anualizado, todo el histórico hasta el final
            df_mov_anual = df_mov[
                (df_mov["fecha"] <= end_ts_anual)
            ].copy()
        else:
            df_mov_anual = pd.DataFrame()
        
        # Construimos resumen anual SIEMPRE
        df_resumen_anual = construir_resumen(df_mov_anual, start_ts_anual, end_ts_anual, "Y")
        
        if not df_resumen.empty:
            # Merge: Usamos df_resumen como base para mantener el orden de filas
            # El usuario quiere que la estructura sea idéntica a cuando no hay anualizados
            
            # Identificar columnas de datos (excluyendo bloque/linea)
            cols_anuales = [c for c in df_resumen_anual.columns if c not in ("bloque", "linea")]
            cols_usuario = [c for c in df_resumen.columns if c not in ("bloque", "linea")]
            
            # Evitar duplicados si el usuario seleccionó años que ya están en el anualizado
            cols_usuario_final = [c for c in cols_usuario if c not in cols_anuales]
            
            # Merge usando df_resumen como izquierda (LEFT JOIN) para preservar SU orden y filas
            df_merged = pd.merge(
                df_resumen, 
                df_resumen_anual[["bloque", "linea"] + cols_anuales], 
                on=["bloque", "linea"], 
                how="left"
            )
            
            # Reordenar columnas: bloque, linea, anuales, usuario
            final_cols = ["bloque", "linea"] + cols_anuales + cols_usuario_final
            df_resumen = df_merged[final_cols]
        else:
            # Si la selección de usuario estaba vacía, mostramos solo anual
            df_resumen = df_resumen_anual

    if df_resumen.empty:
        st.warning("No ha sido posible construir el resumen.")
        return

    # Redondear números sin decimales
    for col in df_resumen.columns:
        if col not in ("bloque", "linea"):
            df_resumen[col] = pd.to_numeric(df_resumen[col], errors="coerce").round(0)

    # ---------------------------
    # Acordeón con claves de búsqueda
    # ---------------------------
    with st.expander("ℹ️ Ver claves de búsqueda (Entidad - Cuenta)"):
        st.markdown("**Cuentas de Efectivo:**")
        for k, v in CUENTAS_EFECTIVO.items():
            st.write(f"- {k}: {v}")
        
        st.markdown("---")
        st.markdown("**Cuentas de Valores:**")
        for k, v in CUENTAS_VALORES.items():
            st.write(f"- {k}: {v}")

    st.markdown("### Tabla de resumen")

    gb = GridOptionsBuilder.from_dataframe(df_resumen)

    gb.configure_default_column(
        sortable=False,
        resizable=True,
        filter=False,
        floatingFilter=False,
    )

    gb.configure_column("bloque", hide=True)

    gb.configure_column(
        "linea",
        pinned="left",
        width=220,
        sortable=False,
    )

    # Formateador JS condicional (números normales o porcentajes según la fila)
    js_cell_formatter = JsCode("""
    function(params) {
        if (params.value != null && !isNaN(params.value)) {
            // Filas que deben mostrar porcentaje
            if (params.data.linea === 'Tasa ahorro (%)' || params.data.linea === '% Ingresos pasivos') {
                return new Intl.NumberFormat('es-ES', { 
                    minimumFractionDigits: 2, 
                    maximumFractionDigits: 2,
                    useGrouping: true
                }).format(params.value) + ' %';
            }
            // Resto de filas: formato numérico normal (2 decimales)
            return new Intl.NumberFormat('es-ES', { 
                minimumFractionDigits: 2, 
                maximumFractionDigits: 2,
                useGrouping: true
            }).format(params.value);
        }
        return '';
    }
    """)

    # Estilos de fila (negrita y sombreado para cabeceras y totales)
    js_row_style = JsCode("""
    function(params) {
        if (params.data.linea === 'Efectivo' || params.data.linea === 'Total efectivo') {
            return {'fontWeight': 'bold', 'backgroundColor': '#E3F2FD'}; // Azul muy claro
        }
        if (params.data.linea === 'Valores' && params.data.bloque === 'Valores') {
            return {'fontWeight': 'bold', 'backgroundColor': '#F3E5F5'}; // Violeta muy claro
        }
        if (params.data.linea === 'Total Valores') {
            return {'fontWeight': 'bold', 'backgroundColor': '#F3E5F5'}; // Violeta muy claro
        }
        if (params.data.linea === 'Ingresos' || params.data.linea === 'Total ingresos') {
            return {'fontWeight': 'bold', 'backgroundColor': '#E8F5E9'}; // Verde muy claro
        }
        if (params.data.linea === 'Gastos diarios' || params.data.linea === 'Total gastos diarios') {
            return {'fontWeight': 'bold', 'backgroundColor': '#FFEBEE'}; // Rojo muy claro
        }
        if (params.data.linea === 'Gastos extraordinarios' || params.data.linea === 'Total gastos extraordinarios') {
            return {'fontWeight': 'bold', 'backgroundColor': '#FFF3E0'}; // Naranja muy claro
        }
        if (params.data.linea === 'Ingresos pasivos' || params.data.linea === 'Total ingresos pasivos') {
            return {'fontWeight': 'bold', 'backgroundColor': '#FFF9C4'}; // Amarillo muy claro
        }
        if (params.data.linea === 'PyG Inversiones' || params.data.linea === 'Total PyG Inversiones') {
            return {'fontWeight': 'bold', 'backgroundColor': '#E0F2F1'}; // Teal muy claro
        }
        if (params.data.linea === 'Métricas periodo') {
            return {'fontWeight': 'bold', 'backgroundColor': '#E1BEE7'}; // Púrpura muy claro
        }
        if (params.data.linea === 'Resumen por periodo' || params.data.linea === 'Total patrimonio') {
            return {'fontWeight': 'bold', 'backgroundColor': '#ECEFF1'}; // Gris claro
        }
        return null;
    }
    """)

    gb.configure_grid_options(
        getRowStyle=js_row_style,
        alwaysShowHorizontalScroll=True,
        suppressColumnVirtualisation=True
    )

    # Columnas de datos
    for col in df_resumen.columns:
        if col not in ("bloque", "linea"):
            gb.configure_column(
                col,
                type=["numericColumn"],
                width=100,
                cellRenderer=js_cell_formatter
            )

    grid_options = gb.build()

    AgGrid(
        df_resumen,
        gridOptions=grid_options,
        update_mode=GridUpdateMode.NO_UPDATE,
        enable_enterprise_modules=False,
        allow_unsafe_jscode=True, # Necesario para JsCode
        height=600,
        fit_columns_on_grid_load=False, # False para que el scroll horizontal funcione bien si hay muchas cols
        key=f"grid_resumen_{freq_pandas}",
    )

    # Botón de exportación a Excel
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        df_resumen.to_excel(writer, sheet_name="Resumen", index=False)
    output.seek(0)
    
    st.download_button(
        "Descargar Excel",
        data=output,
        file_name=f"resumen_{frecuencia_label.lower()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    # ---------------------------------------------------------
    # DASHBOARD - Estilo Monarch Money
    # ---------------------------------------------------------
    st.markdown(vertical_space(2), unsafe_allow_html=True)
    st.markdown(get_section_header_html(
        "Dashboard Financiero",
        f"Resumen de tu situación financiera · YTD {pd.Timestamp.now().year}",
        "📊"
    ), unsafe_allow_html=True)

    # 1. KPIs
    # ---------------------------------------------------------
    try:
        # Identificar columnas del año actual (YTD) - SOLO MESES
        current_year = pd.Timestamp.now().year
        
        # Filtrar columnas que sean fechas o años, excluyendo columnas internas de AgGrid o metadatos
        # Asumimos que las columnas de datos son strings de fecha o año
        all_cols = [c for c in df_resumen.columns if c not in ("bloque", "linea")]
        cols_datos = []
        for c in all_cols:
            # Verificar si parece una fecha o año
            if "-" in str(c) or str(c).isdigit():
                 cols_datos.append(c)

        cols_ytd = []
        for c in cols_datos:
            # Intentar parsear fecha
            try:
                if "-" in str(c): # Formato YYYY-MM-DD (Meses)
                    if pd.to_datetime(c).year == current_year:
                        cols_ytd.append(c)
                # Excluímos explícitamente el formato YYYY (Anual) para no duplicar en YTD
            except:
                pass
        
        # Helper para obtener valor de una línea y columnas específicas
        def get_linea_sum(nombre_linea, cols):
            if not cols: return 0.0
            fila = df_resumen[df_resumen["linea"] == nombre_linea]
            if not fila.empty:
                # Convertir a numeric y sumar
                return float(fila[cols].apply(pd.to_numeric, errors='coerce').sum(axis=1).values[0])
            return 0.0

        # Total Patrimonio: Último valor disponible (de todas las columnas de DATOS reales)
        val_patrimonio = 0.0
        fila_pat = df_resumen[df_resumen["linea"] == "Total patrimonio"]
        if not fila_pat.empty and cols_datos:
            # Usamos la última columna de datos válida
            last_col = cols_datos[-1]
            val = fila_pat.iloc[0][last_col]
            val_patrimonio = float(val) if pd.notna(val) else 0.0

        # Total Ingresos YTD: Ingresos + Ingresos pasivos
        ingresos_ytd = get_linea_sum("Total ingresos", cols_ytd)
        pasivos_ytd = get_linea_sum("Total ingresos pasivos", cols_ytd)
        val_ingresos_ytd = ingresos_ytd + pasivos_ytd

        # Total Gastos YTD: Gastos diarios + Gastos extraordinarios
        gastos_diarios_ytd = get_linea_sum("Total gastos diarios", cols_ytd)
        gastos_extra_ytd = get_linea_sum("Total gastos extraordinarios", cols_ytd)
        val_gastos_ytd = gastos_diarios_ytd + gastos_extra_ytd

        # Total Ahorro YTD: Ingresos - Gastos (Considerando que gastos son negativos, sería Ingresos + Gastos)
        val_ahorro_ytd = val_ingresos_ytd + val_gastos_ytd

        # Total Incremento Patrimonio YTD
        val_incremento_ytd = get_linea_sum("Incremento patrimonio periodo", cols_ytd)
        
        # Calcular tasa de ahorro
        tasa_ahorro_ytd = (val_ahorro_ytd / ingresos_ytd * 100) if ingresos_ytd != 0 else 0

    except Exception as e:
        st.error(f"Error calculando KPIs: {e}")
        val_patrimonio = 0.0
        val_ingresos_ytd = 0.0
        val_gastos_ytd = 0.0
        val_ahorro_ytd = 0.0
        val_incremento_ytd = 0.0
        tasa_ahorro_ytd = 0.0

    # Render KPIs con nuevo diseño Monarch Money
    kpi_cols = st.columns(5)
    
    with kpi_cols[0]:
        delta_patrimonio = f"+{val_incremento_ytd:,.0f} € YTD" if val_incremento_ytd >= 0 else f"{val_incremento_ytd:,.0f} € YTD"
        delta_color = "green" if val_incremento_ytd >= 0 else "red"
        st.markdown(get_kpi_card_html(
            "Total Patrimonio",
            format_currency(val_patrimonio),
            delta_patrimonio,
            delta_color,
            "💰"
        ), unsafe_allow_html=True)
    
    with kpi_cols[1]:
        st.markdown(get_kpi_card_html(
            "Ingresos YTD",
            format_currency(val_ingresos_ytd),
            f"Activos: {format_currency(pasivos_ytd)}",
            "green",
            "📈"
        ), unsafe_allow_html=True)
    
    with kpi_cols[2]:
        st.markdown(get_kpi_card_html(
            "Gastos YTD",
            format_currency(abs(val_gastos_ytd)),
            f"Fijos: {format_currency(abs(gastos_extra_ytd))}",
            "red",
            "📉"
        ), unsafe_allow_html=True)
    
    with kpi_cols[3]:
        delta_ahorro = f"Tasa: {tasa_ahorro_ytd:.1f}%"
        delta_color = "green" if val_ahorro_ytd >= 0 else "red"
        st.markdown(get_kpi_card_html(
            "Ahorro Neto YTD",
            format_currency(val_ahorro_ytd),
            delta_ahorro,
            delta_color,
            "🎯"
        ), unsafe_allow_html=True)
    
    with kpi_cols[4]:
        delta_color = "green" if val_incremento_ytd >= 0 else "red"
        st.markdown(get_kpi_card_html(
            "Incremento Pat.",
            format_currency(val_incremento_ytd),
            "Variación YTD",
            delta_color,
            "📊"
        ), unsafe_allow_html=True)


    # ---------------------------------------------------------
    # DISTRIBUCIÓN DE CARTERA - Estilo Monarch Money
    # ---------------------------------------------------------
    st.markdown(vertical_space(2), unsafe_allow_html=True)
    st.markdown(get_section_header_html(
        "Distribución de Cartera",
        "Composición actual de tu patrimonio por tipo de activo",
        "🥧"
    ), unsafe_allow_html=True)

    if not df_mov.empty:
        # Filtrar hasta la fecha fin seleccionada
        df_portfolio = df_mov[df_mov["fecha"] <= end_ts].copy()
        
        saldos_finales = []
        
        # Lista de todas las cuentas de interés
        all_accounts = []
        for k, v in CUENTAS_EFECTIVO.items(): all_accounts.append({"tipo": "Efectivo", "entidad": v[0], "cuenta": v[1]})
        for k, v in CUENTAS_VALORES.items():
            # Determinar subtipo
            cta_lower = v[1].lower()
            if "indexados" in cta_lower: subtipo = "Indexados"
            elif "cripto" in cta_lower: subtipo = "Criptos"
            else: subtipo = "Valores"
            all_accounts.append({"tipo": subtipo, "entidad": v[0], "cuenta": v[1]})
            
        for acc in all_accounts:
            ent = acc["entidad"]
            cta = acc["cuenta"]
            tipo = acc["tipo"]
            
            # Filtrar DF para esta cuenta
            # Normalizamos mayúsculas para asegurar match
            ent_upper = ent.upper()
            cta_upper = cta.upper()
            
            mask = (df_portfolio["entidad"].str.upper() == ent_upper) & (df_portfolio["cuenta"].str.upper() == cta_upper)
            df_acc = df_portfolio[mask].sort_values("fecha")
            
            if df_acc.empty:
                saldo = 0.0
            else:
                # Lógica específica de filtrado
                if tipo == "Valores": # Acciones (Selfbank, ING, IB)
                     # Intentar filtrar por movimiento="Saldo"
                     if "movimiento" in df_acc.columns:
                         mask_saldo = df_acc["movimiento"].astype(str).str.upper() == "SALDO"
                         if mask_saldo.any():
                             saldo = df_acc[mask_saldo].iloc[-1]["saldo"]
                         else:
                             saldo = df_acc.iloc[-1]["saldo"]
                     else:
                         saldo = df_acc.iloc[-1]["saldo"]
                else:
                    # Efectivo, Indexados, Criptos -> Último registro
                    saldo = df_acc.iloc[-1]["saldo"]
            
            if saldo > 0.01: # Solo cuentas con saldo positivo relevante
                saldos_finales.append({
                    "Grupo": tipo,
                    "Entidad": ent,
                    "Cuenta": cta,
                    "Saldo": saldo,
                    "Etiqueta": f"{ent} - {cta}"
                })
                
        df_dist = pd.DataFrame(saldos_finales)
        
        if not df_dist.empty:
            col_pie, col_details = st.columns([1, 2])
            
            with col_pie:
                # Gráfico de Tarta (Agrupado por Grupo)
                df_pie = df_dist.groupby("Grupo", as_index=False)["Saldo"].sum()
                
                # Colores coherentes
                color_map = {
                    "Valores": "#E53935",   # Rojo
                    "Indexados": "#43A047", # Verde
                    "Criptos": "#FB8C00",   # Naranja
                    "Efectivo": "#1E88E5"   # Azul
                }
                
                fig_pie = px.pie(
                    df_pie, 
                    values="Saldo", 
                    names="Grupo",
                    hole=0.5,
                    color="Grupo",
                    color_discrete_map=color_map
                )
                fig_pie.update_traces(
                    textposition='outside', 
                    texttemplate='%{label}<br>%{value:,.0f} €<br>(%{percent})',
                    showlegend=False,
                    textfont=dict(size=12, color=COLORS["text_secondary"])
                )
                # Aplicar tema Monarch Money
                fig_pie.update_layout(
                    margin=dict(t=30, b=30, l=50, r=50),
                    height=400,
                    font=dict(family="Inter, sans-serif", size=12, color=COLORS["text_secondary"]),
                    paper_bgcolor=COLORS["card_bg"],
                    plot_bgcolor=COLORS["card_bg"],
                    separators=",."
                )
                st.plotly_chart(fig_pie, use_container_width=True)
                
            with col_details:
                def plot_detail_bar(group_name, color_scale):
                    df_g = df_dist[df_dist["Grupo"] == group_name].copy()
                    if df_g.empty: return
                    
                    # Calcular total
                    total_grupo = df_g["Saldo"].sum()
                    
                    # Ordenar descendente para barras verticales
                    df_g = df_g.sort_values("Saldo", ascending=False)
                    
                    fig = px.bar(
                        df_g,
                        x="Etiqueta",
                        y="Saldo",
                        text="Saldo",
                        title=f"{group_name}<br><span style='font-size:16px; color:gray'>{total_grupo:,.0f} €</span>",
                        color="Saldo",
                        color_continuous_scale=color_scale
                    )
                    fig.update_traces(
                        texttemplate='%{text:,.0f} €', 
                        textposition='outside',
                        textfont=dict(size=12),
                        cliponaxis=False
                    )
                    fig.update_layout(
                        xaxis_title=None, 
                        yaxis_visible=False,
                        coloraxis_showscale=False,
                        margin=dict(t=70, b=100, l=10, r=10),
                        height=400,
                        font=dict(size=14),
                        title_x=0.5,
                        title_y=0.95,
                        separators=",."
                    )
                    fig.update_xaxes(tickangle=-45, tickfont=dict(size=11))
                    
                    st.plotly_chart(fig, use_container_width=True)

                c1, c2, c3 = st.columns(3)
                with c1: plot_detail_bar("Valores", "Reds")
                with c2: plot_detail_bar("Indexados", "Greens")
                with c3: plot_detail_bar("Criptos", "Oranges")
        else:
            st.info("No hay datos de saldo para la fecha seleccionada.")


    # 2. Gráficos Gastos Diarios - Estilo Monarch Money
    # ---------------------------------------------------------
    st.markdown(vertical_space(2), unsafe_allow_html=True)
    st.markdown(get_section_header_html(
        "Evolución Gastos Diarios",
        "Análisis de tus gastos por categoría a lo largo del tiempo",
        "💳"
    ), unsafe_allow_html=True)

    # Preparación de datos
    
    # Multiselect
    default_cats = ["Hostelería", "Alimentación", "Vacaciones", "Comunidad", "Electricidad"]
    # Obtener todas las categorías disponibles en gastos diarios (usando la whitelist)
    if not df_mov.empty:
        all_cats = df_mov[df_mov["categoria"].isin(CATEGORIAS_GASTOS_DIARIOS)]["categoria"].unique().tolist()
    else:
        all_cats = []
        
    selected_cats = st.multiselect(
        "Selecciona categorías para detallar (el resto se agrupará en 'Resto')",
        options=all_cats,
        default=[c for c in default_cats if c in all_cats]
    )

    # Función helper para agrupar
    def preparar_datos_grafico(df_in, cats_detalle, freq_chart):
        if df_in.empty:
            return pd.DataFrame()
        
        # 1. Filtrar universo de Gastos Diarios (igual que en la tabla)
        # Usamos la lista explícita de categorías de gastos diarios para asegurar coincidencia total
        df_g = df_in[df_in["categoria"].isin(CATEGORIAS_GASTOS_DIARIOS)].copy()
        df_g = df_g[df_g["importe"] < 0] # Solo gastos (aunque la lista ya debería filtrar, aseguramos signo)
        df_g["importe"] = -df_g["importe"] # Invertir signo
        
        # 2. Definir periodo
        if freq_chart == "Y":
            df_g["periodo_plot"] = df_g["fecha"].dt.year.astype(str)
        else:
            df_g["periodo_plot"] = df_g["fecha"].dt.to_period("M").astype(str)
            
        # 3. Calcular Total por periodo
        df_total = df_g.groupby("periodo_plot", as_index=False)["importe"].sum()
        df_total = df_total.rename(columns={"importe": "total_periodo"})
        
        # 4. Calcular Suma de Seleccionados por periodo
        df_selected = df_g[df_g["categoria"].isin(cats_detalle)].copy()
        df_selected_grouped = df_selected.groupby(["periodo_plot", "categoria"], as_index=False)["importe"].sum()
        
        # 5. Calcular Resto por periodo
        # Resto = Total - Sum(Selected)
        df_sum_selected = df_selected_grouped.groupby("periodo_plot", as_index=False)["importe"].sum()
        df_sum_selected = df_sum_selected.rename(columns={"importe": "sum_selected"})
        
        df_merge = pd.merge(df_total, df_sum_selected, on="periodo_plot", how="left").fillna(0)
        df_merge["resto"] = df_merge["total_periodo"] - df_merge["sum_selected"]
        
        # 6. Construir DF final para plot
        # Filas de seleccionados
        rows = []
        # Añadir filas de categorías seleccionadas
        for _, row in df_selected_grouped.iterrows():
            rows.append({
                "periodo_plot": row["periodo_plot"],
                "categoria_plot": row["categoria"],
                "importe": row["importe"]
            })
            
        # Añadir filas de Resto
        for _, row in df_merge.iterrows():
            if row["resto"] > 0.001: # Evitar ceros o negativos por error de redondeo
                rows.append({
                    "periodo_plot": row["periodo_plot"],
                    "categoria_plot": "Resto",
                    "importe": row["resto"]
                })
                
        return pd.DataFrame(rows)

    col_chart1, col_chart2 = st.columns(2)

    with col_chart1:
        st.markdown("##### Evolución Anualizada")
        # Datos anualizados (todo el histórico)
        df_plot_anual = preparar_datos_grafico(df_mov, selected_cats, "Y")
        
        if not df_plot_anual.empty:
            fig_anual = px.area(
                df_plot_anual, 
                x="periodo_plot", 
                y="importe", 
                color="categoria_plot",
                category_orders={"categoria_plot": selected_cats + ["Resto"]},
                labels={"periodo_plot": "Año", "importe": "Euros", "categoria_plot": "Categoría"}
            )
            fig_anual.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1), separators=",.")
            st.plotly_chart(fig_anual, use_container_width=True)
        else:
            st.info("No hay datos para mostrar.")


    with col_chart2:
        st.markdown("##### Evolución Mensual (Periodo Seleccionado)")
        # Datos mensuales (rango seleccionado)
        # Usamos df_mov_rango que ya está filtrado por el usuario (sin buffer extra si lo hubiera)
        # Pero ojo, df_mov_rango en el código anterior lo cambiamos para tener todo el histórico hasta end_ts.
        # Así que debemos filtrar por start_ts aquí para que coincida con la tabla visual.
        
        df_mensual_filtrado = df_mov_rango[df_mov_rango["fecha"] >= start_ts].copy()
        
        df_plot_mensual = preparar_datos_grafico(df_mensual_filtrado, selected_cats, "M")
        
        if not df_plot_mensual.empty:
            fig_mensual = px.area(
                df_plot_mensual, 
                x="periodo_plot", 
                y="importe", 
                color="categoria_plot",
                category_orders={"categoria_plot": selected_cats + ["Resto"]},
                labels={"periodo_plot": "Mes", "importe": "Euros", "categoria_plot": "Categoría"}
            )
            fig_mensual.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1), separators=",.")
            st.plotly_chart(fig_mensual, use_container_width=True)
        else:
            st.info("No hay datos para mostrar.")

    # 3. Gráficos PyG Inversiones (Dual: Anualizado y Mensual) - Estilo Monarch Money
    # ---------------------------------------------------------
    st.markdown(vertical_space(2), unsafe_allow_html=True)
    st.markdown(get_section_header_html(
        "Evolución PyG Inversiones",
        "Rendimiento de tus inversiones por tipo de activo",
        "📈"
    ), unsafe_allow_html=True)

    # Selector de visualización
    viz_mode = st.radio(
        "Modo de visualización",
        ["Líneas (Tendencia)", "Grid (Comparativa)", "Barras (Contribución)"],
        index=2,
        horizontal=True,
        key="selector_viz_pyg"
    )

    col_pyg1, col_pyg2 = st.columns(2)

    # Helper para preparar datos de gráfico PyG
    def preparar_datos_pyg_chart(df_source, start, end, freq_chart):
        # Generar rango de periodos para el eje X
        if freq_chart == "Y":
            # Para anual, desde 2020 hasta hoy
            periodos_chart = pd.period_range("2020", pd.Timestamp.now().strftime("%Y"), freq="Y")
            col_labels_chart = [str(p.year) for p in periodos_chart]
        else:
            # Para mensual, rango seleccionado
            periodos_chart = pd.period_range(start, end, freq="M")
            col_labels_chart = [p.strftime("%Y-%m-%d") for p in periodos_chart.to_timestamp(how="end")]
            
        # Calcular PyG específico para este gráfico
        filas_pyg = calcular_bloque_pyg_inversiones(df_source, periodos_chart, col_labels_chart, freq=freq_chart)
        
        # Añadir Ingresos Pasivos como una serie más
        filas_pasivos = calcular_bloque_ingresos_pasivos(df_source, periodos_chart, col_labels_chart, freq=freq_chart)
        fila_total_pasivos = next((f for f in filas_pasivos if f["linea"] == "Total ingresos pasivos"), None)
        
        if fila_total_pasivos:
            # Ajustamos el bloque para que pase el filtro siguiente y se grafique junto con el resto
            fila_total_pasivos = fila_total_pasivos.copy()
            fila_total_pasivos["bloque"] = "PyG Inversiones"
            filas_pyg.append(fila_total_pasivos)

        df_pyg_res = pd.DataFrame(filas_pyg)
        
        # Filtrar solo filas de grupos (sin titulo ni total de PyG)
        df_pyg_rows = df_pyg_res[df_pyg_res["bloque"] == "PyG Inversiones"].copy()
        df_pyg_rows = df_pyg_rows[~df_pyg_rows["linea"].isin(["PyG Inversiones", "Total PyG Inversiones"])]
        
        if df_pyg_rows.empty:
            return pd.DataFrame()
            
        # Melt
        period_cols = [c for c in df_pyg_rows.columns if c not in ["bloque", "linea"]]
        df_plot = df_pyg_rows.melt(
            id_vars=["linea"], 
            value_vars=period_cols, 
            var_name="periodo_plot", 
            value_name="importe"
        )
        df_plot["importe"] = pd.to_numeric(df_plot["importe"], errors="coerce").fillna(0.0)
        
        # Ajustar formato de periodo para plot
        if freq_chart == "Y":
            pass
        else:
            # Convertir YYYY-MM-DD a YYYY-MM para mejor visualización
            df_plot["periodo_plot"] = pd.to_datetime(df_plot["periodo_plot"]).dt.to_period("M").astype(str)
            
        return df_plot

    def crear_figura_pyg(df_plot, mode, freq_chart):
        if df_plot.empty: return None
        
        label_periodo = "Año" if freq_chart == "Y" else "Mes"
        
        if mode == "Líneas (Tendencia)":
            # OPCIÓN 1: Gráfico de Líneas Limpio
            fig = px.line(
                df_plot, 
                x="periodo_plot", 
                y="importe", 
                color="linea",
                markers=True,
                labels={"periodo_plot": label_periodo, "importe": "P&L (€)", "linea": "Grupo"}
            )
            # Eje Cero marcado
            fig.add_hline(y=0, line_color="black", line_width=1.5)
            
            # Interacción: Hover highlight
            fig.update_traces(mode="lines+markers", hovertemplate="<b>%{y:,.0f} €</b><br>%{x}")
            fig.update_layout(hovermode="x unified")
            
        elif mode == "Grid (Comparativa)":
            # OPCIÓN 2: Grid de Múltiples Pequeños
            fig = px.line(
                df_plot, 
                x="periodo_plot", 
                y="importe", 
                color="linea",
                facet_col="linea", 
                facet_col_wrap=3,
                markers=False,
                labels={"periodo_plot": label_periodo, "importe": "P&L (€)", "linea": "Grupo"}
            )
            # Escala compartida (matches="y" es default en facet_col)
            fig.update_yaxes(matches="y", showticklabels=True)
            # Eje cero en todos
            fig.update_yaxes(zeroline=True, zerolinewidth=1, zerolinecolor="gray")
            # Limpiar títulos de facetas
            fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
            
        else:
            # OPCIÓN 3: Barras Divergentes Agregadas
            fig = px.bar(
                df_plot, 
                x="periodo_plot", 
                y="importe", 
                color="linea",
                labels={"periodo_plot": label_periodo, "importe": "P&L (€)", "linea": "Grupo"}
            )
            # Línea de P&L Neto Total
            df_neto = df_plot.groupby("periodo_plot", as_index=False)["importe"].sum()
            
            fig.add_trace(
                go.Scatter(
                    x=df_neto["periodo_plot"],
                    y=df_neto["importe"],
                    mode="lines+markers",
                    name="P&L Neto",
                    line=dict(color="#333333", width=3),
                    marker=dict(color="#333333", size=6, symbol="diamond")
                )
            )
            fig.add_hline(y=0, line_color="black", line_width=1)
            
        # Ajustes generales de diseño
        fig.update_layout(
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            margin=dict(l=20, r=20, t=40, b=20),
            separators=",."
        )
        
        return fig

    with col_pyg1:
        st.markdown("##### Evolución Anualizada")
        df_plot_anual_pyg = preparar_datos_pyg_chart(df_mov, None, None, "Y")
        
        if not df_plot_anual_pyg.empty:
            fig_anual = crear_figura_pyg(df_plot_anual_pyg, viz_mode, "Y")
            if fig_anual:
                st.plotly_chart(fig_anual, use_container_width=True)
        else:
            st.info("No hay datos para mostrar.")

    with col_pyg2:
        st.markdown("##### Evolución Mensual (Periodo Seleccionado)")
        df_mensual_filtrado_pyg = df_mov_rango[df_mov_rango["fecha"] >= start_ts].copy()
        df_plot_mensual_pyg = preparar_datos_pyg_chart(df_mensual_filtrado_pyg, start_ts, end_ts, "M")
        
        if not df_plot_mensual_pyg.empty:
            fig_mensual = crear_figura_pyg(df_plot_mensual_pyg, viz_mode, "M")
            if fig_mensual:
                st.plotly_chart(fig_mensual, use_container_width=True)
        else:
            st.info("No hay datos para mostrar.")

    # 4. Gráficos Ahorro Vs Gastos - Estilo Monarch Money
    # ---------------------------------------------------------
    st.markdown(vertical_space(2), unsafe_allow_html=True)
    st.markdown(get_section_header_html(
        "Ahorro vs Gastos",
        "Balance entre ahorro e ingresos pasivos frente a gastos fijos y variables",
        "⚖️"
    ), unsafe_allow_html=True)

    # Selector de visualización
    viz_mode_ahorro = st.radio(
        "Modo de visualización",
        ["Líneas (Tendencia)", "Áreas Apiladas (Composición)", "Grid (Comparativa)", "Barras (Contribución)"],
        index=3,
        horizontal=True,
        key="selector_viz_ahorro"
    )

    col_ahorro1, col_ahorro2 = st.columns(2)

    def preparar_datos_ahorro_gastos(df_source, start, end, freq_chart):
        # 1. Construir periodos
        if freq_chart == "Y":
            periodos = pd.period_range("2020", pd.Timestamp.now().strftime("%Y"), freq="Y")
            col_labels = [str(p.year) for p in periodos]
        else:
            periodos = pd.period_range(start, end, freq="M")
            col_labels = [p.strftime("%Y-%m-%d") for p in periodos.to_timestamp(how="end")]

        # 2. Calcular bloques necesarios
        filas_ingresos = calcular_bloque_ingresos(df_source, periodos, col_labels, freq=freq_chart)
        filas_gastos_diarios = calcular_bloque_gastos_diarios(df_source, periodos, col_labels, freq=freq_chart)
        filas_gastos_extra = calcular_bloque_gastos_extra(df_source, periodos, col_labels, freq=freq_chart)
        filas_pasivos = calcular_bloque_ingresos_pasivos(df_source, periodos, col_labels, freq=freq_chart)
        
        todas_filas = filas_ingresos + filas_gastos_diarios + filas_gastos_extra + filas_pasivos
        
        # 3. Calcular métricas
        filas_metricas = calcular_bloque_metricas(todas_filas, col_labels)
        
        # 4. Extraer las series deseadas
        series_deseadas = [
            "Ahorro sobre sueldo",
            "Total ingresos pasivos",
            "Gastos fijos",
            "Gastos variables",
            "Gastos extraordinarios"
        ]
        
        data_rows = [f for f in filas_metricas if f["linea"] in series_deseadas]
        
        if not data_rows:
            return pd.DataFrame()
            
        df_res = pd.DataFrame(data_rows)
        
        # Melt
        period_cols = [c for c in df_res.columns if c not in ["bloque", "linea"]]
        df_plot = df_res.melt(
            id_vars=["linea"], 
            value_vars=period_cols, 
            var_name="periodo_plot", 
            value_name="importe"
        )
        df_plot["importe"] = pd.to_numeric(df_plot["importe"], errors="coerce").fillna(0.0)
        
        # Ajustar formato periodo
        if freq_chart != "Y":
             df_plot["periodo_plot"] = pd.to_datetime(df_plot["periodo_plot"]).dt.to_period("M").astype(str)
             
        return df_plot

    def crear_figura_ahorro(df_plot, mode, freq_chart):
        if df_plot.empty: return None
        label_periodo = "Año" if freq_chart == "Y" else "Mes"
        
        color_map = {
            "Ahorro sobre sueldo": "#4CAF50", # Green
            "Total ingresos pasivos": "#FFC107", # Amber
            "Gastos fijos": "#D32F2F", # Red
            "Gastos variables": "#FF9800", # Orange
            "Gastos extraordinarios": "#9C27B0" # Purple
        }

        if mode == "Líneas (Tendencia)":
            fig = px.line(df_plot, x="periodo_plot", y="importe", color="linea", markers=True,
                          color_discrete_map=color_map,
                          labels={"periodo_plot": label_periodo, "importe": "Euros", "linea": "Concepto"})
            fig.add_hline(y=0, line_color="black", line_width=1)
            
        elif mode == "Áreas Apiladas (Composición)":
            fig = px.area(df_plot, x="periodo_plot", y="importe", color="linea",
                          color_discrete_map=color_map,
                          labels={"periodo_plot": label_periodo, "importe": "Euros", "linea": "Concepto"})
            fig.add_hline(y=0, line_color="black", line_width=1)

        elif mode == "Grid (Comparativa)":
            fig = px.line(df_plot, x="periodo_plot", y="importe", color="linea", facet_col="linea", facet_col_wrap=3,
                          color_discrete_map=color_map,
                          labels={"periodo_plot": label_periodo, "importe": "Euros", "linea": "Concepto"})
            fig.update_yaxes(matches="y", showticklabels=True)
            fig.update_yaxes(zeroline=True, zerolinewidth=1, zerolinecolor="gray")
            fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))

        else: # Barras (Contribución)
            fig = px.bar(df_plot, x="periodo_plot", y="importe", color="linea",
                         color_discrete_map=color_map,
                         labels={"periodo_plot": label_periodo, "importe": "Euros", "linea": "Concepto"})
            # Net line
            df_net = df_plot.groupby("periodo_plot", as_index=False)["importe"].sum()
            fig.add_trace(go.Scatter(x=df_net["periodo_plot"], y=df_net["importe"], mode="lines+markers", name="Neto (Ahorro Líquido)",
                                     line=dict(color="black", width=2, dash="dot")))
            fig.add_hline(y=0, line_color="black", line_width=1)

        fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                          margin=dict(l=20, r=20, t=40, b=20), hovermode="x unified", separators=",.")
        return fig

    with col_ahorro1:
        st.markdown("##### Evolución Anualizada")
        df_plot_anual_ahorro = preparar_datos_ahorro_gastos(df_mov, None, None, "Y")
        
        if not df_plot_anual_ahorro.empty:
            fig_anual = crear_figura_ahorro(df_plot_anual_ahorro, viz_mode_ahorro, "Y")
            if fig_anual:
                st.plotly_chart(fig_anual, use_container_width=True)
        else:
            st.info("No hay datos para mostrar.")

    with col_ahorro2:
        st.markdown("##### Evolución Mensual (Periodo Seleccionado)")
        df_mensual_filtrado_ahorro = df_mov_rango[df_mov_rango["fecha"] >= start_ts].copy()
        df_plot_mensual_ahorro = preparar_datos_ahorro_gastos(df_mensual_filtrado_ahorro, start_ts, end_ts, "M")
        
        if not df_plot_mensual_ahorro.empty:
            fig_mensual = crear_figura_ahorro(df_plot_mensual_ahorro, viz_mode_ahorro, "M")
            if fig_mensual:
                st.plotly_chart(fig_mensual, use_container_width=True)
        else:
            st.info("No hay datos para mostrar.")


if __name__ == "__main__":
    main()
