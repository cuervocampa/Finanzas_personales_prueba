import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
import numpy as np
import io
from src.utils import get_price_yahoo, get_exchange_rate_yahoo, resolve_yahoo_ticker
from src.dashboard_components import render_modern_ui
from src.styles import get_monarch_css, COLORS, get_section_header_html, vertical_space
import yfinance as yf
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode, JsCode
import src.finance_metrics as fm

st.set_page_config(
    page_title="Análisis de Rentabilidad | Finanzas",
    layout="wide",
    page_icon="📊",
    initial_sidebar_state="expanded"
)

# Aplicar estilos globales Monarch Money
st.markdown(get_monarch_css(), unsafe_allow_html=True)

# Header profesional
st.markdown(f'''
<div style="margin-bottom: 1.5rem;">
    <h1 style="margin: 0; color: {COLORS["text_primary"]};">📊 Análisis de Rentabilidad</h1>
    <p style="color: {COLORS["text_muted"]}; margin: 0.25rem 0 0 0;">
        Métricas avanzadas de rendimiento de tus inversiones
    </p>
</div>
''', unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 1. Carga y Validación de Datos
# -----------------------------------------------------------------------------

def load_data_from_cartera_jcc(uploaded_file):
    """
    Carga datos desde el formato Cartera_JCC.xlsx con pestañas Valores y Criptos.
    Ambas pestañas tienen header en fila 3 (header=2 en pandas, 0-indexed).
    
    Estructura de columnas:
    A - Ticker: acción o moneda
    B - Mercado: solo para valores
    C - Broker/Exchange/Wallet: dónde está guardado
    D - Nombre: nombre largo
    E - Moneda: denominación original (EUR para criptos)
    F - Operación: número de operación para distinguir compras
    """
    try:
        xl = pd.ExcelFile(uploaded_file)
    except Exception as e:
        st.error(f"Error al leer el archivo Excel: {e}")
        return None
    
    all_positions = []
    
    # Procesar pestaña "Valores"
    if "Valores" in xl.sheet_names:
        try:
            # Header en fila 3 (0-indexed = 2)
            df_val = pd.read_excel(xl, sheet_name="Valores", header=2)
            
            # Procesar cada fila
            for idx, row in df_val.iterrows():
                ticker = row.get('Ticker')
                
                # Saltar filas sin ticker válido
                if pd.isna(ticker) or str(ticker).strip() == '':
                    continue
                
                # Extraer datos básicos (columnas A-F)
                mercado = row.get('Mercado')
                broker = row.get('Broker')
                nombre = row.get('Nombre')
                moneda = row.get('Moneda')
                operacion = row.get('Operación')
                
                # Columnas específicas por posición
                # H (index 7): Títulos
                cantidad = row.iloc[7] if len(row) > 7 else None
                
                # K (index 10): Coste compra (€)
                valor_compra = row.iloc[10] if len(row) > 10 else None
                
                # P (index 15): Venta final (€)
                valor_venta = row.iloc[15] if len(row) > 15 else None
                
                # Buscar fechas de compra y venta
                fecha_compra = None
                fecha_venta = None
                
                for col in df_val.columns:
                    col_lower = str(col).lower()
                    if 'fecha' in col_lower and 'compra' in col_lower and fecha_compra is None:
                        fecha_compra = row.get(col)
                    elif 'fecha' in col_lower and 'venta' in col_lower and fecha_venta is None:
                        fecha_venta = row.get(col)
                
                pos = {
                    'Ticker/Moneda': str(ticker).strip(),
                    'Número de acciones/criptos': cantidad,
                    'Fecha de adquisición': fecha_compra,
                    'Valor de adquisición': valor_compra,
                    'Fecha de venta': fecha_venta,
                    'Valor de venta': valor_venta,
                    'Tipo': 'Acción',
                    'Mercado': mercado,
                    'Broker/Exchange': broker,
                    'Nombre': nombre,
                    'Moneda': moneda,
                    'Operación': operacion
                }
                all_positions.append(pos)
                
        except Exception as e:
            st.warning(f"Error al procesar pestaña Valores: {e}")
            import traceback
            st.text(traceback.format_exc())
    
    # Procesar pestaña "Criptos"
    if "Criptos" in xl.sheet_names:
        try:
            # Header en fila 3 (0-indexed = 2)
            df_crip = pd.read_excel(xl, sheet_name="Criptos", header=2)
            
            # Procesar cada fila
            for idx, row in df_crip.iterrows():
                ticker = row.get('Ticker')
                
                # Saltar filas sin ticker válido
                if pd.isna(ticker) or str(ticker).strip() == '':
                    continue
                
                # Extraer datos básicos (columnas A-F)
                mercado = row.get('Mercado')  # Será NaN para criptos
                wallet = row.get('WALLET') or row.get('Broker') or row.get(df_crip.columns[2] if len(df_crip.columns) > 2 else None)
                nombre = row.get('Nombre')
                moneda = row.get('Moneda')  # Debería ser EUR
                operacion = row.get('Operación')
                
                # Columnas específicas por posición
                # H (index 7): Cantidad
                cantidad = row.iloc[7] if len(row) > 7 else None
                
                # K (index 10): Coste compra (€)
                valor_compra = row.iloc[10] if len(row) > 10 else None
                
                # P (index 15): Venta final (€)
                valor_venta = row.iloc[15] if len(row) > 15 else None
                
                # Buscar fechas de compra y venta
                fecha_compra = None
                fecha_venta = None
                
                for col in df_crip.columns:
                    col_lower = str(col).lower()
                    if 'fecha' in col_lower and 'compra' in col_lower and fecha_compra is None:
                        fecha_compra = row.get(col)
                    elif 'fecha' in col_lower and 'venta' in col_lower and fecha_venta is None:
                        fecha_venta = row.get(col)
                
                pos = {
                    'Ticker/Moneda': str(ticker).strip(),
                    'Número de acciones/criptos': cantidad,
                    'Fecha de adquisición': fecha_compra,
                    'Valor de adquisición': valor_compra,
                    'Fecha de venta': fecha_venta,
                    'Valor de venta': valor_venta,
                    'Tipo': 'Cripto',
                    'Mercado': mercado,
                    'Broker/Exchange': wallet,
                    'Nombre': nombre,
                    'Moneda': moneda,
                    'Operación': operacion
                }
                all_positions.append(pos)
                
        except Exception as e:
            st.warning(f"Error al procesar pestaña Criptos: {e}")
            import traceback
            st.text(traceback.format_exc())
    
    if not all_positions:
        st.error("No se encontraron posiciones válidas en las pestañas Valores o Criptos.")
        return None
    
    df = pd.DataFrame(all_positions)
    
    # Normalización de fechas - convertir a datetime primero, luego a date
    for col in ["Fecha de adquisición", "Fecha de venta"]:
        # Convertir a datetime
        df[col] = pd.to_datetime(df[col], errors='coerce')
        # Convertir a date, manejando NaT
        df[col] = df[col].apply(lambda x: x.date() if pd.notna(x) else None)
    
    # Normalización de números
    numeric_cols = ["Número de acciones/criptos", "Valor de adquisición", "Valor de venta"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    
    return df

# Sidebar
st.sidebar.header("Configuración")
uploaded_file = st.sidebar.file_uploader("Subir archivo Excel", type=["xlsx", "xls"])

with st.sidebar.expander("ℹ️ Ayuda: Formato Excel"):
    st.markdown("""
    **Estructura esperada del archivo:**
    
    *   **Pestañas**: "Valores" y "Criptos".
    *   **Cabecera**: Fila 3 (la lectura empieza en fila 3).
    
    **Columnas clave (Valores):**
    *   `Ticker`, `Mercado`, `Broker`, `Nombre`
    *   `Títulos` (Columna H)
    *   `Coste compra (€)` (Columna K)
    *   `Venta final (€)` (Columna P)
    *   `Fecha compra`, `Fecha Venta`
    """)

if uploaded_file is None:
    st.info("Por favor, sube un archivo Excel con tus inversiones para comenzar.")
    
    # Mostrar glosario incluso si no hay archivo, para educar
    with st.expander("📚 Glosario de Métricas Financieras"):
        st.markdown("""
        *   **MWR (Money-Weighted Return):** También conocida como **TIR (XIRR)**. Mide la rentabilidad real de tu dinero, teniendo en cuenta *cuándo* y *cuánto* invertiste. Si aciertas con el "Market Timing" (comprar bajo, vender alto), esta métrica sube.
        *   **TWR (Time-Weighted Return):** Mide el desempeño de la cartera **aislando** el efecto de tus aportaciones o retiradas. Es la métrica correcta para comparar tu habilidad como inversor frente a un índice o fondo.
        *   **CAGR (Compound Annual Growth Rate):** Tasa de crecimiento anual compuesto. Es la tasa anual constante imaginaria a la que habría crecido la inversión.
        *   **PER (Price-to-Earnings):** Veces que el precio contiene el beneficio. PER bajo suele indicar "barato" (Value), PER alto "caro" o altas expectativas (Growth).
        *   **MN200:** Media móvil de las últimas 200 sesiones (aprox. 10 meses). Útil para ver la tendencia de medio plazo.
        *   **MN1000:** Media móvil de las últimas 1000 sesiones (aprox. 4 años). Útil para ver la tendencia de largo plazo.
        """)
    
    st.stop()

# -----------------------------------------------------------------------------
# 2. Procesamiento y Edición (Precio Actual Manual)
# -----------------------------------------------------------------------------

# Cargar datos
df_raw = load_data_from_cartera_jcc(uploaded_file)
if df_raw is None:
    st.stop()

# Permitir edición de precios actuales para posiciones abiertas
# Creamos una copia para trabajar
df_proc = df_raw.copy()

# Identificar estado
df_proc["Estado"] = df_proc["Fecha de venta"].apply(lambda x: "Cerrada" if pd.notna(x) else "Abierta")

st.sidebar.markdown("---")
st.sidebar.subheader("Filtros")

# Filtro Fechas
fechas_validas = df_proc["Fecha de adquisición"].dropna()
if not fechas_validas.empty:
    min_date = fechas_validas.min()
else:
    min_date = date.today()
    
max_date = date.today()

# Por defecto, comenzar desde la primera fecha disponible
default_start = min_date

date_range = st.sidebar.date_input(
    "Rango de Fechas (Adquisición)",
    value=(default_start, max_date),
    min_value=min_date,
    max_value=max_date
)

if len(date_range) == 2:
    start_d, end_d = date_range
else:
    start_d, end_d = min_date, max_date

# Periodificación
st.sidebar.subheader("Periodificación")
period_option = st.sidebar.selectbox(
    "Frecuencia de columnas temporales",
    ["Anual", "Trimestral", "Mensual"],
    index=0
)

# Generar fechas de fin de periodo
period_ends = []
current_d = start_d
# Ajustar al final del periodo inicial
if period_option == "Anual":
    # Fin de año del start_d
    next_end = date(current_d.year, 12, 31)
elif period_option == "Trimestral":
    # Fin de trimestre actual
    q = (current_d.month - 1) // 3 + 1
    if q == 4:
        next_end = date(current_d.year, 12, 31)
    else:
        # Mes final del trimestre: 3, 6, 9
        m_end = q * 3
        # Día final: 31 o 30
        if m_end in [3, 12]: d_end = 31
        else: d_end = 30
        next_end = date(current_d.year, m_end, d_end)
else: # Mensual
    # Fin de mes actual
    if current_d.month == 12:
        next_end = date(current_d.year, 12, 31)
    else:
        next_month = date(current_d.year, current_d.month + 1, 1)
        next_end = next_month - pd.Timedelta(days=1)
        next_end = next_end.date() # Convert back to date

while next_end <= end_d:
    if next_end >= start_d:
        period_ends.append(next_end)
    
    # Calcular siguiente
    if period_option == "Anual":
        next_end = date(next_end.year + 1, 12, 31)
    elif period_option == "Trimestral":
        # Sumar 3 meses aprox o ir al siguiente fin de Q
        curr_m = next_end.month
        curr_y = next_end.year
        if curr_m == 12:
            next_end = date(curr_y + 1, 3, 31)
        elif curr_m == 3:
            next_end = date(curr_y, 6, 30)
        elif curr_m == 6:
            next_end = date(curr_y, 9, 30)
        elif curr_m == 9:
            next_end = date(curr_y, 12, 31)
    else: # Mensual
        # Sumar 1 mes (ir al fin del siguiente mes)
        # Truco: día 1 del mes siguiente + 32 días -> día 1 del mes subsiguiente -> restar 1 día
        # Mejor: next_end es fin de mes. Sumar 1 día -> día 1 del mes siguiente. Sumar 1 mes...
        # Simplemente:
        curr_m = next_end.month
        curr_y = next_end.year
        if curr_m == 12:
            next_end = date(curr_y + 1, 1, 31)
        else:
            # Fin del siguiente mes
            # Si estamos en enero (1), queremos fin de febrero.
            # Vamos al día 1 del mes m+2 (o m+1 si m=12) y restamos 1 día
            if curr_m == 11:
                next_end = date(curr_y, 12, 31)
            else:
                # Ejemplo: estamos en 31/01. Queremos fin de febrero.
                # Mes siguiente: 2. Mes subsiguiente: 3.
                # Dia 1 del mes subsiguiente - 1 día.
                next_m_sub = curr_m + 2
                next_end = date(curr_y, next_m_sub, 1) - pd.Timedelta(days=1)
                next_end = next_end.date()

# Añadir el periodo en curso (año/trimestre/mes actual) si no está completo pero está dentro del rango
today = date.today()
if period_option == "Anual":
    # Si el año actual no se ha completado, añadir una entrada especial para el año en curso
    current_year_end = date(today.year, 12, 31)
    # Verificar si el año en curso no está ya en period_ends y el año actual está dentro del rango
    if current_year_end not in period_ends and today >= start_d:
        # Usar la fecha de hoy para evaluar el valor actual del año en curso
        period_ends.append(today)  # Añadimos la fecha actual como "corte" del año en curso
elif period_option == "Trimestral":
    # Trimestre actual
    q = (today.month - 1) // 3 + 1
    if q == 4:
        current_q_end = date(today.year, 12, 31)
    else:
        m_end = q * 3
        d_end = 31 if m_end in [3, 12] else 30
        current_q_end = date(today.year, m_end, d_end)
    if current_q_end not in period_ends and today >= start_d:
        period_ends.append(today)
else:  # Mensual
    # Mes actual
    if today.month == 12:
        current_m_end = date(today.year, 12, 31)
    else:
        current_m_end = date(today.year, today.month + 1, 1) - pd.Timedelta(days=1)
        current_m_end = current_m_end.date()
    if current_m_end not in period_ends and today >= start_d:
        period_ends.append(today)

# FILTRO JERÁRQUICO 1: Tipo de Activo (Acción/Cripto)
tipos_avail = sorted(list(df_proc["Tipo"].unique()))
selected_tipos = st.sidebar.multiselect("Tipo de Activo", tipos_avail, default=tipos_avail)

# Filtrar DataFrame por tipo seleccionado para obtener tickers relevantes
if selected_tipos:
    df_tipo_filtered = df_proc[df_proc["Tipo"].isin(selected_tipos)]
else:
    df_tipo_filtered = df_proc

# Para filas con Nombre inválido, usar Ticker como fallback ANTES de construir filtros
df_proc["Nombre"] = df_proc.apply(
    lambda row: row["Ticker/Moneda"] if pd.isna(row["Nombre"]) or str(row["Nombre"]).strip() in ['', '#N/A', 'nan'] else row["Nombre"],
    axis=1
)

# FILTRO JERÁRQUICO 2: Nombre (solo los del tipo seleccionado) - ahora incluye todos
nombres_avail = sorted(list(df_tipo_filtered["Nombre"].dropna().unique()))
# También incluir tickers para filas sin nombre original
tickers_sin_nombre = df_tipo_filtered[df_tipo_filtered["Nombre"].isna()]["Ticker/Moneda"].unique()
for t in tickers_sin_nombre:
    if t not in nombres_avail:
        nombres_avail.append(t)
nombres_avail = sorted(nombres_avail)

selected_nombres = st.sidebar.multiselect(
    "Nombre", 
    nombres_avail, 
    default=nombres_avail,
    help="Filtra por nombre del activo. Los nombres mostrados dependen del Tipo de Activo seleccionado."
)

# Filtrar DataFrame por nombre seleccionado para obtener brokers/exchanges relevantes
if selected_nombres:
    df_nombre_filtered = df_tipo_filtered[df_tipo_filtered["Nombre"].isin(selected_nombres)]
else:
    df_nombre_filtered = df_tipo_filtered

# FILTRO JERÁRQUICO 3: Broker/Exchange (solo los de tipo y nombre seleccionados)
brokers_avail = sorted(list(df_nombre_filtered["Broker/Exchange"].dropna().unique()))
selected_brokers = st.sidebar.multiselect(
    "Broker/Exchange", 
    brokers_avail, 
    default=brokers_avail,
    help="Filtra por broker o exchange. Los brokers mostrados dependen del Tipo de Activo y Nombre seleccionados."
)

# Filtro Estado
estados_avail = ["Abierta", "Cerrada"]
selected_estados = st.sidebar.multiselect("Estado", estados_avail, default=estados_avail)

# Para filas con fecha inválida, usar fecha de hoy como fallback (no excluirlas)
df_proc["Fecha de adquisición (original)"] = df_proc["Fecha de adquisición"]
df_proc["Fecha de adquisición"] = df_proc["Fecha de adquisición"].apply(
    lambda x: x if pd.notna(x) else date.today()
)

# Crear máscara - ahora incluye filas por Nombre O Ticker
mask = (
    (df_proc["Fecha de adquisición"] >= start_d) &
    (df_proc["Fecha de adquisición"] <= end_d) &
    (df_proc["Tipo"].isin(selected_tipos)) &
    (df_proc["Nombre"].isin(selected_nombres)) &
    (df_proc["Broker/Exchange"].isin(selected_brokers)) &
    (df_proc["Estado"].isin(selected_estados))
)
df_filtered = df_proc[mask].copy()

if df_filtered.empty:
    st.warning("No hay datos que coincidan con los filtros seleccionados.")
    st.stop()

# -----------------------------------------------------------------------------
# Recálculo de datos faltantes/erróneos usando yfinance
# -----------------------------------------------------------------------------

@st.cache_data(ttl=3600, show_spinner=False)
def get_ticker_info_yf(ticker, mercado, tipo):
    """
    Obtiene información básica del ticker desde yfinance:
    - Nombre largo
    - Moneda de cotización
    """
    try:
        if tipo == "cripto":
            ticker_yf = f"{ticker}-EUR"
        else:
            # Usar resolve_yahoo_ticker para obtener el símbolo correcto
            ticker_yf = resolve_yahoo_ticker(ticker, mercado, "valor", None)
            if not ticker_yf:
                ticker_yf = ticker
        
        t_obj = yf.Ticker(ticker_yf)
        info = t_obj.info
        
        # Verificar que obtuvimos datos válidos
        if not info or info.get('regularMarketPrice') is None:
            # Si no hay precio, probablemente el símbolo no es válido
            return None, None
        
        nombre = info.get('longName') or info.get('shortName') or ticker
        moneda = info.get('currency', 'EUR')
        
        return nombre, moneda
    except:
        return None, None

@st.cache_data(ttl=3600, show_spinner=False)
def get_historical_price_yf(ticker, mercado, moneda_original, fecha, tipo):
    """
    Obtiene el precio histórico a una fecha específica en EUR.
    """
    try:
        if tipo == "cripto":
            ticker_yf = f"{ticker}-EUR"
        else:
            ticker_yf = resolve_yahoo_ticker(ticker, mercado, "valor", moneda_original)
        
        # Convertir fecha a Timestamp
        ts_date = pd.Timestamp(fecha)
        
        # Obtener precio y tipo de cambio
        price = get_price_yahoo(ticker, mercado, moneda_original, ts_date, "valor" if tipo != "cripto" else "cripto")
        fx = get_exchange_rate_yahoo(moneda_original, ts_date) if moneda_original and moneda_original != 'EUR' else 1.0
        
        if pd.notna(price) and pd.notna(fx):
            return price * fx
        return None
    except:
        return None

def enrich_position_data(row):
    """
    Recalcula/corrige datos de una posición usando yfinance:
    - Nombre (si está vacío o es #N/A)
    - Moneda (si está vacía o es #N/A)
    - Valor de adquisición (si está vacío, se calcula como cantidad × precio histórico)
    """
    ticker = row["Ticker/Moneda"]
    mercado = row["Mercado"]
    tipo = row["Tipo"]
    tipo_yf = "cripto" if tipo == "Cripto" else "valor"
    
    # Valores originales
    nombre = row.get("Nombre")
    moneda = row.get("Moneda")
    valor_adq = row.get("Valor de adquisición")
    cantidad = row.get("Número de acciones/criptos")
    fecha_adq = row.get("Fecha de adquisición")
    
    # Verificar si necesitamos recalcular
    nombre_invalido = pd.isna(nombre) or str(nombre).strip() in ['', '#N/A', 'nan']
    moneda_invalida = pd.isna(moneda) or str(moneda).strip() in ['', '#N/A', 'nan']
    valor_invalido = pd.isna(valor_adq) or valor_adq == 0
    
    # Si hay datos inválidos, consultamos yfinance
    if nombre_invalido or moneda_invalida:
        yf_nombre, yf_moneda = get_ticker_info_yf(ticker, mercado, tipo_yf)
        if nombre_invalido and yf_nombre:
            nombre = yf_nombre
        if moneda_invalida and yf_moneda:
            moneda = yf_moneda
    
    # Si el valor de adquisición es inválido, lo recalculamos
    if valor_invalido and pd.notna(cantidad) and cantidad > 0 and pd.notna(fecha_adq):
        precio_historico = get_historical_price_yf(ticker, mercado, moneda, fecha_adq, tipo_yf)
        if precio_historico:
            valor_adq = cantidad * precio_historico
    
    return pd.Series([nombre, moneda, valor_adq])

# Aplicar enriquecimiento de datos
with st.spinner("Verificando y corrigiendo datos del Excel con yfinance..."):
    enriched = df_filtered.apply(enrich_position_data, axis=1)
    df_filtered["Nombre"] = enriched[0]
    df_filtered["Moneda"] = enriched[1]
    df_filtered["Valor de adquisición"] = enriched[2]

# Mostrar aviso si hubo correcciones
filas_corregidas = df_filtered[
    (df_filtered["Fecha de adquisición (original)"].isna()) |
    (df_filtered["Nombre"] != df_proc.loc[df_filtered.index, "Nombre"]) |
    (df_filtered["Moneda"] != df_proc.loc[df_filtered.index, "Moneda"])
]
if not filas_corregidas.empty:
    with st.expander(f"⚠️ {len(filas_corregidas)} posiciones corregidas automáticamente", expanded=False):
        st.caption("Estas posiciones tenían datos faltantes o erróneos en el Excel y fueron corregidas usando yfinance:")
        st.dataframe(filas_corregidas[["Ticker/Moneda", "Nombre", "Moneda", "Fecha de adquisición", "Valor de adquisición"]].head(20))

# -----------------------------------------------------------------------------
# Cálculo de Precio Actual (Valoración a fecha fin de filtro)
# -----------------------------------------------------------------------------

def calculate_valuations(row):
    cantidad = row["Número de acciones/criptos"]
    if pd.isna(cantidad) or cantidad == 0:
        return pd.Series([0.0, 0.0])

    # Si está cerrada, mantenemos el valor de venta real
    if row["Estado"] == "Cerrada":
        total = row["Valor de venta"]
        # Unitario implícito de venta
        unit = total / cantidad if cantidad != 0 else 0.0
        return pd.Series([unit, total])
    
    # Si está abierta, calculamos valor a fecha end_d
    ticker = row["Ticker/Moneda"]
    mercado = row["Mercado"]
    moneda = row["Moneda"]
    
    tipo = "valor" if row["Tipo"] == "Acción" else "cripto"
    
    # Convert date to timestamp for the function
    ts_date = pd.Timestamp(end_d)
    
    try:
        price = get_price_yahoo(ticker, mercado, moneda, ts_date, tipo)
        fx = get_exchange_rate_yahoo(moneda, ts_date)
        
        if pd.isna(price) or pd.isna(fx):
            # Fallback: si no encontramos precio, usamos el de adquisición
            total = row["Valor de adquisición"]
            unit = total / cantidad if cantidad != 0 else 0.0
            return pd.Series([unit, total])
            
        unit_eur = price * fx
        total_eur = cantidad * unit_eur
        return pd.Series([unit_eur, total_eur])
    except Exception:
        total = row["Valor de adquisición"]
        unit = total / cantidad if cantidad != 0 else 0.0
        return pd.Series([unit, total])

with st.spinner(f"Calculando valoraciones a fecha {end_d}..."):
    df_filtered[["Actual unitario (€)", "Precio Actual"]] = df_filtered.apply(calculate_valuations, axis=1)

# -----------------------------------------------------------------------------
# Cálculo de Métricas Fundamentales y Técnicas (PER, EPS, MN1000)
# -----------------------------------------------------------------------------

@st.cache_data(ttl=3600, show_spinner=False)
def get_fundamentals_and_technicals_v3(ticker, mercado, moneda, tipo):
    """
    Obtiene PER, EPS, Media Móvil 200 sesiones y Media Móvil 1000 sesiones.
    Devuelve (per, eps, mn200, mn1000).
    """
    try:
        if tipo == "cripto":
            ticker_yf = f"{ticker}-{moneda}" if moneda else f"{ticker}-EUR"
        else:
            ticker_yf = resolve_yahoo_ticker(ticker, mercado, tipo, moneda)
            
        t_obj = yf.Ticker(ticker_yf)
        info = t_obj.info
        
        per = info.get('trailingPE')
        eps = info.get('trailingEps')
        
        # Descargamos 5 años de datos para asegurar suficientes sesiones
        hist = t_obj.history(period="5y")
        
        if not hist.empty and len(hist) > 0:
            # Media de las últimas 200 sesiones (aprox 10 meses)
            mn200 = hist['Close'].tail(200).mean()
            # Media de las últimas 1000 sesiones (aprox 4 años)
            mn1000 = hist['Close'].tail(1000).mean()
        else:
            mn200 = None
            mn1000 = None
            
        return pd.Series([per, eps, mn200, mn1000])
    except:
        return pd.Series([None, None, None, None])

# Solo calcular para posiciones abiertas, para ahorrar tiempo
# Opcional: Calcular para todas si se quiere ver histórico, pero PER/EPS son actuales.
# Lo haremos para todas las filas visibles para consistencia, aunque para cerradas el PER actual no aplica tanto a la operación pasada.
# Pero el usuario lo pide en la tabla.
with st.spinner("Obteniendo datos fundamentales (PER, EPS, MN200, MN1000)..."):
    # Optimizacion: Obtener datos únicos por ticker para no llamar a la API N veces
    unique_tickers = df_filtered[["Ticker/Moneda", "Mercado", "Moneda", "Tipo"]].drop_duplicates()
    
    fundamentals_map = {}
    for _, row in unique_tickers.iterrows():
        t = row["Ticker/Moneda"]
        # Convert tipo to match resolve_yahoo_ticker expected values
        tipo_resolved = "valor" if row["Tipo"] == "Acción" else "cripto"
        res = get_fundamentals_and_technicals_v3(t, row["Mercado"], row["Moneda"], tipo_resolved)
        fundamentals_map[t] = res
        
    def apply_fundamentals(row):
        return fundamentals_map.get(row["Ticker/Moneda"], pd.Series([None, None, None, None]))

    df_filtered[["PER", "EPS", "MN200", "MN1000"]] = df_filtered.apply(apply_fundamentals, axis=1)

# -----------------------------------------------------------------------------
# Cálculo de Columnas Temporales (Periodificación)
# -----------------------------------------------------------------------------

def get_value_at_date(row, target_date):
    """Calcula el valor de la posición en una fecha específica."""
    f_compra = row["Fecha de adquisición"]
    f_venta = row["Fecha de venta"]
    cantidad = row["Número de acciones/criptos"]
    
    if pd.isna(f_compra) or pd.isna(cantidad) or cantidad == 0:
        return 0.0
    
    # Si la fecha objetivo es anterior a la compra, valor 0
    if target_date < f_compra:
        return 0.0
    
    # Si la posición ya se vendió antes de la fecha objetivo, valor 0
    if pd.notna(f_venta) and f_venta <= target_date:
        return 0.0
        
    # Si la posición está viva en target_date
    ticker = row["Ticker/Moneda"]
    mercado = row["Mercado"]
    moneda = row["Moneda"]
    tipo = "valor" if row["Tipo"] == "Acción" else "cripto"
    
    ts_date = pd.Timestamp(target_date)
    
    try:
        price = get_price_yahoo(ticker, mercado, moneda, ts_date, tipo)
        fx = get_exchange_rate_yahoo(moneda, ts_date)
        
        if pd.isna(price) or pd.isna(fx):
            # Si no hay precio (ej. festivo), intentar buscar precio de adquisición si es reciente?
            # O simplemente devolver 0 o Nan?
            # Para evitar ceros feos, podríamos usar el precio de compra como fallback muy sucio,
            # pero mejor ser honestos: si no hay precio, 0 o NaN.
            # Sin embargo, get_price_yahoo ya tiene lógica de +/- 7 días.
            return 0.0 
            
        return cantidad * price * fx
    except:
        return 0.0

def get_period_return(row, period_start, period_end):
    """
    Calcula la rentabilidad acumulada de una posición durante un periodo específico.
    
    Rentabilidad del periodo = Valor al final del periodo - Valor al inicio del periodo
    
    Casos:
    1. Comprada ANTES del periodo, abierta al final: 
       Rentabilidad = Valor(fin periodo) - Valor(inicio periodo)
    
    2. Comprada DURANTE el periodo, abierta al final:
       Rentabilidad = Valor(fin periodo) - Valor de adquisición
    
    3. Comprada ANTES del periodo, vendida DURANTE el periodo:
       Rentabilidad = Valor de venta - Valor(inicio periodo)
    
    4. Comprada DURANTE el periodo, vendida DURANTE el periodo:
       Rentabilidad = Valor de venta - Valor de adquisición
    
    5. Comprada DESPUÉS del periodo: Rentabilidad = 0
    
    6. Vendida ANTES del periodo: Rentabilidad = 0
    """
    f_compra = row["Fecha de adquisición"]
    f_venta = row["Fecha de venta"]
    cantidad = row["Número de acciones/criptos"]
    valor_adquisicion = row["Valor de adquisición"]
    valor_venta = row["Valor de venta"]
    
    # Validaciones básicas
    if pd.isna(f_compra) or pd.isna(cantidad) or cantidad == 0:
        return 0.0
    
    # Caso 5: Comprada después del periodo → sin rentabilidad en este periodo
    if f_compra > period_end:
        return 0.0
    
    # Caso 6: Vendida antes del inicio del periodo → sin rentabilidad en este periodo
    if pd.notna(f_venta) and f_venta < period_start:
        return 0.0
    
    # Obtener datos del ticker
    ticker = row["Ticker/Moneda"]
    mercado = row["Mercado"]
    moneda = row["Moneda"]
    tipo = "valor" if row["Tipo"] == "Acción" else "cripto"
    
    # --- Determinar VALOR INICIAL del periodo ---
    if f_compra >= period_start:
        # Comprada durante el periodo: valor inicial = valor de adquisición
        valor_inicio = valor_adquisicion if pd.notna(valor_adquisicion) else 0.0
    else:
        # Comprada antes del periodo: valor inicial = valoración al inicio del periodo
        ts_start = pd.Timestamp(period_start)
        try:
            price_start = get_price_yahoo(ticker, mercado, moneda, ts_start, tipo)
            fx_start = get_exchange_rate_yahoo(moneda, ts_start)
            if pd.notna(price_start) and pd.notna(fx_start):
                valor_inicio = cantidad * price_start * fx_start
            else:
                # Fallback: usar valor de adquisición
                valor_inicio = valor_adquisicion if pd.notna(valor_adquisicion) else 0.0
        except:
            valor_inicio = valor_adquisicion if pd.notna(valor_adquisicion) else 0.0
    
    # --- Determinar VALOR FINAL del periodo ---
    if pd.notna(f_venta) and f_venta <= period_end:
        # Vendida durante el periodo: valor final = valor de venta
        valor_fin = valor_venta if pd.notna(valor_venta) else 0.0
    else:
        # Abierta al final del periodo: valor final = valoración al final del periodo
        ts_end = pd.Timestamp(period_end)
        try:
            price_end = get_price_yahoo(ticker, mercado, moneda, ts_end, tipo)
            fx_end = get_exchange_rate_yahoo(moneda, ts_end)
            if pd.notna(price_end) and pd.notna(fx_end):
                valor_fin = cantidad * price_end * fx_end
            else:
                # Fallback: si no hay precio, asumir mismo valor que al inicio (rentabilidad 0)
                valor_fin = valor_inicio
        except:
            valor_fin = valor_inicio
    
    # Calcular rentabilidad del periodo
    return valor_fin - valor_inicio

# Calcular columnas históricas si hay periodos
# Ahora mostramos RENTABILIDAD del periodo (ganancia/pérdida) en lugar de valor absoluto
period_cols = []
if period_ends:
    progress_text = "Calculando rentabilidad por periodos. Esto puede tardar..."
    my_bar = st.progress(0, text=progress_text)
    total_steps = len(period_ends)
    
    for i, p_date in enumerate(period_ends):
        # Determinar fecha inicio y fin del periodo
        if period_option == "Anual":
            period_start = date(p_date.year, 1, 1)
            period_end = p_date  # Fin de año o fecha actual para YTD
            # Si es la fecha de hoy, marcar como año en curso (YTD = Year To Date)
            if p_date == today:
                col_name = f"Rtab. {p_date.year} (YTD)"
            else:
                col_name = f"Rtab. {p_date.year}"
        elif period_option == "Trimestral":
            # Determinar inicio del trimestre
            q = (p_date.month - 1) // 3 + 1
            period_start = date(p_date.year, (q - 1) * 3 + 1, 1)
            period_end = p_date
            if p_date == today:
                col_name = f"Rtab. {p_date.strftime('%Y-Q')}{q} (QTD)"
            else:
                col_name = f"Rtab. {p_date.strftime('%Y-Q')}{q}"
        else:  # Mensual
            period_start = date(p_date.year, p_date.month, 1)
            period_end = p_date
            if p_date == today:
                col_name = f"Rtab. {p_date.strftime('%Y-%m')} (MTD)"
            else:
                col_name = f"Rtab. {p_date.strftime('%Y-%m')}"
        
        # Evitar duplicados si end_d coincide con un periodo
        if col_name in df_filtered.columns: continue
        
        period_cols.append(col_name)
        
        # Calcular columna de RENTABILIDAD del periodo
        # Usa get_period_return para calcular ganancia/pérdida
        df_filtered[col_name] = df_filtered.apply(
            lambda r, ps=period_start, pe=period_end: get_period_return(r, ps, pe), 
            axis=1
        )
        
        my_bar.progress((i + 1) / total_steps, text=f"Calculando {col_name}...")
        
    my_bar.empty()

# -----------------------------------------------------------------------------
# 3. Cálculos de Métricas
# -----------------------------------------------------------------------------

# Permitir edición final en la tabla filtrada (especialmente para actualizar precios de abiertas)
st.markdown("### 📝 Datos de Inversiones (Editable)")
st.markdown("Puedes modificar el 'Precio Actual' para posiciones abiertas aquí:")

# Reordenar columnas según el orden deseado
# Calcular columna Resultado
df_filtered["Resultado"] = df_filtered["Precio Actual"] - df_filtered["Valor de adquisición"]

# Calcular columna Resultado (%)
# Evitar división por cero
df_filtered["Resultado (%)"] = df_filtered.apply(
    lambda x: (x["Resultado"] / x["Valor de adquisición"] * 100) if x["Valor de adquisición"] != 0 else 0.0, 
    axis=1
)

# -----------------------------------------------------------------------------
# Cálculo de Resultado YTD (Year To Date - rendimiento del año en curso)
# -----------------------------------------------------------------------------
def calc_resultado_ytd(row):
    """
    Calcula el resultado del año en curso (YTD).
    - Si la posición fue comprada este año: Valor Actual - Valor de Adquisición
    - Si la posición existía antes del 1 de enero: Valor Actual - Valor al 1 de enero
    - Si la posición fue vendida antes del inicio de este año: 0
    """
    try:
        f_compra = row["Fecha de adquisición"]
        f_venta = row["Fecha de venta"]
        cantidad = row["Número de acciones/criptos"]
        valor_actual = row["Precio Actual"]
        
        # Validaciones básicas
        if pd.isna(f_compra) or pd.isna(cantidad) or cantidad == 0:
            return pd.Series([0.0, 0.0])
        
        # Convertir a date si es necesario
        if isinstance(f_compra, str):
            try:
                f_compra = datetime.strptime(f_compra, "%Y-%m-%d").date()
            except:
                return pd.Series([0.0, 0.0])
        elif isinstance(f_compra, pd.Timestamp):
            f_compra = f_compra.date()
            
        if pd.notna(f_venta):
            if isinstance(f_venta, str):
                try:
                    f_venta = datetime.strptime(f_venta, "%Y-%m-%d").date()
                except:
                    f_venta = None
            elif isinstance(f_venta, pd.Timestamp):
                f_venta = f_venta.date()
        
        # Inicio del año en curso
        inicio_anio = date(today.year, 1, 1)
        
        # Si la posición se vendió antes del inicio de este año, no hay resultado YTD
        if pd.notna(f_venta) and f_venta < inicio_anio:
            return pd.Series([0.0, 0.0])
        
        # Determinar el valor de referencia inicial para YTD
        if f_compra >= inicio_anio:
            # Comprada este año: usamos el valor de adquisición
            valor_inicio_ytd = row["Valor de adquisición"]
        else:
            # Existía antes del 1 de enero: calcular valor al 1 de enero
            valor_inicio_ytd = get_value_at_date(row, inicio_anio)
            # Si no se pudo obtener precio al 1 de enero, usar valor de adquisición como fallback
            if valor_inicio_ytd == 0.0:
                valor_inicio_ytd = row["Valor de adquisición"]
        
        # Determinar el valor final
        if pd.notna(f_venta) and f_venta <= today:
            # Se vendió este año: usar valor de venta
            valor_final_ytd = row["Valor de venta"]
        else:
            # Posición abierta: usar precio actual
            valor_final_ytd = valor_actual
        
        # Calcular resultado YTD
        resultado_ytd = valor_final_ytd - valor_inicio_ytd
        
        # Calcular porcentaje YTD
        if valor_inicio_ytd != 0:
            resultado_ytd_pct = (resultado_ytd / valor_inicio_ytd) * 100
        else:
            resultado_ytd_pct = 0.0
            
        return pd.Series([resultado_ytd, resultado_ytd_pct])
        
    except Exception:
        return pd.Series([0.0, 0.0])

with st.spinner("Calculando resultado YTD..."):
    df_filtered[["Resultado YTD", "Resultado YTD (%)"]] = df_filtered.apply(calc_resultado_ytd, axis=1)

# -----------------------------------------------------------------------------
# Cálculo de Métricas de Rentabilidad por Fila (MWR, TWR, CAGR)
# -----------------------------------------------------------------------------
def calc_row_metrics(row):
    try:
        # Obtener fechas y valores
        start_date = row["Fecha de adquisición"]
        start_val = row["Valor de adquisición"]
        
        if pd.isna(start_date) or pd.isna(start_val) or start_val == 0:
            return pd.Series([0.0, 0.0, 0.0])
            
        # Convertir a date si es timestamp
        if isinstance(start_date, pd.Timestamp):
            start_date = start_date.date()
            
        if row["Estado"] == "Cerrada":
            end_date = row["Fecha de venta"]
            end_val = row["Valor de venta"]
        else:
            # Abierta: Usamos fecha de hoy (o end_d del filtro) y Precio Actual
            end_date = date.today() # Usamos hoy para "Actual"
            end_val = row["Precio Actual"]
            
        if pd.isna(end_date):
            end_date = date.today()
        elif isinstance(end_date, pd.Timestamp):
            end_date = end_date.date()
            
        if pd.isna(end_val): end_val = 0.0
        
        # TWR (Total Return para un solo periodo)
        # Fórmula: (Valor Final - Valor Inicial) / Valor Inicial
        # Para caso sin flujos intermedios, TWR = MWR simple = ROI absoluto
        twr_fraction = (end_val - start_val) / start_val if start_val != 0 else 0.0
        
        # MWR (XIRR) - Tasa anualizada
        # Flujos: Inversión inicial (-), Valor final (+)
        flows = [(start_date, -start_val), (end_date, end_val)]
        mwr_fraction = fm.xirr(flows)
        
        # CAGR - Tasa anualizada basada en TWR
        cagr_fraction = fm.calculate_cagr(twr_fraction, start_date, end_date)
        
        # Convertir a porcentaje (* 100) para mostrar en la tabla
        mwr_pct = mwr_fraction * 100
        twr_pct = twr_fraction * 100
        cagr_pct = cagr_fraction * 100
        
        return pd.Series([mwr_pct, twr_pct, cagr_pct])
    except Exception:
        return pd.Series([0.0, 0.0, 0.0])

with st.spinner("Calculando métricas detalladas (MWR, TWR, CAGR)..."):
    df_filtered[["MWR", "TWR", "CAGR"]] = df_filtered.apply(calc_row_metrics, axis=1)

# Convertir fechas a string para que AgGrid las muestre bien
for date_col in ["Fecha de adquisición", "Fecha de venta"]:
    if date_col in df_filtered.columns:
        df_filtered[date_col] = df_filtered[date_col].astype(str).replace("NaT", "")

# Reordenar columnas según el orden deseado
column_order = [
    'Ticker/Moneda',
    'Mercado',
    'Broker/Exchange',
    'Nombre',
    'Moneda',
    'Operación',
    'Número de acciones/criptos',
    'Fecha de adquisición',
    'Valor de adquisición',
    'Fecha de venta',
    'Valor de venta',
    'Actual unitario (€)',
    'Precio Actual',
    'Resultado',
    'Resultado (%)',
    'Resultado YTD',
    'Resultado YTD (%)',
    'MWR',
    'TWR',
    'CAGR',
    'PER',
    'EPS',
    'MN200',
    'MN1000',
    'Tipo',
    'Estado'
] + period_cols # Añadir columnas de periodos al final

# Filtrar solo las columnas que existen
existing_cols = [col for col in column_order if col in df_filtered.columns]
# Añadir columnas que no están en el orden pero existen en el DataFrame (excluyendo auxiliares)
cols_to_exclude = ['Fecha de adquisición (original)']  # Columnas auxiliares internas
remaining_cols = [col for col in df_filtered.columns if col not in existing_cols and col not in cols_to_exclude]
final_column_order = existing_cols + remaining_cols

# Reordenar
df_filtered = df_filtered[final_column_order]

# Configuración de AgGrid
gb = GridOptionsBuilder.from_dataframe(df_filtered)
# Habilitar filtrado, ordenado y redimensionado por defecto en todas las columnas
gb.configure_default_column(
    groupable=True, 
    value=True, 
    enableRowGroup=True, 
    aggFunc='sum', 
    editable=False,
    filter=True,
    sortable=True,
    resizable=True,
    minWidth=110
)

# Configurar columnas específicas (Texto y Fechas)
gb.configure_column("Ticker/Moneda", pinned="left", width=120)
gb.configure_column("Nombre", width=250)
gb.configure_column("Mercado", width=110)
gb.configure_column("Broker/Exchange", width=130)
gb.configure_column("Moneda", width=90)
gb.configure_column("Operación", width=100)
gb.configure_column("Fecha de adquisición", width=130)
gb.configure_column("Fecha de venta", width=130)
gb.configure_column("Tipo", width=100)
gb.configure_column("Estado", width=100)
gb.configure_column("Precio Actual", editable=False)

# Formateadores JS para AgGrid
currency_formatter = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined) {
        return '';
    }
    return new Intl.NumberFormat('en-US', {
        minimumFractionDigits: 0,
        maximumFractionDigits: 0
    }).format(params.value) + ' €';
}
""")

currency_2_decimals_formatter = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined) {
        return '';
    }
    return new Intl.NumberFormat('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(params.value) + ' €';
}
""")

number_formatter = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined) {
        return '';
    }
    return new Intl.NumberFormat('en-US', {
        minimumFractionDigits: 0,
        maximumFractionDigits: 4
    }).format(params.value);
}
""")

# ... (otros formateadores se mantienen igual, pero necesitamos re-insertar el bloque de configuración de columnas para usar el nuevo)

# Configurar columnas numéricas
numeric_cols = ["Valor de adquisición", "Valor de venta", "Actual unitario (€)", "Precio Actual", "Resultado"] + period_cols
for col in numeric_cols:
    if col == "Actual unitario (€)":
         # Usar currency_2_decimals_formatter para 2 decimales y símbolo €
         gb.configure_column(col, type=["numericColumn", "numberColumnFilter"], valueFormatter=currency_2_decimals_formatter, width=150)
    else:
         gb.configure_column(col, type=["numericColumn", "numberColumnFilter"], valueFormatter=currency_formatter, width=160)

percent_formatter = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined) {
        return '';
    }
    return new Intl.NumberFormat('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(params.value) + ' %';
}
""")

percent_1_decimal_formatter = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined) {
        return '';
    }
    return new Intl.NumberFormat('en-US', {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1
    }).format(params.value) + ' %';
}
""")

integer_formatter = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined) {
        return '';
    }
    return new Intl.NumberFormat('en-US', {
        minimumFractionDigits: 0,
        maximumFractionDigits: 0
    }).format(params.value);
}
""")

color_cell_style = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined) {
        return null;
    }
    
    let val = params.value;
    let color = '';
    let textColor = 'black';
    
    if (val > 0) {
        if (val > 50) color = '#28a745'; 
        else if (val > 20) color = '#5dd879'; 
        else if (val > 0) color = '#c3e6cb'; 
        else color = 'transparent';
        if (val > 20) textColor = 'white';
    } else if (val < 0) {
        if (val < -50) color = '#dc3545'; 
        else if (val < -20) color = '#f5c6cb'; 
        else if (val < 0) color = '#f8d7da'; 
        else color = 'transparent';
        if (val < -50) textColor = 'white';
    }
    
    if (color) {
        return {'backgroundColor': color, 'color': textColor, 'fontWeight': 'bold'};
    }
    return null;
}
""")

mn1000_style = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined || params.data['Actual unitario (€)'] === null) {
        return null;
    }
    
    let mn1000 = params.value;
    let current_price = params.data['Actual unitario (€)']; 
    
    if (current_price === null || current_price === undefined) return null;
    
    if (current_price > mn1000) {
        return {'color': '#dc3545', 'fontWeight': 'bold'};
    } else if (current_price < mn1000) {
        return {'color': '#28a745', 'fontWeight': 'bold'};
    }
    return null;
}
""")

mn200_style = JsCode("""
function(params) {
    if (params.value === null || params.value === undefined || params.data['Actual unitario (€)'] === null) {
        return null;
    }
    
    let mn200 = params.value;
    let current_price = params.data['Actual unitario (€)']; 
    
    if (current_price === null || current_price === undefined) return null;
    
    if (current_price > mn200) {
        return {'color': '#dc3545', 'fontWeight': 'bold'};
    } else if (current_price < mn200) {
        return {'color': '#28a745', 'fontWeight': 'bold'};
    }
    return null;
}
""")

# Configurar columnas numéricas


gb.configure_column("Número de acciones/criptos", type=["numericColumn", "numberColumnFilter"], valueFormatter=number_formatter, width=180)

# Configurar Resultado (%)
gb.configure_column("Resultado (%)", 
                    type=["numericColumn", "numberColumnFilter"], 
                    valueFormatter=percent_formatter, 
                    cellStyle=color_cell_style,
                    width=130)

# Configurar Resultado YTD (valor en €)
gb.configure_column("Resultado YTD", 
                    type=["numericColumn", "numberColumnFilter"], 
                    valueFormatter=currency_formatter, 
                    width=140)

# Configurar Resultado YTD (%) con colores condicionales
gb.configure_column("Resultado YTD (%)", 
                    type=["numericColumn", "numberColumnFilter"], 
                    valueFormatter=percent_formatter, 
                    cellStyle=color_cell_style,
                    width=140)

# Configurar Métricas de Rentabilidad
gb.configure_column("MWR", type=["numericColumn", "numberColumnFilter"], valueFormatter=percent_formatter, width=110)
gb.configure_column("TWR", type=["numericColumn", "numberColumnFilter"], valueFormatter=percent_formatter, width=110)
gb.configure_column("CAGR", type=["numericColumn", "numberColumnFilter"], valueFormatter=percent_formatter, width=110)

# Configurar nuevas columnas
gb.configure_column("PER", type=["numericColumn", "numberColumnFilter"], valueFormatter=integer_formatter, width=100)
gb.configure_column("EPS", type=["numericColumn", "numberColumnFilter"], valueFormatter=percent_1_decimal_formatter, width=100)
gb.configure_column("MN200", 
                    type=["numericColumn", "numberColumnFilter"], 
                    valueFormatter=currency_formatter, 
                    cellStyle=mn200_style,
                    headerName="MN200 (EUR)",
                    width=140)
gb.configure_column("MN1000", 
                    type=["numericColumn", "numberColumnFilter"], 
                    valueFormatter=currency_formatter, 
                    cellStyle=mn1000_style,
                    headerName="MN1000 (EUR)",
                    width=150)

# Habilitar barra de estado con agregaciones (suma de seleccionados)
gb.configure_grid_options(
    statusBar={
        'statusPanels': [
            {'statusPanel': 'agTotalAndFilteredRowCountComponent', 'align': 'left'},
            {'statusPanel': 'agTotalRowCountComponent', 'align': 'center'},
            {'statusPanel': 'agFilteredRowCountComponent'},
            {'statusPanel': 'agSelectedRowCountComponent'},
            {'statusPanel': 'agAggregationComponent'}
        ]
    },
    enableRangeSelection=True,
    rowSelection='multiple'
)

# Habilitar selección de filas con checkbox
gb.configure_selection(selection_mode='multiple', use_checkbox=True)

gridOptions = gb.build()

grid_response = AgGrid(
    df_filtered,
    gridOptions=gridOptions,
    update_mode=GridUpdateMode.MODEL_CHANGED,  # Captura filtros y cambios
    data_return_mode='FILTERED_AND_SORTED', 
    fit_columns_on_grid_load=False,
    enable_enterprise_modules=False,
    height=500,
    width='100%',
    theme='streamlit',
    allow_unsafe_jscode=True
)

# df_edited contiene las filas filtradas en AgGrid (puede estar paginado)
df_edited = grid_response['data']

# -----------------------------------------------------------------------------
# Botón de descarga Excel
# -----------------------------------------------------------------------------
def convert_df_to_excel(df):
    """Convierte DataFrame a bytes de Excel para descarga."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Rentabilidad')
    return output.getvalue()

# Preparar datos para descarga (usando df_filtered = todas las filas filtradas por sidebar)
excel_data = convert_df_to_excel(df_filtered)

col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 2])
with col_btn1:
    st.download_button(
        label="📥 Descargar Excel",
        data=excel_data,
        file_name=f"rentabilidad_{today.strftime('%Y%m%d')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        help=f"Descarga las {len(df_filtered)} posiciones filtradas en formato Excel"
    )
with col_btn2:
    st.caption(f"📋 {len(df_filtered)} posiciones")

# -----------------------------------------------------------------------------
# Expander de depuración: mostrar tabla original
# -----------------------------------------------------------------------------
with st.expander("🔍 Ver datos originales (depuración)", expanded=False):
    st.caption(f"Total de filas en df_filtered (después de filtros sidebar): **{len(df_filtered)}**")
    st.caption(f"Total de filas en df_edited (devueltas por AgGrid): **{len(df_edited)}**")
    st.dataframe(df_filtered, use_container_width=True, height=300)

# -----------------------------------------------------------------------------
# Tabla de Resumen/Totales (usando df_edited - filas visibles en la tabla)
# -----------------------------------------------------------------------------
st.markdown("### 📊 Resumen de Totales (filtrado)")
st.caption(f"📋 Basado en **{len(df_edited)}** posiciones visibles en la tabla")

# Calcular totales sobre las filas visibles en AgGrid (después de todos los filtros)
if not df_edited.empty and len(df_edited) > 0:
    # Separar abiertas y cerradas para cálculos correctos
    df_abiertas_filt = df_edited[df_edited["Estado"] == "Abierta"] if "Estado" in df_edited.columns else df_edited
    df_cerradas_filt = df_edited[df_edited["Estado"] == "Cerrada"] if "Estado" in df_edited.columns else pd.DataFrame()
    
    # Totales de valores monetarios
    total_valor_adq = pd.to_numeric(df_edited["Valor de adquisición"], errors='coerce').sum()
    total_valor_venta = pd.to_numeric(df_cerradas_filt["Valor de venta"], errors='coerce').sum() if not df_cerradas_filt.empty else 0
    
    # Valor Actual: solo posiciones ABIERTAS (las cerradas ya no tienen "valor actual" relevante)
    total_precio_actual_abiertas = pd.to_numeric(df_abiertas_filt["Precio Actual"], errors='coerce').sum() if not df_abiertas_filt.empty else 0
    # Para el cálculo de resultado total, usamos todos
    total_precio_actual = pd.to_numeric(df_edited["Precio Actual"], errors='coerce').sum()
    
    total_resultado = pd.to_numeric(df_edited["Resultado"], errors='coerce').sum()
    total_resultado_ytd = pd.to_numeric(df_edited["Resultado YTD"], errors='coerce').sum()
    
    # Valor de adquisición solo de abiertas (para mostrar en valoraciones)
    total_valor_adq_abiertas = pd.to_numeric(df_abiertas_filt["Valor de adquisición"], errors='coerce').sum() if not df_abiertas_filt.empty else 0
    
    # Calcular porcentajes correctamente (sobre los totales, no sumando %)
    resultado_pct_total = (total_resultado / total_valor_adq * 100) if total_valor_adq != 0 else 0.0
    
    # Para Resultado YTD %, necesitamos el valor al inicio del año
    # Aproximación: usar Precio Actual - Resultado YTD como base
    total_valor_inicio_ytd = total_precio_actual - total_resultado_ytd
    resultado_ytd_pct_total = (total_resultado_ytd / total_valor_inicio_ytd * 100) if total_valor_inicio_ytd != 0 else 0.0
    
    # Número de posiciones
    num_posiciones = len(df_edited)
    num_abiertas = len(df_abiertas_filt)
    num_cerradas = len(df_cerradas_filt)
    
    # Colores para resultados
    color_resultado = "#28a745" if total_resultado >= 0 else "#dc3545"
    color_resultado_ytd = "#28a745" if total_resultado_ytd >= 0 else "#dc3545"
    
    # Mostrar en columnas
    col1, col2, col3 = st.columns([1, 1, 2])
    
    with col1:
        st.markdown(f"""
        <div style="background: linear-gradient(135deg, {COLORS['card_bg']}, #F8FAFC); 
                    padding: 1.2rem; border-radius: 12px; border: 1px solid {COLORS['card_border']};">
            <h4 style="color: {COLORS['text_primary']}; margin: 0 0 1rem 0;">📈 Posiciones</h4>
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.5rem;">
                <span style="color: {COLORS['text_muted']};">Totales:</span>
                <span style="color: {COLORS['text_primary']}; font-weight: 600;">{num_posiciones}</span>
            </div>
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.5rem;">
                <span style="color: {COLORS['text_muted']};">Abiertas:</span>
                <span style="color: #28a745; font-weight: 600;">{num_abiertas}</span>
            </div>
            <div style="display: flex; justify-content: space-between;">
                <span style="color: {COLORS['text_muted']};">Cerradas:</span>
                <span style="color: #6c757d; font-weight: 600;">{num_cerradas}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
        <div style="background: linear-gradient(135deg, {COLORS['card_bg']}, #F8FAFC); 
                    padding: 1.2rem; border-radius: 12px; border: 1px solid {COLORS['card_border']};">
            <h4 style="color: {COLORS['text_primary']}; margin: 0 0 1rem 0;">💰 Resultados</h4>
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.5rem;">
                <span style="color: {COLORS['text_muted']};">Total:</span>
                <span style="color: {color_resultado}; font-weight: 600;">{total_resultado:,.0f} € ({resultado_pct_total:,.1f}%)</span>
            </div>
            <div style="display: flex; justify-content: space-between;">
                <span style="color: {COLORS['text_muted']};">YTD {today.year}:</span>
                <span style="color: {color_resultado_ytd}; font-weight: 600;">{total_resultado_ytd:,.0f} € ({resultado_ytd_pct_total:,.1f}%)</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"""
        <div style="background: linear-gradient(135deg, {COLORS['card_bg']}, #F8FAFC); 
                    padding: 1.2rem; border-radius: 12px; border: 1px solid {COLORS['card_border']};">
            <h4 style="color: {COLORS['text_primary']}; margin: 0 0 1rem 0;">📊 Valoraciones (Abiertas)</h4>
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.5rem;">
                <span style="color: {COLORS['text_muted']};">Coste Adquisición:</span>
                <span style="color: {COLORS['text_primary']}; font-weight: 600;">{total_valor_adq_abiertas:,.0f} €</span>
            </div>
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.5rem;">
                <span style="color: {COLORS['text_muted']};">Valor Actual:</span>
                <span style="color: {COLORS['primary_light']}; font-weight: 600;">{total_precio_actual_abiertas:,.0f} €</span>
            </div>
            <div style="display: flex; justify-content: space-between; border-top: 1px solid {COLORS['card_border']}; padding-top: 0.5rem; margin-top: 0.25rem;">
                <span style="color: {COLORS['text_muted']}; font-size: 0.85em;">Cerradas (Venta):</span>
                <span style="color: {COLORS['text_secondary']}; font-weight: 500; font-size: 0.85em;">{total_valor_venta:,.0f} €</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

else:
    st.info("No hay datos para mostrar. Ajusta los filtros.")

# Recuperar tipos de datos correctos (especialmente fechas) tras edición en AgGrid
# AgGrid devuelve todo como strings o números simples, las fechas vienen como strings
for col in ["Fecha de adquisición", "Fecha de venta"]:
    if col in df_edited.columns:
        df_edited[col] = pd.to_datetime(df_edited[col], format='%Y-%m-%d', errors='coerce').dt.date

# Recalcular métricas con los datos editados
def calculate_kpis(row):
    cantidad = row["Número de acciones/criptos"]
    precio_compra = row["Valor de adquisición"]
    precio_actual = row["Precio Actual"]
    
    # Manejo de nulos
    if pd.isna(cantidad): cantidad = 0.0
    if pd.isna(precio_compra): precio_compra = 0.0
    if pd.isna(precio_actual): precio_actual = 0.0
    
    # Asumimos que "Valor de adquisición" y "Precio Actual" son TOTALES (Coste Total y Valor Total Actual)
    # Por tanto, no multiplicamos por cantidad nuevamente.
    inversion_inicial = precio_compra
    valor_actual = precio_actual
    pnl = valor_actual - inversion_inicial
    roi_pct = (pnl / inversion_inicial) * 100 if inversion_inicial != 0 else 0
    
    # Días invertidos
    fecha_fin = row["Fecha de venta"] if pd.notna(row["Fecha de venta"]) else date.today()
    if pd.notna(row["Fecha de adquisición"]) and pd.notna(fecha_fin):
        dias = (fecha_fin - row["Fecha de adquisición"]).days
        dias = max(1, dias) # Evitar división por cero
    else:
        dias = 1
    
    # CAGR
    # ((Valor Final / Valor Inicial)^(365/días)) - 1
    if inversion_inicial > 0 and valor_actual > 0:
        try:
            cagr = ((valor_actual / inversion_inicial) ** (365 / dias)) - 1
        except:
            cagr = 0.0
    else:
        cagr = 0.0
        
    return pd.Series([inversion_inicial, valor_actual, pnl, roi_pct, dias, cagr * 100])

df_edited[["Inversión Inicial", "Valor Final", "PnL €", "ROI %", "Días", "CAGR %"]] = df_edited.apply(calculate_kpis, axis=1)

# KPIs Globales
# KPIs Globales

# Preparación de datos para YTD
year_current = end_d.year
# Usamos 1 de enero como fecha de referencia para YTD (consistente con calc_resultado_ytd)
inicio_anio_ref = date(year_current, 1, 1)

def get_ytd_start_val(row):
    # Si no hay fecha de adquisición, 0
    if pd.isna(row["Fecha de adquisición"]):
        return 0.0
    # Si comprada este año (o después del cierre anterior), coste
    if row["Fecha de adquisición"].year >= year_current:
        return row["Valor de adquisición"]
    # Si no, valor al 1 de enero del año actual
    return get_value_at_date(row, inicio_anio_ref)

# Calculamos valor inicio año solo si es necesario (para métricas YTD)
# Lo hacemos sobre df_edited para tener coherencia, aunque el valor histórico viene de Yahoo
with st.spinner("Calculando métricas YTD..."):
    df_edited["Valor Inicio Año"] = df_edited.apply(get_ytd_start_val, axis=1)

# Segmentación
df_abiertas = df_edited[df_edited["Estado"] == "Abierta"]
df_cerradas = df_edited[df_edited["Estado"] == "Cerrada"]
df_cerradas_anio = df_cerradas[pd.to_datetime(df_cerradas["Fecha de venta"]).dt.year == year_current]

# --- 1. PyG A ORIGEN (Desde el inicio) ---
# Realizadas: Total histórico de cerradas en el filtro
pyg_origen_realizadas = (df_cerradas["Valor de venta"] - df_cerradas["Valor de adquisición"]).sum()
# No Realizadas: Valor Actual - Coste (Abiertas)
pyg_origen_no_realizadas = (df_abiertas["Precio Actual"] - df_abiertas["Valor de adquisición"]).sum()
# Total Origen
pyg_origen_total = pyg_origen_realizadas + pyg_origen_no_realizadas

# --- 2. PyG EN EL AÑO (YTD) ---
# Realizadas YTD: Venta - Valor Inicio Año (para las cerradas este año)
# Nota: Si se compró este año, Valor Inicio Año = Coste. Si venía de antes, Valor Inicio Año = Valor @ 31-Dic
pyg_anio_realizadas = (df_cerradas_anio["Valor de venta"] - df_cerradas_anio["Valor Inicio Año"]).sum()

# No Realizadas YTD: Precio Actual - Valor Inicio Año (para las abiertas)
pyg_anio_no_realizadas = (df_abiertas["Precio Actual"] - df_abiertas["Valor Inicio Año"]).sum()

# Total Año
pyg_anio_total = pyg_anio_realizadas + pyg_anio_no_realizadas

# Valor Portfolio (Solo abiertas)
valor_total_portfolio = df_abiertas["Precio Actual"].sum()

# -----------------------------------------------------------------------------
# 4. Cálculo de Métricas Avanzadas (XIRR, TWR) y Línea Temporal
# -----------------------------------------------------------------------------

# --- Funciones Auxiliares ---
def xirr(transactions):
    """
    Calcula la Tasa Interna de Retorno (XIRR).
    transactions: lista de tuplas (fecha, monto). Monto negativo = inversión.
    """
    if not transactions: return 0.0
    dates = [t[0] for t in transactions]
    amounts = [t[1] for t in transactions]
    
    if not amounts or min(amounts) >= 0 or max(amounts) <= 0: return 0.0
    
    min_date = min(dates)
    # Normalizar fechas a años desde el inicio
    years = [(d - min_date).days / 365.0 for d in dates]
    
    # Función NPV y su derivada para Newton-Raphson
    def npv(r):
        return sum([a / ((1 + r) ** y) for a, y in zip(amounts, years)])
    
    def npv_prime(r):
        return sum([-y * a / ((1 + r) ** (y + 1)) for a, y in zip(amounts, years)])
        
    r = 0.1 # Guess inicial 10%
    for _ in range(50):
        try:
            val = npv(r)
            deriv = npv_prime(r)
            if deriv == 0: break
            new_r = r - val / deriv
            if abs(new_r - r) < 1e-5: return new_r
            r = new_r
        except:
            return 0.0
    return r

# --- Generación de Línea Temporal y Flujos Diarios ---
df_timeline = pd.DataFrame()
twr_origen = 0.0
twr_anio = 0.0
xirr_origen = 0.0
xirr_anio = 0.0

if not df_edited.empty:
    fechas_validas = df_edited["Fecha de adquisición"].dropna()
    if not fechas_validas.empty:
        start_date = fechas_validas.min()
        end_date = date.today()
        full_date_range = pd.date_range(start=start_date, end=end_date, freq='D').date
        
        # Asegurar que las columnas de fecha sean datetime64[ns] para comparaciones vectoriales rápidas y seguras
        # Esto evita errores de tipo "Cannot compare Timestamp with datetime.date"
        df_calc = df_edited.copy()
        for col in ["Fecha de adquisición", "Fecha de venta"]:
            if col in df_calc.columns:
                df_calc[col] = pd.to_datetime(df_calc[col], errors='coerce')

        # Pre-calcular flujos diarios (Compras y Ventas)
        # Diccionario: fecha -> flujo neto (positivo = entrada de dinero al portfolio, negativo = salida)
        daily_flows = {d: 0.0 for d in full_date_range}
        
        # Usamos df_edited original para iterar flujos, asumiendo que las fechas son comparables con las claves del dict (date)
        # O mejor, usamos df_calc y convertimos a date al guardar en dict
        for _, row in df_calc.iterrows():
            f_compra = row["Fecha de adquisición"]
            v_compra = row["Valor de adquisición"]
            f_venta = row["Fecha de venta"]
            v_venta = row["Valor de venta"]
            
            # Convertir a date si es timestamp
            if isinstance(f_compra, pd.Timestamp): f_compra = f_compra.date()
            if isinstance(f_venta, pd.Timestamp): f_venta = f_venta.date()
            
            if pd.notna(f_compra) and pd.notna(v_compra) and f_compra in daily_flows:
                daily_flows[f_compra] += v_compra # Aportación (+)
            
            if pd.notna(f_venta) and pd.notna(v_venta) and f_venta in daily_flows:
                daily_flows[f_venta] -= v_venta # Retirada (-)

        timeline_data = []
        
        # Para TWR acumulado
        cum_twr = 1.0
        cum_twr_ytd = 1.0
        ytd_started = False
        
        # Valor previo para TWR
        prev_val = 0.0

        for d in full_date_range:
            day_val = 0.0
            day_invested = 0.0
            
            # Convertir d a Timestamp para comparación compatible con pandas datetime64
            ts_d = pd.Timestamp(d)
            
            # Filtrar posiciones activas en fecha d usando el DataFrame con fechas normalizadas
            active_pos = df_calc[
                (df_calc["Fecha de adquisición"].notna()) &
                (df_calc["Fecha de adquisición"] <= ts_d) & 
                ((df_calc["Fecha de venta"].isna()) | (df_calc["Fecha de venta"] > ts_d))
            ]
            
            for _, row in active_pos.iterrows():
                f_ini = row["Fecha de adquisición"]
                # Convertir a date si es timestamp
                if isinstance(f_ini, pd.Timestamp): f_ini = f_ini.date()
                
                # Obtener cantidad y evitar división por cero
                cant = row["Número de acciones/criptos"]
                if pd.isna(cant) or cant == 0: cant = 1.0
                
                # PRECIO UNITARIO INICIAL
                # "Valor de adquisición" es el monto total pagado.
                total_ini = row["Valor de adquisición"]
                if pd.isna(total_ini): total_ini = 0.0
                p_ini_unit = total_ini / cant
                
                if row["Estado"] == "Cerrada":
                    f_fin = row["Fecha de venta"]
                    total_fin = row["Valor de venta"]
                    if pd.isna(total_fin): total_fin = 0.0
                    p_fin_unit = total_fin / cant
                else:
                    f_fin = date.today()
                    # "Precio Actual" viene de Yahoo y es UNITARIO
                    p_fin_unit = row["Precio Actual"]
                
                if pd.isna(f_fin): f_fin = date.today()
                if isinstance(f_fin, pd.Timestamp): f_fin = f_fin.date()
                
                if pd.isna(p_fin_unit): p_fin_unit = p_ini_unit

                # Interpolación de PRECIO UNITARIO
                total_days = (f_fin - f_ini).days
                if total_days > 0:
                    days_passed = (d - f_ini).days
                    progress = days_passed / total_days
                    progress = max(0.0, min(1.0, progress))
                    price_d_unit = p_ini_unit + (p_fin_unit - p_ini_unit) * progress
                else:
                    price_d_unit = p_ini_unit
                
                # Valor diario = Cantidad * Precio Unitario Interpolado
                day_val += cant * price_d_unit
                day_invested += total_ini # Capital invertido es el total pagado originalmente
            
            # Cálculo TWR Diario
            flow = daily_flows.get(d, 0.0)
            denom = prev_val + flow
            
            if denom > 10.0: 
                daily_r = (day_val - denom) / denom
            else:
                daily_r = 0.0
                
            cum_twr *= (1 + daily_r)
            
            if d.year == year_current:
                if not ytd_started:
                    ytd_started = True
                cum_twr_ytd *= (1 + daily_r)
            
            timeline_data.append({
                "Fecha": d,
                "Valor Portfolio": day_val,
                "Capital Invertido": day_invested,
                "Flujo Diario": flow,
                "Retorno Diario": daily_r
            })
            
            prev_val = day_val

        df_timeline = pd.DataFrame(timeline_data)

        # -----------------------------------------------------------------------------
        # 4. Cálculo de KPIs Globales y YTD
        # -----------------------------------------------------------------------------
        
        # MWR (XIRR) - A Origen
        tx_origen = []
        for _, row in df_edited.iterrows():
            if pd.notna(row["Fecha de adquisición"]) and pd.notna(row["Valor de adquisición"]):
                tx_origen.append((row["Fecha de adquisición"], -row["Valor de adquisición"]))
            if pd.notna(row["Fecha de venta"]) and pd.notna(row["Valor de venta"]):
                tx_origen.append((row["Fecha de venta"], row["Valor de venta"]))
        # Añadir valor final de abiertas
        abiertas_now = df_edited[df_edited["Estado"] == "Abierta"]
        # Calcular valor total actual sumando (Precio Actual * Cantidad) si Precio Actual es unitario
        # Pero en df_edited, "Precio Actual" ya parece ser unitario según la lógica anterior,
        # sin embargo, en calculate_kpis se usaba como Total.
        # Vamos a asegurar: En la carga inicial (línea ~400), "Precio Actual" se obtiene de Yahoo.
        # Si es unitario, debemos multiplicar por cantidad.
        # REVISIÓN: En la línea 450 aprox, se asigna row["Precio Actual"] = current_price (Unitario).
        # PERO luego en calculate_kpis (línea 700) se asumía TOTAL. ¡Ahí está la confusión!
        # Para XIRR necesitamos flujos de caja reales.
        # Inversión = Valor de adquisición (Total).
        # Valor Final = Cantidad * Precio Actual (Unitario).
        
        val_abiertas = (abiertas_now["Precio Actual"] * abiertas_now["Número de acciones/criptos"]).sum()
        
        if val_abiertas > 0:
            tx_origen.append((date.today(), val_abiertas))

        # Validación básica para XIRR
        if len(tx_origen) >= 2:
            xirr_origen = xirr(tx_origen) * 100
        else:
            xirr_origen = 0.0

        # TWR - A Origen
        twr_origen = (cum_twr - 1) * 100
        
        # TWR - YTD
        twr_anio = (cum_twr_ytd - 1) * 100

        # MWR (XIRR) - YTD
        tx_anio = []
        prev_year_end_dt = date(year_current - 1, 12, 31)
        val_start_ytd = 0.0

        # Buscar valor inicial YTD en timeline (Búsqueda robusta)
        if not df_timeline.empty and "Fecha" in df_timeline.columns:
            mask_prev = df_timeline["Fecha"] <= prev_year_end_dt
            if mask_prev.any():
                val_start_ytd = df_timeline.loc[mask_prev].iloc[-1]["Valor Portfolio"]

        # Si hay valor al inicio del año, cuenta como inversión inicial (-)
        if val_start_ytd > 0:
            tx_anio.append((date(year_current, 1, 1), -val_start_ytd))

        # Flujos durante el año (Compras y Ventas)
        for _, row in df_edited.iterrows():
            # Compras este año
            if pd.notna(row["Fecha de adquisición"]) and row["Fecha de adquisición"].year == year_current:
                tx_anio.append((row["Fecha de adquisición"], -row["Valor de adquisición"]))
            # Ventas este año
            if pd.notna(row["Fecha de venta"]) and row["Fecha de venta"].year == year_current:
                tx_anio.append((row["Fecha de venta"], row["Valor de venta"]))

        # Valor final (hoy)
        if val_abiertas > 0:
            tx_anio.append((date.today(), val_abiertas))

        # Validación para XIRR YTD
        has_negative = any(t[1] < 0 for t in tx_anio)
        has_positive = any(t[1] > 0 for t in tx_anio)

        if has_negative and has_positive:
            xirr_anio = xirr(tx_anio) * 100
        else:
            xirr_anio = 0.0


# -----------------------------------------------------------------------------
# 5. Visualización de KPIs (Nuevo Layout)
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# 5. Visualización de KPIs (Nuevo Layout)
# -----------------------------------------------------------------------------

# Calcular CAGR (Annualized TWR) - Solo si hay histórico suficiente
cagr_val = 0.0
if 'start_date' in locals() and start_date:
    days_total = (date.today() - start_date).days
    if days_total > 0:
        years = days_total / 365.25
        try:
            # twr_origen es % (ej: 50.0). Convertir a decimal para fórmula
            cagr_val = ((1 + twr_origen/100) ** (1/years) - 1) * 100
        except:
            cagr_val = 0.0

# Calcular capital invertido para ROI
# Capital invertido total = suma de todos los valores de adquisición (tanto abiertas como cerradas)
capital_invertido_total = df_edited["Valor de adquisición"].sum()

# Capital al inicio del año (para ROI YTD)
# Para abiertas: usar Valor Inicio Año
# Para cerradas en el año: usar Valor Inicio Año
capital_inicio_anio = df_abiertas["Valor Inicio Año"].sum() + df_cerradas_anio["Valor Inicio Año"].sum()

# Preparar diccionario de métricas
metrics_dict = {
    'portfolio_value': valor_total_portfolio,
    'pnl_total': pyg_origen_total,
    'pnl_ytd': pyg_anio_total,
    'mwr_origen': xirr_origen,
    'twr_origen': twr_origen,
    'mwr_ytd': xirr_anio,
    'twr_ytd': twr_anio,
    'cagr_origen': cagr_val,
    # Desgloses
    'pyg_origen_realizadas': pyg_origen_realizadas,
    'pyg_origen_no_realizadas': pyg_origen_no_realizadas,
    'pyg_anio_realizadas': pyg_anio_realizadas,
    'pyg_anio_no_realizadas': pyg_anio_no_realizadas,
    # Capital para ROI
    'capital_invertido_total': capital_invertido_total,
    'capital_inicio_anio': capital_inicio_anio
}

# Renderizar Dashboard
render_modern_ui(df_edited, df_timeline, metrics_dict)



# -----------------------------------------------------------------------------
# 5. Tabs de Análisis
# -----------------------------------------------------------------------------

tab1, tab2, tab3, tab4 = st.tabs(["📈 Evolución Temporal", "🔍 Análisis por Activo", "🧮 Métricas Detalladas", "📊 Evaluación valores"])

with tab1:
    st.subheader("Evolución del Valor del Portfolio")
    if 'df_timeline' in locals() and not df_timeline.empty:
        fig_evol = px.line(
            df_timeline, 
            x="Fecha", 
            y=["Valor Portfolio", "Capital Invertido"],
            title="Evolución Temporal (Interpolación Lineal de Precios)",
            color_discrete_map={"Valor Portfolio": "#00CC96", "Capital Invertido": "#636EFA"}
        )
        st.plotly_chart(fig_evol, width='stretch')
    else:
        st.info("No hay datos suficientes para generar la línea temporal.")

        
        # Tabla resumen por año
        if "Fecha de adquisición" in df_edited.columns:
            df_edited["Año Adquisición"] = pd.to_datetime(df_edited["Fecha de adquisición"]).dt.year
            resumen_anio = df_edited.groupby("Año Adquisición")[["PnL €", "Inversión Inicial"]].sum().reset_index()
            resumen_anio["ROI %"] = (resumen_anio["PnL €"] / resumen_anio["Inversión Inicial"]) * 100
            
            st.write("#### Resumen por Año de Adquisición")
            st.dataframe(resumen_anio.style.format({"PnL €": "{:.0f} €", "Inversión Inicial": "{:.0f} €", "ROI %": "{:.2f} %"}))

with tab2:
    col_t2_1, col_t2_2 = st.columns(2)
    
    with col_t2_1:
        st.subheader("Top 10 Performers (ROI €)")
        top_10 = df_edited.nlargest(10, "PnL €")
        fig_top = px.bar(
            top_10, 
            x="PnL €", 
            y="Ticker/Moneda", 
            orientation='h',
            color="PnL €",
            color_continuous_scale=["red", "green"],
            text_auto='.2s'
        )
        fig_top.update_layout(yaxis={'categoryorder':'total ascending'})
        st.plotly_chart(fig_top, use_container_width=True)
        
        st.subheader("Bottom 10 Performers (ROI €)")
        bot_10 = df_edited.nsmallest(10, "PnL €")
        fig_bot = px.bar(
            bot_10, 
            x="PnL €", 
            y="Ticker/Moneda", 
            orientation='h',
            color="PnL €",
            color_continuous_scale=["red", "green"],
            text_auto='.2s'
        )
        fig_bot.update_layout(yaxis={'categoryorder':'total descending'})
        st.plotly_chart(fig_bot, use_container_width=True)

    with col_t2_2:
        st.subheader("Distribución del Portfolio")
        # Solo posiciones abiertas para la distribución actual
        df_abiertas = df_edited[df_edited["Estado"] == "Abierta"]
        if not df_abiertas.empty:
            fig_pie = px.pie(
                df_abiertas, 
                values="Valor Final", 
                names="Ticker/Moneda", 
                title="Peso en Portfolio (Abiertas)"
            )
            # Etiquetas fuera con nombre y porcentaje
            fig_pie.update_traces(textposition='outside', textinfo='percent+label')
            st.plotly_chart(fig_pie, use_container_width=True)
        else:
            st.info("No hay posiciones abiertas para mostrar distribución.")

with tab3:
    st.subheader("Métricas Avanzadas")
    
    col_m1, col_m2, col_m3 = st.columns(3)
    
    # Tasa de acierto (solo cerradas)
    df_cerradas = df_edited[df_edited["Estado"] == "Cerrada"]
    if not df_cerradas.empty:
        wins = len(df_cerradas[df_cerradas["PnL €"] > 0])
        total_closed = len(df_cerradas)
        win_rate = (wins / total_closed) * 100
        
        avg_win = df_cerradas[df_cerradas["PnL €"] > 0]["PnL €"].mean()
        avg_loss = df_cerradas[df_cerradas["PnL €"] <= 0]["PnL €"].mean()
        
        col_m1.metric("Tasa de Acierto (Cerradas)", f"{win_rate:.1f} %")
        col_m2.metric("Ganancia Media", f"{avg_win:,.0f} €" if pd.notna(avg_win) else "0 €")
        col_m3.metric("Pérdida Media", f"{avg_loss:,.0f} €" if pd.notna(avg_loss) else "0 €")
    else:
        st.info("Necesitas cerrar posiciones para ver estadísticas de acierto.")

    # Distribución Positivo/Negativo (Global)
    pos_count = len(df_edited[df_edited["PnL €"] > 0])
    neg_count = len(df_edited[df_edited["PnL €"] <= 0])
    
    fig_dist = px.bar(
        x=["Positivas", "Negativas"], 
        y=[pos_count, neg_count],
        color=["Positivas", "Negativas"],
        color_discrete_map={"Positivas": "green", "Negativas": "red"},
        title="Conteo de Operaciones (Positivas vs Negativas)"
    )
    st.plotly_chart(fig_dist, width='stretch')



# Exportar
st.sidebar.markdown("---")

# CSV
csv = df_edited.to_csv(index=False).encode('utf-8')
st.sidebar.download_button(
    "📥 Descargar Datos (CSV)",
    csv,
    "inversiones_filtradas.csv",
    "text/csv",
    key='download-csv'
)

# Excel
buffer = io.BytesIO()
with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
    df_edited.to_excel(writer, index=False, sheet_name='Inversiones')
    
st.sidebar.download_button(
    label="📥 Descargar Datos (Excel)",
    data=buffer.getvalue(),
    file_name="inversiones_filtradas.xlsx",
    mime="application/vnd.ms-excel"
)

with tab4:
    st.subheader("Evaluación de Valores Individuales")
    
    # Selector de Ticker
    tickers_avail = sorted(list(df_edited["Ticker/Moneda"].unique()))
    selected_ticker_eval = st.selectbox("Selecciona un activo para analizar:", [""] + tickers_avail)
    
    if selected_ticker_eval:
        # Obtener datos del activo seleccionado (usamos la primera fila que coincida)
        row_eval = df_edited[df_edited["Ticker/Moneda"] == selected_ticker_eval].iloc[0]
        mercado_eval = row_eval["Mercado"]
        tipo_eval = "valor" if row_eval["Tipo"] == "Acción" else "cripto"
        moneda_eval = row_eval["Moneda"]
        
        # Resolver símbolo Yahoo
        if tipo_eval == "cripto":
             ticker_yf_eval = f"{selected_ticker_eval}-{moneda_eval}" if moneda_eval else f"{selected_ticker_eval}-EUR"
        else:
             ticker_yf_eval = resolve_yahoo_ticker(selected_ticker_eval, mercado_eval, tipo_eval)
             
        st.write(f"Analizando: **{selected_ticker_eval}** (Yahoo Symbol: `{ticker_yf_eval}`)")
        
        # Selector de periodo
        period_map = {"1 Año": "1y", "3 Años": "3y", "5 Años": "5y", "10 Años": "10y", "Máximo": "max"}
        selected_period_label = st.selectbox("Selecciona periodo histórico:", list(period_map.keys()), index=1) # Default 3 Años
        selected_period = period_map[selected_period_label]
        
        # Descargar datos históricos
        try:
            with st.spinner(f"Descargando datos históricos ({selected_period_label}) y fundamentales..."):
                ticker_obj = yf.Ticker(ticker_yf_eval)
                hist = ticker_obj.history(period=selected_period)
                
                if not hist.empty:
                    # Calcular Media Móvil 1000 sesiones (solo si hay suficientes datos, o ajustar ventana)
                    # Si el periodo es corto, 1000 sesiones puede ser mucho. Ajustamos o mostramos lo que haya.
                    # Para periodos cortos, SMA 1000 no tiene sentido (son ~4 años de trading).
                    # Quizás mostrar SMA 200 para periodos cortos?
                    # El usuario pidió explícitamente "media de las últimas 1000 sesiones".
                    # Si el histórico descargado es menor a 1000 sesiones, la SMA será NaN.
                    # Para calcular la SMA 1000 correctamente incluso en visualización corta, necesitaríamos descargar más historia.
                    # Pero para simplificar y obedecer la selección, calculamos sobre lo descargado.
                    # Si selecciona "1 Año", SMA 1000 no saldrá.
                    
                    # MEJORA: Descargar siempre MAX para calcular indicadores, luego filtrar para visualizar?
                    # O simplemente calcular sobre lo pedido. Si pide 1 año, no ve SMA 1000.
                    # Vamos a descargar MAX si se pide SMA 1000 para que se pinte aunque veamos 1 año?
                    # No, eso haría lenta la carga. Respetemos el periodo solicitado.
                    
                    hist["SMA_1000"] = hist["Close"].rolling(window=1000).mean()
                    hist["SMA_200"] = hist["Close"].rolling(window=200).mean()
                    hist["SMA_100"] = hist["Close"].rolling(window=100).mean()
                    
                    # Crear subplot con eje X compartido (precio arriba, volumen abajo)
                    has_volume = "Volume" in hist.columns and not hist["Volume"].isnull().all()
                    
                    if has_volume:
                        fig_combined = make_subplots(
                            rows=2, cols=1,
                            shared_xaxes=True,
                            vertical_spacing=0.03,
                            row_heights=[0.75, 0.25],
                            subplot_titles=(f"Evolución Precio {selected_ticker_eval} ({selected_period_label})", "Volumen")
                        )
                    else:
                        fig_combined = make_subplots(rows=1, cols=1)
                    
                    # Gráfico de Precio y SMA (fila 1)
                    fig_combined.add_trace(
                        go.Scatter(x=hist.index, y=hist["Close"], mode='lines', name='Precio Cierre'),
                        row=1, col=1
                    )
                    
                    # Añadir SMA 100
                    if not hist["SMA_100"].isnull().all():
                        fig_combined.add_trace(
                            go.Scatter(x=hist.index, y=hist["SMA_100"], mode='lines', name='Media 100 sesiones', line=dict(color='blue', width=1.5)),
                            row=1, col=1
                        )
                    
                    # Añadir SMA 200
                    if not hist["SMA_200"].isnull().all():
                        fig_combined.add_trace(
                            go.Scatter(x=hist.index, y=hist["SMA_200"], mode='lines', name='Media 200 sesiones', line=dict(color='purple', width=2)),
                            row=1, col=1
                        )
                    
                    # Solo añadir SMA 1000 si tiene datos válidos
                    if not hist["SMA_1000"].isnull().all():
                        fig_combined.add_trace(
                            go.Scatter(x=hist.index, y=hist["SMA_1000"], mode='lines', name='Media 1000 sesiones', line=dict(color='orange', width=2)),
                            row=1, col=1
                        )
                    else:
                        if selected_period in ["1y", "3y"]:
                            st.caption("⚠️ La media móvil de 1000 sesiones requiere al menos 4 años de datos históricos. Selecciona un periodo mayor para visualizarla.")
                    
                    # Gráfico de Volumen (fila 2) - barras coloreadas
                    if has_volume:
                        colors = ['#28a745' if hist['Close'].iloc[i] >= hist['Open'].iloc[i] else '#dc3545' 
                                  for i in range(len(hist))]
                        
                        fig_combined.add_trace(
                            go.Bar(
                                x=hist.index, 
                                y=hist["Volume"],
                                marker_color=colors,
                                name='Volumen',
                                opacity=0.7,
                                showlegend=False
                            ),
                            row=2, col=1
                        )
                    
                    # Configurar layout
                    fig_combined.update_layout(
                        height=600 if has_volume else 400,
                        xaxis_rangeslider_visible=False,
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                        margin=dict(t=60, b=20)
                    )
                    
                    # Etiquetas de ejes
                    fig_combined.update_yaxes(title_text="Precio", row=1, col=1)
                    if has_volume:
                        fig_combined.update_yaxes(title_text="Volumen", row=2, col=1)
                        fig_combined.update_xaxes(title_text="Fecha", row=2, col=1)
                    else:
                        fig_combined.update_xaxes(title_text="Fecha", row=1, col=1)
                    
                    st.plotly_chart(fig_combined, use_container_width=True)
                    
                    # Datos Fundamentales
                    info = ticker_obj.info
                    
                    st.subheader("Métricas Fundamentales")
                    col_f1, col_f2, col_f3 = st.columns(3)
                    
                    # PER
                    pe = info.get('trailingPE')
                    col_f1.metric("PER (Trailing)", f"{pe:.2f}" if pe else "N/A")
                    
                    # EPS
                    eps = info.get('trailingEps')
                    col_f2.metric("EPS (Beneficio/Acción)", f"{eps:.2f}" if eps else "N/A")
                    
                    # Dividendo
                    div_yield = info.get('dividendYield')
                    col_f3.metric("Dividend Yield", f"{div_yield*100:.2f} %" if div_yield else "N/A")
                    
                    st.markdown("---")
                    st.subheader("Evolución de Fundamentales (Anual)")
                    
                    col_fund_1, col_fund_2 = st.columns(2)
                    
                    # Gráfico 1: EPS (Beneficio por Acción)
                    with col_fund_1:
                        financials = ticker_obj.financials
                        if not financials.empty:
                            # Transponer para tener fechas en índice
                            fin_T = financials.T
                            fin_T.index = pd.to_datetime(fin_T.index)
                            fin_T = fin_T.sort_index()
                            
                            # Buscar filas relevantes
                            eps_col = None
                            for c in fin_T.columns:
                                if "Basic EPS" in c or "Diluted EPS" in c:
                                    eps_col = c
                                    break
                            
                            if eps_col:
                                fig_eps = px.bar(fin_T, x=fin_T.index.year, y=eps_col, title="Beneficio por Acción (EPS)")
                                st.plotly_chart(fig_eps, use_container_width=True)
                            else:
                                st.info("No se encontró histórico de EPS.")
                        else:
                            st.info("No hay datos financieros históricos.")

                    # Gráfico 2: Dividendos y Yield
                    with col_fund_2:
                        divs = ticker_obj.dividends
                        if not divs.empty:
                            # Agrupar dividendos por año
                            divs_yearly = divs.resample('Y').sum()
                            df_divs = pd.DataFrame({'Dividendos': divs_yearly})
                            df_divs.index = df_divs.index.year
                            
                            # Calcular precio medio anual para estimar Yield
                            # Usamos 'hist' que ya tenemos descargado (según periodo seleccionado)
                            # Si el periodo es corto, el yield solo se verá para esos años.
                            hist_yearly = hist["Close"].resample('Y').mean()
                            hist_yearly.index = hist_yearly.index.year
                            
                            # Unir
                            df_combined = df_divs.join(hist_yearly, how='inner') # Solo años con precio y dividendo
                            df_combined['Yield %'] = (df_combined['Dividendos'] / df_combined['Close']) * 100
                            
                            # Crear gráfico con doble eje
                            from plotly.subplots import make_subplots
                            fig_div = make_subplots(specs=[[{"secondary_y": True}]])
                            
                            # Barras: Dividendos Totales
                            fig_div.add_trace(
                                go.Bar(x=df_divs.index, y=df_divs['Dividendos'], name="Dividendos Totales", marker_color='green', opacity=0.6),
                                secondary_y=False
                            )
                            
                            # Línea: Yield % (solo donde pudimos calcularlo)
                            if not df_combined.empty:
                                fig_div.add_trace(
                                    go.Scatter(x=df_combined.index, y=df_combined['Yield %'], name="Dividend Yield %", mode='lines+markers', line=dict(color='blue', width=2)),
                                    secondary_y=True
                                )
                            
                            fig_div.update_layout(
                                title="Dividendos y Rentabilidad (Yield)",
                                xaxis_title="Año",
                                yaxis_title="Dividendos Totales",
                                yaxis2_title="Yield (%)",
                                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                            )
                            
                            st.plotly_chart(fig_div, use_container_width=True)
                        else:
                            st.info("No hay histórico de dividendos.")
                    
        except Exception as e:
            st.error(f"Error al analizar el activo: {e}")

