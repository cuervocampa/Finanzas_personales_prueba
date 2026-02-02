"""
portfolio.py - Módulo para gestión de posiciones de cartera (Valores y Criptos)

Funcionalidades:
- Carga de posiciones desde Excel (Cartera_JCC.xlsx)
- Almacenamiento en BBDD
- Cálculo de valoraciones y rentabilidades por periodo
"""

import pandas as pd
import numpy as np
import hashlib
from datetime import date, datetime
from typing import Optional, List, Tuple, Dict

from .db import get_connection, init_db
from .config import TABLE_POSICIONES
from .utils import get_price_yahoo, get_exchange_rate_yahoo, resolve_yahoo_ticker


# =============================================================================
# CARGA DESDE EXCEL
# =============================================================================

def load_posiciones_from_excel(uploaded_file) -> Optional[pd.DataFrame]:
    """
    Carga posiciones desde el formato Cartera_JCC.xlsx con pestañas Valores y Criptos.
    Ambas pestañas tienen header en fila 3 (header=2 en pandas, 0-indexed).
    
    Devuelve un DataFrame con columnas normalizadas:
    - ticker, tipo, mercado, broker_exchange, nombre, moneda, operacion
    - cantidad, fecha_compra, valor_compra, fecha_venta, valor_venta
    """
    try:
        xl = pd.ExcelFile(uploaded_file)
    except Exception as e:
        print(f"Error al leer el archivo Excel: {e}")
        return None
    
    all_positions = []
    
    # Procesar pestaña "Valores"
    if "Valores" in xl.sheet_names:
        try:
            df_val = pd.read_excel(xl, sheet_name="Valores", header=2)
            
            for idx, row in df_val.iterrows():
                ticker = row.get('Ticker')
                
                if pd.isna(ticker) or str(ticker).strip() == '':
                    continue
                
                mercado = row.get('Mercado')
                broker = row.get('Broker')
                nombre = row.get('Nombre')
                moneda = row.get('Moneda')
                operacion = row.get('Operación')
                
                # Columnas específicas por posición
                cantidad = row.iloc[7] if len(row) > 7 else None
                valor_compra = row.iloc[10] if len(row) > 10 else None
                valor_venta = row.iloc[15] if len(row) > 15 else None
                
                # Buscar fechas
                fecha_compra = None
                fecha_venta = None
                
                for col in df_val.columns:
                    col_lower = str(col).lower()
                    if 'fecha' in col_lower and 'compra' in col_lower and fecha_compra is None:
                        fecha_compra = row.get(col)
                    elif 'fecha' in col_lower and 'venta' in col_lower and fecha_venta is None:
                        fecha_venta = row.get(col)
                
                pos = {
                    'ticker': str(ticker).strip(),
                    'tipo': 'Acción',
                    'mercado': mercado,
                    'broker_exchange': broker,
                    'nombre': nombre,
                    'moneda': moneda,
                    'operacion': operacion,
                    'cantidad': cantidad,
                    'fecha_compra': fecha_compra,
                    'valor_compra': valor_compra,
                    'fecha_venta': fecha_venta,
                    'valor_venta': valor_venta,
                }
                all_positions.append(pos)
                
        except Exception as e:
            print(f"Error al procesar pestaña Valores: {e}")
    
    # Procesar pestaña "Criptos"
    if "Criptos" in xl.sheet_names:
        try:
            df_crip = pd.read_excel(xl, sheet_name="Criptos", header=2)
            
            for idx, row in df_crip.iterrows():
                ticker = row.get('Ticker')
                
                if pd.isna(ticker) or str(ticker).strip() == '':
                    continue
                
                mercado = row.get('Mercado')
                wallet = row.get('WALLET') or row.get('Broker') or row.get(df_crip.columns[2] if len(df_crip.columns) > 2 else None)
                nombre = row.get('Nombre')
                moneda = row.get('Moneda')
                operacion = row.get('Operación')
                
                cantidad = row.iloc[7] if len(row) > 7 else None
                valor_compra = row.iloc[10] if len(row) > 10 else None
                valor_venta = row.iloc[15] if len(row) > 15 else None
                
                fecha_compra = None
                fecha_venta = None
                
                for col in df_crip.columns:
                    col_lower = str(col).lower()
                    if 'fecha' in col_lower and 'compra' in col_lower and fecha_compra is None:
                        fecha_compra = row.get(col)
                    elif 'fecha' in col_lower and 'venta' in col_lower and fecha_venta is None:
                        fecha_venta = row.get(col)
                
                pos = {
                    'ticker': str(ticker).strip(),
                    'tipo': 'Cripto',
                    'mercado': mercado,
                    'broker_exchange': wallet,
                    'nombre': nombre,
                    'moneda': moneda,
                    'operacion': operacion,
                    'cantidad': cantidad,
                    'fecha_compra': fecha_compra,
                    'valor_compra': valor_compra,
                    'fecha_venta': fecha_venta,
                    'valor_venta': valor_venta,
                }
                all_positions.append(pos)
                
        except Exception as e:
            print(f"Error al procesar pestaña Criptos: {e}")
    
    if not all_positions:
        return None
    
    df = pd.DataFrame(all_positions)
    
    # Normalización de fechas
    for col in ["fecha_compra", "fecha_venta"]:
        df[col] = pd.to_datetime(df[col], errors='coerce')
        df[col] = df[col].apply(lambda x: x.strftime('%Y-%m-%d') if pd.notna(x) else None)
    
    # Normalización de números
    numeric_cols = ["cantidad", "valor_compra", "valor_venta", "operacion"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # Generar hash único para cada posición
    df['hash_unico'] = df.apply(_generate_position_hash, axis=1)
    
    return df


def _generate_position_hash(row) -> str:
    """Genera un hash único para identificar una posición."""
    key = f"{row['ticker']}_{row['tipo']}_{row['broker_exchange']}_{row['operacion']}_{row['fecha_compra']}_{row['cantidad']}"
    return hashlib.md5(key.encode()).hexdigest()


# =============================================================================
# OPERACIONES CON BBDD
# =============================================================================

def save_posiciones_to_db(df: pd.DataFrame) -> Tuple[int, int]:
    """
    Guarda las posiciones en la BBDD.
    
    Returns:
        Tuple con (nuevas insertadas, duplicadas omitidas)
    """
    init_db()
    
    nuevas = 0
    duplicadas = 0
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        for _, row in df.iterrows():
            # Verificar si ya existe por hash
            cursor.execute(
                f"SELECT id FROM {TABLE_POSICIONES} WHERE hash_unico = ?",
                (row['hash_unico'],)
            )
            if cursor.fetchone():
                duplicadas += 1
                continue
            
            # Insertar nueva posición
            cursor.execute(f"""
                INSERT INTO {TABLE_POSICIONES} 
                (ticker, tipo, mercado, broker_exchange, nombre, moneda, operacion,
                 cantidad, fecha_compra, valor_compra, fecha_venta, valor_venta, hash_unico)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                row['ticker'],
                row['tipo'],
                row.get('mercado'),
                row.get('broker_exchange'),
                row.get('nombre'),
                row.get('moneda'),
                row.get('operacion'),
                row['cantidad'],
                row['fecha_compra'],
                row['valor_compra'],
                row.get('fecha_venta'),
                row.get('valor_venta'),
                row['hash_unico']
            ))
            nuevas += 1
    
    return nuevas, duplicadas


def get_posiciones_from_db(
    tipo: Optional[str] = None,
    broker: Optional[str] = None,
    solo_abiertas: bool = False
) -> pd.DataFrame:
    """
    Obtiene posiciones desde la BBDD con filtros opcionales.
    
    Args:
        tipo: Filtrar por tipo ("Acción" o "Cripto")
        broker: Filtrar por broker/exchange
        solo_abiertas: Si True, solo devuelve posiciones sin fecha de venta
    """
    init_db()
    
    query = f"SELECT * FROM {TABLE_POSICIONES} WHERE 1=1"
    params = []
    
    if tipo:
        query += " AND tipo = ?"
        params.append(tipo)
    
    if broker:
        query += " AND broker_exchange = ?"
        params.append(broker)
    
    if solo_abiertas:
        query += " AND fecha_venta IS NULL"
    
    with get_connection() as conn:
        df = pd.read_sql_query(query, conn, params=params)
    
    # Convertir fechas
    for col in ["fecha_compra", "fecha_venta"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
    
    return df


def delete_all_posiciones() -> int:
    """Elimina todas las posiciones de la BBDD. Devuelve el número de filas eliminadas."""
    init_db()
    
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM {TABLE_POSICIONES}")
        return cursor.rowcount


def update_posicion_venta(
    posicion_id: int,
    fecha_venta: str,
    valor_venta: float
) -> bool:
    """Actualiza la fecha y valor de venta de una posición."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"""
            UPDATE {TABLE_POSICIONES}
            SET fecha_venta = ?, valor_venta = ?
            WHERE id = ?
        """, (fecha_venta, valor_venta, posicion_id))
        return cursor.rowcount > 0


# =============================================================================
# CÁLCULO DE VALORACIONES
# =============================================================================

def calculate_position_value_at_date(
    row: pd.Series,
    target_date: date
) -> float:
    """
    Calcula el valor de una posición a una fecha específica (en EUR).
    
    - Si target_date < fecha_compra: valor = 0
    - Si fecha_venta exists and target_date >= fecha_venta: valor = 0
    - En otro caso: valor = cantidad * precio_actual * fx
    """
    f_compra = row['fecha_compra']
    f_venta = row['fecha_venta']
    cantidad = row['cantidad']
    
    if pd.isna(cantidad) or cantidad == 0:
        return 0.0
    
    # Convertir fechas a date si son datetime
    if isinstance(f_compra, (datetime, pd.Timestamp)):
        f_compra = f_compra.date()
    elif isinstance(f_compra, str):
        f_compra = datetime.strptime(f_compra, '%Y-%m-%d').date()
    
    if pd.notna(f_venta):
        if isinstance(f_venta, (datetime, pd.Timestamp)):
            f_venta = f_venta.date()
        elif isinstance(f_venta, str):
            f_venta = datetime.strptime(f_venta, '%Y-%m-%d').date()
    
    # Si target_date es anterior a la compra
    if f_compra and target_date < f_compra:
        return 0.0
    
    # Si ya se vendió antes o en target_date
    if pd.notna(f_venta) and f_venta <= target_date:
        return 0.0
    
    # Obtener precio actual
    ticker = row['ticker']
    mercado = row.get('mercado')
    moneda = row.get('moneda') or 'EUR'
    tipo = 'cripto' if row['tipo'] == 'Cripto' else 'valor'
    
    ts_date = pd.Timestamp(target_date)
    
    try:
        price = get_price_yahoo(ticker, mercado, moneda, ts_date, tipo)
        fx = get_exchange_rate_yahoo(moneda, ts_date) if moneda and moneda != 'EUR' else 1.0
        
        if pd.notna(price) and pd.notna(fx):
            return cantidad * price * fx
        else:
            # Fallback: usar valor de compra prorrateado
            return row.get('valor_compra', 0.0) or 0.0
    except Exception:
        return row.get('valor_compra', 0.0) or 0.0


def calculate_period_pnl(
    row: pd.Series,
    period_start: date,
    period_end: date
) -> float:
    """
    Calcula la rentabilidad de una posición durante un periodo específico.
    
    Rentabilidad = Valor al final - Valor al inicio
    
    Casos:
    1. Comprada ANTES del periodo, abierta al final: 
       Rentabilidad = Valor(fin) - Valor(inicio)
    
    2. Comprada DURANTE el periodo, abierta al final:
       Rentabilidad = Valor(fin) - Valor de adquisición
    
    3. Comprada ANTES, vendida DURANTE:
       Rentabilidad = Valor de venta - Valor(inicio)
    
    4. Comprada DURANTE, vendida DURANTE:
       Rentabilidad = Valor de venta - Valor de adquisición
    
    5. Comprada DESPUÉS del periodo: Rentabilidad = 0
    
    6. Vendida ANTES del periodo: Rentabilidad = 0
    """
    f_compra = row['fecha_compra']
    f_venta = row['fecha_venta']
    cantidad = row['cantidad']
    valor_adquisicion = row['valor_compra']
    valor_venta_real = row.get('valor_venta')
    
    if pd.isna(cantidad) or cantidad == 0:
        return 0.0
    
    # Convertir fechas
    if isinstance(f_compra, (datetime, pd.Timestamp)):
        f_compra = f_compra.date()
    elif isinstance(f_compra, str):
        f_compra = datetime.strptime(f_compra, '%Y-%m-%d').date()
    
    if pd.notna(f_venta):
        if isinstance(f_venta, (datetime, pd.Timestamp)):
            f_venta = f_venta.date()
        elif isinstance(f_venta, str):
            f_venta = datetime.strptime(f_venta, '%Y-%m-%d').date()
    else:
        f_venta = None
    
    # Caso 5: Comprada después del periodo
    if f_compra > period_end:
        return 0.0
    
    # Caso 6: Vendida antes del inicio del periodo
    if f_venta and f_venta < period_start:
        return 0.0
    
    # --- Determinar VALOR INICIAL del periodo ---
    if f_compra >= period_start:
        # Comprada durante el periodo: valor inicial = valor de adquisición
        valor_inicio = float(valor_adquisicion) if pd.notna(valor_adquisicion) else 0.0
    else:
        # Comprada antes del periodo: valor inicial = valoración al inicio del periodo
        valor_inicio = calculate_position_value_at_date(row, period_start)
    
    # --- Determinar VALOR FINAL del periodo ---
    if f_venta and f_venta <= period_end:
        # Vendida durante el periodo: valor final = valor de venta real
        valor_final = float(valor_venta_real) if pd.notna(valor_venta_real) else 0.0
    else:
        # Posición abierta al final: valor final = valoración a fin de periodo
        valor_final = calculate_position_value_at_date(row, period_end)
    
    return valor_final - valor_inicio


def calculate_portfolio_pnl_by_period(
    df_posiciones: pd.DataFrame,
    periods: List[Tuple[date, date]],
    group_by: Optional[str] = None
) -> pd.DataFrame:
    """
    Calcula el PyG para un conjunto de posiciones por periodo.
    
    Args:
        df_posiciones: DataFrame con las posiciones
        periods: Lista de tuplas (inicio_periodo, fin_periodo)
        group_by: Columna para agrupar (ej: 'broker_exchange', 'tipo')
    
    Returns:
        DataFrame con el PyG por periodo (y por grupo si se especifica)
    """
    resultados = []
    
    if group_by:
        groups = df_posiciones[group_by].unique()
    else:
        groups = [None]
    
    for grupo in groups:
        if grupo:
            df_grupo = df_posiciones[df_posiciones[group_by] == grupo]
        else:
            df_grupo = df_posiciones
        
        fila = {'grupo': grupo or 'Total'}
        
        for period_start, period_end in periods:
            # Calcular PyG para cada posición en este periodo
            pyg_periodo = 0.0
            for _, row in df_grupo.iterrows():
                pyg_periodo += calculate_period_pnl(row, period_start, period_end)
            
            # Nombre columna: YYYY-MM-DD o YYYY dependiendo del formato
            col_name = period_end.strftime('%Y-%m-%d')
            fila[col_name] = pyg_periodo
        
        resultados.append(fila)
    
    return pd.DataFrame(resultados)


def get_portfolio_summary(df_posiciones: pd.DataFrame, valuation_date: date) -> Dict:
    """
    Obtiene un resumen de la cartera a una fecha dada.
    
    Returns:
        Dict con: total_posiciones, posiciones_abiertas, posiciones_cerradas,
                  valor_actual, coste_adquisicion, pnl_total, pnl_pct
    """
    total = len(df_posiciones)
    abiertas = df_posiciones[df_posiciones['fecha_venta'].isna()]
    cerradas = df_posiciones[df_posiciones['fecha_venta'].notna()]
    
    # Valoración actual de posiciones abiertas
    valor_actual = 0.0
    for _, row in abiertas.iterrows():
        valor_actual += calculate_position_value_at_date(row, valuation_date)
    
    # Coste de adquisición de posiciones abiertas
    coste_adq = abiertas['valor_compra'].sum()
    
    # Valor de ventas realizadas
    valor_ventas = cerradas['valor_venta'].sum() if not cerradas.empty else 0.0
    coste_cerradas = cerradas['valor_compra'].sum() if not cerradas.empty else 0.0
    
    # PnL total = (valor actual + ventas) - (coste abiertas + coste cerradas)
    pnl_total = (valor_actual + valor_ventas) - (coste_adq + coste_cerradas)
    coste_total = coste_adq + coste_cerradas
    pnl_pct = (pnl_total / coste_total * 100) if coste_total > 0 else 0.0
    
    return {
        'total_posiciones': total,
        'posiciones_abiertas': len(abiertas),
        'posiciones_cerradas': len(cerradas),
        'valor_actual': valor_actual,
        'coste_adquisicion': coste_adq,
        'valor_ventas': valor_ventas,
        'pnl_total': pnl_total,
        'pnl_pct': pnl_pct
    }
