"""
📡 Radar de Análisis de Empresas
=================================
Herramienta para evaluar empresas desde la perspectiva de Value Investing y Dividendos.
"""

import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
from src.utils import resolve_yahoo_ticker, search_yahoo_symbol, search_yahoo_symbols
from src.styles import get_monarch_css, COLORS, get_section_header_html, vertical_space

# Configuración de página
st.set_page_config(
    page_title="Radar de Análisis | Finanzas",
    layout="wide",
    page_icon="📡",
    initial_sidebar_state="expanded"
)

# Aplicar estilos globales Monarch Money
st.markdown(get_monarch_css(), unsafe_allow_html=True)

# Header profesional
st.markdown(f'''
<div style="margin-bottom: 1.5rem;">
    <h1 style="margin: 0; color: {COLORS["text_primary"]};">📡 Radar de Análisis de Empresas</h1>
    <p style="color: {COLORS["text_muted"]}; margin: 0.25rem 0 0 0;">
        Evalúa el valor y evolución de empresas desde la perspectiva de Value Investing y Dividendos
    </p>
</div>
''', unsafe_allow_html=True)

# =============================================================================
# CONSTANTES Y UTILIDADES
# =============================================================================

MERCADOS = {
    # Europa Occidental
    "BME (España)": {"suffix": ".MC", "keywords": ["BME", "MADRID", "MC", "CONTINUO", "ESPAÑA"]},
    "LSE (Reino Unido)": {"suffix": ".L", "keywords": ["LOND", "LSE", "UK", "LONDRES"]},
    "Xetra (Alemania)": {"suffix": ".DE", "keywords": ["XETRA", "GER", "DE", "ALEMANIA", "FRANKFURT"]},
    "Euronext París": {"suffix": ".PA", "keywords": ["PAR", "PARIS", "FRANCIA"]},
    "Euronext Amsterdam": {"suffix": ".AS", "keywords": ["AMS", "AMSTERDAM", "HOLANDA"]},
    "Euronext Bruselas": {"suffix": ".BR", "keywords": ["BRU", "BRUSELAS", "BELGICA"]},
    "Euronext Lisboa": {"suffix": ".LS", "keywords": ["LIS", "LISBOA", "PORTUGAL"]},
    "Milán": {"suffix": ".MI", "keywords": ["MIL", "MILAN", "ITALIA"]},
    "SIX Swiss (Suiza)": {"suffix": ".SW", "keywords": ["SWX", "SWISS", "SUIZA", "ZURICH"]},
    
    # Escandinavos (Nórdicos)
    "Copenhague (Dinamarca)": {"suffix": ".CO", "keywords": ["CPH", "COPENHAGEN", "DINAMARCA", "DENMARK"]},
    "Estocolmo (Suecia)": {"suffix": ".ST", "keywords": ["STO", "STOCKHOLM", "SUECIA", "SWEDEN"]},
    "Helsinki (Finlandia)": {"suffix": ".HE", "keywords": ["HEL", "HELSINKI", "FINLANDIA", "FINLAND"]},
    "Oslo (Noruega)": {"suffix": ".OL", "keywords": ["OSL", "OSLO", "NORUEGA", "NORWAY"]},
    
    # América
    "NYSE (EE.UU.)": {"suffix": "", "keywords": ["NYSE", "US", "USA", "NEW YORK"]},
    "NASDAQ (EE.UU.)": {"suffix": "", "keywords": ["NASDAQ", "US", "USA"]},
    "Toronto (Canadá)": {"suffix": ".TO", "keywords": ["TSE", "TSX", "TORONTO", "CANADA"]},
    "México": {"suffix": ".MX", "keywords": ["BMV", "MEXICO"]},
    "Brasil (B3)": {"suffix": ".SA", "keywords": ["BOVESPA", "B3", "BRASIL", "SAO PAULO"]},
    
    # Asia-Pacífico
    "Hong Kong": {"suffix": ".HK", "keywords": ["HKG", "HONG KONG", "HKEX"]},
    "Tokio (Japón)": {"suffix": ".T", "keywords": ["TYO", "TOKYO", "JAPON", "JAPAN"]},
    "Sídney (Australia)": {"suffix": ".AX", "keywords": ["ASX", "SYDNEY", "AUSTRALIA"]},
    "Singapur": {"suffix": ".SI", "keywords": ["SGX", "SINGAPORE", "SINGAPUR"]},
    "Seúl (Corea)": {"suffix": ".KS", "keywords": ["KRX", "SEOUL", "KOREA", "COREA"]},
}

# Colores para el dashboard
COLORS = {
    "positive": "#10b981",  # Verde esmeralda
    "negative": "#ef4444",  # Rojo
    "neutral": "#6b7280",   # Gris
    "primary": "#3b82f6",   # Azul
    "secondary": "#8b5cf6", # Púrpura
    "accent": "#f59e0b",    # Ámbar
    "background": "#1e293b", # Slate oscuro
    "card": "#334155",      # Slate
}

# =============================================================================
# FUNCIONES DE OBTENCIÓN DE DATOS (Multi-source con fallback)
# =============================================================================

# APIs alternativas (gratuitas con límites)
# - Financial Modeling Prep: https://financialmodelingprep.com (250 calls/día gratis)
# - Alpha Vantage: https://www.alphavantage.co (5 calls/min gratis)

import requests

# Claves API (gratuitas - registrar en los sitios para obtenerlas)
FMP_API_KEY = "demo"  # Usar "demo" para testing limitado, o registrar una clave gratis
ALPHA_VANTAGE_KEY = "demo"  # Registrar en alphavantage.co para clave gratis


def _safe_float(value):
    """Convierte un valor a float de forma segura."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            # Limpiar strings como "1.5B", "N/A", etc.
            clean = value.replace(',', '').replace('%', '').strip()
            if clean.lower() in ['n/a', 'none', 'null', '-', '']:
                return None
            return float(clean)
        except ValueError:
            return None
    return None


@st.cache_data(ttl=3600, show_spinner=False)
def get_fmp_data(ticker: str) -> dict:
    """
    Obtiene datos de Financial Modeling Prep API.
    Fuente: https://financialmodelingprep.com
    Datos: Fundamentales, ratios, dividendos, estados financieros
    """
    base_url = "https://financialmodelingprep.com/api/v3"
    headers = {"User-Agent": "Mozilla/5.0"}
    data = {}
    
    try:
        # Quote y ratios
        url = f"{base_url}/quote/{ticker}?apikey={FMP_API_KEY}"
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            quotes = resp.json()
            if quotes and len(quotes) > 0:
                q = quotes[0]
                data['price'] = _safe_float(q.get('price'))
                data['pe'] = _safe_float(q.get('pe'))
                data['eps'] = _safe_float(q.get('eps'))
                data['marketCap'] = _safe_float(q.get('marketCap'))
                data['name'] = q.get('name')
                data['exchange'] = q.get('exchange')
        
        # Ratios clave
        url = f"{base_url}/ratios-ttm/{ticker}?apikey={FMP_API_KEY}"
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            ratios = resp.json()
            if ratios and len(ratios) > 0:
                r = ratios[0]
                data['priceToBook'] = _safe_float(r.get('priceToBookRatioTTM'))
                data['priceToSales'] = _safe_float(r.get('priceToSalesRatioTTM'))
                data['returnOnEquity'] = _safe_float(r.get('returnOnEquityTTM'))
                data['returnOnAssets'] = _safe_float(r.get('returnOnAssetsTTM'))
                data['debtToEquity'] = _safe_float(r.get('debtEquityRatioTTM'))
                data['dividendYield'] = _safe_float(r.get('dividendYieldTTM'))
                data['payoutRatio'] = _safe_float(r.get('payoutRatioTTM'))
                data['profitMargins'] = _safe_float(r.get('netProfitMarginTTM'))
                
    except Exception:
        pass
    
    return data


@st.cache_data(ttl=3600, show_spinner=False)
def get_alpha_vantage_data(ticker: str) -> dict:
    """
    Obtiene datos de Alpha Vantage API.
    Fuente: https://www.alphavantage.co
    Datos: Overview de la empresa, fundamentales básicos
    """
    base_url = "https://www.alphavantage.co/query"
    data = {}
    
    try:
        params = {
            "function": "OVERVIEW",
            "symbol": ticker,
            "apikey": ALPHA_VANTAGE_KEY
        }
        resp = requests.get(base_url, params=params, timeout=10)
        if resp.status_code == 200:
            info = resp.json()
            if info and 'Symbol' in info:
                data['pe'] = _safe_float(info.get('TrailingPE'))
                data['forwardPE'] = _safe_float(info.get('ForwardPE'))
                data['peg'] = _safe_float(info.get('PEGRatio'))
                data['priceToBook'] = _safe_float(info.get('PriceToBookRatio'))
                data['priceToSales'] = _safe_float(info.get('PriceToSalesRatioTTM'))
                data['eps'] = _safe_float(info.get('EPS'))
                data['dividendPerShare'] = _safe_float(info.get('DividendPerShare'))
                data['dividendYield'] = _safe_float(info.get('DividendYield'))
                data['returnOnEquity'] = _safe_float(info.get('ReturnOnEquityTTM'))
                data['returnOnAssets'] = _safe_float(info.get('ReturnOnAssetsTTM'))
                data['profitMargin'] = _safe_float(info.get('ProfitMargin'))
                data['name'] = info.get('Name')
                data['sector'] = info.get('Sector')
                data['industry'] = info.get('Industry')
                data['marketCap'] = _safe_float(info.get('MarketCapitalization'))
                data['52WeekHigh'] = _safe_float(info.get('52WeekHigh'))
                data['52WeekLow'] = _safe_float(info.get('52WeekLow'))
                
    except Exception:
        pass
    
    return data


@st.cache_data(ttl=3600, show_spinner=False)
def get_ticker_info(ticker_yf: str) -> dict:
    """
    Obtiene información del ticker con múltiples fuentes de fallback.
    
    Fuentes de datos (en orden de prioridad):
    1. Yahoo Finance (yfinance) - Fuente principal
       - Datos de: Morningstar, Refinitiv, Reuters, FactSet
       - API: https://finance.yahoo.com
       
    2. Financial Modeling Prep - Fallback #1
       - Fundamentales y ratios detallados
       - API: https://financialmodelingprep.com
       
    3. Alpha Vantage - Fallback #2
       - Overview y fundamentales básicos
       - API: https://www.alphavantage.co
    """
    info = {}
    data_sources = []
    
    # FUENTE 1: Yahoo Finance (principal)
    try:
        ticker_obj = yf.Ticker(ticker_yf)
        yf_info = ticker_obj.info
        if yf_info:
            info = yf_info.copy()
            data_sources.append("Yahoo Finance")
    except Exception:
        pass
    
    # Verificar qué datos faltan
    missing_pe = not isinstance(info.get('trailingPE'), (int, float))
    missing_pb = not isinstance(info.get('priceToBook'), (int, float))
    missing_roe = not isinstance(info.get('returnOnEquity'), (int, float))
    missing_div = not isinstance(info.get('dividendYield'), (int, float))
    
    # FUENTE 2: Financial Modeling Prep (si faltan datos clave)
    if missing_pe or missing_pb or missing_roe or missing_div:
        ticker_clean = ticker_yf.split('.')[0]  # Quitar sufijos como .MC
        fmp_data = get_fmp_data(ticker_clean)
        
        if fmp_data:
            data_sources.append("Financial Modeling Prep")
            # Rellenar datos faltantes
            if missing_pe and fmp_data.get('pe'):
                info['trailingPE'] = fmp_data['pe']
            if missing_pb and fmp_data.get('priceToBook'):
                info['priceToBook'] = fmp_data['priceToBook']
            if missing_roe and fmp_data.get('returnOnEquity'):
                info['returnOnEquity'] = fmp_data['returnOnEquity']
            if missing_div and fmp_data.get('dividendYield'):
                info['dividendYield'] = fmp_data['dividendYield']
            if not info.get('profitMargins') and fmp_data.get('profitMargins'):
                info['profitMargins'] = fmp_data['profitMargins']
            if not info.get('debtToEquity') and fmp_data.get('debtToEquity'):
                info['debtToEquity'] = fmp_data['debtToEquity']
            if not info.get('payoutRatio') and fmp_data.get('payoutRatio'):
                info['payoutRatio'] = fmp_data['payoutRatio']
    
    # FUENTE 3: Alpha Vantage (último recurso)
    missing_pe = not isinstance(info.get('trailingPE'), (int, float))
    missing_pb = not isinstance(info.get('priceToBook'), (int, float))
    
    if missing_pe or missing_pb:
        ticker_clean = ticker_yf.split('.')[0]
        av_data = get_alpha_vantage_data(ticker_clean)
        
        if av_data:
            data_sources.append("Alpha Vantage")
            if missing_pe and av_data.get('pe'):
                info['trailingPE'] = av_data['pe']
            if not info.get('forwardPE') and av_data.get('forwardPE'):
                info['forwardPE'] = av_data['forwardPE']
            if not info.get('pegRatio') and av_data.get('peg'):
                info['pegRatio'] = av_data['peg']
            if missing_pb and av_data.get('priceToBook'):
                info['priceToBook'] = av_data['priceToBook']
    
    # Calcular ratios manualmente si tenemos los datos base
    if not isinstance(info.get('trailingPE'), (int, float)):
        price = _safe_float(info.get('currentPrice') or info.get('regularMarketPrice'))
        eps = _safe_float(info.get('trailingEps'))
        if price and eps and eps != 0:
            info['trailingPE'] = price / eps
            data_sources.append("Calculado")
    
    # Guardar fuentes de datos para mostrar al usuario
    info['_data_sources'] = data_sources
    
    return info if info else {}


@st.cache_data(ttl=3600, show_spinner=False)  
def get_historical_data(ticker_yf: str, period: str = "5y") -> pd.DataFrame:
    """Obtiene datos históricos del ticker desde Yahoo Finance."""
    try:
        ticker_obj = yf.Ticker(ticker_yf)
        hist = ticker_obj.history(period=period)
        return hist if not hist.empty else pd.DataFrame()
    except Exception as e:
        st.error(f"Error obteniendo histórico de {ticker_yf}: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def get_financials(ticker_yf: str) -> dict:
    """Obtiene datos financieros históricos desde Yahoo Finance."""
    try:
        ticker_obj = yf.Ticker(ticker_yf)
        return {
            "income_stmt": ticker_obj.income_stmt,
            "balance_sheet": ticker_obj.balance_sheet,
            "cashflow": ticker_obj.cashflow,
            "dividends": ticker_obj.dividends,
            "earnings": getattr(ticker_obj, 'earnings', pd.DataFrame()),
        }
    except Exception as e:
        st.error(f"Error obteniendo financials de {ticker_yf}: {e}")
        return {}

# =============================================================================
# FUNCIONES DE VISUALIZACIÓN
# =============================================================================

def create_metric_card(label: str, value, suffix: str = "", prefix: str = "", 
                       delta=None, inverse_colors: bool = False, help_text: str = None):
    """Crea una métrica estilizada."""
    if value is None:
        display_value = "N/A"
        delta_display = None
    elif isinstance(value, (int, float)):
        if abs(value) >= 1e9:
            display_value = f"{prefix}{value/1e9:.2f}B{suffix}"
        elif abs(value) >= 1e6:
            display_value = f"{prefix}{value/1e6:.2f}M{suffix}"
        elif abs(value) >= 1e3:
            display_value = f"{prefix}{value/1e3:.2f}K{suffix}"
        else:
            display_value = f"{prefix}{value:.2f}{suffix}"
        delta_display = delta
    else:
        display_value = str(value)
        delta_display = delta
    
    if delta_display is not None:
        delta_color = "normal" if not inverse_colors else "inverse"
        st.metric(label=label, value=display_value, delta=delta, delta_color=delta_color, help=help_text)
    else:
        st.metric(label=label, value=display_value, help=help_text)


def create_gauge_chart(value: float, title: str, min_val: float = 0, max_val: float = 100,
                      thresholds: dict = None):
    """Crea un gráfico de gauge/indicador."""
    if thresholds is None:
        thresholds = {"low": 33, "mid": 66}
    
    if value is None:
        value = 0
    
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={'text': title, 'font': {'size': 14, 'color': '#e2e8f0'}},
        number={'font': {'size': 24, 'color': '#e2e8f0'}},
        gauge={
            'axis': {'range': [min_val, max_val], 'tickcolor': '#64748b'},
            'bar': {'color': COLORS['primary']},
            'bgcolor': COLORS['card'],
            'borderwidth': 0,
            'steps': [
                {'range': [min_val, thresholds['low']], 'color': '#10b98133'},
                {'range': [thresholds['low'], thresholds['mid']], 'color': '#f59e0b33'},
                {'range': [thresholds['mid'], max_val], 'color': '#ef444433'}
            ],
        }
    ))
    
    fig.update_layout(
        height=200,
        margin=dict(l=20, r=20, t=40, b=20),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'color': '#e2e8f0'}
    )
    
    return fig


def create_price_chart(hist: pd.DataFrame, ticker: str):
    """Crea gráfico de evolución de precio con medias móviles y volumen - Estilo minimalista."""
    if hist.empty:
        return None
    
    # Calcular medias móviles
    hist = hist.copy()
    hist['SMA_50'] = hist['Close'].rolling(window=50).mean()
    hist['SMA_200'] = hist['Close'].rolling(window=200).mean()
    hist['SMA_1000'] = hist['Close'].rolling(window=1000).mean()
    
    # Verificar si hay datos de volumen
    has_volume = "Volume" in hist.columns and not hist["Volume"].isnull().all()
    
    if has_volume:
        # Crear subplot con eje X compartido (precio arriba, volumen abajo)
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.75, 0.25]
        )
    else:
        fig = make_subplots(rows=1, cols=1)
    
    # Precio de cierre - línea principal
    fig.add_trace(go.Scatter(
        x=hist.index, 
        y=hist['Close'],
        mode='lines',
        name='Precio',
        line=dict(color='#2563eb', width=2.5),
        fill='tozeroy',
        fillcolor='rgba(37, 99, 235, 0.08)'
    ), row=1, col=1)
    
    # SMA 50 - línea sutil
    if not hist['SMA_50'].isnull().all():
        fig.add_trace(go.Scatter(
            x=hist.index,
            y=hist['SMA_50'],
            mode='lines',
            name='SMA 50',
            line=dict(color='#f59e0b', width=1.5)
        ), row=1, col=1)
    
    # SMA 200 - línea sutil
    if not hist['SMA_200'].isnull().all():
        fig.add_trace(go.Scatter(
            x=hist.index,
            y=hist['SMA_200'],
            mode='lines',
            name='SMA 200',
            line=dict(color='#8b5cf6', width=1.5)
        ), row=1, col=1)
    
    # SMA 1000 - línea para tendencia de largo plazo
    if not hist['SMA_1000'].isnull().all():
        fig.add_trace(go.Scatter(
            x=hist.index,
            y=hist['SMA_1000'],
            mode='lines',
            name='SMA 1000',
            line=dict(color='#ef4444', width=2)
        ), row=1, col=1)
    
    # Gráfico de Volumen (fila 2) - barras coloreadas
    if has_volume:
        colors = ['#10b981' if hist['Close'].iloc[i] >= hist['Open'].iloc[i] else '#ef4444' 
                  for i in range(len(hist))]
        
        fig.add_trace(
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
    
    fig.update_layout(
        title=dict(
            text=f"Evolución del Precio",
            font=dict(size=18, color='#1e293b', family='Inter, sans-serif'),
            x=0, xanchor='left'
        ),
        height=550 if has_volume else 380,
        paper_bgcolor='white',
        plot_bgcolor='white',
        legend=dict(
            orientation="h", 
            yanchor="bottom", 
            y=1.02, 
            xanchor="left", 
            x=0,
            font=dict(size=11, color='#475569'),
            bgcolor='rgba(255,255,255,0)'
        ),
        hovermode='x unified',
        margin=dict(l=20, r=60, t=60, b=40),
        hoverlabel=dict(bgcolor='white', font_size=12, font_family='Inter, sans-serif'),
        xaxis_rangeslider_visible=False
    )
    
    # Configurar ejes del gráfico de precios (fila 1)
    fig.update_xaxes(
        showgrid=True,
        gridcolor='rgba(226, 232, 240, 0.6)',
        gridwidth=1,
        linecolor='#e2e8f0',
        tickfont=dict(size=11, color='#64748b'),
        showline=True,
        zeroline=False,
        row=1, col=1
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor='rgba(226, 232, 240, 0.6)',
        gridwidth=1,
        linecolor='#e2e8f0',
        tickfont=dict(size=11, color='#64748b'),
        showline=True,
        zeroline=False,
        side='right',
        row=1, col=1
    )
    
    # Configurar ejes del gráfico de volumen (fila 2)
    if has_volume:
        fig.update_xaxes(
            showgrid=True,
            gridcolor='rgba(226, 232, 240, 0.6)',
            linecolor='#e2e8f0',
            tickfont=dict(size=11, color='#64748b'),
            row=2, col=1
        )
        fig.update_yaxes(
            showgrid=True,
            gridcolor='rgba(226, 232, 240, 0.6)',
            linecolor='#e2e8f0',
            tickfont=dict(size=11, color='#64748b'),
            side='right',
            row=2, col=1
        )
    
    return fig


def create_candlestick_chart(hist: pd.DataFrame, ticker: str, period_days: int = 90):
    """Crea gráfico de velas japonesas - Estilo minimalista."""
    if hist.empty:
        return None
    
    # Filtrar últimos N días
    hist_recent = hist.tail(period_days).copy()
    
    fig = go.Figure(data=[go.Candlestick(
        x=hist_recent.index,
        open=hist_recent['Open'],
        high=hist_recent['High'],
        low=hist_recent['Low'],
        close=hist_recent['Close'],
        increasing_line_color='#10b981',
        increasing_fillcolor='#10b981',
        decreasing_line_color='#ef4444',
        decreasing_fillcolor='#ef4444'
    )])
    
    fig.update_layout(
        title=dict(
            text=f"Velas Japonesas · Últimos {period_days} días",
            font=dict(size=18, color='#1e293b', family='Inter, sans-serif'),
            x=0, xanchor='left'
        ),
        xaxis=dict(
            title=None,
            showgrid=True,
            gridcolor='rgba(226, 232, 240, 0.6)',
            linecolor='#e2e8f0',
            tickfont=dict(size=11, color='#64748b'),
            rangeslider_visible=False
        ),
        yaxis=dict(
            title=None,
            showgrid=True,
            gridcolor='rgba(226, 232, 240, 0.6)',
            linecolor='#e2e8f0',
            tickfont=dict(size=11, color='#64748b'),
            side='right'
        ),
        height=380,
        paper_bgcolor='white',
        plot_bgcolor='white',
        margin=dict(l=20, r=60, t=60, b=40),
        hoverlabel=dict(bgcolor='white', font_size=12)
    )
    
    return fig


def create_dividend_chart(dividends: pd.Series, hist: pd.DataFrame, ticker: str):
    """Crea gráfico de dividendos históricos y yield - Estilo minimalista."""
    if dividends.empty:
        return None
    
    # Agrupar dividendos por año
    divs_yearly = dividends.resample('YE').sum()
    df_divs = pd.DataFrame({'Dividendos': divs_yearly})
    df_divs.index = df_divs.index.year
    
    # Calcular precio medio anual para yield
    if not hist.empty:
        hist_yearly = hist['Close'].resample('YE').mean()
        hist_yearly = pd.DataFrame({'Close': hist_yearly})
        hist_yearly.index = hist_yearly.index.year
        
        df_combined = df_divs.join(hist_yearly, how='inner')
        df_combined['Yield %'] = (df_combined['Dividendos'] / df_combined['Close']) * 100
    else:
        df_combined = df_divs.copy()
        df_combined['Yield %'] = None
    
    # Crear figura con doble eje
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    # Barras: Dividendos Totales
    fig.add_trace(
        go.Bar(
            x=list(df_divs.index), 
            y=df_divs['Dividendos'], 
            name="Dividendo",
            marker=dict(
                color='#10b981',
                cornerradius=4
            ),
            opacity=0.85
        ),
        secondary_y=False
    )
    
    # Línea: Yield %
    if 'Yield %' in df_combined.columns and not df_combined['Yield %'].isnull().all():
        fig.add_trace(
            go.Scatter(
                x=list(df_combined.index), 
                y=df_combined['Yield %'], 
                name="Yield %",
                mode='lines+markers',
                line=dict(color='#f59e0b', width=2.5),
                marker=dict(size=7, color='#f59e0b')
            ),
            secondary_y=True
        )
    
    fig.update_layout(
        title=dict(
            text="Historial de Dividendos",
            font=dict(size=18, color='#1e293b', family='Inter, sans-serif'),
            x=0, xanchor='left'
        ),
        height=340,
        paper_bgcolor='white',
        plot_bgcolor='white',
        legend=dict(
            orientation="h", 
            yanchor="bottom", 
            y=1.02, 
            xanchor="left", 
            x=0,
            font=dict(size=11, color='#475569'),
            bgcolor='rgba(255,255,255,0)'
        ),
        barmode='group',
        margin=dict(l=20, r=60, t=60, b=40),
        bargap=0.4
    )
    
    fig.update_xaxes(
        showgrid=False,
        linecolor='#e2e8f0',
        tickfont=dict(size=11, color='#64748b')
    )
    
    fig.update_yaxes(
        title_text=None,
        showgrid=True,
        gridcolor='rgba(226, 232, 240, 0.6)',
        linecolor='#e2e8f0',
        tickfont=dict(size=11, color='#64748b'),
        secondary_y=False
    )
    
    fig.update_yaxes(
        title_text=None,
        showgrid=False,
        tickfont=dict(size=11, color='#f59e0b'),
        ticksuffix='%',
        secondary_y=True
    )
    
    return fig


def create_fundamentals_evolution_chart(income_stmt: pd.DataFrame, ticker: str):
    """Crea gráfico de evolución de fundamentales - Estilo minimalista."""
    if income_stmt.empty:
        return None
    
    # Transponer para tener años en filas
    df = income_stmt.T
    df.index = pd.to_datetime(df.index)
    df = df.sort_index()
    
    # Buscar columnas relevantes
    revenue_col = None
    income_col = None
    
    for col in df.columns:
        col_lower = str(col).lower()
        if 'total revenue' in col_lower or 'revenue' in col_lower:
            revenue_col = col
        if 'net income' in col_lower:
            income_col = col
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    if revenue_col and revenue_col in df.columns:
        fig.add_trace(
            go.Bar(
                x=df.index.year,
                y=df[revenue_col] / 1e9,  # En billones
                name="Ingresos",
                marker=dict(color='#3b82f6', cornerradius=4),
                opacity=0.85
            ),
            secondary_y=False
        )
    
    if income_col and income_col in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df.index.year,
                y=df[income_col] / 1e9,  # En billones
                name="Beneficio Neto",
                mode='lines+markers',
                line=dict(color='#10b981', width=2.5),
                marker=dict(size=8, color='#10b981')
            ),
            secondary_y=True
        )
    
    fig.update_layout(
        title=dict(
            text="Evolución Financiera",
            font=dict(size=18, color='#1e293b', family='Inter, sans-serif'),
            x=0, xanchor='left'
        ),
        height=340,
        paper_bgcolor='white',
        plot_bgcolor='white',
        legend=dict(
            orientation="h", 
            yanchor="bottom", 
            y=1.02, 
            xanchor="left", 
            x=0,
            font=dict(size=11, color='#475569'),
            bgcolor='rgba(255,255,255,0)'
        ),
        margin=dict(l=20, r=60, t=60, b=40),
        bargap=0.4
    )
    
    fig.update_xaxes(
        showgrid=False,
        linecolor='#e2e8f0',
        tickfont=dict(size=11, color='#64748b')
    )
    
    fig.update_yaxes(
        title_text=None,
        showgrid=True,
        gridcolor='rgba(226, 232, 240, 0.6)',
        linecolor='#e2e8f0',
        tickfont=dict(size=11, color='#64748b'),
        ticksuffix='B',
        secondary_y=False
    )
    
    fig.update_yaxes(
        title_text=None,
        showgrid=False,
        tickfont=dict(size=11, color='#10b981'),
        ticksuffix='B',
        secondary_y=True
    )
    
    return fig


def create_value_radar_chart(info: dict, ticker: str):
    """Crea un gráfico radar con métricas de valoración - Estilo minimalista."""
    
    # Función auxiliar para normalizar ratios/porcentajes
    def normalize_ratio(value):
        """Convierte a formato ratio (0-1). Si ya es >1, divide entre 100."""
        if value is None or not isinstance(value, (int, float)):
            return None
        # Si el valor absoluto es mayor que 1, asumimos que está en porcentaje
        if abs(value) > 1:
            return value / 100
        return value
    
    # Obtener valores normalizados
    roe_val = normalize_ratio(info.get('returnOnEquity'))
    margin_val = normalize_ratio(info.get('profitMargins'))
    yield_val = normalize_ratio(info.get('dividendYield'))
    
    # Definir métricas y sus rangos ideales (para normalizar)
    # Todos los valores deben estar en formato ratio (0-1) para métricas de porcentaje
    metrics = {
        'PER': {'value': info.get('trailingPE'), 'ideal': 15, 'max': 50, 'inverse': True},
        'P/B': {'value': info.get('priceToBook'), 'ideal': 1.5, 'max': 5, 'inverse': True},
        'P/S': {'value': info.get('priceToSalesTrailing12Months'), 'ideal': 2, 'max': 10, 'inverse': True},
        'ROE': {'value': roe_val, 'ideal': 0.15, 'max': 0.4, 'inverse': False},
        'Margen': {'value': margin_val, 'ideal': 0.15, 'max': 0.4, 'inverse': False},
        'Yield': {'value': yield_val, 'ideal': 0.04, 'max': 0.08, 'inverse': False},
    }
    
    categories = []
    values = []
    
    for name, config in metrics.items():
        v = config['value']
        if v is None:
            score = 0
        else:
            # Normalizar a escala 0-100
            if config['inverse']:
                score = max(0, 100 - (v / config['max']) * 100)
            else:
                if isinstance(v, (int, float)):
                    score = min(100, (v / config['max']) * 100)
                else:
                    score = 0
        
        categories.append(name)
        values.append(max(0, min(100, score)))
    
    # Cerrar el polígono
    categories.append(categories[0])
    values.append(values[0])
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatterpolar(
        r=values,
        theta=categories,
        fill='toself',
        name=ticker,
        line=dict(color='#3b82f6', width=2),
        fillcolor='rgba(59, 130, 246, 0.15)'
    ))
    
    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                showticklabels=True,
                tickfont=dict(size=10, color='#94a3b8'),
                gridcolor='rgba(226, 232, 240, 0.8)',
                linecolor='#e2e8f0'
            ),
            angularaxis=dict(
                tickfont=dict(size=12, color='#334155', family='Inter, sans-serif'),
                gridcolor='rgba(226, 232, 240, 0.8)',
                linecolor='#e2e8f0'
            ),
            bgcolor='white'
        ),
        title=dict(
            text="Perfil de Valoración",
            font=dict(size=18, color='#1e293b', family='Inter, sans-serif'),
            x=0, xanchor='left'
        ),
        height=380,
        paper_bgcolor='white',
        showlegend=False,
        margin=dict(l=80, r=80, t=60, b=40)
    )
    
    return fig


def calculate_dividend_cagr(dividends: pd.Series, years: int = 5) -> float:
    """Calcula el CAGR de dividendos."""
    if dividends.empty or len(dividends) < 2:
        return None
    
    # Agrupar por año
    yearly_divs = dividends.resample('Y').sum()
    
    if len(yearly_divs) < 2:
        return None
    
    # Tomar los últimos N años con datos
    yearly_divs = yearly_divs[yearly_divs > 0]
    if len(yearly_divs) < 2:
        return None
    
    start_val = yearly_divs.iloc[0]
    end_val = yearly_divs.iloc[-1]
    n_years = len(yearly_divs) - 1
    
    if start_val <= 0 or n_years <= 0:
        return None
    
    cagr = (end_val / start_val) ** (1 / n_years) - 1
    return cagr * 100  # En porcentaje


def get_score_color(score: float, inverse: bool = False) -> str:
    """Devuelve color basado en puntuación."""
    if score is None:
        return COLORS['neutral']
    
    if inverse:
        # Para métricas donde menor es mejor (PER, Deuda, etc.)
        if score <= 15:
            return COLORS['positive']
        elif score <= 25:
            return COLORS['accent']
        else:
            return COLORS['negative']
    else:
        # Para métricas donde mayor es mejor (ROE, Yield, etc.)
        if score >= 15:
            return COLORS['positive']
        elif score >= 5:
            return COLORS['accent']
        else:
            return COLORS['negative']


# =============================================================================
# INTERFAZ PRINCIPAL
# =============================================================================

# Sidebar: Selección de ticker y mercado
st.sidebar.header("🔍 Selección de Activo")

# Inicializar session state para el símbolo seleccionado
if 'selected_ticker_yf' not in st.session_state:
    st.session_state.selected_ticker_yf = None

# Búsqueda por nombre (primero para que sea más prominente)
st.sidebar.subheader("🔎 Buscar por nombre")
search_query = st.sidebar.text_input("Buscar empresa", placeholder="Ej: Novo Nordisk, Apple...", key="search_query")

# Variable para almacenar el ticker final a analizar
ticker_yf = None
analyze_from_search = False

if search_query:
    # Buscar solo valores (acciones), sin límite práctico (50 resultados)
    found_results = search_yahoo_symbols(search_query, max_results=50, only_equity=True)
    if found_results:
        # Crear opciones para el selectbox con formato legible
        options = ["-- Selecciona un resultado --"]
        options_map = {}
        
        for result in found_results:
            symbol = result['symbol']
            name = result['name'][:40] + "..." if len(result['name']) > 40 else result['name']
            exchange = result['exchange_display'] or result['exchange']
            tipo = result['type']
            
            # Formato: SÍMBOLO | Nombre | Mercado
            option_label = f"{symbol} | {name} | {exchange}"
            options.append(option_label)
            options_map[option_label] = symbol
        
        selected_option = st.sidebar.selectbox(
            f"📊 Resultados ({len(found_results)})",
            options,
            key="search_results_select"
        )
        
        if selected_option != "-- Selecciona un resultado --":
            ticker_yf = options_map[selected_option]
            st.sidebar.success(f"✅ Símbolo seleccionado: **`{ticker_yf}`**")
            analyze_from_search = True
    else:
        st.sidebar.warning("No se encontró ningún resultado")

st.sidebar.markdown("---")

# Entrada manual (alternativa)
st.sidebar.subheader("✏️ O introduce manualmente")

col1, col2 = st.sidebar.columns([2, 1])
with col1:
    ticker_input = st.text_input(
        "Ticker",
        value="",
        help="Introduce el símbolo (ej: AAPL, NVO.CO)",
        key="manual_ticker"
    ).upper().strip()

with col2:
    # Selector de mercado (solo si no tiene punto)
    mercado_selected = st.selectbox(
        "Mercado",
        list(MERCADOS.keys()),
        index=4,  # NYSE por defecto
        help="Mercado",
        key="mercado_select",
        label_visibility="collapsed"
    )

# Construir símbolo Yahoo desde entrada manual (si no viene de búsqueda)
if not analyze_from_search and ticker_input:
    if "." in ticker_input:
        ticker_yf = ticker_input
    else:
        suffix = MERCADOS[mercado_selected]["suffix"]
        if suffix:
            ticker_yf = f"{ticker_input}{suffix}"
        else:
            ticker_yf = ticker_input

# Periodo de análisis
periodo_selected = st.sidebar.selectbox(
    "📅 Periodo histórico",
    ["1y", "2y", "3y", "5y", "10y", "max"],
    index=3,  # 5 años por defecto
    format_func=lambda x: {
        "1y": "1 Año", "2y": "2 Años", "3y": "3 Años", 
        "5y": "5 Años", "10y": "10 Años", "max": "Máximo"
    }.get(x, x)
)

# Mostrar símbolo final
if ticker_yf:
    st.sidebar.markdown(f"**🎯 Símbolo a analizar:** `{ticker_yf}`")

# Botón de análisis
analyze_button = st.sidebar.button("🚀 Analizar", type="primary", use_container_width=True)

# =============================================================================
# CONTENIDO PRINCIPAL
# =============================================================================

if ticker_yf and (analyze_button or analyze_from_search):
    
    with st.spinner(f"📡 Analizando {ticker_yf}..."):
        # Obtener datos
        info = get_ticker_info(ticker_yf)
        hist = get_historical_data(ticker_yf, periodo_selected)
        financials = get_financials(ticker_yf)
    
    if not info:
        st.error(f"❌ No se pudo obtener información para el ticker **{ticker_yf}**. Verifica que el símbolo y mercado son correctos.")
        st.stop()
    
    # Header con información básica
    company_name = info.get('longName', info.get('shortName', ticker_yf))
    sector = info.get('sector', 'N/A')
    industry = info.get('industry', 'N/A')
    currency = info.get('currency', 'USD')
    current_price = info.get('currentPrice', info.get('regularMarketPrice', 0))
    previous_close = info.get('previousClose', 0)
    
    if current_price and previous_close:
        price_change = current_price - previous_close
        price_change_pct = (price_change / previous_close) * 100 if previous_close else 0
    else:
        price_change = 0
        price_change_pct = 0
    
    # Header estilizado
    col_header1, col_header2 = st.columns([3, 1])
    
    with col_header1:
        st.markdown(f"""
        ## {company_name}
        **{ticker_yf}** · {sector} · {industry}
        """)
    
    with col_header2:
        price_color = COLORS['positive'] if price_change >= 0 else COLORS['negative']
        price_arrow = "▲" if price_change >= 0 else "▼"
        st.markdown(f"""
        <div style="text-align: right; padding: 10px;">
            <span style="font-size: 28px; font-weight: bold; color: #1e293b;">
                {current_price:.2f} {currency}
            </span>
            <br>
            <span style="font-size: 16px; color: {price_color};">
                {price_arrow} {price_change:+.2f} ({price_change_pct:+.2f}%)
            </span>
        </div>
        """, unsafe_allow_html=True)
    
    # Mostrar fuentes de datos utilizadas
    data_sources = info.get('_data_sources', ['Yahoo Finance'])
    sources_text = " · ".join(data_sources) if data_sources else "Yahoo Finance"
    st.caption(f"📡 Fuentes de datos: {sources_text}")
    
    st.markdown("---")
    
    # ==========================================================================
    # SECCIÓN 1: KPIs DE VALUE INVESTING
    # ==========================================================================
    
    st.subheader("📊 Métricas de Valoración (Value Investing)")
    
    col_v1, col_v2, col_v3, col_v4, col_v5 = st.columns(5)
    
    with col_v1:
        per = info.get('trailingPE')
        forward_pe = info.get('forwardPE')
        delta_pe = None
        # Validar que ambos son números antes de operar
        if isinstance(per, (int, float)) and isinstance(forward_pe, (int, float)) and per != 0:
            delta_pe = f"{((forward_pe - per) / per * 100):+.1f}% (Forward)"
        create_metric_card(
            "PER (Trailing)", per if isinstance(per, (int, float)) else None, 
            help_text="Price to Earnings Ratio. Menor es mejor. <15 es atractivo, >25 puede estar sobrevalorado."
        )
        if isinstance(forward_pe, (int, float)):
            st.caption(f"Forward: {forward_pe:.1f}")
    
    with col_v2:
        peg = info.get('pegRatio')
        create_metric_card(
            "PEG Ratio", peg,
            help_text="PER / Crecimiento. <1 sugiere infravaloración, >2 puede indicar sobrevaloración."
        )
    
    with col_v3:
        pb = info.get('priceToBook')
        create_metric_card(
            "P/B (Precio/Valor Libro)", pb,
            help_text="Price to Book. <1 puede indicar infravaloración. Comparar con sector."
        )
    
    with col_v4:
        ps = info.get('priceToSalesTrailing12Months')
        create_metric_card(
            "P/S (Precio/Ventas)", ps,
            help_text="Price to Sales. Menor es mejor. Útil para empresas sin beneficios."
        )
    
    with col_v5:
        ev_ebitda = info.get('enterpriseToEbitda')
        create_metric_card(
            "EV/EBITDA", ev_ebitda,
            help_text="Enterprise Value / EBITDA. <10 es atractivo, <8 muy atractivo."
        )
    
    # Segunda fila de métricas Value
    st.markdown("")
    col_v6, col_v7, col_v8, col_v9, col_v10 = st.columns(5)
    
    # Función auxiliar para convertir ratio a porcentaje de forma segura
    # Yahoo Finance a veces devuelve 0.15 (15%) y otras veces 15.0 (15%)
    def ratio_to_pct(value):
        """Convierte un ratio a porcentaje. Si el valor ya parece ser porcentaje (>1), no multiplica."""
        if value is None or not isinstance(value, (int, float)):
            return None
        # Si el valor absoluto es mayor que 1, asumimos que ya está en porcentaje
        if abs(value) > 1:
            return value
        # Si es menor que 1, es un ratio que hay que multiplicar por 100
        return value * 100
    
    with col_v6:
        roe = info.get('returnOnEquity')
        roe_display = ratio_to_pct(roe)
        create_metric_card(
            "ROE (%)", roe_display, suffix="%",
            help_text="Return on Equity. >15% es bueno, >20% excelente."
        )
    
    with col_v7:
        roa = info.get('returnOnAssets')
        roa_display = ratio_to_pct(roa)
        create_metric_card(
            "ROA (%)", roa_display, suffix="%",
            help_text="Return on Assets. >5% es aceptable, >10% es muy bueno."
        )
    
    with col_v8:
        profit_margin = info.get('profitMargins')
        margin_display = ratio_to_pct(profit_margin)
        create_metric_card(
            "Margen Neto (%)", margin_display, suffix="%",
            help_text="Net Profit Margin. >10% es bueno, >20% excelente."
        )
    
    with col_v9:
        debt_equity = info.get('debtToEquity')
        create_metric_card(
            "Deuda/Equity", debt_equity,
            help_text="Debt to Equity ratio. <1 es conservador, >2 puede ser riesgoso."
        )
    
    with col_v10:
        current_ratio = info.get('currentRatio')
        create_metric_card(
            "Current Ratio", current_ratio,
            help_text="Activo Corriente / Pasivo Corriente. >1.5 es saludable."
        )
    
    # ==========================================================================
    # SECCIÓN 2: KPIs DE DIVIDENDOS
    # ==========================================================================
    
    st.markdown("---")
    st.subheader("💰 Métricas de Dividendos")
    
    col_d1, col_d2, col_d3, col_d4, col_d5 = st.columns(5)
    
    div_yield = info.get('dividendYield')
    div_rate = info.get('dividendRate')
    payout = info.get('payoutRatio')
    ex_div_date = info.get('exDividendDate')
    
    # Calcular CAGR de dividendos
    dividends = financials.get('dividends', pd.Series())
    div_cagr = calculate_dividend_cagr(dividends)
    
    with col_d1:
        yield_display = ratio_to_pct(div_yield)
        create_metric_card(
            "Dividend Yield (%)", yield_display, suffix="%",
            help_text="Rentabilidad por dividendo anual. >3% es atractivo, >5% puede indicar riesgo."
        )
    
    with col_d2:
        create_metric_card(
            "Dividendo Anual", div_rate, prefix=f"{currency} ",
            help_text="Dividendo total anualizado por acción."
        )
    
    with col_d3:
        payout_display = ratio_to_pct(payout)
        create_metric_card(
            "Payout Ratio (%)", payout_display, suffix="%",
            help_text="% de beneficios que se pagan como dividendo. <60% es sostenible."
        )
    
    with col_d4:
        # CAGR ya viene en porcentaje desde calculate_dividend_cagr
        create_metric_card(
            "CAGR Dividendos (%)", div_cagr, suffix="%",
            help_text="Crecimiento anual compuesto del dividendo."
        )
    
    with col_d5:
        # Número de años pagando dividendos
        if not dividends.empty:
            years_paying = len(dividends.resample('Y').sum())
            st.metric("Años con Dividendos", f"{years_paying}", help="Años con pagos de dividendos en el histórico.")
        else:
            st.metric("Años con Dividendos", "N/A")
    
    # ==========================================================================
    # SECCIÓN 3: GRÁFICOS
    # ==========================================================================
    
    st.markdown("---")
    st.subheader("📈 Análisis Gráfico")
    
    # Tabs para diferentes gráficos
    tab_price, tab_candles, tab_radar, tab_divs, tab_fundamentals = st.tabs([
        "📊 Precio", "🕯️ Velas", "🎯 Radar", "💰 Dividendos", "📈 Financieros"
    ])
    
    with tab_price:
        if not hist.empty:
            # Selector de periodo temporal para el gráfico
            period_options = {
                "1M": 21,      # ~1 mes de trading
                "3M": 63,      # ~3 meses
                "6M": 126,     # ~6 meses
                "YTD": "ytd",  # Año hasta la fecha
                "1A": 252,     # ~1 año
                "3A": 756,     # ~3 años
                "5A": 1260,    # ~5 años
                "Máx": "max"   # Todo el histórico
            }
            
            col_period_selector, col_spacer = st.columns([1, 3])
            with col_period_selector:
                selected_period_label = st.selectbox(
                    "Periodo",
                    list(period_options.keys()),
                    index=4,  # 1A por defecto
                    key="price_period_selector"
                )
            
            period_value = period_options[selected_period_label]
            
            # Filtrar datos según el periodo seleccionado
            if period_value == "ytd":
                # Desde el 1 de enero del año actual
                current_year = pd.Timestamp.now().year
                hist_filtered = hist[hist.index >= f"{current_year}-01-01"]
            elif period_value == "max":
                hist_filtered = hist
            else:
                # Últimos N días de trading
                hist_filtered = hist.tail(period_value)
            
            # Crear gráfico con datos filtrados
            fig_price = create_price_chart(hist_filtered, ticker_yf)
            if fig_price:
                st.plotly_chart(fig_price, use_container_width=True)
                
                # KPIs ajustados al periodo seleccionado
                if len(hist_filtered) > 1:
                    start_price = hist_filtered['Close'].iloc[0]
                    end_price = hist_filtered['Close'].iloc[-1]
                    total_return = ((end_price - start_price) / start_price) * 100
                    max_price = hist_filtered['High'].max()
                    min_price = hist_filtered['Low'].min()
                    
                    # Fecha de inicio del periodo
                    start_date = hist_filtered.index[0].strftime('%d/%m/%Y')
                    end_date = hist_filtered.index[-1].strftime('%d/%m/%Y')
                    
                    col_ret1, col_ret2, col_ret3, col_ret4 = st.columns(4)
                    with col_ret1:
                        st.metric(
                            f"Precio Inicial ({start_date})", 
                            f"{start_price:.2f} {currency}"
                        )
                    with col_ret2:
                        st.metric(
                            f"Precio Actual ({end_date})", 
                            f"{end_price:.2f} {currency}"
                        )
                    with col_ret3:
                        st.metric(
                            f"Rendimiento ({selected_period_label})", 
                            f"{total_return:+.2f}%", 
                            delta=f"{total_return:+.2f}%"
                        )
                    with col_ret4:
                        st.metric(
                            f"Rango ({selected_period_label})", 
                            f"{min_price:.2f} - {max_price:.2f}"
                        )
        else:
            st.warning("No hay datos históricos disponibles.")
    
    with tab_candles:
        if not hist.empty:
            days_options = {"30 días": 30, "60 días": 60, "90 días": 90, "180 días": 180}
            selected_days_label = st.selectbox("Período", list(days_options.keys()), index=2)
            selected_days = days_options[selected_days_label]
            
            fig_candles = create_candlestick_chart(hist, ticker_yf, selected_days)
            if fig_candles:
                st.plotly_chart(fig_candles, use_container_width=True)
        else:
            st.warning("No hay datos históricos disponibles.")
    
    with tab_radar:
        fig_radar = create_value_radar_chart(info, ticker_yf)
        if fig_radar:
            col_radar, col_explanation = st.columns([2, 1])
            
            with col_radar:
                st.plotly_chart(fig_radar, use_container_width=True)
            
            with col_explanation:
                st.markdown("""
                **Interpretación del Radar de Valoración:**
                
                📊 **Métricas Inversas** (mayor puntuación = mejor):
                - **PER**: Menor es mejor (<15 ideal)
                - **P/B**: Menor es mejor (<1.5 ideal)
                - **P/S**: Menor es mejor (<2 ideal)
                
                📈 **Métricas Directas** (mayor = mejor):
                - **ROE %**: >15% bueno
                - **Margin %**: >15% bueno
                - **Div Yield %**: >4% atractivo
                
                🎯 **Puntuación**:
                - **>70**: Excelente
                - **50-70**: Bueno
                - **<50**: Revisar
                """)
    
    with tab_divs:
        if not dividends.empty:
            fig_divs = create_dividend_chart(dividends, hist, ticker_yf)
            if fig_divs:
                st.plotly_chart(fig_divs, use_container_width=True)
            
            # Tabla de últimos dividendos
            st.markdown("**Últimos Pagos de Dividendos:**")
            recent_divs = dividends.tail(12).reset_index()
            recent_divs.columns = ['Fecha', 'Dividendo']
            recent_divs['Fecha'] = pd.to_datetime(recent_divs['Fecha']).dt.strftime('%Y-%m-%d')
            st.dataframe(recent_divs, use_container_width=True, hide_index=True)
        else:
            st.info("Esta empresa no paga dividendos o no hay datos disponibles.")
    
    with tab_fundamentals:
        income_stmt = financials.get('income_stmt', pd.DataFrame())
        if income_stmt is not None and not income_stmt.empty:
            fig_fund = create_fundamentals_evolution_chart(income_stmt, ticker_yf)
            if fig_fund:
                st.plotly_chart(fig_fund, use_container_width=True)
            
            # Mostrar tabla de datos
            with st.expander("📋 Ver datos financieros detallados"):
                st.dataframe(income_stmt, use_container_width=True)
        else:
            st.info("No hay datos financieros históricos disponibles.")
    
    # ==========================================================================
    # SECCIÓN 4: RESUMEN Y VALORACIÓN
    # ==========================================================================
    
    st.markdown("---")
    st.subheader("📋 Resumen Ejecutivo")
    
    col_summary1, col_summary2 = st.columns(2)
    
    with col_summary1:
        st.markdown("**📊 Datos de la Empresa**")
        
        company_data = {
            "Nombre": company_name,
            "Ticker": ticker_yf,
            "Sector": sector,
            "Industria": industry,
            "País": info.get('country', 'N/A'),
            "Moneda": currency,
            "Empleados": info.get('fullTimeEmployees', 'N/A'),
            "Market Cap": f"{info.get('marketCap', 0)/1e9:.2f}B {currency}" if info.get('marketCap') else 'N/A',
            "Enterprise Value": f"{info.get('enterpriseValue', 0)/1e9:.2f}B {currency}" if info.get('enterpriseValue') else 'N/A',
        }
        
        df_company = pd.DataFrame(list(company_data.items()), columns=['Métrica', 'Valor'])
        st.dataframe(df_company, use_container_width=True, hide_index=True)
    
    with col_summary2:
        st.markdown("**📝 Descripción**")
        description = info.get('longBusinessSummary', 'No hay descripción disponible.')
        if len(description) > 500:
            description = description[:500] + "..."
        st.markdown(f"*{description}*")
        
        # Website
        website = info.get('website')
        if website:
            st.markdown(f"🌐 [Visitar sitio web]({website})")
    
    # ==========================================================================
    # SECCIÓN 5: CHECKLIST DE INVERSIÓN
    # ==========================================================================
    
    st.markdown("---")
    st.subheader("✅ Checklist de Inversión")
    
    # Evaluar métricas
    checks = []
    
    # Value checks
    if per and per < 20:
        checks.append(("✅", "PER atractivo", f"PER de {per:.1f} está por debajo de 20"))
    elif per and per < 30:
        checks.append(("⚠️", "PER moderado", f"PER de {per:.1f} está en rango normal"))
    elif per:
        checks.append(("❌", "PER elevado", f"PER de {per:.1f} puede indicar sobrevaloración"))
    
    if pb and pb < 3:
        checks.append(("✅", "P/B razonable", f"P/B de {pb:.2f} indica precio cerca del valor contable"))
    elif pb:
        checks.append(("⚠️", "P/B alto", f"P/B de {pb:.2f} podría indicar prima de mercado"))
    
    roe_val = info.get('returnOnEquity')
    if roe_val and roe_val > 0.15:
        checks.append(("✅", "ROE elevado", f"ROE de {roe_val*100:.1f}% indica buena rentabilidad"))
    elif roe_val:
        checks.append(("⚠️", "ROE bajo", f"ROE de {roe_val*100:.1f}% está por debajo del ideal"))
    
    # Dividend checks
    if div_yield and div_yield > 0.02:
        checks.append(("✅", "Paga dividendos", f"Yield de {div_yield*100:.2f}%"))
    elif div_yield:
        checks.append(("⚠️", "Dividendo bajo", f"Yield de {div_yield*100:.2f}% es reducido"))
    else:
        checks.append(("❌", "Sin dividendos", "La empresa no paga dividendos actualmente"))
    
    if payout and payout < 0.6:
        checks.append(("✅", "Payout sostenible", f"Payout de {payout*100:.1f}% permite crecimiento"))
    elif payout:
        checks.append(("⚠️", "Payout elevado", f"Payout de {payout*100:.1f}% limita reinversión"))
    
    # Debt check
    if debt_equity and debt_equity < 1:
        checks.append(("✅", "Deuda conservadora", f"D/E de {debt_equity:.2f} indica bajo apalancamiento"))
    elif debt_equity:
        checks.append(("⚠️", "Deuda moderada/alta", f"D/E de {debt_equity:.2f} - revisar estructura"))
    
    # Mostrar checklist
    cols_check = st.columns(3)
    for i, (icon, title, detail) in enumerate(checks):
        with cols_check[i % 3]:
            st.markdown(f"""
            <div style="background: #334155; padding: 12px; border-radius: 8px; margin-bottom: 8px;">
                <span style="font-size: 18px;">{icon}</span>
                <strong style="color: #e2e8f0;">{title}</strong>
                <br>
                <span style="color: #94a3b8; font-size: 12px;">{detail}</span>
            </div>
            """, unsafe_allow_html=True)

else:
    # Estado inicial
    st.info("👈 Introduce un **ticker** y selecciona el **mercado** en el panel lateral, luego pulsa **Analizar** para comenzar.")
    
    st.markdown("""
    ### 🚀 ¿Qué puedes hacer con el Radar?
    
    **📊 Análisis de Value Investing:**
    - Métricas clave: PER, PEG, P/B, P/S, EV/EBITDA
    - Rentabilidad: ROE, ROA, Márgenes
    - Solvencia: Deuda/Equity, Current Ratio
    
    **💰 Análisis de Dividendos:**
    - Dividend Yield actual
    - Payout Ratio
    - CAGR de dividendos (crecimiento histórico)
    - Historial de pagos
    
    **📈 Visualizaciones:**
    - Evolución de precio con medias móviles
    - Gráfico de velas japonesas
    - Radar de valoración comparativa
    - Historial de dividendos y yield
    - Evolución de fundamentales (Ingresos, Beneficios)
    
    ---
    
    **Ejemplos de tickers:**
    - 🇺🇸 AAPL, MSFT, NVDA, JNJ, KO (NYSE/NASDAQ)
    - 🇪🇸 VIS, ITX, IBE, TEF, SAN (BME)
    - 🇬🇧 DGE, ULVR, HSBA (LSE)
    - 🇩🇪 SAP, SIE, ALV (Xetra)
    """)
