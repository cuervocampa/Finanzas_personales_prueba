# pages/2_Importar_valores.py

import streamlit as st
import pandas as pd
import requests
import io
import yfinance as yf
from datetime import timedelta
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode

from src.importers.indexa_indexados import cargar_valores_indexa
from src.importers.cargador_indexados import cargar_cargador_indexados
from src.import_movimientos_limpios import separar_nuevos_y_duplicados
from src.db import get_connection, init_db
from src.config import TABLE_MOVIMIENTOS
from src.styles import get_monarch_css, COLORS, get_section_header_html, vertical_space

# Configuración de página al inicio
st.set_page_config(
    page_title="Importar Valores | Finanzas",
    layout="wide",
    page_icon="📈",
    initial_sidebar_state="expanded"
)

# Aplicar estilos globales Monarch Money
st.markdown(get_monarch_css(), unsafe_allow_html=True)


# -------------------------------------------------------------------------
# Configuración de importadores de VALORES / CRIPTOS
# -------------------------------------------------------------------------

VALORES_IMPORTADORES_CONFIG: dict[tuple[str, str], dict] = {
    ("INDEXA", "INDEXADOS"): {
        "nombre": "INDEXA - Indexados",
        "func": cargar_valores_indexa,
    },
    ("INBESTME", "INDEXADOS"): {
        "nombre": "INBESTME - Indexados",
        "func": cargar_cargador_indexados,
    },
    ("CARTERA", "VALORES"): {
        "nombre": "CARTERA - Valores (Valuación)",
        "func": None,  # Lógica custom en UI
        "custom_ui": "cartera_valores"
    },
    ("GENERICO", "GENERICO"): {
        "nombre": "GENERICO - Genérico",
        "func": None,  # Lógica custom en UI
        "custom_ui": "generico"
    },
}


# -------------------------------------------------------------------------
# Funciones de VALORACIÓN (traídas de prueba_valores_1.py)
# -------------------------------------------------------------------------

def detectar_fila_cabecera(df_raw: pd.DataFrame) -> int:
    mask = (df_raw.iloc[:, 0] == "Ticker") & (df_raw.iloc[:, 1] == "Mercado")
    idx = df_raw.index[mask]
    if len(idx) == 0:
        raise ValueError("No se ha encontrado la fila de cabecera (Ticker / Mercado).")
    return idx[0]

def preparar_tabla_valores(df_raw: pd.DataFrame):
    header_idx = detectar_fila_cabecera(df_raw)
    header = df_raw.loc[header_idx]
    df = df_raw.loc[header_idx + 1:].reset_index(drop=True)
    df.columns = header

    rename_map = {
        "Ticker": "ticker",
        "Mercado": "mercado",
        "Broker": "broker",
        "Nombre": "nombre",
        "Moneda": "moneda",
        "Operación": "operacion",
        "Fecha\ncompra": "fecha_compra",
        "Títulos": "titulos",
        "Valor\ncompra (€)": "precio_compra_eur",
        "Comisión\n(€)": "comision_compra_eur",
        "Coste\ncompra (€)": "coste_compra_eur",
        "Fecha Venta": "fecha_venta",
        "Títulos venta": "titulos_venta",
        "Valor venta": "precio_venta",
        "Comisión2": "comision_venta",
        "Venta\nfinal (€)": "importe_venta_eur",
    }
    df = df.rename(columns=rename_map)
    if "ticker" in df.columns:
        df = df[df["ticker"].notna()].reset_index(drop=True)
    if "fecha_compra" in df.columns:
        df["fecha_compra"] = pd.to_datetime(df["fecha_compra"], errors="coerce")
    if "fecha_venta" in df.columns:
        df["fecha_venta"] = pd.to_datetime(df["fecha_venta"], errors="coerce")
    if "titulos" in df.columns:
        df["titulos"] = pd.to_numeric(df["titulos"], errors="coerce")
    if "titulos_venta" in df.columns:
        df["titulos_venta"] = pd.to_numeric(df["titulos_venta"], errors="coerce")
    
    # No calculamos date_cols aquí porque las fechas vendrán del input del usuario
    return df

def preparar_tabla_criptos(df_raw: pd.DataFrame):
    header_idx = detectar_fila_cabecera(df_raw)
    header = df_raw.loc[header_idx]
    df = df_raw.loc[header_idx + 1:].reset_index(drop=True)
    df.columns = header

    rename_map = {
        "Ticker": "ticker",
        "Mercado": "mercado",
        "WALLET": "wallet",
        "Nombre": "nombre",
        "Moneda": "moneda",
        "Operación": "operacion",
        "Fecha\ncompra": "fecha_compra",
        "Cantidad": "cantidad",
        "Valor\ncompra (€)": "precio_compra_eur",
        "Comisión\n(€)": "comision_compra_eur",
        "Coste\ncompra (€)": "coste_compra_eur",
        "Fecha Venta": "fecha_venta",
        "Títulos venta": "cantidad_venta",
        "Valor venta": "precio_venta",
        "Comisión2": "comision_venta",
        "Venta\nfinal (€)": "importe_venta_eur",
    }
    df = df.rename(columns=rename_map)
    if "ticker" in df.columns:
        df = df[df["ticker"].notna()].reset_index(drop=True)
    if "fecha_compra" in df.columns:
        df["fecha_compra"] = pd.to_datetime(df["fecha_compra"], errors="coerce")
    if "fecha_venta" in df.columns:
        df["fecha_venta"] = pd.to_datetime(df["fecha_venta"], errors="coerce")
    if "cantidad" in df.columns:
        df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce")
    if "cantidad_venta" in df.columns:
        df["cantidad_venta"] = pd.to_numeric(df["cantidad_venta"], errors="coerce")
    return df

def unidades_en_fecha(row: pd.Series, fecha: pd.Timestamp, compra_col: str, venta_col: str, qty_col: str, qty_venta_col: str) -> float:
    compra = row.get(compra_col)
    venta = row.get(venta_col)
    qty = row.get(qty_col, 0)
    qty_venta = row.get(qty_venta_col, 0)

    if pd.isna(compra) or pd.isna(qty) or qty == 0:
        return 0.0
    if pd.isna(venta):
        if fecha < compra: return 0.0
        return float(qty)
    if fecha < compra:
        return 0.0
    elif compra <= fecha <= venta:
        return float(qty)
    else:
        if pd.isna(qty_venta): return float(qty)
        return float(max(qty - qty_venta, 0.0))

@st.cache_data(show_spinner=False)
def search_yahoo_symbol(query: str) -> str:
    url = "https://query2.finance.yahoo.com/v1/finance/search"
    params = {"q": query, "quotesCount": 1, "newsCount": 0, "enableFuzzyQuery": False, "quotesQueryId": "tss_match_phrase_query"}
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(url, params=params, headers=headers, timeout=5)
        data = r.json()
        if "quotes" in data and len(data["quotes"]) > 0:
            return data["quotes"][0]["symbol"]
    except: pass
    return None

@st.cache_data(show_spinner=False)
def get_daily_close_yahoo(ticker_yf: str, fecha: pd.Timestamp) -> float:
    start = (fecha - timedelta(days=7)).strftime("%Y-%m-%d")
    end = (fecha + timedelta(days=1)).strftime("%Y-%m-%d")
    try:
        # Catch generic exceptions like YFTzMissingError or others
        data = yf.download(ticker_yf, start=start, end=end, progress=False, auto_adjust=True)
    except Exception:
        return float("nan")
        
    if data.empty: return float("nan")
    data = data[data.index <= fecha]
    if data.empty: 
        val = data["Close"].iloc[0] if len(data) > 0 else float("nan")
        return float(val.iloc[0]) if isinstance(val, pd.Series) else float(val)
    val = data["Close"].iloc[-1]
    return float(val.iloc[0]) if isinstance(val, pd.Series) else float(val)

def get_price_yahoo(ticker: str, mercado: str, moneda: str, fecha: pd.Timestamp, tipo: str) -> float:
    if pd.isna(ticker): return float("nan")
    mercado_str = str(mercado).upper() if mercado is not None else ""
    moneda_str = str(moneda).upper() if moneda is not None else ""
    
    if tipo == "valor":
        mercado_upper = mercado_str.upper()
        if any(x in mercado_upper for x in ["BME", "MADRID", "MC", "CONTINUO"]): ticker_yf = f"{ticker}.MC"
        elif any(x in mercado_upper for x in ["LOND", "LSE", "UK", "LONDRES", "LON"]): ticker_yf = f"{ticker}.L"
        elif any(x in mercado_upper for x in ["PAR", "PARIS", "FRANCIA", "EPA"]): ticker_yf = f"{ticker}.PA"
        elif any(x in mercado_upper for x in ["AMS", "AMSTERDAM", "HOLANDA"]): ticker_yf = f"{ticker}.AS"
        elif any(x in mercado_upper for x in ["XETRA", "GER", "DE", "ALEMANIA", "FRANKFURT", "FRA", "ETR"]): ticker_yf = f"{ticker}.DE"
        elif any(x in mercado_upper for x in ["MIL", "MILAN", "ITALIA", "BIT"]): ticker_yf = f"{ticker}.MI"
        elif any(x in mercado_upper for x in ["TSE", "TORONTO", "CAN", "CANADA"]): ticker_yf = f"{ticker}.TO"
        else:
            query = f"{ticker} {mercado_str}"
            found = search_yahoo_symbol(query)
            ticker_yf = found if found else str(ticker)
    else:
        if moneda_str == "EUR": ticker_yf = f"{ticker}-EUR"
        elif moneda_str == "USD": ticker_yf = f"{ticker}-USD"
        else: ticker_yf = f"{ticker}-{moneda_str}"
    
    return get_daily_close_yahoo(ticker_yf, fecha)

def get_exchange_rate_yahoo(moneda: str, fecha: pd.Timestamp) -> float:
    moneda_str = str(moneda).strip().upper() if moneda is not None else "EUR"
    is_gbx = False
    if moneda_str == "GBX":
        moneda_str = "GBP"
        is_gbx = True
    if moneda_str == "EUR": return 1.0
    
    ticker_yf = f"EUR{moneda_str}=X"
    rate = get_daily_close_yahoo(ticker_yf, fecha)
    final_rate = float("nan")
    if not pd.isna(rate) and rate != 0: final_rate = 1.0 / rate
    else:
        ticker_yf_inv = f"{moneda_str}EUR=X"
        rate_inv = get_daily_close_yahoo(ticker_yf_inv, fecha)
        if not pd.isna(rate_inv): final_rate = rate_inv
    
    if is_gbx and not pd.isna(final_rate): return final_rate / 100.0
    return final_rate

def sanitizar_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpia el DataFrame para evitar errores de serialización en Streamlit (Arrow/JSON).
    - Elimina columnas con nombre NaN.
    - Convierte columnas numéricas mixtas a float.
    - Rellena NaN en numéricos con 0.0.
    """
    if df.empty: return df
    
    # Eliminar columnas sin nombre válido (NaN)
    df = df.loc[:, df.columns.notna()]
    
    # Lista ampliada de columnas que sabemos que deben ser numéricas
    cols_numeric = [
        "titulos", "precio_compra_eur", "comision_compra_eur", "coste_compra_eur",
        "titulos_venta", "precio_venta", "comision_venta", "importe_venta_eur",
        "cantidad", "cantidad_venta", 
        "Valor\nactual (€)", "Diferencia", "Cotización\nactual (€)", "Cotización\ninicio año (€)",
        "Valor actual (€)", "Cotización actual (€)", "Cotización inicio año (€)"
    ]
    
    for col in df.columns:
        # Detectar columnas numéricas por nombre (incluyendo fin en EUR, Cotiz, FX, Unidades)
        is_numeric_col = (
            col in cols_numeric or 
            str(col).endswith("EUR") or 
            str(col).endswith("Cotiz") or 
            str(col).endswith("FX") or 
            str(col).endswith("Unidades")
        )

        if is_numeric_col:
            # Forzar conversión a numérico, convirtiendo errores (como #REF!) a NaN y luego a 0.0
            # Usando loc para evitar SettingWithCopyWarning
            df.loc[:, col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        
        # Si la columna es object pero no está en la lista blanca,
        # intentamos limpiar strings típicos de error de Excel por si acaso
        elif df[col].dtype == "object":
            # Reemplazar valores de error explícitos por None
            df[col] = df[col].replace(["#REF!", "#N/A", "#VALUE!", "#DIV/0!", "#NOMBRE?"], None)
                
    return df

def calcular_valores_valores(df_raw: pd.DataFrame, fechas_valoracion: list[pd.Timestamp]) -> pd.DataFrame:
    df = preparar_tabla_valores(df_raw)
    resultado = df.copy()
    for fecha in fechas_valoracion:
        unidades = df.apply(unidades_en_fecha, axis=1, fecha=fecha, compra_col="fecha_compra", venta_col="fecha_venta", qty_col="titulos", qty_venta_col="titulos_venta")
        precios = df.apply(lambda r: get_price_yahoo(r.get("ticker"), r.get("mercado"), r.get("moneda"), fecha, "valor"), axis=1)
        fx_rates = df.apply(lambda r: get_exchange_rate_yahoo(r.get("moneda"), fecha), axis=1)
        valor_eur = unidades * precios * fx_rates
        fecha_str = fecha.strftime("%Y-%m-%d")
        resultado[f"{fecha_str} Unidades"] = unidades
        resultado[f"{fecha_str} FX"] = fx_rates
        resultado[f"{fecha_str} Cotiz"] = precios
        resultado[f"{fecha_str} Valor EUR"] = valor_eur
    
    return sanitizar_dataframe(resultado)

def calcular_valores_criptos(df_raw: pd.DataFrame, fechas_valoracion: list[pd.Timestamp]) -> pd.DataFrame:
    df = preparar_tabla_criptos(df_raw)
    resultado = df.copy()
    for fecha in fechas_valoracion:
        unidades = df.apply(unidades_en_fecha, axis=1, fecha=fecha, compra_col="fecha_compra", venta_col="fecha_venta", qty_col="cantidad", qty_venta_col="cantidad_venta")
        precios = df.apply(lambda r: get_price_yahoo(r.get("ticker"), r.get("mercado"), r.get("moneda"), fecha, "cripto"), axis=1)
        fx_rates = df.apply(lambda r: get_exchange_rate_yahoo(r.get("moneda"), fecha), axis=1)
        valor_eur = unidades * precios * fx_rates
        fecha_str = fecha.strftime("%Y-%m-%d")
        resultado[f"{fecha_str} Unidades"] = unidades
        resultado[f"{fecha_str} FX"] = fx_rates
        resultado[f"{fecha_str} Cotiz"] = precios
        resultado[f"{fecha_str} Valor EUR"] = valor_eur
    return sanitizar_dataframe(resultado)


def generar_movimientos_desde_valoracion(df_valoracion: pd.DataFrame, tipo: str) -> pd.DataFrame:
    """
    Convierte un DataFrame de valoración (con columnas dinámicas de fechas) en movimientos listos para DB.
    
    Args:
        df_valoracion: DataFrame resultante de calcular_valores_valores() o calcular_valores_criptos()
        tipo: "valores" o "criptos"
    
    Returns:
        DataFrame con columnas preparadas para inserción en BBDD, agregado por (fecha, entidad, cuenta)
    """
    if df_valoracion.empty:
        return pd.DataFrame()
    
    # Detectar columnas de valoración (formato: "YYYY-MM-DD Valor EUR")
    col_valor_pattern = r"^\d{4}-\d{2}-\d{2} Valor EUR$"
    cols_valor = [c for c in df_valoracion.columns if pd.Series([c]).str.match(col_valor_pattern).iloc[0]]
    
    if not cols_valor:
        return pd.DataFrame()
    
    # Determinar la columna de entidad según el tipo
    if tipo == "valores":
        entidad_col = "broker"  # Para valores, viene del Excel
        cuenta_tipo = "VALORES"
    else:  # criptos
        entidad_col = "wallet"  # Para criptos, viene del Excel
        cuenta_tipo = "Cripto"
    
    # Verificar que existe la columna
    if entidad_col not in df_valoracion.columns:
        st.error(f"Columna '{entidad_col}' no encontrada en el DataFrame")
        return pd.DataFrame()
    
    # Generar movimientos
    movimientos = []
    
    for col_valor in cols_valor:
        # Extraer fecha de la columna
        fecha_str = col_valor.split(" ")[0]
        fecha = pd.to_datetime(fecha_str)
        
        # Agrupar por entidad y sumar valor EUR
        df_temp = df_valoracion[[entidad_col, col_valor]].copy()
        df_temp.columns = ["entidad", "valor_eur"]
        
        # Agrupar y sumar por entidad
        df_agrupado = df_temp.groupby("entidad")["valor_eur"].sum().reset_index()
        
        # Crear una fila por cada entidad
        for _, row in df_agrupado.iterrows():
            entidad = str(row["entidad"]).strip().upper()
            saldo = round(float(row["valor_eur"]), 2)
            
            # Saltar si el saldo es 0 o NaN
            if pd.isna(saldo) or saldo == 0:
                continue
            
            movimiento = {
                "fecha": fecha,
                "entidad": entidad,
                "cuenta": cuenta_tipo,
                "descripcion": f"Valoración a {fecha_str}",
                "importe": 0.0,
                "saldo": saldo,
                "ticker": None,
                "movimiento": "Saldo",
                "categoria": None,
            }
            
            movimientos.append(movimiento)
    
    if not movimientos:
        return pd.DataFrame()
    
    # Convertir a DataFrame
    df_movimientos = pd.DataFrame(movimientos)
    
    # Agregar campos automáticos
    df_movimientos["anio"] = df_movimientos["fecha"].dt.year
    df_movimientos["mes"] = df_movimientos["fecha"].dt.month
    df_movimientos["dia_semana"] = df_movimientos["fecha"].dt.dayofweek
    df_movimientos["tipo_operacion"] = None
    
    # Calcular hash_unico
    df_movimientos["hash_unico"] = df_movimientos.apply(
        lambda r: pd.util.hash_pandas_object(
            pd.Series([r["fecha"], r["entidad"], r["cuenta"], r["movimiento"], r["saldo"]]),
            index=False
        ).sum(),
        axis=1
    ).astype(str)
    
    return df_movimientos


# -------------------------------------------------------------------------


def insertar_en_bd(df: pd.DataFrame):
    """
    Inserta el DataFrame ya normalizado en la tabla movimientos.
    Aquí asumimos que df ya tiene las columnas correctas y hash_unico calculado.
    Sólo inserta, nunca actualiza registros existentes.
    """
    if df.empty:
        return 0

    # Aseguramos columnas y orden según el modelo de movimientos
    cols = [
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

    df = df.copy()
    for col in cols:
        if col not in df.columns:
            df[col] = None

    df = df[cols]

    # Sustituir NaN por None para que sqlite no se queje
    df = df.where(pd.notna(df), None)

    placeholders = ", ".join(["?"] * len(cols))
    colnames_sql = ", ".join(cols)

    with get_connection() as conn:
        conn.executemany(
            f"""
            INSERT INTO {TABLE_MOVIMIENTOS}
            ({colnames_sql})
            VALUES ({placeholders})
            """,
            df.itertuples(index=False, name=None),
        )

    return len(df)


# -------------------------------------------------------------------------
# Funciones auxiliares UI
# -------------------------------------------------------------------------


def get_importador_valores_for(entidad: str, cuenta: str) -> dict | None:
    """
    Devuelve la configuración del importador (nombre, func) para una dupla Entidad+Cuenta.
    """
    ent_norm = str(entidad).strip().upper()
    cta_norm = str(cuenta).strip().upper()
    return VALORES_IMPORTADORES_CONFIG.get((ent_norm, cta_norm))


def mostrar_vista_previa_valores(df: pd.DataFrame):
    """
    Muestra el DataFrame de valores/criptos en un AgGrid con selección.
    """
    if df.empty:
        st.warning("El DataFrame de valores está vacío.")
        return None

    df_local = df.copy()

    # Convertimos fechas a string por comodidad en la tabla
    if "fecha" in df_local.columns:
        df_local["fecha"] = pd.to_datetime(
            df_local["fecha"], errors="coerce"
        ).dt.strftime("%Y-%m-%d")

    # Añadimos columna interna para poder seleccionar filas
    df_display = df_local.copy()
    df_display.insert(0, "__rowid", df_display.index)

    gb = GridOptionsBuilder.from_dataframe(df_display)

    gb.configure_default_column(
        filter=True,
        sortable=True,
        resizable=True,
        floatingFilter=True,
    )

    # Columna de check a la izquierda
    gb.configure_column(
        "__rowid",
        header_name="",
        checkboxSelection=True,
        headerCheckboxSelection=True,
        width=40,
        filter=False,
        sortable=False,
        pinned="left",
    )

    # Selección múltiple usando checkboxes
    gb.configure_selection(
        selection_mode="multiple",
        use_checkbox=True,
    )

    gb.configure_pagination(
        paginationAutoPageSize=False,
        paginationPageSize=50,
    )

    grid_options = gb.build()

    grid_response = AgGrid(
        df_display,
        gridOptions=grid_options,
        update_mode=GridUpdateMode.SELECTION_CHANGED,
        enable_enterprise_modules=False,
        height=600,
        fit_columns_on_grid_load=True,
        key="grid_valores_preview",
    )

    return grid_response


# -------------------------------------------------------------------------
# Main
# -------------------------------------------------------------------------


@st.dialog("Importación finalizada")
def show_success_dialog(msg):
    st.success(msg)
    if st.button("Cerrar"):
        st.rerun()

def mostrar_fila_debug(ticker, mercado, unidades, cotiz, fx, val_eur):
    """
    Muestra una fila de debug con el formato solicitado.
    """
    c1, c2, c3, c4, c5, c6 = st.columns([1, 1, 1, 1, 1, 1])
    
    # Estilo condicional
    # Si cotiz es 0 o nan, marcamos error
    is_error = pd.isna(cotiz) or cotiz == 0
    
    if is_error:
        # Usamos contenedor de error para toda la fila o solo el texto en rojo
        # Mejor usar st.error para la fila completa sería muy grande, 
        # así que usamos markdown con color.
        color = "red"
        icon = "❌"
    else:
        color = "inherit" # o green
        icon = "✅"
    
    # Helper estilo
    def style(txt, bold=False):
        fw = "bold" if bold else "normal"
        return f'<span style="color:{color}; font-weight:{fw};">{txt}</span>'

    c1.markdown(f"{icon} {style(ticker, True)}", unsafe_allow_html=True)
    c2.markdown(style(f"{unidades:.2f}"), unsafe_allow_html=True)
    c3.markdown(style(mercado), unsafe_allow_html=True)
    c4.markdown(style(f"{cotiz:.2f}" if not pd.isna(cotiz) else "N/A"), unsafe_allow_html=True)
    c5.markdown(style(f"{fx:.4f}" if not pd.isna(fx) else "N/A"), unsafe_allow_html=True)
    c6.markdown(style(f"**{val_eur:.2f} €**"), unsafe_allow_html=True)


def main():
    # Header profesional
    st.markdown(f'''
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; color: {COLORS["text_primary"]};">📈 Importar Valores / Criptos</h1>
        <p style="color: {COLORS["text_muted"]}; margin: 0.25rem 0 0 0;">
            Carga tu cartera de inversiones incluyendo acciones, fondos y criptomonedas
        </p>
    </div>
    ''', unsafe_allow_html=True)

    # Mostrar mensaje de éxito persistente si existe
    just_finished_import = False
    if "import_success_msg" in st.session_state:
        # Usamos el dialog
        show_success_dialog(st.session_state["import_success_msg"])
        
        # Importante: borrarlo para que no salga siempre
        del st.session_state["import_success_msg"]
        just_finished_import = True

    st.markdown(f'''
    <div class="section-container" style="margin-bottom: 1.5rem;">
        <h3 style="margin: 0 0 0.75rem 0; color: {COLORS["text_primary"]};">📋 Flujo de importación</h3>
        <ol style="color: {COLORS["text_secondary"]}; margin: 0; padding-left: 1.5rem; line-height: 1.8;">
            <li><strong>Seleccionar Entidad + Cuenta</strong> (p.ej. INDEXA - Indexados)</li>
            <li><strong>Subir el fichero de posiciones</strong> propio de esa entidad</li>
            <li>Ver una <strong>vista previa</strong> y seleccionar las filas a cargar</li>
            <li><strong>Guardar las filas seleccionadas</strong> en la tabla de movimientos</li>
        </ol>
    </div>
    ''', unsafe_allow_html=True)

    # Asegurarnos de que la BBDD (tabla movimientos) está inicializada
    init_db()

    st.divider()

    # ---------------------------------------------------------------------
    # PASO 1: Seleccionar Entidad + Cuenta (valores/criptos)
    # ---------------------------------------------------------------------
    st.subheader("Paso 1: Seleccionar Entidad + Cuenta (valores / criptos)")

    # Orden explícito de las opciones del dropdown
    ORDEN_VALORES = [
        ("INDEXA", "INDEXADOS"),
        ("INBESTME", "INDEXADOS"),
        ("CARTERA", "VALORES"),
        ("GENERICO", "GENERICO"),
    ]

    opciones_clave = ORDEN_VALORES

    seleccion = st.selectbox(
        "Selecciona la combinación Entidad + Cuenta:",
        opciones_clave,
        format_func=lambda t: f"{t[0]} - {t[1]}",
        index=0,  # por defecto el primero
    )

    selected_entidad, selected_cuenta = seleccion
    importador_conf = get_importador_valores_for(selected_entidad, selected_cuenta)

    st.info(
        f"""
        **Entidad seleccionada:** `{selected_entidad}`  
        **Cuenta seleccionada:** `{selected_cuenta}`  
        **Importador lógico:** `{importador_conf.get("nombre", "Sin nombre") if importador_conf else "No definido"}`
        """
    )

    importador_func = importador_conf.get("func") if importador_conf else None

    st.divider()

    # ---------------------------------------------------------------------
    # PASO 2: Subir fichero de posiciones y ejecutar importador
    # ---------------------------------------------------------------------
    # ---------------------------------------------------------------------
    # PASO 2: Subir fichero de posiciones y ejecutar importador
    # ---------------------------------------------------------------------
    st.subheader("Paso 2: Subir fichero de posiciones y procesar")

    custom_ui_type = importador_conf.get("custom_ui") if importador_conf else None

    # CASO 1: Importadores estándar (Indexa, Inbestme)
    if not custom_ui_type:
        uploaded_file = st.file_uploader(
            "Sube el fichero de posiciones (CSV / Excel según la entidad):",
            type=["csv", "xlsx", "xls"],
        )

        if importador_func is None:
            st.warning("⚠️ Todavía no hay un importador implementado para esta combinación.")
        else:
            if uploaded_file is None:
                st.info("Sube un fichero para poder ejecutar el importador.")
            else:
                if st.button("Procesar fichero", type="primary"):
                    try:
                        df_valores = importador_func(uploaded_file, entidad=selected_entidad, cuenta=selected_cuenta)
                        procesar_dataframe_resultante(df_valores)
                    except Exception as e:
                        st.error(f"Error al ejecutar el importador: {e}")
        
        # Mostrar tabla de vista previa si existe en session_state
        df_nuevos_ss = st.session_state.get("df_valores_nuevos")
        df_duplicados_ss = st.session_state.get("df_valores_duplicados")

        if df_nuevos_ss is not None and not df_nuevos_ss.empty:
            st.divider()
            st.markdown("### Vista previa (NUEVOS MOVIMIENTOS)")
            st.info("Selecciona las filas que quieres guardar definitivamente en la BBDD.")

            grid_response = mostrar_vista_previa_valores(df_nuevos_ss)
            if grid_response is not None:
                selected_rows = grid_response.get("selected_rows", [])
                st.session_state["df_valores_selected_rows"] = selected_rows
        
        elif df_nuevos_ss is not None and df_nuevos_ss.empty:
            st.warning("No hay movimientos nuevos para importar (todos son duplicados).")

        if df_duplicados_ss is not None and not df_duplicados_ss.empty:
            with st.expander(f"Ver movimientos DUPLICADOS ({len(df_duplicados_ss)}) - No se importarán"):
                st.dataframe(df_duplicados_ss)

    # CASO 2: CARTERA - VALORES (Lógica de valoración)
    elif custom_ui_type == "cartera_valores":
        uploaded_file = st.file_uploader("Sube el Excel de cartera (Cartera_JCC.xlsx):", type=["xlsx"])
        
        st.write("Introduce las fechas a valorar:")
        col1, col2 = st.columns(2)
        with col1:
            fechas_text = st.text_area("Fechas (separadas por coma o salto de línea)", height=100, placeholder="2023-01-31, 2023-02-28")
        with col2:
            fecha_picker = st.date_input("O selecciona una fecha del calendario", value=None)
        
        # Botón de cálculo
        if uploaded_file and st.button("Calcular Valoración y Generar Importación", type="primary"):
            try:
                # Parsear fechas
                lista_fechas = []
                if fechas_text:
                    raw_dates = fechas_text.replace("\n", ",").split(",")
                    for d in raw_dates:
                        dt = pd.to_datetime(d.strip(), errors="coerce")
                        if not pd.isna(dt): lista_fechas.append(dt)
                
                if fecha_picker:
                    if isinstance(fecha_picker, (list, tuple)): # Si es rango
                        pass 
                    else:
                        ts_pick = pd.to_datetime(fecha_picker)
                        if ts_pick not in lista_fechas: lista_fechas.append(ts_pick)
                
                lista_fechas = sorted(list(set(lista_fechas)))
                
                if not lista_fechas:
                    st.error("Debes introducir al menos una fecha válida.")
                else:
                    with st.spinner("Calculando valoraciones..."):
                        df_val_raw = pd.read_excel(uploaded_file, sheet_name="Valores", header=None)
                        df_crip_raw = pd.read_excel(uploaded_file, sheet_name="Criptos", header=None)
                        
                        df_val_valorados = calcular_valores_valores(df_val_raw, lista_fechas)
                        df_crip_valoradas = calcular_valores_criptos(df_crip_raw, lista_fechas)
                        
                        # ---------------------------------------------------------
                        # Resumen Agregado
                        # ---------------------------------------------------------
                        val_eur_cols = [c for c in df_val_valorados.columns if str(c).endswith("Valor EUR")]
                        crip_eur_cols = [c for c in df_crip_valoradas.columns if str(c).endswith("Valor EUR")]

                        # Desglose por Broker
                        if not df_val_valorados.empty and val_eur_cols:
                            df_broker = df_val_valorados.groupby("broker")[val_eur_cols].sum().T
                            df_broker.index = [c.replace(" Valor EUR", "") for c in df_broker.index]
                        else:
                            df_broker = pd.DataFrame()

                        if not df_broker.empty:
                            total_valores = df_broker.sum(axis=1)
                        else:
                            total_valores = pd.Series(dtype=float)

                        # Desglose por Wallet
                        if not df_crip_valoradas.empty and crip_eur_cols:
                            df_wallet = df_crip_valoradas.groupby("wallet")[crip_eur_cols].sum().T
                            df_wallet.index = [c.replace(" Valor EUR", "") for c in df_wallet.index]
                        else:
                            df_wallet = pd.DataFrame()

                        if not df_wallet.empty:
                            total_criptos = df_wallet.sum(axis=1)
                        else:
                            total_criptos = pd.Series(dtype=float)

                        # Construcción del DataFrame Resumen
                        resumen = pd.DataFrame(index=total_valores.index.union(total_criptos.index))
                        
                        if not df_broker.empty:
                            resumen = resumen.join(df_broker, how="outer")
                        
                        resumen["Total Valores"] = total_valores

                        if not df_wallet.empty:
                            resumen = resumen.join(df_wallet, how="outer")
                            
                        resumen["Total Criptos"] = total_criptos
                        resumen = resumen.fillna(0.0)
                        resumen["Total Cartera"] = resumen["Total Valores"] + resumen["Total Criptos"]

                        # Generar DataFrame para importar a BBDD usando la función helper
                        df_mov_valores = generar_movimientos_desde_valoracion(df_val_valorados, "valores")
                        df_mov_criptos = generar_movimientos_desde_valoracion(df_crip_valoradas, "criptos")
                        
                        # Combinar ambos
                        df_import = pd.concat([df_mov_valores, df_mov_criptos], ignore_index=True)

                        # GUARDAR EN SESSION STATE
                        st.session_state["val_df_val_valorados"] = df_val_valorados
                        st.session_state["val_df_crip_valoradas"] = df_crip_valoradas
                        st.session_state["val_resumen"] = resumen
                        st.session_state["val_df_import"] = df_import
                        st.session_state["val_calculated"] = True

            except Exception as e:
                st.error(f"Error en valoración: {e}")

        # MOSTRAR RESULTADOS SI EXISTEN EN SESSION STATE
        if st.session_state.get("val_calculated", False):
            df_val_valorados = st.session_state["val_df_val_valorados"]
            df_crip_valoradas = st.session_state["val_df_crip_valoradas"]
            resumen = st.session_state["val_resumen"]
            df_import = st.session_state["val_df_import"]

            st.success("Cálculo completado (o recuperado de sesión).")
            
            # --- DEBUG VIEW REQUESTED BY USER ---
            st.divider()
            with st.expander("🛠️ DEBUG: Detalle de Valoración (Línea por línea)", expanded=True):
                
                # Obtener fechas procesadas de columnas
                all_cols = list(df_val_valorados.columns) + list(df_crip_valoradas.columns)
                date_cols = [c for c in all_cols if " Cotiz" in c]
                fechas_proc = sorted(list(set([c.split(" ")[0] for c in date_cols])))
                
                for f in fechas_proc:
                    st.markdown(f"### 📅 Fecha: {f}")
                    
                    # Encabezados
                    c1, c2, c3, c4, c5, c6 = st.columns([1, 1, 1, 1, 1, 1])
                    c1.markdown("**Ticker**")
                    c2.markdown("**Unidades**")
                    c3.markdown("**Mercado**")
                    c4.markdown("**Cotiz (Orig)**")
                    c5.markdown("**FX**")
                    c6.markdown("**Valor EUR**")
                    st.divider()
                    
                    # 1. VALORES
                    if not df_val_valorados.empty:
                        for _, row in df_val_valorados.iterrows():
                             # Usamos la columna calculada "Unidades" si existe, si no fallback
                             unidades = row.get(f"{f} Unidades", 0.0)
                             if unidades > 0:
                                 ticker = row.get("ticker", "")
                                 mercado = row.get("mercado", "")
                                 cotiz = row.get(f"{f} Cotiz", 0.0)
                                 fx = row.get(f"{f} FX", 0.0)
                                 val_eur = row.get(f"{f} Valor EUR", 0.0)
                                 
                                 mostrar_fila_debug(ticker, mercado, unidades, cotiz, fx, val_eur)
                                 
                    # 2. CRIPTOS
                    if not df_crip_valoradas.empty:
                        for _, row in df_crip_valoradas.iterrows():
                             unidades = row.get(f"{f} Unidades", 0.0)
                             if unidades > 0:
                                 ticker = row.get("ticker", "")
                                 mercado = row.get("mercado", "")
                                 cotiz = row.get(f"{f} Cotiz", 0.0)
                                 fx = row.get(f"{f} FX", 0.0)
                                 val_eur = row.get(f"{f} Valor EUR", 0.0)
                                 
                                 mostrar_fila_debug(ticker, mercado, unidades, cotiz, fx, val_eur)

            # ------------------------------------
            
            st.subheader("Resultado Valoración")
            st.dataframe(df_val_valorados, width="stretch")
            st.dataframe(df_crip_valoradas, width="stretch")
            
            st.subheader("Resumen Agregado")
            st.dataframe(resumen, width="stretch")
            
            # Botón descarga Excel completo
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
                df_val_valorados.to_excel(writer, sheet_name="Valores_valorados", index=False)
                df_crip_valoradas.to_excel(writer, sheet_name="Criptos_valoradas", index=False)
                resumen.reset_index(names=["Fecha"]).to_excel(writer, sheet_name="Resumen_Agregado", index=False)
            output.seek(0)
            st.download_button("📥 Descargar Excel Valoración", data=output, file_name="cartera_valorada.xlsx")
            
            # Procesar para importación (actualiza session_state con nuevos/duplicados)
            procesar_dataframe_resultante(df_import)
            
            # Mostrar tabla de vista previa con selector de filas (igual que GENERICO)
            st.divider()
            st.subheader("Importar Valoraciones a BBDD")
            
            df_nuevos_ss = st.session_state.get("df_valores_nuevos")
            df_duplicados_ss = st.session_state.get("df_valores_duplicados")

            if df_nuevos_ss is not None and not df_nuevos_ss.empty:
                st.markdown("### Vista previa (NUEVOS MOVIMIENTOS)")
                st.info("Selecciona las filas que quieres guardar definitivamente en la BBDD.")

                grid_response = mostrar_vista_previa_valores(df_nuevos_ss)
                if grid_response is not None:
                    selected_rows = grid_response.get("selected_rows", [])
                    st.session_state["df_valores_selected_rows"] = selected_rows
            
            elif df_nuevos_ss is not None and df_nuevos_ss.empty:
                st.warning("No hay movimientos nuevos para importar (todos son duplicados).")

            if df_duplicados_ss is not None and not df_duplicados_ss.empty:
                with st.expander(f"Ver movimientos DUPLICADOS ({len(df_duplicados_ss)}) - No se importarán"):
                    st.dataframe(df_duplicados_ss)

    # CASO 3: GENERICO
    elif custom_ui_type == "generico":
        with st.expander("ℹ️ Ayuda: Formato para Genérico"):
            st.markdown("""
            El fichero debe contener las siguientes columnas exactas (no distingue mayúsculas):
            *   `fecha`: Fecha del movimiento (ej. 2023-12-31).
            *   `entidad`: Nombre de la entidad (ej. Binance).
            *   `cuenta`: Nombre de la cuenta (ej. Wallet Spot).
            *   `importe`: Aportación o retiro (positivo o negativo).
            *   `saldo`: Valoración total o saldo en ese momento.
            *   `descripcion`: (Opcional) Detalle del movimiento.
            """)
        
        uploaded_file = st.file_uploader("Sube Excel Genérico:", type=["xlsx", "xls"])
        if uploaded_file and st.button("Procesar Genérico", type="primary"):
            try:
                df_gen = pd.read_excel(uploaded_file)
                # Asumimos que el excel ya trae las columnas correctas o las mapeamos
                # Limpieza básica
                df_gen.columns = [c.lower().strip() for c in df_gen.columns]
                procesar_dataframe_resultante(df_gen)
            except Exception as e:
                st.error(f"Error procesando genérico: {e}")
        
        # Mostrar tabla de vista previa si existe en session_state (para GENERICO)
        # Esto permite que la tabla persista cuando el usuario selecciona filas
        df_nuevos_ss = st.session_state.get("df_valores_nuevos")
        df_duplicados_ss = st.session_state.get("df_valores_duplicados")

        if df_nuevos_ss is not None and not df_nuevos_ss.empty:
            st.markdown("### Vista previa (NUEVOS MOVIMIENTOS)")
            st.info("Selecciona las filas que quieres guardar definitivamente en la BBDD.")

            grid_response = mostrar_vista_previa_valores(df_nuevos_ss)
            if grid_response is not None:
                selected_rows = grid_response.get("selected_rows", [])
                st.session_state["df_valores_selected_rows"] = selected_rows
        
        elif df_nuevos_ss is not None and df_nuevos_ss.empty:
            st.warning("No hay movimientos nuevos para importar.")

        if df_duplicados_ss is not None and not df_duplicados_ss.empty:
            with st.expander(f"Ver movimientos DUPLICADOS ({len(df_duplicados_ss)}) - No se importarán"):
                st.dataframe(df_duplicados_ss)

    # ---------------------------------------------------------------------
    # PASO 3: Guardar filas seleccionadas en la BBDD de movimientos
    # ---------------------------------------------------------------------
    mostrar_seccion_guardado(just_finished_import)


def procesar_dataframe_resultante(df_valores: pd.DataFrame):
    """
    Lógica común para normalizar, calcular hash y mostrar resultados (nuevos vs duplicados).
    """
    if df_valores is None or df_valores.empty:
        st.warning("El DataFrame resultante está vacío.")
        return

    # Aseguramos columnas mínimas
    for col in ["fecha", "cuenta", "entidad", "descripcion", "importe", "saldo"]:
        if col not in df_valores.columns:
            df_valores[col] = None

    # Tipos básicos y formateo
    df_valores["fecha"] = pd.to_datetime(df_valores["fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
    df_valores["cuenta"] = df_valores["cuenta"].astype(str)
    df_valores["entidad"] = df_valores["entidad"].astype(str)
    df_valores["descripcion"] = df_valores["descripcion"].astype(str)
    df_valores["importe"] = pd.to_numeric(df_valores["importe"], errors="coerce").fillna(0.0)
    df_valores["saldo"] = pd.to_numeric(df_valores["saldo"], errors="coerce").fillna(0.0)

    # Campos extra
    for col in ["ticker", "movimiento", "categoria", "tipo_operacion"]:
        if col not in df_valores.columns:
            df_valores[col] = None

    # LÓGICA ESPECÍFICA (Aportación vs Saldo)
    # Si viene de valoración, movimiento ya es "Saldo". Si es genérico, puede variar.
    # Mantenemos lógica original si no está definido
    if "movimiento" not in df_valores.columns or df_valores["movimiento"].isnull().all():
         mask_aport = df_valores["importe"].fillna(0.0) != 0.0
         if mask_aport.any():
             df_valores.loc[mask_aport, "descripcion"] = "Aportación"
             df_valores.loc[mask_aport, "categoria"] = "Traspasos internos"
    

    # SEPARACIÓN DE NUEVOS Y DUPLICADOS
    df_nuevos, df_duplicados = separar_nuevos_y_duplicados(df_valores)

    st.success(
        f"Fichero procesado correctamente.\n"
        f"- Total filas: {len(df_valores)}\n"
        f"- Nuevos: {len(df_nuevos)}\n"
        f"- Duplicados: {len(df_duplicados)}"
    )

    st.session_state["df_valores_nuevos"] = df_nuevos
    st.session_state["df_valores_duplicados"] = df_duplicados
    st.session_state["df_valores_selected_rows"] = []


def mostrar_seccion_guardado(just_finished_import: bool):
    st.divider()

    # ---------------------------------------------------------------------
    # PASO 3: Guardar filas seleccionadas en la BBDD de movimientos
    # ---------------------------------------------------------------------
    st.subheader("Paso 3: Guardar en la BBDD de movimientos")

    df_nuevos_ss = st.session_state.get("df_valores_nuevos")

    if df_nuevos_ss is None:
        if not just_finished_import:
            st.info("Primero sube un fichero y procésalo.")
        return

    selected_rows = st.session_state.get("df_valores_selected_rows", [])

    # Si por algún motivo viniera como DataFrame, lo pasamos a lista de dicts
    if isinstance(selected_rows, pd.DataFrame):
        selected_rows = selected_rows.to_dict(orient="records")

    num_sel = len(selected_rows) if selected_rows is not None else 0
    st.write(f"Filas seleccionadas para guardar: **{num_sel}**")

    if st.button("Guardar filas seleccionadas en BBDD de movimientos"):
        if selected_rows is None or len(selected_rows) == 0:
            st.warning("No hay filas seleccionadas.")
            return

        # Recuperamos las filas originales del DF de nuevos usando el índice o rowid
        # Como AgGrid devuelve los datos, podemos reconstruir un DF para insertar
        # Pero OJO: AgGrid puede devolver solo las columnas visibles o modificadas.
        # Lo más seguro es usar el __rowid para filtrar df_nuevos_ss si lo tenemos,
        # o confiar en que selected_rows tiene todo lo necesario.
        
        # En mostrar_vista_previa_valores añadimos __rowid.
        idxs = [row.get("__rowid") for row in selected_rows if "__rowid" in row]
        
        if not idxs:
             # Fallback si no hay rowid (raro), intentamos usar el dict directo
             df_to_insert = pd.DataFrame(selected_rows)
        else:
             # Filtramos del DF original para asegurar tipos y columnas ocultas si las hubiera
             df_to_insert = df_nuevos_ss.loc[idxs].copy()

        try:
            # Ya están normalizados y con hash, solo insertar
            n_insertadas = insertar_en_bd(df_to_insert)
            
            # Guardamos mensaje en sesión para que sobreviva al rerun
            st.session_state["import_success_msg"] = (
                f"Se han insertado **{n_insertadas}** movimientos nuevos en la BBDD."
            )
            
            # Limpiar estado para forzar reinicio o evitar doble inserción visual
            st.session_state["df_valores_nuevos"] = None
            st.session_state["df_valores_duplicados"] = None
            st.session_state["df_valores_selected_rows"] = []
            st.rerun()

        except Exception as e:
            st.error(f"Error al insertar en la base de datos de movimientos: {e}")


if __name__ == "__main__":
    main()
