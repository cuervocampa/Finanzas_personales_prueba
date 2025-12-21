import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import date

def calculate_cagr(start_val, end_val, days):
    """
    Calcula la Tasa de Crecimiento Anual Compuesto (CAGR).
    """
    if days <= 0 or start_val <= 0 or end_val <= 0:
        return 0.0
    years = days / 365.25
    try:
        return (end_val / start_val) ** (1 / years) - 1
    except:
        return 0.0

def calculate_risk_metrics(df_timeline):
    """
    Calcula métricas de riesgo basadas en la línea temporal diaria.
    Espera un DataFrame con columnas: 'Retorno Diario', 'Valor Portfolio'.
    """
    if df_timeline.empty or 'Retorno Diario' not in df_timeline.columns:
        return {
            "volatility": 0.0,
            "max_drawdown": 0.0,
            "sharpe": 0.0,
            "drawdown_series": pd.Series()
        }

    # 1. Volatilidad Anualizada
    # Desviación estándar de los retornos diarios * sqrt(252)
    daily_returns = df_timeline['Retorno Diario'].fillna(0)
    volatility = daily_returns.std() * np.sqrt(252)

    # 2. Max Drawdown
    # Caída máxima desde el pico
    cumulative_max = df_timeline['Valor Portfolio'].cummax()
    drawdown = (df_timeline['Valor Portfolio'] - cumulative_max) / cumulative_max
    # El drawdown es negativo, buscamos el mínimo (la caída más profunda)
    max_drawdown = drawdown.min() 

    # 3. Sharpe Ratio (Simplificado, asumiendo Rf=0 por ahora si no se pasa)
    # (Retorno Anualizado - Rf) / Volatilidad
    # Retorno medio diario anualizado
    mean_return = daily_returns.mean() * 252
    sharpe = mean_return / volatility if volatility != 0 else 0.0

    return {
        "volatility": volatility,
        "max_drawdown": max_drawdown,
        "sharpe": sharpe,
        "drawdown_series": drawdown # Para graficar si se quiere
    }

def format_currency(val):
    return f"{val:,.0f} €"

def format_pct(val):
    return f"{val:.2f} %"

def render_modern_ui(df_transactions, df_timeline, metrics_dict):
    """
    Renderiza el dashboard de KPIs con diseño moderno y jerárquico.
    
    Args:
        df_transactions: DataFrame con las transacciones/posiciones (df_edited).
        df_timeline: DataFrame con la evolución diaria.
        metrics_dict: Diccionario con métricas pre-calculadas.
    """
    
    # Extraer métricas básicas
    curr_val = metrics_dict.get('portfolio_value', 0.0)
    pnl_total = metrics_dict.get('pnl_total', 0.0)
    pnl_ytd = metrics_dict.get('pnl_ytd', 0.0)
    
    # Calcular ROI% para Total y YTD
    capital_invertido_total = metrics_dict.get('capital_invertido_total', 0.0)
    capital_inicio_anio = metrics_dict.get('capital_inicio_anio', 0.0)
    
    roi_total_pct = (pnl_total / capital_invertido_total * 100) if capital_invertido_total != 0 else 0.0
    roi_ytd_pct = (pnl_ytd / capital_inicio_anio * 100) if capital_inicio_anio != 0 else 0.0
    
    # --- 1. HERO SECTION ---
    with st.container():
        st.markdown("### 🚀 Resumen de Rendimiento")
        h1, h2, h3 = st.columns(3)
        
        with h1:
            st.markdown(f"<h2 style='text-align: center; color: #4CAF50;'>{format_currency(curr_val)}</h2>", unsafe_allow_html=True)
            st.markdown("<p style='text-align: center;'>Valor Actual Portfolio</p>", unsafe_allow_html=True)
        
        with h2:
            # Color del delta según positivo/negativo
            delta_color = "#09AB3B" if pnl_total >= 0 else "#FF2B2B"
            arrow = "↑" if pnl_total >= 0 else "↓"
            
            st.markdown(f"""
                <div style="font-size: 0.875rem; color: rgb(49, 51, 63);">PnL Total (A Origen)</div>
                <div style="font-size: 2.25rem; font-weight: 600; line-height: 1.2;">{format_currency(pnl_total)}</div>
                <div style="background-color: {delta_color}1A; color: {delta_color}; padding: 0.25rem 0.5rem; border-radius: 0.25rem; display: inline-block; font-size: 0.875rem; margin-top: 0.5rem;">
                    {arrow} {format_currency(pnl_total)} | {format_pct(roi_total_pct)}
                </div>
            """, unsafe_allow_html=True)
            
        with h3:
            # Color del delta según positivo/negativo
            delta_color_ytd = "#09AB3B" if pnl_ytd >= 0 else "#FF2B2B"
            arrow_ytd = "↑" if pnl_ytd >= 0 else "↓"
            
            st.markdown(f"""
                <div style="font-size: 0.875rem; color: rgb(49, 51, 63);">PnL Año en Curso (YTD)</div>
                <div style="font-size: 2.25rem; font-weight: 600; line-height: 1.2;">{format_currency(pnl_ytd)}</div>
                <div style="background-color: {delta_color_ytd}1A; color: {delta_color_ytd}; padding: 0.25rem 0.5rem; border-radius: 0.25rem; display: inline-block; font-size: 0.875rem; margin-top: 0.5rem;">
                    {arrow_ytd} {format_currency(pnl_ytd)} | {format_pct(roi_ytd_pct)}
                </div>
            """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # --- 2. TABS DE DETALLE ---
    tab_rendimiento, tab_riesgo = st.tabs(["📊 Rendimiento Detallado", "🛡️ Análisis de Riesgo"])
    
    # --- TAB 1: CALCULADORA DE RENTABILIDAD ---
    with tab_rendimiento:
        st.markdown("Selecciona activos para calcular métricas de rendimiento específicas.")
        
        # Selector de Activos
        if "Ticker/Moneda" in df_transactions.columns:
            tickers_all = sorted(list(df_transactions["Ticker/Moneda"].unique()))
        else:
            tickers_all = []
        
        tickers_options = ["TODOS"] + tickers_all
        selected_tickers = st.multiselect(
            "Activos a analizar:", 
            tickers_options, 
            default=["TODOS"],
            help="Selecciona 'TODOS' o activos específicos para calcular sus métricas."
        )
        
        # Filtrar datos según selección
        if selected_tickers and "TODOS" not in selected_tickers:
            df_calc = df_transactions[df_transactions["Ticker/Moneda"].isin(selected_tickers)].copy()
        else:
            df_calc = df_transactions.copy()
        
        if not df_calc.empty and "Estado" in df_calc.columns:
            # --- CÁLCULOS A ORIGEN ---
            df_abiertas = df_calc[df_calc["Estado"] == "Abierta"]
            df_cerradas = df_calc[df_calc["Estado"] == "Cerrada"]
            
            # Valores
            valor_final_abiertas = df_abiertas["Precio Actual"].sum() if "Precio Actual" in df_abiertas.columns and not df_abiertas.empty else 0.0
            valor_ventas_cerradas = df_cerradas["Valor de venta"].sum() if "Valor de venta" in df_cerradas.columns and not df_cerradas.empty else 0.0
            total_compras = df_calc["Valor de adquisición"].sum() if "Valor de adquisición" in df_calc.columns else 0.0
            
            # TWR = (Valor Final + Ventas) / Compras - 1
            if total_compras > 0:
                twr_origen = (valor_final_abiertas + valor_ventas_cerradas) / total_compras - 1
            else:
                twr_origen = 0.0
            
            # PnL
            pnl_origen = valor_final_abiertas + valor_ventas_cerradas - total_compras
            pnl_realizadas = (df_cerradas["Valor de venta"].sum() - df_cerradas["Valor de adquisición"].sum()) if not df_cerradas.empty else 0.0
            pnl_latentes = (df_abiertas["Precio Actual"].sum() - df_abiertas["Valor de adquisición"].sum()) if not df_abiertas.empty and "Precio Actual" in df_abiertas.columns else 0.0
            
            # MWR (XIRR) - Importar función
            from src.finance_metrics import xirr
            xirr_flows = []
            for _, row in df_calc.iterrows():
                if pd.notna(row.get("Fecha de adquisición")):
                    f_compra = row["Fecha de adquisición"]
                    if isinstance(f_compra, str):
                        try:
                            f_compra = pd.to_datetime(f_compra).date()
                        except:
                            continue
                    elif hasattr(f_compra, 'date'):
                        f_compra = f_compra.date() if callable(getattr(f_compra, 'date', None)) else f_compra
                    xirr_flows.append((f_compra, -row.get("Valor de adquisición", 0)))
                
                if row.get("Estado") == "Cerrada" and pd.notna(row.get("Fecha de venta")):
                    f_venta = row["Fecha de venta"]
                    if isinstance(f_venta, str):
                        try:
                            f_venta = pd.to_datetime(f_venta).date()
                        except:
                            continue
                    elif hasattr(f_venta, 'date'):
                        f_venta = f_venta.date() if callable(getattr(f_venta, 'date', None)) else f_venta
                    xirr_flows.append((f_venta, row.get("Valor de venta", 0)))
            
            if valor_final_abiertas > 0:
                xirr_flows.append((date.today(), valor_final_abiertas))
            
            mwr_origen = xirr(xirr_flows) if xirr_flows else 0.0
            
            # CAGR
            if "Fecha de adquisición" in df_calc.columns:
                fechas_compra = df_calc["Fecha de adquisición"].dropna()
                if not fechas_compra.empty:
                    fechas_dt = pd.to_datetime(fechas_compra, errors='coerce')
                    primera_fecha = fechas_dt.min()
                    if pd.notna(primera_fecha):
                        dias = (date.today() - primera_fecha.date()).days
                        if dias > 0:
                            years = dias / 365.25
                            cagr_origen = ((1 + twr_origen) ** (1 / years)) - 1
                        else:
                            cagr_origen = 0.0
                    else:
                        cagr_origen = 0.0
                else:
                    cagr_origen = 0.0
            else:
                cagr_origen = 0.0
            
            # --- CÁLCULOS YTD ---
            year_current = date.today().year
            
            # Valor al inicio del año: suma de "Valor Inicio Año" para posiciones que existían antes del año
            # (Solo para las que ya estaban abiertas al inicio del año, no las compradas este año)
            if "Valor Inicio Año" in df_calc.columns and "Fecha de adquisición" in df_calc.columns:
                # Posiciones compradas ANTES de este año
                df_antes = df_calc[pd.to_datetime(df_calc["Fecha de adquisición"], errors='coerce').dt.year < year_current]
                valor_inicio_ytd = df_antes["Valor Inicio Año"].sum() if not df_antes.empty else 0.0
            else:
                valor_inicio_ytd = 0.0
            
            # Compras YTD (posiciones adquiridas este año)
            if "Fecha de adquisición" in df_calc.columns:
                df_compras_ytd = df_calc[pd.to_datetime(df_calc["Fecha de adquisición"], errors='coerce').dt.year == year_current]
                compras_ytd = df_compras_ytd["Valor de adquisición"].sum() if not df_compras_ytd.empty else 0.0
            else:
                compras_ytd = 0.0
            
            # Ventas YTD
            if "Fecha de venta" in df_cerradas.columns and not df_cerradas.empty:
                df_ventas_ytd = df_cerradas[pd.to_datetime(df_cerradas["Fecha de venta"], errors='coerce').dt.year == year_current]
                ventas_ytd = df_ventas_ytd["Valor de venta"].sum() if not df_ventas_ytd.empty else 0.0
                pnl_realizadas_ytd = (ventas_ytd - df_ventas_ytd["Valor de adquisición"].sum()) if not df_ventas_ytd.empty else 0.0
            else:
                ventas_ytd = 0.0
                pnl_realizadas_ytd = 0.0
            
            # Capital base YTD = Valor al inicio del año + Compras del año
            capital_base_ytd = valor_inicio_ytd + compras_ytd
            
            # TWR YTD = (Valor Actual + Ventas YTD) / Capital Base YTD - 1
            if capital_base_ytd > 0:
                twr_ytd = (valor_final_abiertas + ventas_ytd) / capital_base_ytd - 1
            else:
                twr_ytd = 0.0
            
            # PnL YTD = Valor Final - Capital Base + Ventas
            # Alternativamente: Valor Actual - Valor Inicio Año + (Ventas - Compras del año)
            pnl_ytd = valor_final_abiertas - valor_inicio_ytd + ventas_ytd - compras_ytd
            pnl_latentes_ytd = pnl_ytd - pnl_realizadas_ytd
            
            # --- MOSTRAR RESULTADOS ---
            col_origen, col_ytd = st.columns(2)
            
            with col_origen:
                with st.container(border=True):
                    st.subheader("🌍 Desde Origen")
                    
                    # Métricas principales
                    m1, m2, m3 = st.columns(3)
                    m1.metric("MWR (TIR)", f"{mwr_origen:.2%}", help="Tasa Interna de Retorno anualizada.")
                    m2.metric("TWR", f"{twr_origen:.2%}", help="Retorno acumulado total.")
                    m3.metric("CAGR", f"{cagr_origen:.2%}", help="Crecimiento anual compuesto.")
                    
                    st.divider()
                    st.caption("Desglose de PnL")
                    d1, d2 = st.columns(2)
                    d1.metric("Realizadas", format_currency(pnl_realizadas))
                    d2.metric("Latentes", format_currency(pnl_latentes))
                    st.metric("PnL Total", format_currency(pnl_origen), delta=f"{twr_origen:.2%}")
            
            with col_ytd:
                with st.container(border=True):
                    st.subheader(f"📆 YTD {year_current}")
                    
                    # Métricas principales
                    y1, y2 = st.columns(2)
                    y1.metric("MWR YTD", f"{twr_ytd:.2%}", help="Retorno del año (≈MWR sin flujos).")
                    y2.metric("TWR YTD", f"{twr_ytd:.2%}", help="Retorno del año en curso.")
                    
                    st.divider()
                    st.caption("Desglose de PnL (YTD)")
                    dy1, dy2 = st.columns(2)
                    dy1.metric("Realizadas YTD", format_currency(pnl_realizadas_ytd))
                    dy2.metric("Latentes YTD", format_currency(pnl_latentes_ytd))
                    st.metric("PnL Total YTD", format_currency(pnl_ytd), delta=f"{twr_ytd:.2%}")
            
            # Expander con detalles de depuración
            with st.expander("🔍 Ver detalle de cálculos"):
                st.markdown("#### 📊 A Origen")
                st.write(f"- **Valor actual posiciones abiertas:** {format_currency(valor_final_abiertas)}")
                st.write(f"- **Total ventas cerradas:** {format_currency(valor_ventas_cerradas)}")
                st.write(f"- **Total compras históricas:** {format_currency(total_compras)}")
                st.write(f"- **TWR Origen:** ({valor_final_abiertas:,.0f} + {valor_ventas_cerradas:,.0f}) / {total_compras:,.0f} - 1 = **{twr_origen:.4f}**")
                st.write(f"- **PnL Origen:** {valor_final_abiertas:,.0f} + {valor_ventas_cerradas:,.0f} - {total_compras:,.0f} = **{pnl_origen:,.0f} €**")
                
                st.markdown(f"#### 📆 YTD {year_current}")
                st.write(f"- **Valor Inicio Año (31/12/{year_current-1}):** {format_currency(valor_inicio_ytd)}")
                st.write(f"- **Compras YTD:** {format_currency(compras_ytd)}")
                st.write(f"- **Capital Base YTD:** {valor_inicio_ytd:,.0f} + {compras_ytd:,.0f} = **{capital_base_ytd:,.0f} €**")
                st.write(f"- **Valor Actual:** {format_currency(valor_final_abiertas)}")
                st.write(f"- **Ventas YTD:** {format_currency(ventas_ytd)}")
                st.write(f"- **TWR YTD:** ({valor_final_abiertas:,.0f} + {ventas_ytd:,.0f}) / {capital_base_ytd:,.0f} - 1 = **{twr_ytd:.4f}**")
                st.write(f"- **PnL YTD:** {valor_final_abiertas:,.0f} - {valor_inicio_ytd:,.0f} + {ventas_ytd:,.0f} - {compras_ytd:,.0f} = **{pnl_ytd:,.0f} €**")
        else:
            st.warning("No hay datos suficientes para calcular métricas. Asegúrate de que el DataFrame tiene las columnas necesarias.")

    # --- TAB 2: RIESGO ---
    with tab_riesgo:
        # Calcular métricas de riesgo on-the-fly
        risk_metrics = calculate_risk_metrics(df_timeline)
        
        # Tarjetas de Riesgo
        with st.container(border=True):
            st.subheader("Métricas de Volatilidad y Caída")
            r1, r2, r3 = st.columns(3)
            r1.metric("Volatilidad (Anualizada)", format_pct(risk_metrics['volatility']*100), help="Desviación estándar de los retornos diarios anualizada. Mide cuánto oscila tu cartera.")
            r2.metric("Max Drawdown", format_pct(risk_metrics['max_drawdown']*100), help="La peor caída desde un pico histórico en el periodo seleccionado.", delta_color="inverse")
            r3.metric("Sharpe Ratio (Est.)", f"{risk_metrics['sharpe']:.2f}", help="Retorno por unidad de riesgo. >1 es bueno, >2 es excelente.")
        
        st.divider()
        
        # Gráficos
        c_graf1, c_graf2 = st.columns(2)
        
        with c_graf1:
            st.subheader("Patrimonio vs Capital Invertido")
            if not df_timeline.empty:
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=df_timeline['Fecha'], 
                    y=df_timeline['Valor Portfolio'],
                    mode='lines',
                    name='Valor Portfolio',
                    fill='tozeroy',
                    line=dict(color='#00CC96', width=2)
                ))
                fig.add_trace(go.Scatter(
                    x=df_timeline['Fecha'], 
                    y=df_timeline['Capital Invertido'],
                    mode='lines',
                    name='Capital Neto',
                    line=dict(color='#636EFA', width=2, dash='dash')
                ))
                fig.update_layout(
                    hovermode="x unified",
                    margin=dict(l=0, r=0, t=30, b=0),
                    height=350,
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No hay datos suficientes.")
                
        with c_graf2:
            st.subheader("Evolución del Drawdown")
            if not df_timeline.empty:
                dd_series = risk_metrics['drawdown_series']
                fig_dd = px.area(
                    x=df_timeline['Fecha'], 
                    y=dd_series * 100, 
                    labels={'y': 'Caída (%)'}
                )
                fig_dd.update_traces(line_color='#EF553B')
                fig_dd.update_layout(height=350, margin=dict(l=0, r=0, t=30, b=0))
                st.plotly_chart(fig_dd, use_container_width=True)
            else:
                st.info("No hay datos suficientes.")
