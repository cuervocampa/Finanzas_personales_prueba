"""
API REST - Finanzas Personales

FastAPI backend que replica toda la lógica de la aplicación Streamlit.

Ejecutar con:
    uvicorn main:app --reload --port 8000

Documentación automática disponible en:
    - Swagger UI: http://localhost:8000/docs
    - ReDoc: http://localhost:8000/redoc
"""

import sys
from pathlib import Path

# Agregar el directorio padre al path para importar los módulos de src
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import hashlib
import unicodedata
from datetime import date, datetime
from typing import Optional, List, Dict, Any, Union
from io import BytesIO

import pandas as pd
import numpy as np
from scipy import optimize

from fastapi import FastAPI, HTTPException, Query, UploadFile, File, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Importar módulos existentes del proyecto
from src.config import DB_PATH, TABLE_MOVIMIENTOS, TABLE_POSICIONES, DATA_DIR
from src.db import get_connection, init_db


# =============================================================================
# APLICACIÓN FASTAPI
# =============================================================================

app = FastAPI(
    title="Finanzas Personales API",
    description="""
API REST para gestión de finanzas personales.

## Funcionalidades

* **Movimientos**: CRUD de movimientos bancarios
* **Posiciones**: Gestión de cartera de inversión (acciones, criptos)
* **Importación**: Importar extractos bancarios y carteras desde Excel
* **Yahoo Finance**: Búsqueda de tickers, precios y tipos de cambio
* **Métricas**: Cálculo de XIRR, TWR, CAGR y otras métricas financieras
* **Categorización**: Sugerencias automáticas de categorías
* **Resumen**: Dashboard con KPIs y agregaciones
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Habilitar CORS para cualquier origen
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# MODELOS PYDANTIC (SCHEMAS)
# =============================================================================

class MovimientoBase(BaseModel):
    fecha: str = Field(..., description="Fecha en formato YYYY-MM-DD")
    cuenta: str = Field(..., description="Nombre de la cuenta")
    entidad: str = Field(..., description="Entidad bancaria")
    descripcion: str = Field(..., description="Descripción del movimiento")
    importe: float = Field(..., description="Importe (negativo = gasto)")
    saldo: Optional[float] = Field(None, description="Saldo posterior")
    ticker: Optional[str] = Field(None, description="Ticker del valor asociado")
    movimiento: Optional[str] = Field(None, description="Tipo: cargo, abono, compra, etc.")
    categoria: Optional[str] = Field(None, description="Categoría del gasto/ingreso")
    tipo_operacion: Optional[str] = Field(None, description="Tipo de operación")


class MovimientoCreate(MovimientoBase):
    pass


class MovimientoUpdate(BaseModel):
    fecha: Optional[str] = None
    cuenta: Optional[str] = None
    entidad: Optional[str] = None
    descripcion: Optional[str] = None
    importe: Optional[float] = None
    saldo: Optional[float] = None
    ticker: Optional[str] = None
    movimiento: Optional[str] = None
    categoria: Optional[str] = None
    tipo_operacion: Optional[str] = None


class MovimientoResponse(MovimientoBase):
    id: int
    anio: Optional[int] = None
    mes: Optional[int] = None
    dia_semana: Optional[int] = None
    hash_unico: Optional[str] = None

    class Config:
        from_attributes = True


class PosicionBase(BaseModel):
    ticker: str = Field(..., description="Símbolo del activo")
    tipo: str = Field(..., description="Tipo: Acción, ETF, Cripto, Fondo")
    mercado: Optional[str] = Field(None, description="Mercado de cotización")
    broker_exchange: Optional[str] = Field(None, description="Broker o exchange")
    nombre: Optional[str] = Field(None, description="Nombre completo del activo")
    moneda: Optional[str] = Field(None, description="Moneda de cotización")
    operacion: Optional[int] = Field(None, description="Número de operación")
    cantidad: float = Field(..., description="Cantidad de títulos/coins")
    fecha_compra: str = Field(..., description="Fecha de compra YYYY-MM-DD")
    valor_compra: float = Field(..., description="Precio unitario de compra")
    fecha_venta: Optional[str] = Field(None, description="Fecha de venta YYYY-MM-DD")
    valor_venta: Optional[float] = Field(None, description="Precio unitario de venta")


class PosicionCreate(PosicionBase):
    pass


class PosicionUpdate(BaseModel):
    ticker: Optional[str] = None
    tipo: Optional[str] = None
    mercado: Optional[str] = None
    broker_exchange: Optional[str] = None
    nombre: Optional[str] = None
    moneda: Optional[str] = None
    operacion: Optional[int] = None
    cantidad: Optional[float] = None
    fecha_compra: Optional[str] = None
    valor_compra: Optional[float] = None
    fecha_venta: Optional[str] = None
    valor_venta: Optional[float] = None


class PosicionResponse(PosicionBase):
    id: int
    hash_unico: Optional[str] = None

    class Config:
        from_attributes = True


class CashflowItem(BaseModel):
    fecha: str = Field(..., description="Fecha del flujo YYYY-MM-DD")
    monto: float = Field(..., description="Monto del flujo (negativo = salida)")


class MetricsRequest(BaseModel):
    cashflows: List[CashflowItem] = Field(..., description="Lista de flujos de caja")
    valor_final: Optional[float] = Field(None, description="Valor final del portfolio")
    fecha_final: Optional[str] = Field(None, description="Fecha de valoración final")


class YahooSearchResult(BaseModel):
    symbol: str
    name: str
    exchange: str
    exchange_display: str
    type: str


class ResumenMensual(BaseModel):
    anio: int
    mes: int
    ingresos: float
    gastos: float
    ahorro: float
    saldo_final: Optional[float] = None


class ResumenCategoria(BaseModel):
    categoria: str
    total: float
    num_movimientos: int


class PortfolioSummary(BaseModel):
    total_posiciones: int
    posiciones_abiertas: int
    posiciones_cerradas: int
    valor_actual: float
    coste_adquisicion: float
    valor_ventas: float
    pnl_total: float
    pnl_pct: float


class ImportResult(BaseModel):
    nuevos: int
    duplicados: int
    errores: Optional[List[str]] = None


# =============================================================================
# FUNCIONES AUXILIARES
# =============================================================================

def _normalizar_texto(texto: str) -> str:
    """Normaliza texto para hash: sin tildes, mayúsculas, sin espacios dobles."""
    if texto is None:
        return ""
    s = str(texto).strip()
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.upper()
    return " ".join(s.split())


def _calcular_hash_unico(
    fecha: str,
    cuenta: str,
    entidad: str,
    importe: float,
    saldo: float,
    descripcion: str,
) -> str:
    """Calcula hash SHA-256 único para un movimiento."""
    base = (
        f"{fecha}|{cuenta}|{entidad}|"
        f"{importe:.2f}|{saldo:.2f}|{_normalizar_texto(descripcion)}"
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _generate_position_hash(ticker, tipo, broker, operacion, fecha_compra, cantidad) -> str:
    """Genera hash MD5 único para una posición."""
    key = f"{ticker}_{tipo}_{broker}_{operacion}_{fecha_compra}_{cantidad}"
    return hashlib.md5(key.encode()).hexdigest()


def _row_to_dict(row) -> dict:
    """Convierte una fila SQLite Row a diccionario."""
    return dict(row) if row else None


def _parse_euro(value) -> Optional[float]:
    """Convierte formato europeo '1.234,56' a float."""
    if isinstance(value, (int, float)) and not pd.isna(value):
        return float(value)
    if pd.isna(value):
        return None
    s = str(value).strip()
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


# =============================================================================
# YAHOO FINANCE - Funciones sin cache de Streamlit
# =============================================================================

import requests
import yfinance as yf
from datetime import timedelta


def search_yahoo_symbols(query: str, max_results: int = 50, only_equity: bool = True) -> list:
    """Busca símbolos en Yahoo Finance."""
    url = "https://query2.finance.yahoo.com/v1/finance/search"
    params = {
        "q": query,
        "quotesCount": max_results * 2 if only_equity else max_results,
        "newsCount": 0,
        "enableFuzzyQuery": True,
        "quotesQueryId": "tss_match_phrase_query"
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    try:
        r = requests.get(url, params=params, headers=headers, timeout=10)
        data = r.json()
        results = []
        if "quotes" in data:
            for quote in data["quotes"]:
                quote_type = quote.get("quoteType", "")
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
                if len(results) >= max_results:
                    break
        return results
    except Exception:
        return []


def search_yahoo_symbol(query: str) -> Optional[str]:
    """Busca un símbolo único en Yahoo Finance."""
    results = search_yahoo_symbols(query, max_results=1, only_equity=False)
    if results:
        return results[0]["symbol"]
    return None


def get_daily_close_yahoo(ticker_yf: str, fecha: date) -> float:
    """Obtiene precio de cierre de Yahoo Finance en una fecha."""
    fecha_ts = pd.Timestamp(fecha)
    start = (fecha_ts - timedelta(days=7)).strftime("%Y-%m-%d")
    end = (fecha_ts + timedelta(days=1)).strftime("%Y-%m-%d")

    try:
        data = yf.download(ticker_yf, start=start, end=end, progress=False)
    except Exception:
        return float("nan")

    if data.empty:
        return float("nan")

    data = data[data.index <= fecha_ts]
    if data.empty:
        close = data["Close"].iloc[0]
    else:
        close = data["Close"].iloc[-1]

    if isinstance(close, pd.Series):
        return float(close.iloc[0])
    return float(close)


def resolve_yahoo_ticker(ticker: str, mercado: str, tipo: str, moneda: str = None) -> str:
    """Resuelve el símbolo de Yahoo Finance."""
    if pd.isna(ticker):
        return None

    ticker = str(ticker).strip()
    mercado_str = str(mercado).strip().upper() if pd.notna(mercado) and str(mercado).strip() else ""
    moneda_str = str(moneda).strip().upper() if pd.notna(moneda) else ""

    if tipo == "valor":
        market_suffixes = {
            ".MC": ["BME", "MADRID", "MC", "CONTINUO", "ESPAÑA", "SPAIN", "IBEX", "SIBE"],
            ".L": ["LOND", "LSE", "UK", "LONDRES", "LON"],
            ".PA": ["PAR", "PARIS", "FRANCIA", "EPA"],
            ".AS": ["AMS", "AMSTERDAM", "HOLANDA"],
            ".DE": ["XETRA", "GER", "DE", "ALEMANIA", "FRANKFURT", "FRA", "ETR"],
            ".MI": ["MIL", "MILAN", "ITALIA", "BIT"],
            ".TO": ["TSE", "TORONTO", "CAN", "CANADA"],
            "": ["NASDAQ", "NYSE", "US", "USA"]
        }

        if mercado_str:
            for suffix, keywords in market_suffixes.items():
                if any(k in mercado_str for k in keywords):
                    if suffix == "":
                        return ticker
                    return f"{ticker}{suffix}"

        query = f"{ticker} {mercado_str}" if mercado_str else ticker
        found_symbol = search_yahoo_symbol(query)
        return found_symbol if found_symbol else ticker

    return ticker


def get_price_yahoo(ticker: str, mercado: str, moneda: str, fecha: date, tipo: str) -> float:
    """Obtiene precio en la moneda de cotización."""
    if pd.isna(ticker):
        return float("nan")

    moneda_str = str(moneda).upper() if moneda else ""

    if tipo == "cripto":
        ticker_clean = str(ticker).strip().upper()
        if moneda_str == "EUR":
            ticker_yf = f"{ticker_clean}-EUR"
        elif moneda_str == "USD":
            ticker_yf = f"{ticker_clean}-USD"
        else:
            ticker_yf = f"{ticker_clean}-{moneda_str}"
    else:
        ticker_yf = resolve_yahoo_ticker(ticker, mercado, tipo, moneda_str)

    return get_daily_close_yahoo(ticker_yf, fecha)


def get_exchange_rate_yahoo(moneda: str, fecha: date) -> float:
    """Obtiene tipo de cambio a EUR."""
    moneda_str = str(moneda).strip().upper() if moneda else "EUR"

    is_gbx = False
    if moneda_str == "GBX":
        moneda_str = "GBP"
        is_gbx = True

    if moneda_str == "EUR":
        return 1.0

    ticker_yf = f"EUR{moneda_str}=X"
    rate = get_daily_close_yahoo(ticker_yf, fecha)

    final_rate = float("nan")

    if not pd.isna(rate) and rate != 0:
        final_rate = 1.0 / rate
    else:
        ticker_yf_inv = f"{moneda_str}EUR=X"
        rate_inv = get_daily_close_yahoo(ticker_yf_inv, fecha)
        if not pd.isna(rate_inv):
            final_rate = rate_inv

    if is_gbx and not pd.isna(final_rate):
        return final_rate / 100.0

    return final_rate


# =============================================================================
# MÉTRICAS FINANCIERAS
# =============================================================================

def xirr(cashflows: List[tuple], guess: float = 0.1) -> float:
    """Calcula XIRR usando Newton-Raphson."""
    if not cashflows:
        return 0.0

    dates = [cf[0] for cf in cashflows]
    amounts = [cf[1] for cf in cashflows]

    if len(amounts) < 2:
        return 0.0

    if min(amounts) >= 0 or max(amounts) <= 0:
        return 0.0

    min_date = min(dates)

    def xnpv(rate):
        if rate <= -1.0:
            return float('inf')
        return sum([a / ((1 + rate) ** ((d - min_date).days / 365.0)) for d, a in zip(dates, amounts)])

    def xnpv_prime(rate):
        if rate <= -1.0:
            return float('inf')
        return sum([-a * ((d - min_date).days / 365.0) / ((1 + rate) ** (((d - min_date).days / 365.0) + 1)) for d, a in zip(dates, amounts)])

    try:
        return optimize.newton(xnpv, guess, fprime=xnpv_prime, tol=1e-5, maxiter=100)
    except Exception:
        return 0.0


def calculate_cagr(total_return: float, start_date: date, end_date: date) -> float:
    """Calcula CAGR."""
    if start_date is None or end_date is None:
        return 0.0

    days = (end_date - start_date).days
    if days <= 0:
        return 0.0

    years = days / 365.0

    try:
        cagr = ((1 + total_return) ** (1 / years)) - 1
        return cagr
    except Exception:
        return 0.0


# =============================================================================
# CATEGORIZACIÓN
# =============================================================================

def _sugerencia_por_reglas(descripcion: str, tipo_operacion: str = None) -> Optional[str]:
    """Sugerencia de categoría por reglas de palabras clave."""
    base = (descripcion or "") + " " + (tipo_operacion or "")
    t = base.lower()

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

    return None


# =============================================================================
# EVENTOS DE INICIO
# =============================================================================

@app.on_event("startup")
async def startup_event():
    """Inicializa la base de datos al arrancar."""
    DATA_DIR.mkdir(exist_ok=True)
    init_db()


# =============================================================================
# ENDPOINTS - HEALTH CHECK
# =============================================================================

@app.get("/", tags=["Health"])
async def root():
    """Endpoint raíz con información de la API."""
    return {
        "name": "Finanzas Personales API",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc"
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Verifica el estado de la API y la base de datos."""
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1")
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "database": str(e)}


# =============================================================================
# ENDPOINTS - MOVIMIENTOS
# =============================================================================

@app.get("/movimientos", response_model=List[MovimientoResponse], tags=["Movimientos"])
async def listar_movimientos(
    entidad: Optional[str] = Query(None, description="Filtrar por entidad"),
    cuenta: Optional[str] = Query(None, description="Filtrar por cuenta"),
    categoria: Optional[str] = Query(None, description="Filtrar por categoría"),
    anio: Optional[int] = Query(None, description="Filtrar por año"),
    mes: Optional[int] = Query(None, description="Filtrar por mes"),
    fecha_desde: Optional[str] = Query(None, description="Fecha desde (YYYY-MM-DD)"),
    fecha_hasta: Optional[str] = Query(None, description="Fecha hasta (YYYY-MM-DD)"),
    limit: int = Query(1000, ge=1, le=10000, description="Límite de resultados"),
    offset: int = Query(0, ge=0, description="Offset para paginación"),
):
    """Lista todos los movimientos con filtros opcionales."""
    query = f"SELECT * FROM {TABLE_MOVIMIENTOS} WHERE 1=1"
    params = []

    if entidad:
        query += " AND entidad = ?"
        params.append(entidad)
    if cuenta:
        query += " AND cuenta = ?"
        params.append(cuenta)
    if categoria:
        query += " AND categoria = ?"
        params.append(categoria)
    if anio:
        query += " AND anio = ?"
        params.append(anio)
    if mes:
        query += " AND mes = ?"
        params.append(mes)
    if fecha_desde:
        query += " AND fecha >= ?"
        params.append(fecha_desde)
    if fecha_hasta:
        query += " AND fecha <= ?"
        params.append(fecha_hasta)

    query += " ORDER BY fecha DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        rows = cursor.fetchall()

    return [dict(row) for row in rows]


@app.get("/movimientos/count", tags=["Movimientos"])
async def contar_movimientos(
    entidad: Optional[str] = Query(None),
    cuenta: Optional[str] = Query(None),
    categoria: Optional[str] = Query(None),
    anio: Optional[int] = Query(None),
    mes: Optional[int] = Query(None),
):
    """Cuenta el total de movimientos con filtros opcionales."""
    query = f"SELECT COUNT(*) as total FROM {TABLE_MOVIMIENTOS} WHERE 1=1"
    params = []

    if entidad:
        query += " AND entidad = ?"
        params.append(entidad)
    if cuenta:
        query += " AND cuenta = ?"
        params.append(cuenta)
    if categoria:
        query += " AND categoria = ?"
        params.append(categoria)
    if anio:
        query += " AND anio = ?"
        params.append(anio)
    if mes:
        query += " AND mes = ?"
        params.append(mes)

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        row = cursor.fetchone()

    return {"total": row["total"]}


@app.get("/movimientos/{movimiento_id}", response_model=MovimientoResponse, tags=["Movimientos"])
async def obtener_movimiento(movimiento_id: int):
    """Obtiene un movimiento por su ID."""
    with get_connection() as conn:
        cursor = conn.execute(
            f"SELECT * FROM {TABLE_MOVIMIENTOS} WHERE id = ?",
            (movimiento_id,)
        )
        row = cursor.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Movimiento no encontrado")

    return dict(row)


@app.post("/movimientos", response_model=MovimientoResponse, tags=["Movimientos"])
async def crear_movimiento(movimiento: MovimientoCreate):
    """Crea un nuevo movimiento."""
    # Calcular campos derivados
    fecha_dt = datetime.strptime(movimiento.fecha, "%Y-%m-%d")
    anio = fecha_dt.year
    mes = fecha_dt.month
    dia_semana = fecha_dt.weekday()

    # Calcular hash único
    hash_unico = _calcular_hash_unico(
        fecha=movimiento.fecha,
        cuenta=movimiento.cuenta,
        entidad=movimiento.entidad,
        importe=movimiento.importe,
        saldo=movimiento.saldo or 0.0,
        descripcion=movimiento.descripcion,
    )

    with get_connection() as conn:
        cursor = conn.execute(
            f"""
            INSERT INTO {TABLE_MOVIMIENTOS}
            (fecha, cuenta, entidad, descripcion, importe, saldo, ticker, movimiento,
             categoria, anio, mes, dia_semana, tipo_operacion, hash_unico)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                movimiento.fecha,
                movimiento.cuenta,
                movimiento.entidad,
                movimiento.descripcion,
                movimiento.importe,
                movimiento.saldo,
                movimiento.ticker,
                movimiento.movimiento,
                movimiento.categoria,
                anio,
                mes,
                dia_semana,
                movimiento.tipo_operacion,
                hash_unico,
            )
        )
        new_id = cursor.lastrowid

        # Recuperar el registro creado
        cursor = conn.execute(
            f"SELECT * FROM {TABLE_MOVIMIENTOS} WHERE id = ?",
            (new_id,)
        )
        row = cursor.fetchone()

    return dict(row)


@app.put("/movimientos/{movimiento_id}", response_model=MovimientoResponse, tags=["Movimientos"])
async def actualizar_movimiento(movimiento_id: int, movimiento: MovimientoUpdate):
    """Actualiza un movimiento existente."""
    # Verificar que existe
    with get_connection() as conn:
        cursor = conn.execute(
            f"SELECT * FROM {TABLE_MOVIMIENTOS} WHERE id = ?",
            (movimiento_id,)
        )
        existing = cursor.fetchone()

    if not existing:
        raise HTTPException(status_code=404, detail="Movimiento no encontrado")

    # Construir query de actualización solo con campos proporcionados
    update_fields = []
    params = []

    update_data = movimiento.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        if value is not None:
            update_fields.append(f"{field} = ?")
            params.append(value)

    # Si se actualiza la fecha, recalcular campos derivados
    if movimiento.fecha:
        fecha_dt = datetime.strptime(movimiento.fecha, "%Y-%m-%d")
        update_fields.extend(["anio = ?", "mes = ?", "dia_semana = ?"])
        params.extend([fecha_dt.year, fecha_dt.month, fecha_dt.weekday()])

    if not update_fields:
        raise HTTPException(status_code=400, detail="No hay campos para actualizar")

    params.append(movimiento_id)

    with get_connection() as conn:
        conn.execute(
            f"UPDATE {TABLE_MOVIMIENTOS} SET {', '.join(update_fields)} WHERE id = ?",
            params
        )

        cursor = conn.execute(
            f"SELECT * FROM {TABLE_MOVIMIENTOS} WHERE id = ?",
            (movimiento_id,)
        )
        row = cursor.fetchone()

    return dict(row)


@app.delete("/movimientos/{movimiento_id}", tags=["Movimientos"])
async def eliminar_movimiento(movimiento_id: int):
    """Elimina un movimiento."""
    with get_connection() as conn:
        cursor = conn.execute(
            f"DELETE FROM {TABLE_MOVIMIENTOS} WHERE id = ?",
            (movimiento_id,)
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Movimiento no encontrado")

    return {"message": "Movimiento eliminado", "id": movimiento_id}


@app.delete("/movimientos", tags=["Movimientos"])
async def eliminar_todos_movimientos():
    """Elimina todos los movimientos. Usar con precaución."""
    with get_connection() as conn:
        cursor = conn.execute(f"DELETE FROM {TABLE_MOVIMIENTOS}")
        deleted = cursor.rowcount

    return {"message": f"Se eliminaron {deleted} movimientos", "deleted": deleted}


# =============================================================================
# ENDPOINTS - RESUMEN Y AGREGACIONES
# =============================================================================

@app.get("/movimientos/resumen/mensual", response_model=List[ResumenMensual], tags=["Resumen"])
async def resumen_mensual(
    anio: Optional[int] = Query(None, description="Filtrar por año"),
):
    """Obtiene el resumen mensualizado de ingresos, gastos y ahorro."""
    query = f"""
        SELECT
            anio,
            mes,
            SUM(CASE WHEN importe > 0 THEN importe ELSE 0 END) as ingresos,
            SUM(CASE WHEN importe < 0 THEN ABS(importe) ELSE 0 END) as gastos,
            SUM(importe) as ahorro
        FROM {TABLE_MOVIMIENTOS}
        WHERE 1=1
    """
    params = []

    if anio:
        query += " AND anio = ?"
        params.append(anio)

    query += " GROUP BY anio, mes ORDER BY anio DESC, mes DESC"

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        rows = cursor.fetchall()

    return [dict(row) for row in rows]


@app.get("/movimientos/resumen/categorias", response_model=List[ResumenCategoria], tags=["Resumen"])
async def resumen_por_categorias(
    anio: Optional[int] = Query(None),
    mes: Optional[int] = Query(None),
    solo_gastos: bool = Query(True, description="Solo mostrar gastos (importes negativos)"),
):
    """Obtiene el resumen de gastos/ingresos por categoría."""
    query = f"""
        SELECT
            COALESCE(categoria, 'Sin categoría') as categoria,
            SUM(ABS(importe)) as total,
            COUNT(*) as num_movimientos
        FROM {TABLE_MOVIMIENTOS}
        WHERE 1=1
    """
    params = []

    if solo_gastos:
        query += " AND importe < 0"

    if anio:
        query += " AND anio = ?"
        params.append(anio)
    if mes:
        query += " AND mes = ?"
        params.append(mes)

    query += " GROUP BY categoria ORDER BY total DESC"

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        rows = cursor.fetchall()

    return [dict(row) for row in rows]


@app.get("/movimientos/resumen/entidades", tags=["Resumen"])
async def resumen_por_entidades():
    """Obtiene el saldo y movimientos por entidad/cuenta."""
    query = f"""
        SELECT
            entidad,
            cuenta,
            COUNT(*) as num_movimientos,
            SUM(importe) as total_neto,
            MAX(fecha) as ultima_fecha,
            (SELECT saldo FROM {TABLE_MOVIMIENTOS} m2
             WHERE m2.entidad = m1.entidad AND m2.cuenta = m1.cuenta
             AND m2.saldo IS NOT NULL
             ORDER BY m2.fecha DESC, m2.id DESC LIMIT 1) as ultimo_saldo
        FROM {TABLE_MOVIMIENTOS} m1
        GROUP BY entidad, cuenta
        ORDER BY entidad, cuenta
    """

    with get_connection() as conn:
        cursor = conn.execute(query)
        rows = cursor.fetchall()

    return [dict(row) for row in rows]


@app.get("/movimientos/categorias/lista", tags=["Resumen"])
async def listar_categorias():
    """Lista todas las categorías únicas."""
    query = f"""
        SELECT DISTINCT categoria
        FROM {TABLE_MOVIMIENTOS}
        WHERE categoria IS NOT NULL AND categoria != ''
        ORDER BY categoria
    """

    with get_connection() as conn:
        cursor = conn.execute(query)
        rows = cursor.fetchall()

    return [row["categoria"] for row in rows]


@app.get("/movimientos/entidades/lista", tags=["Resumen"])
async def listar_entidades():
    """Lista todas las entidades únicas."""
    query = f"""
        SELECT DISTINCT entidad
        FROM {TABLE_MOVIMIENTOS}
        WHERE entidad IS NOT NULL
        ORDER BY entidad
    """

    with get_connection() as conn:
        cursor = conn.execute(query)
        rows = cursor.fetchall()

    return [row["entidad"] for row in rows]


@app.get("/movimientos/cuentas/lista", tags=["Resumen"])
async def listar_cuentas():
    """Lista todas las cuentas únicas."""
    query = f"""
        SELECT DISTINCT cuenta
        FROM {TABLE_MOVIMIENTOS}
        WHERE cuenta IS NOT NULL
        ORDER BY cuenta
    """

    with get_connection() as conn:
        cursor = conn.execute(query)
        rows = cursor.fetchall()

    return [row["cuenta"] for row in rows]


# =============================================================================
# ENDPOINTS - POSICIONES (CARTERA)
# =============================================================================

@app.get("/posiciones", response_model=List[PosicionResponse], tags=["Posiciones"])
async def listar_posiciones(
    tipo: Optional[str] = Query(None, description="Filtrar por tipo (Acción, Cripto, ETF)"),
    broker: Optional[str] = Query(None, description="Filtrar por broker/exchange"),
    solo_abiertas: bool = Query(False, description="Solo posiciones sin vender"),
    limit: int = Query(1000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Lista todas las posiciones de la cartera."""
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

    query += " ORDER BY fecha_compra DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        rows = cursor.fetchall()

    return [dict(row) for row in rows]


@app.get("/posiciones/count", tags=["Posiciones"])
async def contar_posiciones(
    tipo: Optional[str] = Query(None),
    solo_abiertas: bool = Query(False),
):
    """Cuenta el total de posiciones."""
    query = f"SELECT COUNT(*) as total FROM {TABLE_POSICIONES} WHERE 1=1"
    params = []

    if tipo:
        query += " AND tipo = ?"
        params.append(tipo)
    if solo_abiertas:
        query += " AND fecha_venta IS NULL"

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        row = cursor.fetchone()

    return {"total": row["total"]}


@app.get("/posiciones/resumen", response_model=PortfolioSummary, tags=["Posiciones"])
async def resumen_cartera(
    fecha_valoracion: Optional[str] = Query(None, description="Fecha de valoración (YYYY-MM-DD)"),
):
    """Obtiene un resumen de la cartera con valoración actual."""
    target_date = datetime.strptime(fecha_valoracion, "%Y-%m-%d").date() if fecha_valoracion else date.today()

    with get_connection() as conn:
        cursor = conn.execute(f"SELECT * FROM {TABLE_POSICIONES}")
        rows = cursor.fetchall()

    if not rows:
        return PortfolioSummary(
            total_posiciones=0,
            posiciones_abiertas=0,
            posiciones_cerradas=0,
            valor_actual=0.0,
            coste_adquisicion=0.0,
            valor_ventas=0.0,
            pnl_total=0.0,
            pnl_pct=0.0,
        )

    df = pd.DataFrame([dict(row) for row in rows])

    total = len(df)
    abiertas = df[df['fecha_venta'].isna()]
    cerradas = df[df['fecha_venta'].notna()]

    # Valoración actual de posiciones abiertas
    valor_actual = 0.0
    for _, row in abiertas.iterrows():
        try:
            tipo = 'cripto' if row['tipo'] == 'Cripto' else 'valor'
            price = get_price_yahoo(
                row['ticker'],
                row.get('mercado'),
                row.get('moneda') or 'EUR',
                target_date,
                tipo
            )
            fx = get_exchange_rate_yahoo(row.get('moneda') or 'EUR', target_date)
            if pd.notna(price) and pd.notna(fx):
                valor_actual += row['cantidad'] * price * fx
            else:
                valor_actual += row.get('valor_compra', 0) or 0
        except Exception:
            valor_actual += row.get('valor_compra', 0) or 0

    coste_adq = float(abiertas['valor_compra'].sum()) if not abiertas.empty else 0.0
    valor_ventas = float(cerradas['valor_venta'].sum()) if not cerradas.empty else 0.0
    coste_cerradas = float(cerradas['valor_compra'].sum()) if not cerradas.empty else 0.0

    pnl_total = (valor_actual + valor_ventas) - (coste_adq + coste_cerradas)
    coste_total = coste_adq + coste_cerradas
    pnl_pct = (pnl_total / coste_total * 100) if coste_total > 0 else 0.0

    return PortfolioSummary(
        total_posiciones=total,
        posiciones_abiertas=len(abiertas),
        posiciones_cerradas=len(cerradas),
        valor_actual=round(valor_actual, 2),
        coste_adquisicion=round(coste_adq, 2),
        valor_ventas=round(valor_ventas, 2),
        pnl_total=round(pnl_total, 2),
        pnl_pct=round(pnl_pct, 2),
    )


@app.get("/posiciones/{posicion_id}", response_model=PosicionResponse, tags=["Posiciones"])
async def obtener_posicion(posicion_id: int):
    """Obtiene una posición por su ID."""
    with get_connection() as conn:
        cursor = conn.execute(
            f"SELECT * FROM {TABLE_POSICIONES} WHERE id = ?",
            (posicion_id,)
        )
        row = cursor.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Posición no encontrada")

    return dict(row)


@app.post("/posiciones", response_model=PosicionResponse, tags=["Posiciones"])
async def crear_posicion(posicion: PosicionCreate):
    """Crea una nueva posición."""
    hash_unico = _generate_position_hash(
        posicion.ticker,
        posicion.tipo,
        posicion.broker_exchange,
        posicion.operacion,
        posicion.fecha_compra,
        posicion.cantidad,
    )

    with get_connection() as conn:
        # Verificar si ya existe
        cursor = conn.execute(
            f"SELECT id FROM {TABLE_POSICIONES} WHERE hash_unico = ?",
            (hash_unico,)
        )
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="La posición ya existe")

        cursor = conn.execute(
            f"""
            INSERT INTO {TABLE_POSICIONES}
            (ticker, tipo, mercado, broker_exchange, nombre, moneda, operacion,
             cantidad, fecha_compra, valor_compra, fecha_venta, valor_venta, hash_unico)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                posicion.ticker,
                posicion.tipo,
                posicion.mercado,
                posicion.broker_exchange,
                posicion.nombre,
                posicion.moneda,
                posicion.operacion,
                posicion.cantidad,
                posicion.fecha_compra,
                posicion.valor_compra,
                posicion.fecha_venta,
                posicion.valor_venta,
                hash_unico,
            )
        )
        new_id = cursor.lastrowid

        cursor = conn.execute(
            f"SELECT * FROM {TABLE_POSICIONES} WHERE id = ?",
            (new_id,)
        )
        row = cursor.fetchone()

    return dict(row)


@app.put("/posiciones/{posicion_id}", response_model=PosicionResponse, tags=["Posiciones"])
async def actualizar_posicion(posicion_id: int, posicion: PosicionUpdate):
    """Actualiza una posición existente."""
    with get_connection() as conn:
        cursor = conn.execute(
            f"SELECT * FROM {TABLE_POSICIONES} WHERE id = ?",
            (posicion_id,)
        )
        existing = cursor.fetchone()

    if not existing:
        raise HTTPException(status_code=404, detail="Posición no encontrada")

    update_fields = []
    params = []

    update_data = posicion.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        if value is not None:
            update_fields.append(f"{field} = ?")
            params.append(value)

    if not update_fields:
        raise HTTPException(status_code=400, detail="No hay campos para actualizar")

    params.append(posicion_id)

    with get_connection() as conn:
        conn.execute(
            f"UPDATE {TABLE_POSICIONES} SET {', '.join(update_fields)} WHERE id = ?",
            params
        )

        cursor = conn.execute(
            f"SELECT * FROM {TABLE_POSICIONES} WHERE id = ?",
            (posicion_id,)
        )
        row = cursor.fetchone()

    return dict(row)


@app.delete("/posiciones/{posicion_id}", tags=["Posiciones"])
async def eliminar_posicion(posicion_id: int):
    """Elimina una posición."""
    with get_connection() as conn:
        cursor = conn.execute(
            f"DELETE FROM {TABLE_POSICIONES} WHERE id = ?",
            (posicion_id,)
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Posición no encontrada")

    return {"message": "Posición eliminada", "id": posicion_id}


@app.delete("/posiciones", tags=["Posiciones"])
async def eliminar_todas_posiciones():
    """Elimina todas las posiciones. Usar con precaución."""
    with get_connection() as conn:
        cursor = conn.execute(f"DELETE FROM {TABLE_POSICIONES}")
        deleted = cursor.rowcount

    return {"message": f"Se eliminaron {deleted} posiciones", "deleted": deleted}


# =============================================================================
# ENDPOINTS - YAHOO FINANCE
# =============================================================================

@app.get("/yahoo/search", response_model=List[YahooSearchResult], tags=["Yahoo Finance"])
async def buscar_simbolos_yahoo(
    query: str = Query(..., description="Término de búsqueda"),
    max_results: int = Query(10, ge=1, le=50),
    only_equity: bool = Query(True, description="Solo acciones (excluir ETFs, índices, etc.)"),
):
    """Busca símbolos en Yahoo Finance."""
    results = search_yahoo_symbols(query, max_results, only_equity)
    return results


@app.get("/yahoo/price", tags=["Yahoo Finance"])
async def obtener_precio_yahoo(
    ticker: str = Query(..., description="Símbolo del activo"),
    mercado: Optional[str] = Query(None, description="Mercado de cotización"),
    moneda: Optional[str] = Query("EUR", description="Moneda de cotización"),
    fecha: Optional[str] = Query(None, description="Fecha (YYYY-MM-DD), por defecto hoy"),
    tipo: str = Query("valor", description="Tipo: valor o cripto"),
):
    """Obtiene el precio de cierre de un activo."""
    target_date = datetime.strptime(fecha, "%Y-%m-%d").date() if fecha else date.today()

    price = get_price_yahoo(ticker, mercado, moneda, target_date, tipo)

    if pd.isna(price):
        raise HTTPException(status_code=404, detail="No se encontró precio para el activo")

    return {
        "ticker": ticker,
        "fecha": target_date.isoformat(),
        "precio": round(price, 4),
        "moneda": moneda or "EUR",
    }


@app.get("/yahoo/exchange-rate", tags=["Yahoo Finance"])
async def obtener_tipo_cambio(
    moneda: str = Query(..., description="Código de moneda (USD, GBP, etc.)"),
    fecha: Optional[str] = Query(None, description="Fecha (YYYY-MM-DD)"),
):
    """Obtiene el tipo de cambio a EUR."""
    target_date = datetime.strptime(fecha, "%Y-%m-%d").date() if fecha else date.today()

    rate = get_exchange_rate_yahoo(moneda, target_date)

    if pd.isna(rate):
        raise HTTPException(status_code=404, detail="No se encontró tipo de cambio")

    return {
        "moneda_origen": moneda,
        "moneda_destino": "EUR",
        "fecha": target_date.isoformat(),
        "tasa": round(rate, 6),
    }


@app.get("/yahoo/resolve-ticker", tags=["Yahoo Finance"])
async def resolver_ticker_yahoo(
    ticker: str = Query(..., description="Ticker local"),
    mercado: Optional[str] = Query(None, description="Mercado"),
    tipo: str = Query("valor", description="Tipo: valor o cripto"),
    moneda: Optional[str] = Query(None, description="Moneda"),
):
    """Resuelve un ticker local al formato de Yahoo Finance."""
    yahoo_ticker = resolve_yahoo_ticker(ticker, mercado, tipo, moneda)

    return {
        "ticker_original": ticker,
        "ticker_yahoo": yahoo_ticker,
        "mercado": mercado,
    }


# =============================================================================
# ENDPOINTS - MÉTRICAS FINANCIERAS
# =============================================================================

@app.post("/metrics/xirr", tags=["Métricas"])
async def calcular_xirr(request: MetricsRequest):
    """
    Calcula la Tasa Interna de Retorno (XIRR) a partir de flujos de caja.

    Los flujos negativos representan inversiones (salidas de dinero).
    Los flujos positivos representan retornos (entradas de dinero).
    """
    cashflows = []
    for cf in request.cashflows:
        fecha = datetime.strptime(cf.fecha, "%Y-%m-%d").date()
        cashflows.append((fecha, cf.monto))

    # Añadir valor final si se proporciona
    if request.valor_final is not None and request.fecha_final:
        fecha_final = datetime.strptime(request.fecha_final, "%Y-%m-%d").date()
        cashflows.append((fecha_final, request.valor_final))

    result = xirr(cashflows)

    return {
        "xirr": round(result, 6),
        "xirr_porcentaje": round(result * 100, 2),
    }


@app.post("/metrics/cagr", tags=["Métricas"])
async def calcular_cagr_endpoint(
    valor_inicial: float = Body(..., description="Valor inicial de la inversión"),
    valor_final: float = Body(..., description="Valor final de la inversión"),
    fecha_inicio: str = Body(..., description="Fecha de inicio (YYYY-MM-DD)"),
    fecha_fin: str = Body(..., description="Fecha de fin (YYYY-MM-DD)"),
):
    """Calcula la Tasa de Crecimiento Anual Compuesto (CAGR)."""
    start_date = datetime.strptime(fecha_inicio, "%Y-%m-%d").date()
    end_date = datetime.strptime(fecha_fin, "%Y-%m-%d").date()

    if valor_inicial <= 0:
        raise HTTPException(status_code=400, detail="El valor inicial debe ser positivo")

    total_return = (valor_final / valor_inicial) - 1
    cagr = calculate_cagr(total_return, start_date, end_date)

    return {
        "cagr": round(cagr, 6),
        "cagr_porcentaje": round(cagr * 100, 2),
        "retorno_total": round(total_return, 4),
        "retorno_total_porcentaje": round(total_return * 100, 2),
    }


@app.post("/metrics/portfolio", tags=["Métricas"])
async def calcular_metricas_portfolio(
    periodo: str = Body("Since Inception", description="Período: 'Since Inception' o 'YTD'"),
):
    """
    Calcula métricas completas del portfolio (MWR, TWR, CAGR, PnL).

    Utiliza todas las posiciones almacenadas en la base de datos.
    """
    with get_connection() as conn:
        cursor = conn.execute(f"SELECT * FROM {TABLE_POSICIONES}")
        rows = cursor.fetchall()

    if not rows:
        return {
            "MWR": 0.0,
            "TWR": 0.0,
            "CAGR": 0.0,
            "PnL": 0.0,
            "mensaje": "No hay posiciones en la cartera"
        }

    df = pd.DataFrame([dict(row) for row in rows])

    # Preparar datos para cálculos
    end_date = date.today()

    # Calcular flujos de caja
    cashflows = []
    holdings = {}

    for _, row in df.iterrows():
        ticker = row['ticker']
        cantidad = row['cantidad']
        fecha_compra = datetime.strptime(row['fecha_compra'], "%Y-%m-%d").date() if isinstance(row['fecha_compra'], str) else row['fecha_compra'].date() if row['fecha_compra'] else None
        valor_compra = row['valor_compra'] or 0
        fecha_venta = None
        valor_venta = None

        if row['fecha_venta']:
            fecha_venta = datetime.strptime(row['fecha_venta'], "%Y-%m-%d").date() if isinstance(row['fecha_venta'], str) else row['fecha_venta'].date()
            valor_venta = row['valor_venta'] or 0

        # Compra (salida de dinero)
        if fecha_compra:
            cashflows.append((fecha_compra, -valor_compra))
            holdings[ticker] = holdings.get(ticker, 0) + cantidad

        # Venta (entrada de dinero)
        if fecha_venta and valor_venta:
            cashflows.append((fecha_venta, valor_venta))
            holdings[ticker] = holdings.get(ticker, 0) - cantidad

    # Valoración actual de holdings
    valor_actual = 0.0
    for ticker, qty in holdings.items():
        if qty > 0:
            row = df[df['ticker'] == ticker].iloc[0]
            tipo = 'cripto' if row['tipo'] == 'Cripto' else 'valor'
            try:
                price = get_price_yahoo(ticker, row.get('mercado'), row.get('moneda') or 'EUR', end_date, tipo)
                fx = get_exchange_rate_yahoo(row.get('moneda') or 'EUR', end_date)
                if pd.notna(price) and pd.notna(fx):
                    valor_actual += qty * price * fx
            except Exception:
                pass

    # Añadir valor final a cashflows para XIRR
    if valor_actual > 0:
        cashflows.append((end_date, valor_actual))

    # Calcular XIRR
    mwr = xirr(cashflows) if cashflows else 0.0

    # Calcular TWR simplificado
    total_compras = sum(abs(cf[1]) for cf in cashflows if cf[1] < 0)
    total_ventas = sum(cf[1] for cf in cashflows if cf[1] > 0 and cf[0] != end_date)

    if total_compras > 0:
        twr = (valor_actual + total_ventas) / total_compras - 1
    else:
        twr = 0.0

    # Calcular CAGR
    start_date = min(cf[0] for cf in cashflows) if cashflows else end_date
    cagr = calculate_cagr(twr, start_date, end_date)

    # PnL
    pnl = valor_actual + total_ventas - total_compras

    return {
        "MWR": round(mwr, 4),
        "MWR_porcentaje": round(mwr * 100, 2),
        "TWR": round(twr, 4),
        "TWR_porcentaje": round(twr * 100, 2),
        "CAGR": round(cagr, 4),
        "CAGR_porcentaje": round(cagr * 100, 2),
        "PnL": round(pnl, 2),
        "valor_actual": round(valor_actual, 2),
        "total_invertido": round(total_compras, 2),
    }


# =============================================================================
# ENDPOINTS - CATEGORIZACIÓN
# =============================================================================

@app.post("/categorize", tags=["Categorización"])
async def sugerir_categoria(
    descripcion: str = Body(..., description="Descripción del movimiento"),
    tipo_operacion: Optional[str] = Body(None, description="Tipo de operación"),
    entidad: Optional[str] = Body(None, description="Entidad bancaria"),
):
    """
    Sugiere una categoría para un movimiento basándose en reglas y historial.
    """
    # Primero intentar match por historial
    if entidad:
        entidad_norm = entidad.strip().upper()
        desc_norm = _normalizar_texto(descripcion).lower()

        query = f"""
            SELECT categoria, COUNT(*) as n
            FROM {TABLE_MOVIMIENTOS}
            WHERE categoria IS NOT NULL AND categoria != ''
            AND UPPER(entidad) = ?
            GROUP BY categoria
            ORDER BY n DESC
            LIMIT 1
        """

        with get_connection() as conn:
            cursor = conn.execute(query, (entidad_norm,))
            row = cursor.fetchone()

        if row:
            return {
                "categoria_sugerida": row["categoria"],
                "origen": "historial",
                "confianza": "alta" if row["n"] > 5 else "media",
            }

    # Si no hay match por historial, usar reglas
    sugerencia = _sugerencia_por_reglas(descripcion, tipo_operacion)

    if sugerencia:
        return {
            "categoria_sugerida": sugerencia,
            "origen": "regla",
            "confianza": "media",
        }

    return {
        "categoria_sugerida": None,
        "origen": None,
        "confianza": "ninguna",
        "mensaje": "No se encontró una categoría sugerida"
    }


@app.post("/categorize/batch", tags=["Categorización"])
async def sugerir_categorias_batch(
    movimientos: List[Dict[str, Any]] = Body(..., description="Lista de movimientos a categorizar"),
):
    """
    Sugiere categorías para múltiples movimientos en lote.

    Cada movimiento debe tener: descripcion, y opcionalmente: tipo_operacion, entidad.
    """
    resultados = []

    for mov in movimientos:
        descripcion = mov.get("descripcion", "")
        tipo_operacion = mov.get("tipo_operacion")
        entidad = mov.get("entidad")

        sugerencia = _sugerencia_por_reglas(descripcion, tipo_operacion)

        resultados.append({
            "descripcion": descripcion,
            "categoria_sugerida": sugerencia,
            "origen": "regla" if sugerencia else None,
        })

    return resultados


# =============================================================================
# ENDPOINTS - IMPORTACIÓN
# =============================================================================

@app.post("/import/movimientos", response_model=ImportResult, tags=["Importación"])
async def importar_movimientos(
    file: UploadFile = File(..., description="Archivo Excel o CSV con movimientos"),
    entidad: str = Query(..., description="Nombre de la entidad"),
    cuenta: str = Query(..., description="Nombre de la cuenta"),
    importador: str = Query("generica", description="Tipo de importador: ing, revolut, caixabank, generica, etc."),
):
    """
    Importa movimientos desde un archivo Excel o CSV.

    Importadores disponibles:
    - generica: Formato estándar con columnas (fecha, cuenta, entidad, descripcion, importe, saldo, ticker, movimiento, categoria)
    - ing: Formato de extracto ING
    - (otros importadores se pueden añadir según necesidad)
    """
    try:
        contents = await file.read()
        file_obj = BytesIO(contents)

        if importador == "ing":
            # Importador ING
            df_raw = pd.read_excel(file_obj, header=None)

            # Buscar fila de cabecera
            header_row_idx = None
            for idx in df_raw.index:
                first_cell = str(df_raw.iloc[idx, 0]).strip()
                if first_cell == "F. VALOR":
                    header_row_idx = idx
                    break

            if header_row_idx is None:
                raise ValueError("No se encontró la cabecera 'F. VALOR' en el extracto de ING")

            columnas = df_raw.iloc[header_row_idx].tolist()
            df = df_raw.iloc[header_row_idx + 1:].copy()
            df.columns = columnas
            df = df.dropna(how="all")
            df = df[df["F. VALOR"].notna()].copy()

            df_norm = pd.DataFrame()
            df_norm["fecha"] = pd.to_datetime(df["F. VALOR"], dayfirst=True, errors="coerce").dt.date
            df_norm["descripcion"] = df["DESCRIPCIÓN"].astype(str).str.strip()
            df_norm["importe"] = df["IMPORTE (€)"].apply(_parse_euro)
            df_norm["saldo"] = df["SALDO (€)"].apply(_parse_euro)
            df_norm["entidad"] = entidad
            df_norm["cuenta"] = cuenta
            df_norm["ticker"] = pd.NA
            df_norm["movimiento"] = pd.NA
            df_norm["categoria"] = pd.NA

            cat = df["CATEGORÍA"].fillna("").astype(str).str.strip()
            subcat = df["SUBCATEGORÍA"].fillna("").astype(str).str.strip()
            df_norm["tipo_operacion"] = (cat + " | " + subcat).str.strip(" |")

            fecha_dt = pd.to_datetime(df_norm["fecha"], errors="coerce")
            df_norm["anio"] = fecha_dt.dt.year
            df_norm["mes"] = fecha_dt.dt.month
            df_norm["dia_semana"] = fecha_dt.dt.weekday

            df_norm = df_norm[df_norm["fecha"].notna()].copy()

        else:
            # Importador genérico
            df = pd.read_excel(file_obj, sheet_name="Movimientos" if importador == "generica" else 0)
            df.columns = [str(c).strip().lower() for c in df.columns]

            df_norm = pd.DataFrame()
            df_norm["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.date
            df_norm["descripcion"] = df["descripcion"].astype(str)
            df_norm["importe"] = pd.to_numeric(df["importe"], errors="coerce")
            df_norm["saldo"] = pd.to_numeric(df.get("saldo", pd.Series([None] * len(df))), errors="coerce")
            df_norm["entidad"] = df.get("entidad", entidad)
            df_norm["cuenta"] = df.get("cuenta", cuenta)
            df_norm["ticker"] = df.get("ticker", pd.NA)
            df_norm["movimiento"] = df.get("movimiento", pd.NA)
            df_norm["categoria"] = df.get("categoria", pd.NA)
            df_norm["tipo_operacion"] = df.get("tipo_operacion", pd.NA)

            fecha_dt = pd.to_datetime(df_norm["fecha"], errors="coerce")
            df_norm["anio"] = fecha_dt.dt.year
            df_norm["mes"] = fecha_dt.dt.month
            df_norm["dia_semana"] = fecha_dt.dt.weekday

            df_norm = df_norm[df_norm["fecha"].notna()].copy()

        # Calcular hash único
        df_norm["hash_unico"] = df_norm.apply(
            lambda row: _calcular_hash_unico(
                fecha=str(row["fecha"]),
                cuenta=str(row["cuenta"]),
                entidad=str(row["entidad"]),
                importe=row["importe"] if pd.notna(row["importe"]) else 0.0,
                saldo=row["saldo"] if pd.notna(row["saldo"]) else 0.0,
                descripcion=str(row["descripcion"]),
            ),
            axis=1,
        )

        # Obtener hashes existentes
        with get_connection() as conn:
            cursor = conn.execute(
                f"SELECT hash_unico FROM {TABLE_MOVIMIENTOS} WHERE hash_unico IS NOT NULL"
            )
            hashes_existentes = {row["hash_unico"] for row in cursor.fetchall()}

        # Separar nuevos vs duplicados
        mask_nuevos = ~df_norm["hash_unico"].isin(hashes_existentes)
        df_nuevos = df_norm[mask_nuevos].copy()
        num_duplicados = len(df_norm) - len(df_nuevos)

        # Insertar nuevos
        if not df_nuevos.empty:
            cols = [
                "fecha", "cuenta", "entidad", "descripcion", "importe", "saldo",
                "ticker", "movimiento", "categoria", "anio", "mes", "dia_semana",
                "tipo_operacion", "hash_unico"
            ]

            df_nuevos = df_nuevos[cols]

            placeholders = ", ".join(["?"] * len(cols))
            colnames_sql = ", ".join(cols)

            with get_connection() as conn:
                conn.executemany(
                    f"INSERT INTO {TABLE_MOVIMIENTOS} ({colnames_sql}) VALUES ({placeholders})",
                    df_nuevos.itertuples(index=False, name=None),
                )

        return ImportResult(nuevos=len(df_nuevos), duplicados=num_duplicados)

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/import/posiciones", response_model=ImportResult, tags=["Importación"])
async def importar_posiciones(
    file: UploadFile = File(..., description="Archivo Excel con posiciones (formato Cartera_JCC.xlsx)"),
):
    """
    Importa posiciones desde un archivo Excel con pestañas 'Valores' y 'Criptos'.

    El formato esperado tiene header en fila 3 con columnas:
    Ticker, Mercado, Broker/WALLET, Nombre, Moneda, Operación, Cantidad, Valor Compra, Fecha Compra, etc.
    """
    try:
        contents = await file.read()
        file_obj = BytesIO(contents)

        xl = pd.ExcelFile(file_obj)
        all_positions = []

        # Procesar pestaña "Valores"
        if "Valores" in xl.sheet_names:
            df_val = pd.read_excel(xl, sheet_name="Valores", header=2)

            for idx, row in df_val.iterrows():
                ticker = row.get('Ticker')
                if pd.isna(ticker) or str(ticker).strip() == '':
                    continue

                pos = {
                    'ticker': str(ticker).strip(),
                    'tipo': 'Acción',
                    'mercado': row.get('Mercado'),
                    'broker_exchange': row.get('Broker'),
                    'nombre': row.get('Nombre'),
                    'moneda': row.get('Moneda'),
                    'operacion': row.get('Operación'),
                    'cantidad': row.iloc[7] if len(row) > 7 else None,
                    'fecha_compra': None,
                    'valor_compra': row.iloc[10] if len(row) > 10 else None,
                    'fecha_venta': None,
                    'valor_venta': row.iloc[15] if len(row) > 15 else None,
                }

                for col in df_val.columns:
                    col_lower = str(col).lower()
                    if 'fecha' in col_lower and 'compra' in col_lower:
                        pos['fecha_compra'] = row.get(col)
                    elif 'fecha' in col_lower and 'venta' in col_lower:
                        pos['fecha_venta'] = row.get(col)

                all_positions.append(pos)

        # Procesar pestaña "Criptos"
        if "Criptos" in xl.sheet_names:
            df_crip = pd.read_excel(xl, sheet_name="Criptos", header=2)

            for idx, row in df_crip.iterrows():
                ticker = row.get('Ticker')
                if pd.isna(ticker) or str(ticker).strip() == '':
                    continue

                pos = {
                    'ticker': str(ticker).strip(),
                    'tipo': 'Cripto',
                    'mercado': row.get('Mercado'),
                    'broker_exchange': row.get('WALLET') or row.get('Broker'),
                    'nombre': row.get('Nombre'),
                    'moneda': row.get('Moneda'),
                    'operacion': row.get('Operación'),
                    'cantidad': row.iloc[7] if len(row) > 7 else None,
                    'fecha_compra': None,
                    'valor_compra': row.iloc[10] if len(row) > 10 else None,
                    'fecha_venta': None,
                    'valor_venta': row.iloc[15] if len(row) > 15 else None,
                }

                for col in df_crip.columns:
                    col_lower = str(col).lower()
                    if 'fecha' in col_lower and 'compra' in col_lower:
                        pos['fecha_compra'] = row.get(col)
                    elif 'fecha' in col_lower and 'venta' in col_lower:
                        pos['fecha_venta'] = row.get(col)

                all_positions.append(pos)

        if not all_positions:
            return ImportResult(nuevos=0, duplicados=0, errores=["No se encontraron posiciones válidas"])

        df = pd.DataFrame(all_positions)

        # Normalizar fechas
        for col in ["fecha_compra", "fecha_venta"]:
            df[col] = pd.to_datetime(df[col], errors='coerce')
            df[col] = df[col].apply(lambda x: x.strftime('%Y-%m-%d') if pd.notna(x) else None)

        # Normalizar números
        for col in ["cantidad", "valor_compra", "valor_venta", "operacion"]:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        # Generar hash único
        df['hash_unico'] = df.apply(
            lambda row: _generate_position_hash(
                row['ticker'], row['tipo'], row['broker_exchange'],
                row['operacion'], row['fecha_compra'], row['cantidad']
            ),
            axis=1
        )

        # Insertar en BD
        nuevas = 0
        duplicadas = 0

        with get_connection() as conn:
            cursor = conn.cursor()

            for _, row in df.iterrows():
                cursor.execute(
                    f"SELECT id FROM {TABLE_POSICIONES} WHERE hash_unico = ?",
                    (row['hash_unico'],)
                )
                if cursor.fetchone():
                    duplicadas += 1
                    continue

                cursor.execute(f"""
                    INSERT INTO {TABLE_POSICIONES}
                    (ticker, tipo, mercado, broker_exchange, nombre, moneda, operacion,
                     cantidad, fecha_compra, valor_compra, fecha_venta, valor_venta, hash_unico)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    row['ticker'], row['tipo'], row.get('mercado'),
                    row.get('broker_exchange'), row.get('nombre'), row.get('moneda'),
                    row.get('operacion'), row['cantidad'], row['fecha_compra'],
                    row['valor_compra'], row.get('fecha_venta'), row.get('valor_venta'),
                    row['hash_unico']
                ))
                nuevas += 1

        return ImportResult(nuevos=nuevas, duplicados=duplicadas)

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# ENDPOINTS - EXPORTACIÓN
# =============================================================================

@app.get("/export/movimientos", tags=["Exportación"])
async def exportar_movimientos(
    formato: str = Query("json", description="Formato: json o csv"),
    entidad: Optional[str] = Query(None),
    anio: Optional[int] = Query(None),
):
    """Exporta los movimientos en formato JSON o CSV."""
    query = f"SELECT * FROM {TABLE_MOVIMIENTOS} WHERE 1=1"
    params = []

    if entidad:
        query += " AND entidad = ?"
        params.append(entidad)
    if anio:
        query += " AND anio = ?"
        params.append(anio)

    query += " ORDER BY fecha DESC"

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        rows = cursor.fetchall()

    data = [dict(row) for row in rows]

    if formato == "csv":
        import csv
        from io import StringIO
        from fastapi.responses import StreamingResponse

        output = StringIO()
        if data:
            writer = csv.DictWriter(output, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)

        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=movimientos.csv"}
        )

    return data


@app.get("/export/posiciones", tags=["Exportación"])
async def exportar_posiciones(
    formato: str = Query("json", description="Formato: json o csv"),
    tipo: Optional[str] = Query(None),
):
    """Exporta las posiciones en formato JSON o CSV."""
    query = f"SELECT * FROM {TABLE_POSICIONES} WHERE 1=1"
    params = []

    if tipo:
        query += " AND tipo = ?"
        params.append(tipo)

    query += " ORDER BY fecha_compra DESC"

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        rows = cursor.fetchall()

    data = [dict(row) for row in rows]

    if formato == "csv":
        import csv
        from io import StringIO
        from fastapi.responses import StreamingResponse

        output = StringIO()
        if data:
            writer = csv.DictWriter(output, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)

        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=posiciones.csv"}
        )

    return data


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
