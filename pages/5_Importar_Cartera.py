"""
Página para importar y gestionar posiciones de cartera desde Cartera_JCC.xlsx
"""

import streamlit as st
import pandas as pd
from datetime import date

from src.db import init_db
from src.styles import get_monarch_css, COLORS, get_section_header_html, vertical_space
from src.portfolio import (
    load_posiciones_from_excel,
    save_posiciones_to_db,
    get_posiciones_from_db,
    delete_all_posiciones,
    get_portfolio_summary,
    calculate_position_value_at_date
)

st.set_page_config(
    page_title="Importar Cartera | Finanzas",
    layout="wide",
    page_icon="📁",
    initial_sidebar_state="expanded"
)

# Aplicar estilos globales
st.markdown(get_monarch_css(), unsafe_allow_html=True)

# Inicializar BBDD
init_db()

# Header
st.markdown(f'''
<div style="margin-bottom: 1.5rem;">
    <h1 style="margin: 0; color: {COLORS["text_primary"]};">📁 Importar Cartera de Inversiones</h1>
    <p style="color: {COLORS["text_muted"]}; margin: 0.25rem 0 0 0;">
        Carga tus posiciones desde Cartera_JCC.xlsx para calcular rentabilidades
    </p>
</div>
''', unsafe_allow_html=True)

# =============================================================================
# SECCIÓN 1: Estado actual de la BBDD
# =============================================================================
st.markdown(get_section_header_html("📊 Estado Actual de la Cartera"), unsafe_allow_html=True)

df_existentes = get_posiciones_from_db()

if df_existentes.empty:
    st.info("No hay posiciones guardadas en la base de datos. Sube un archivo para importarlas.")
else:
    # Resumen
    summary = get_portfolio_summary(df_existentes, date.today())
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Posiciones", summary['total_posiciones'])
    with col2:
        st.metric("Abiertas", summary['posiciones_abiertas'])
    with col3:
        st.metric("Cerradas", summary['posiciones_cerradas'])
    with col4:
        pnl_color = "green" if summary['pnl_total'] >= 0 else "red"
        st.metric(
            "PnL Total", 
            f"{summary['pnl_total']:,.0f} €",
            f"{summary['pnl_pct']:.1f}%"
        )
    
    # Mostrar posiciones agrupadas
    with st.expander("Ver posiciones existentes", expanded=False):
        # Agrupar por tipo y broker
        st.dataframe(
            df_existentes[[
                'ticker', 'nombre', 'tipo', 'broker_exchange', 
                'cantidad', 'fecha_compra', 'valor_compra', 
                'fecha_venta', 'valor_venta'
            ]].sort_values(['tipo', 'broker_exchange', 'ticker']),
            use_container_width=True,
            hide_index=True
        )
    
    # Botón para limpiar todo
    with st.expander("⚠️ Zona de Peligro", expanded=False):
        st.warning("Esta acción eliminará TODAS las posiciones de la base de datos.")
        if st.button("🗑️ Eliminar todas las posiciones", type="secondary"):
            deleted = delete_all_posiciones()
            st.success(f"Se eliminaron {deleted} posiciones.")
            st.rerun()

vertical_space(2)

# =============================================================================
# SECCIÓN 2: Importar desde Excel
# =============================================================================
st.markdown(get_section_header_html("📥 Importar desde Excel"), unsafe_allow_html=True)

with st.expander("ℹ️ Formato esperado del archivo", expanded=False):
    st.markdown("""
    **Estructura del archivo Cartera_JCC.xlsx:**
    
    *   **Pestañas**: "Valores" y "Criptos"
    *   **Cabecera**: Fila 3 (la lectura empieza en fila 3)
    
    **Columnas clave (Valores):**
    *   `Ticker`, `Mercado`, `Broker`, `Nombre`, `Moneda`, `Operación`
    *   `Títulos` (Columna H): Número de acciones/criptos
    *   `Coste compra (€)` (Columna K): Valor total de compra en EUR
    *   `Venta final (€)` (Columna P): Valor de venta (si aplica)
    *   `Fecha compra`, `Fecha Venta`
    """)

uploaded_file = st.file_uploader(
    "Selecciona el archivo Cartera_JCC.xlsx",
    type=["xlsx", "xls"],
    key="cartera_uploader"
)

if uploaded_file is not None:
    st.success(f"Archivo cargado: {uploaded_file.name}")
    
    # Cargar y mostrar vista previa
    with st.spinner("Procesando archivo..."):
        df_nuevas = load_posiciones_from_excel(uploaded_file)
    
    if df_nuevas is None or df_nuevas.empty:
        st.error("No se encontraron posiciones válidas en el archivo.")
    else:
        st.markdown(f"**Se encontraron {len(df_nuevas)} posiciones en el archivo.**")
        
        # Mostrar resumen por tipo
        col1, col2 = st.columns(2)
        with col1:
            acciones = df_nuevas[df_nuevas['tipo'] == 'Acción']
            st.metric("Acciones", len(acciones))
        with col2:
            criptos = df_nuevas[df_nuevas['tipo'] == 'Cripto']
            st.metric("Criptos", len(criptos))
        
        # Vista previa
        st.markdown("### Vista Previa")
        st.dataframe(
            df_nuevas[[
                'ticker', 'nombre', 'tipo', 'broker_exchange',
                'cantidad', 'fecha_compra', 'valor_compra',
                'fecha_venta', 'valor_venta'
            ]],
            use_container_width=True,
            hide_index=True,
            height=400  # Altura fija con scroll
        )
        
        # Botón para guardar
        vertical_space(1)
        col_btn1, col_btn2, _ = st.columns([1, 1, 2])
        
        with col_btn1:
            if st.button("💾 Guardar en Base de Datos", type="primary"):
                with st.spinner("Guardando posiciones..."):
                    nuevas, duplicadas = save_posiciones_to_db(df_nuevas)
                
                if nuevas > 0:
                    st.success(f"✅ {nuevas} posiciones guardadas correctamente.")
                if duplicadas > 0:
                    st.info(f"ℹ️ {duplicadas} posiciones ya existían y fueron omitidas.")
                
                st.rerun()
        
        with col_btn2:
            if st.button("🔄 Reemplazar todo", type="secondary"):
                with st.spinner("Eliminando posiciones antiguas..."):
                    delete_all_posiciones()
                with st.spinner("Guardando nuevas posiciones..."):
                    nuevas, _ = save_posiciones_to_db(df_nuevas)
                
                st.success(f"✅ Base de datos actualizada. {nuevas} posiciones guardadas.")
                st.rerun()

vertical_space(2)

# =============================================================================
# SECCIÓN 3: Valoración actual (opcional)
# =============================================================================
if not df_existentes.empty:
    st.markdown(get_section_header_html("💰 Valoración Actual"), unsafe_allow_html=True)
    
    valuation_date = st.date_input(
        "Fecha de valoración",
        value=date.today(),
        max_value=date.today()
    )
    
    if st.button("Calcular valoración", type="secondary"):
        with st.spinner("Calculando valoraciones (esto puede tardar unos segundos)..."):
            # Calcular valor de cada posición abierta
            df_abiertas = df_existentes[df_existentes['fecha_venta'].isna()].copy()
            
            valores = []
            for idx, row in df_abiertas.iterrows():
                valor = calculate_position_value_at_date(row, valuation_date)
                valores.append({
                    'Ticker': row['ticker'],
                    'Nombre': row['nombre'],
                    'Broker': row['broker_exchange'],
                    'Cantidad': row['cantidad'],
                    'Coste': row['valor_compra'],
                    'Valor Actual': valor,
                    'PnL': valor - (row['valor_compra'] or 0),
                    'PnL %': ((valor / row['valor_compra']) - 1) * 100 if row['valor_compra'] and row['valor_compra'] > 0 else 0
                })
            
            df_valoracion = pd.DataFrame(valores)
            
            # Formatear y mostrar
            if not df_valoracion.empty:
                st.dataframe(
                    df_valoracion.style.format({
                        'Cantidad': '{:,.2f}',
                        'Coste': '{:,.2f} €',
                        'Valor Actual': '{:,.2f} €',
                        'PnL': '{:,.2f} €',
                        'PnL %': '{:+.1f}%'
                    }).applymap(
                        lambda x: 'color: green' if isinstance(x, (int, float)) and x > 0 else ('color: red' if isinstance(x, (int, float)) and x < 0 else ''),
                        subset=['PnL', 'PnL %']
                    ),
                    use_container_width=True,
                    hide_index=True
                )
                
                # Totales
                total_coste = df_valoracion['Coste'].sum()
                total_valor = df_valoracion['Valor Actual'].sum()
                total_pnl = total_valor - total_coste
                total_pnl_pct = (total_pnl / total_coste * 100) if total_coste > 0 else 0
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Coste Total", f"{total_coste:,.0f} €")
                with col2:
                    st.metric("Valor Actual", f"{total_valor:,.0f} €")
                with col3:
                    st.metric("PnL Total", f"{total_pnl:,.0f} €", f"{total_pnl_pct:+.1f}%")
            else:
                st.info("No hay posiciones abiertas para valorar.")
