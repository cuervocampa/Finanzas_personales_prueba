import pandas as pd
import numpy as np
from scipy import optimize
from datetime import date, datetime
import streamlit as st
from src.utils import get_price_yahoo, get_exchange_rate_yahoo

# -----------------------------------------------------------------------------
# 1. Transformación de Datos (Cashflow Stream)
# -----------------------------------------------------------------------------

def prepare_cashflows(df_operaciones, current_prices_func=None, end_date=None):
    """
    Transforma el DataFrame de operaciones en un flujo de caja cronológico.
    
    Args:
        df_operaciones (pd.DataFrame): DataFrame con columnas:
            Ticker, Num_Acciones, Fecha_Compra, Total_Compra, Fecha_Venta, Total_Venta
        current_prices_func (callable): Función que acepta (ticker) y devuelve precio actual.
                                        Si None, se asume que se pasa un diccionario o se usa lógica interna.
        end_date (date): Fecha de corte para la valoración (normalmente hoy).
    
    Returns:
        pd.DataFrame: DataFrame con columnas ['Date', 'Ticker', 'Cashflow', 'Quantity_Change']
                      ordenado cronológicamente.
        list: Lista de tuplas (fecha, cashflow) para XIRR, incluyendo el Mark-to-Market final.
    """
    if end_date is None:
        end_date = date.today()
        
    # 1. Compras (Salidas de caja, negativas)
    df_buys = df_operaciones[['Ticker', 'Fecha_Compra', 'Total_Compra', 'Num_Acciones']].copy()
    df_buys.rename(columns={
        'Fecha_Compra': 'Date', 
        'Total_Compra': 'Amount', 
        'Num_Acciones': 'Quantity_Change'
    }, inplace=True)
    df_buys['Cashflow'] = -df_buys['Amount'] # Salida de dinero
    df_buys['Type'] = 'Buy'
    
    # 2. Ventas (Entradas de caja, positivas)
    df_sells = df_operaciones[['Ticker', 'Fecha_Venta', 'Total_Venta', 'Num_Acciones']].copy()
    df_sells = df_sells.dropna(subset=['Fecha_Venta']) # Solo cerradas
    df_sells.rename(columns={
        'Fecha_Venta': 'Date', 
        'Total_Venta': 'Amount', 
        'Num_Acciones': 'Quantity_Change'
    }, inplace=True)
    df_sells['Cashflow'] = df_sells['Amount'] # Entrada de dinero
    df_sells['Quantity_Change'] = -df_sells['Quantity_Change'] # Reducción de inventario
    df_sells['Type'] = 'Sell'
    
    # Combinar
    df_cf = pd.concat([df_buys, df_sells], ignore_index=True)
    df_cf['Date'] = pd.to_datetime(df_cf['Date']).dt.date
    df_cf = df_cf.sort_values(by='Date')
    
    return df_cf

def get_portfolio_valuation(holdings, pricing_date, price_provider_func=None):
    """
    Calcula el valor total de un diccionario de holdings {ticker: cantidad} en una fecha dada.
    """
    total_value = 0.0
    
    for ticker, qty in holdings.items():
        if qty == 0: continue
        
        # Obtener precio
        # Asumimos que price_provider_func tiene firma (ticker, fecha) -> precio_eur
        # Si no se pasa función, habría que usar get_price_yahoo directamente
        # pero necesitamos saber mercado/moneda/tipo. 
        # Para simplificar, asumiremos que el ticker es suficiente o que el provider lo maneja.
        
        # NOTA: En la implementación real, necesitamos mercado/moneda para llamar a get_price_yahoo.
        # Aquí asumiremos que 'ticker' es suficiente o que tenemos un lookup map.
        # Si usamos la lógica existente, deberíamos pasar row completa, pero aquí solo tenemos ticker.
        # Solución: El caller debe proveer una función que encapsule la lógica de precios.
        
        if price_provider_func:
            price = price_provider_func(ticker, pricing_date)
        else:
            price = 0.0 # Fallback
            
        if pd.notna(price):
            total_value += qty * price
            
    return total_value

# -----------------------------------------------------------------------------
# 2. Métricas: XIRR (MWG)
# -----------------------------------------------------------------------------

def xirr(cashflows, guess=0.1):
    """
    Calcula la Tasa Interna de Retorno (XIRR) usando el método de Newton-Raphson.
    
    Args:
        cashflows: Lista de tuplas (fecha, monto).
        guess: Estimación inicial.
        
    Returns:
        float: XIRR anualizada (ej. 0.15 para 15%).
    """
    if not cashflows:
        return 0.0
        
    dates = [cf[0] for cf in cashflows]
    amounts = [cf[1] for cf in cashflows]
    
    if len(amounts) < 2:
        return 0.0
        
    # Verificar que haya al menos un positivo y un negativo
    if min(amounts) >= 0 or max(amounts) <= 0:
        return 0.0
        
    min_date = min(dates)
    
    # Función de Valor Presente Neto
    def xnpv(rate):
        if rate <= -1.0: return float('inf')
        return sum([a / ((1 + rate) ** ((d - min_date).days / 365.0)) for d, a in zip(dates, amounts)])
        
    def xnpv_prime(rate):
        if rate <= -1.0: return float('inf')
        return sum([-a * ((d - min_date).days / 365.0) / ((1 + rate) ** (((d - min_date).days / 365.0) + 1)) for d, a in zip(dates, amounts)])
        
    try:
        return optimize.newton(xnpv, guess, fprime=xnpv_prime, tol=1e-5, maxiter=100)
    except RuntimeError:
        return 0.0
    except Exception:
        return 0.0

# -----------------------------------------------------------------------------
# 3. Métricas: TWR (Time-Weighted Return)
# -----------------------------------------------------------------------------

def calculate_twr(df_cf, price_provider_func, start_date=None, end_date=None):
    """
    Calcula el Time-Weighted Return (TWR) encadenando sub-periodos.
    
    Lógica:
    1. Identificar fechas de flujos de caja.
    2. Para cada fecha de flujo (t):
       a. Valorar portfolio justo ANTES del flujo (usando holdings previos y precios a fecha t).
       b. Calcular retorno del sub-periodo: (Valor_Pre_CF - Valor_Post_CF_Anterior) / Valor_Post_CF_Anterior
          (Ojo: La fórmula estándar es V_end / V_start - 1. Aquí V_end es Valor_Pre_CF).
       c. Actualizar holdings con el flujo de t.
       d. Nuevo V_start = Valor_Pre_CF + Cashflow (o simplemente valorar holdings nuevos a fecha t).
    """
    if df_cf.empty:
        return 0.0
        
    if end_date is None:
        end_date = date.today()
        
    # Filtrar por fechas si es necesario
    if start_date:
        df_cf = df_cf[df_cf['Date'] >= start_date]
        # NOTA: Si filtramos start_date, necesitamos el "Initial Value" en start_date
        # Esto se maneja externamente pasando un flujo inicial ficticio o valorando el portfolio en start_date.
        
    # Obtener fechas únicas ordenadas
    dates = sorted(df_cf['Date'].unique())
    
    # Si la última fecha no es end_date, añadirla para cerrar el periodo
    if dates[-1] < end_date:
        dates.append(end_date)
        
    holdings = {} # Ticker -> Cantidad
    prev_valuation = 0.0
    cumulative_twr = 1.0
    
    # Si hay un valor inicial (para YTD), deberíamos inicializar holdings y prev_valuation
    # Pero aquí asumimos que df_cf contiene todo el historial o un flujo inicial de "compra" del portfolio existente.
    
    for i, d in enumerate(dates):
        # 1. Valorar portfolio actual a fecha d (ANTES de los flujos de hoy)
        current_valuation = get_portfolio_valuation(holdings, d, price_provider_func)
        
        # 2. Calcular retorno del sub-periodo
        if prev_valuation > 0:
            period_return = (current_valuation / prev_valuation) - 1
            cumulative_twr *= (1 + period_return)
        
        # 3. Procesar flujos de este día
        day_flows = df_cf[df_cf['Date'] == d]
        net_cashflow = 0.0
        
        for _, row in day_flows.iterrows():
            ticker = row['Ticker']
            qty_change = row['Quantity_Change']
            cashflow = row['Cashflow'] # Positivo = Venta, Negativo = Compra
            
            holdings[ticker] = holdings.get(ticker, 0) + qty_change
            net_cashflow += cashflow
            
        # 4. Nuevo valor base para el siguiente periodo
        # Es el valor post-flujos.
        # Opción A: current_valuation + net_cashflow (asumiendo cashflow entra/sale a valor de mercado)
        # Opción B: Re-valorar holdings actualizados a fecha d (más preciso si precios varían intra-día, pero aquí usamos cierre)
        
        # Usaremos Opción B para consistencia
        prev_valuation = get_portfolio_valuation(holdings, d, price_provider_func)
        
    return cumulative_twr - 1

# -----------------------------------------------------------------------------
# 4. Métricas: CAGR
# -----------------------------------------------------------------------------

def calculate_cagr(total_return, start_date, end_date):
    """
    Calcula el Compound Annual Growth Rate basado en el retorno total.
    """
    if start_date is None or end_date is None:
        return 0.0
        
    days = (end_date - start_date).days
    if days <= 0:
        return 0.0
        
    years = days / 365.0
    
    try:
        cagr = ((1 + total_return) ** (1 / years)) - 1
        return cagr
    except:
        return 0.0

# -----------------------------------------------------------------------------
# 5. Wrapper Principal
# -----------------------------------------------------------------------------

def calculate_portfolio_metrics(df_operaciones, price_provider_func, period="Since Inception"):
    """
    Calcula todas las métricas para el conjunto de operaciones dado.
    
    Args:
        df_operaciones: DataFrame con operaciones.
        price_provider_func: Función (ticker, date) -> precio EUR.
        period: "Since Inception" o "YTD".
        
    Returns:
        dict: { 'MWR': float, 'TWR': float, 'CAGR': float, 'PnL': float }
    """
    if df_operaciones.empty:
        return {'MWR': 0.0, 'TWR': 0.0, 'CAGR': 0.0, 'PnL': 0.0}
        
    end_date = date.today()
    
    # Preparar Cashflows base (históricos)
    df_cf = prepare_cashflows(df_operaciones, price_provider_func, end_date)
    
    # Lógica para YTD
    if period == "YTD":
        start_date = date(end_date.year, 1, 1)
        prev_year_end = date(end_date.year - 1, 12, 31)
        
        # Para YTD, necesitamos "cortar" la historia.
        # 1. Calcular holdings a 31-Dic del año anterior.
        # 2. Valorarlos (Mark-to-Market).
        # 3. Tratar ese valor como una "Compra Inicial" (Flujo negativo) el 31-Dic o 1-Ene.
        
        # Reconstruir holdings históricos hasta prev_year_end
        df_history = df_cf[df_cf['Date'] <= prev_year_end]
        holdings_start = {}
        for _, row in df_history.iterrows():
            t = row['Ticker']
            q = row['Quantity_Change']
            holdings_start[t] = holdings_start.get(t, 0) + q
            
        start_value = get_portfolio_valuation(holdings_start, prev_year_end, price_provider_func)
        
        # Crear flujo inicial YTD
        initial_cf = {
            'Date': prev_year_end, # O start_date, pero prev_year_end es mejor para XIRR
            'Ticker': 'PORTFOLIO_START',
            'Cashflow': -start_value, # Inversión inicial teórica
            'Quantity_Change': 0, # No cambia holdings reales, es un valor sintético
            'Type': 'Initial_YTD'
        }
        
        # Filtrar flujos de este año
        df_cf_ytd = df_cf[df_cf['Date'] >= start_date].copy()
        
        # Combinar para XIRR
        # Convertir a lista de tuplas
        xirr_flows = [(initial_cf['Date'], initial_cf['Cashflow'])]
        for _, row in df_cf_ytd.iterrows():
            xirr_flows.append((row['Date'], row['Cashflow']))
            
        # Añadir valor final actual (Mark-to-Market de hoy)
        # Calcular holdings actuales
        holdings_now = holdings_start.copy() # Empezamos con los del inicio de año
        for _, row in df_cf_ytd.iterrows():
            t = row['Ticker']
            q = row['Quantity_Change']
            holdings_now[t] = holdings_now.get(t, 0) + q
            
        end_value = get_portfolio_valuation(holdings_now, end_date, price_provider_func)
        xirr_flows.append((end_date, end_value)) # Flujo positivo final
        
        # Calcular Métricas
        mwr_val = xirr(xirr_flows)
        
        # TWR YTD - Fórmula simplificada
        # TWR = (Valor Final + Ventas del periodo) / (Valor Inicio + Compras del periodo) - 1
        # Compras del periodo = |cashflows negativos del YTD|
        # Ventas del periodo = cashflows positivos del YTD
        
        compras_ytd = abs(df_cf_ytd[df_cf_ytd['Cashflow'] < 0]['Cashflow'].sum()) if not df_cf_ytd.empty else 0.0
        ventas_ytd = df_cf_ytd[df_cf_ytd['Cashflow'] > 0]['Cashflow'].sum() if not df_cf_ytd.empty else 0.0
        
        # Capital base YTD = Valor a inicio de año + nuevas compras
        capital_base_ytd = start_value + compras_ytd
        
        if capital_base_ytd > 0:
            # TWR = (Valor Final + Ventas) / Capital Base - 1
            twr_val = (end_value + ventas_ytd) / capital_base_ytd - 1
        else:
            twr_val = 0.0
        
        cagr_val = calculate_cagr(twr_val, prev_year_end, end_date)
        
        # PnL YTD = Valor Final - Valor Inicio + Ventas - Compras
        pnl = end_value - start_value + df_cf_ytd['Cashflow'].sum() if not df_cf_ytd.empty else end_value - start_value

    else: # Since Inception
        # XIRR
        xirr_flows = [(row['Date'], row['Cashflow']) for _, row in df_cf.iterrows()]
        
        # Valor final
        # Calcular holdings actuales
        holdings_now = {}
        for _, row in df_cf.iterrows():
            t = row['Ticker']
            q = row['Quantity_Change']
            holdings_now[t] = holdings_now.get(t, 0) + q
            
        end_value = get_portfolio_valuation(holdings_now, end_date, price_provider_func)
        xirr_flows.append((end_date, end_value))
        
        mwr_val = xirr(xirr_flows)
        
        # TWR - Fórmula simplificada para portfolios
        # TWR = (Valor Final + Ingresos por Ventas) / (Total Compras) - 1
        # Esto es correcto porque:
        # - Total Compras = suma de todos los |cashflows negativos|
        # - Ingresos por Ventas = suma de cashflows positivos
        # - Valor Final = mark-to-market de holdings abiertos
        
        total_compras = abs(df_cf[df_cf['Cashflow'] < 0]['Cashflow'].sum())
        total_ventas = df_cf[df_cf['Cashflow'] > 0]['Cashflow'].sum()
        
        if total_compras > 0:
            # TWR = (Valor Final del portfolio + Ventas realizadas) / Capital Invertido - 1
            twr_val = (end_value + total_ventas) / total_compras - 1
        else:
            twr_val = 0.0
        
        # CAGR
        start_date = df_cf['Date'].min() if not df_cf.empty else date.today()
        cagr_val = calculate_cagr(twr_val, start_date, end_date)
        
        # PnL Total
        # PnL = Valor Final + Ventas - Compras = end_value + sum(Cashflows)
        pnl = end_value + df_cf['Cashflow'].sum()

    return {
        'MWR': mwr_val,
        'TWR': twr_val,
        'CAGR': cagr_val,
        'PnL': pnl
    }
