import requests
import pandas as pd
import yfinance as yf
from datetime import timedelta
import streamlit as st

# ---------------------------------------------------------
# Fetch de precios con Yahoo Finance
# ---------------------------------------------------------

@st.cache_data(show_spinner=False)
def search_yahoo_symbol(query: str) -> str:
    """
    Busca en la API de Yahoo Finance el símbolo más probable para una query dada.
    Ej: "DGE LON" -> "DGE.L"
    """
    results = search_yahoo_symbols(query, max_results=1, only_equity=False)
    if results:
        return results[0]["symbol"]
    return None


@st.cache_data(show_spinner=False)
def search_yahoo_symbols(query: str, max_results: int = 50, only_equity: bool = True) -> list:
    """
    Busca en la API de Yahoo Finance múltiples símbolos para una query dada.
    Devuelve una lista de diccionarios con: symbol, name, exchange, type
    
    Args:
        query: Texto a buscar
        max_results: Número máximo de resultados a devolver
        only_equity: Si es True, solo devuelve acciones (EQUITY), excluyendo ETFs, fondos, índices, etc.
    """
    url = "https://query2.finance.yahoo.com/v1/finance/search"
    # Pedimos más resultados de los necesarios para poder filtrar después
    params = {
        "q": query,
        "quotesCount": max_results * 2 if only_equity else max_results,  # Pedir el doble para tener margen al filtrar
        "newsCount": 0,
        "enableFuzzyQuery": True,
        "quotesQueryId": "tss_match_phrase_query"
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    
    try:
        r = requests.get(url, params=params, headers=headers, timeout=10)
        data = r.json()
        results = []
        if "quotes" in data:
            for quote in data["quotes"]:
                quote_type = quote.get("quoteType", "")
                
                # Filtrar valores si se especifica (excluir tipos que NO son valores)
                # Usamos exclusión en lugar de inclusión para capturar acciones que Yahoo no categoriza bien
                excluded_types = ["ETF", "INDEX", "FUTURE", "CURRENCY", "CRYPTOCURRENCY", "OPTION"]
                if only_equity and quote_type in excluded_types:
                    continue
                
                result = {
                    "symbol": quote.get("symbol", ""),
                    "name": quote.get("shortname") or quote.get("longname") or "",
                    "exchange": quote.get("exchange", ""),
                    "exchange_display": quote.get("exchDisp", quote.get("exchange", "")),
                    "type": quote_type,
                }
                results.append(result)
                
                # Limitar al máximo solicitado
                if len(results) >= max_results:
                    break
                    
        return results
    except Exception:
        pass
    
    return []


@st.cache_data(show_spinner=False)
def get_daily_close_yahoo(ticker_yf: str, fecha: pd.Timestamp) -> float:
    """
    Obtiene el precio de cierre (Close) de Yahoo Finance en la fecha indicada
    o, si no hay cotización ese día, el último día hábil anterior dentro de
    una ventana de +/- 7 días.
    """
    # Ventanita alrededor de la fecha
    start = (fecha - timedelta(days=7)).strftime("%Y-%m-%d")
    end = (fecha + timedelta(days=1)).strftime("%Y-%m-%d")

    try:
        data = yf.download(ticker_yf, start=start, end=end, progress=False)
    except Exception:
        return float("nan")

    if data.empty:
        return float("nan")

    # Nos quedamos con las filas con índice <= fecha
    data = data[data.index <= fecha]
    if data.empty:
        # Si no hay datos antes, usamos el primer valor disponible
        close = data["Close"].iloc[0]
    else:
        close = data["Close"].iloc[-1]

    # Handle Series (if multiple columns returned) or scalar
    if isinstance(close, pd.Series):
        # If multiple tickers were somehow downloaded or structure is complex, take the first
        return float(close.iloc[0])
    
    return float(close)


def resolve_yahoo_ticker(ticker: str, mercado: str, tipo: str, moneda: str = None) -> str:
    """
    Resuelve el símbolo de Yahoo Finance basado en el ticker, mercado y tipo.
    """
    if pd.isna(ticker):
        return None

    ticker = str(ticker).strip()
    
    # Clean inputs
    if pd.isna(mercado) or str(mercado).strip() == "":
        mercado_str = ""
    else:
        mercado_str = str(mercado).strip().upper()
        
    moneda_str = str(moneda).strip().upper() if pd.notna(moneda) else ""
    
    if tipo == "valor":
        # Mapping of suffixes to market keywords
        # The order matters if keywords overlap, but here they are distinct enough.
        market_suffixes = {
            ".MC": ["BME", "MADRID", "MC", "CONTINUO", "ESPAÑA", "SPAIN", "IBEX", "SIBE"],
            ".L": ["LOND", "LSE", "UK", "LONDRES", "LON"],
            ".PA": ["PAR", "PARIS", "FRANCIA", "EPA"],
            ".AS": ["AMS", "AMSTERDAM", "HOLANDA"],
            ".DE": ["XETRA", "GER", "DE", "ALEMANIA", "FRANKFURT", "FRA", "ETR"],
            ".MI": ["MIL", "MILAN", "ITALIA", "BIT"],
            ".TO": ["TSE", "TORONTO", "CAN", "CANADA"],
            "": ["NASDAQ", "NYSE", "US", "USA"] # Explicitly no suffix
        }
        
        # Check explicit market match
        if mercado_str:
            for suffix, keywords in market_suffixes.items():
                if any(k in mercado_str for k in keywords):
                    if suffix == "":
                        return ticker
                    return f"{ticker}{suffix}"
        
        # Fallback heuristics if market is not found or empty
        
        # Heurística por moneda si el mercado no es explícito
        if moneda_str == "EUR":
            # Si es EUR y no hemos encontrado mercado, podría ser MC, PA, AS, DE...
            # Pero sin mercado es arriesgado.
            # Sin embargo, para VIS (Viscofan), si es EUR, es muy probable que sea .MC
            # Mantenemos la heurística de búsqueda si no hay match directo.
            pass
        
        # Búsqueda dinámica como último recurso
        query = f"{ticker} {mercado_str}" if mercado_str else ticker
        found_symbol = search_yahoo_symbol(query)
        return found_symbol if found_symbol else ticker
                
    else:  # tipo == "cripto"
        pass
    return ticker

def get_price_yahoo(ticker: str,
                    mercado: str,
                    moneda: str,
                    fecha: pd.Timestamp,
                    tipo: str) -> float:
    """
    Devuelve precio unitario en la moneda de cotización de Yahoo Finance.
    NO convierte a EUR.
    """
    if pd.isna(ticker):
        return float("nan")

    moneda_str = str(moneda).upper() if moneda is not None else ""

    if tipo == "cripto":
        # Lógica específica para criptos que depende de la moneda
        ticker_clean = str(ticker).strip().upper()
        if moneda_str == "EUR":
            ticker_yf = f"{ticker_clean}-EUR"
        elif moneda_str == "USD":
            ticker_yf = f"{ticker_clean}-USD"
        else:
            ticker_yf = f"{ticker_clean}-{moneda_str}"
    else:
        # Usar la función de resolución para valores, pasando moneda
        ticker_yf = resolve_yahoo_ticker(ticker, mercado, tipo, moneda_str)

    return get_daily_close_yahoo(ticker_yf, fecha)


def get_exchange_rate_yahoo(moneda: str, fecha: pd.Timestamp) -> float:
    """
    Devuelve el tipo de cambio de la moneda a EUR en la fecha dada.
    Si moneda es EUR, devuelve 1.0.
    """
    moneda_str = str(moneda).strip().upper() if moneda is not None else "EUR"
    
    # Caso especial: GBX (peniques) -> GBP / 100
    is_gbx = False
    if moneda_str == "GBX":
        moneda_str = "GBP"
        is_gbx = True

    if moneda_str == "EUR":
        return 1.0
    
    # Intentamos buscar el par EUR{Moneda}=X
    ticker_yf = f"EUR{moneda_str}=X"
    rate = get_daily_close_yahoo(ticker_yf, fecha)
    
    final_rate = float("nan")

    if not pd.isna(rate) and rate != 0:
        final_rate = 1.0 / rate
    else:
        # Fallback: intentar {Moneda}EUR=X
        ticker_yf_inv = f"{moneda_str}EUR=X"
        rate_inv = get_daily_close_yahoo(ticker_yf_inv, fecha)
        if not pd.isna(rate_inv):
            final_rate = rate_inv
    
    # Si era GBX, el rate obtenido es para GBP -> EUR.
    # 1 GBX = 0.01 GBP.
    # Valor en EUR = (Valor en GBX) * (0.01) * (Rate GBP->EUR)
    # Por tanto, el factor de conversión para GBX es final_rate / 100
    if is_gbx and not pd.isna(final_rate):
        return final_rate / 100.0
        
    return final_rate
