# Arquitectura del Proyecto - Finanzas Personales

## Resumen Ejecutivo

Aplicación de gestión financiera personal construida con **Streamlit** que permite importar extractos bancarios de múltiples entidades, categorizar gastos automáticamente, analizar inversiones con métricas avanzadas (XIRR, TWR, CAGR), y visualizar el patrimonio neto con dashboards interactivos.

**Estadísticas del proyecto:**
- ~11.337 líneas de código Python
- 9 importadores de bancos/plataformas
- 7 páginas de la aplicación
- 57 dependencias externas
- Base de datos SQLite local (privacidad total)

---

## 1. Estructura del Proyecto

```
Finanzas_personales_prueba/
├── streamlit_app.py                    # Página principal (Dashboard)
├── requirements.txt                    # Dependencias del proyecto
├── Dockerfile                          # Configuración para Docker
├── README.md                           # Documentación inicial
├── .gitignore                          # Configuración Git
│
├── src/                                # Lógica de negocio
│   ├── __init__.py
│   ├── config.py                       # Configuración global (rutas, BD)
│   ├── db.py                           # Gestión de conexiones SQLite
│   ├── models.py                       # Dataclasses (Movimiento, etc.)
│   ├── utils.py                        # Utilidades (Yahoo Finance, búsqueda)
│   ├── styles.py                       # Sistema de diseño (CSS Monarch Money)
│   ├── categorizador.py                # Motor de categorización automática
│   ├── finance_metrics.py              # Cálculos financieros avanzados
│   ├── portfolio.py                    # Gestión de carteras de inversión
│   ├── dashboard_components.py         # Componentes reutilizables UI
│   ├── import_movimientos_limpios.py   # Carga y normalización de datos
│   │
│   └── importers/                      # Adaptadores por entidad (~1.360 LOC)
│       ├── ing.py                      # ING (nómina, naranja, broker)
│       ├── revolut.py                  # Revolut (tarjeta)
│       ├── caixabank_bankia.py         # CaixaBank/Bankia
│       ├── bankinter_evo.py            # Bankinter EVO
│       ├── selfbank_bolsa.py           # SelfBank (valores)
│       ├── indexa_indexados.py         # Indexa (ETFs/Indexados)
│       ├── cargador_indexados.py       # Cargador genérico de indexados
│       ├── pluxee.py                   # Pluxee (tarjetas comida)
│       └── generica.py                 # Importador genérico fallback
│
├── pages/                              # Páginas de Streamlit
│   ├── 1_Importar_extracto.py          # Upload y procesamiento de extractos
│   ├── 2_Importar_valores.py           # Upload de posiciones de inversión
│   ├── 2_Movimientos.py                # Vista editable de movimientos
│   ├── 3_Resumen_mensualizado.py       # Dashboard principal
│   ├── 4_Analisis_Rentabilidad.py      # Análisis de rendimiento (TWR, XIRR)
│   ├── 5_Importar_Cartera.py           # Upload de cartera en Excel
│   └── 5_Radar.py                      # Análisis fundamental de empresas
│
├── data/                               # Almacenamiento local
│   └── movimientos.db                  # Base de datos SQLite
│
├── ejemplos/                           # Archivos de ejemplo
│   ├── account-statement_*.csv
│   ├── movements_*.csv
│   ├── CaixaBank_*.csv
│   ├── Valor_*.csv
│   └── kk/                             # Más ejemplos
│       ├── Indexa.csv
│       ├── selfbank.csv
│       ├── revolut.csv
│       └── Valor_*.csv
│
├── docs/                               # Documentación
│   ├── ARCHITECTURE.md
│   ├── USER_GUIDE.md
│   └── DEPLOYMENT.md
│
└── .agent/                             # Historial de trabajos con IA
    └── *.md
```

---

## 2. Descripción de Archivos

### Archivos Centrales (src/)

| Archivo | Propósito | Responsabilidades |
|---------|-----------|-------------------|
| `config.py` | Configuración global | Define rutas de BD, directorios, nombres de tablas |
| `db.py` | Gestor de BD | Context manager para SQLite, inicialización de tablas |
| `models.py` | Definición de estructuras | Dataclass `Movimiento` para tipado |
| `utils.py` | Utilidades generales | Búsqueda en Yahoo Finance, resolución de tickers, tasas de cambio |
| `styles.py` | Sistema de diseño | CSS estilo Monarch Money (~500 LOC), paleta de colores, componentes |
| `categorizador.py` | IA de categorización | Sugerencias automáticas basadas en historial y reglas |
| `finance_metrics.py` | Motor financiero | XIRR, TWR, CAGR, cashflow, valoración de portfolio |
| `portfolio.py` | Gestión de cartera | Carga desde Excel, cálculos de P&L por período |
| `dashboard_components.py` | Componentes UI | Renderización de métricas, tarjetas, gráficos |
| `import_movimientos_limpios.py` | Procesamiento de datos | Normalización, deduplicación vía hash SHA-256 |

### Importadores (src/importers/)

| Archivo | Banco/Plataforma | Formato | Lógica Especial |
|---------|-----------------|---------|-----------------|
| `ing.py` | ING | Excel | Detecta header dinámicamente, parsea euros |
| `revolut.py` | Revolut | Excel con CSV embebido | Desencapsula CSV de columna única |
| `caixabank_bankia.py` | CaixaBank/Bankia | Excel/PDF | Manejo de múltiples sucursales |
| `bankinter_evo.py` | Bankinter EVO | Excel | Parsing de formato propietario |
| `selfbank_bolsa.py` | SelfBank | Excel | Filtrado de transacciones en bolsa |
| `indexa_indexados.py` | Indexa | Excel | Selecciona último día/mes + días con aportes |
| `cargador_indexados.py` | Cargador genérico | Excel | Para plataformas de fondos indexados |
| `pluxee.py` | Pluxee | CSV | Tarjetas de comida (formato específico) |
| `generica.py` | Fallback | Excel/CSV | Columnas estándar: fecha, importe, descripción |

### Páginas de la Aplicación (pages/)

| Página | Archivo | Descripción |
|--------|---------|-------------|
| Importar Extracto | `1_Importar_extracto.py` | Upload de extractos bancarios, selector dinámico de importador, deduplicación |
| Importar Valores | `2_Importar_valores.py` | Upload de posiciones inversoras, valoración con Yahoo Finance |
| Movimientos | `2_Movimientos.py` | Tabla editable (AgGrid), actualización de categoría/ticker |
| Resumen Mensualizado | `3_Resumen_mensualizado.py` | Dashboard principal: efectivo, valores, patrimonio, flujos |
| Análisis Rentabilidad | `4_Analisis_Rentabilidad.py` | Cálculo XIRR/TWR/CAGR, gráficos P&L, volatilidad |
| Importar Cartera | `5_Importar_Cartera.py` | Upload de cartera estructurada Excel (Valores/Criptos) |
| Radar | `5_Radar.py` | Análisis fundamental de empresas, métricas Value Investing |

---

## 3. Flujo de la Aplicación

```
┌─────────────────────────────────────────────────────────────────┐
│                    FLUJO COMPLETO DE LA APP                      │
└─────────────────────────────────────────────────────────────────┘

1. INICIALIZACIÓN
   └─ streamlit_app.py (Home)
      ├─ Carga estilos Monarch Money
      ├─ Muestra 6 tarjetas de navegación
      └─ Instrucciones iniciales

2. INGESTA DE DATOS
   ├─ Usuario sube archivo (PDF/Excel)
   ├─ Selector detecta entidad → Importador apropiado
   │  ├─ ING → ing.cargar_movimientos_ing()
   │  ├─ Revolut → revolut.cargar_movimientos_revolut()
   │  ├─ Indexa → indexa_indexados.cargar_valores_indexa()
   │  └─ Otros → importador específico o genérico
   │
   ├─ Normalización a DataFrame estándar:
   │  ├─ fecha, entidad, cuenta, descripcion
   │  ├─ importe, saldo
   │  ├─ anio, mes, dia_semana (derivados)
   │  └─ hash_unico = SHA256(fecha|importe|saldo|desc)
   │
   ├─ Deduplicación:
   │  ├─ Compara hash_unico contra BD existente
   │  └─ Solo inserta movimientos nuevos
   │
   └─ Inserción en BD SQLite

3. CATEGORIZACIÓN
   ├─ Automática (al importar):
   │  ├─ Match por historial: (entidad, descripción) → categoría frecuente
   │  └─ Match por reglas: palabras clave (dividendo, nómina, etc.)
   │
   └─ Manual (en página Movimientos):
      └─ Tabla AgGrid editable para ajustar categorías

4. ANÁLISIS FINANCIERO (Resumen Mensualizado)
   ├─ Efectivo: Suma saldos por entidad
   ├─ Valores: Precio actual × cantidad (Yahoo Finance)
   ├─ Patrimonio Neto: Activos - Pasivos
   ├─ Flujos: Ingresos vs Gastos mensuales
   └─ KPIs: Tasa ahorro, libertad financiera, ratio deuda

5. ANÁLISIS DE RENTABILIDAD (Inversiones)
   ├─ Carga cartera desde Excel
   ├─ Obtiene precios históricos y actuales (Yahoo Finance)
   ├─ Calcula: XIRR, TWR, CAGR, volatilidad, Sharpe ratio
   └─ Renderiza gráficos de P&L

6. RADAR DE EMPRESAS
   ├─ Búsqueda de ticker con resolución de mercado
   ├─ Métricas: P/E, P/B, Dividend Yield, ROE
   └─ Gráficos: Evolución precio, dividendos, volatilidad
```

---

## 4. Funciones Principales

### finance_metrics.py (Cálculos Financieros)

```python
xirr(cashflows, guess=0.1)
```
- **Propósito:** Calcula la Tasa Interna de Retorno (Money-Weighted Return)
- **Algoritmo:** Newton-Raphson solver
- **Entrada:** Lista de tuplas (fecha, monto)
- **Salida:** Rentabilidad anualizada (%)

```python
calculate_twr(df_cf, price_provider_func, start_date, end_date)
```
- **Propósito:** Calcula Time-Weighted Return
- **Uso:** Mide rendimiento eliminando efecto de aportes/retiros
- **Salida:** Retorno acumulado del período

```python
calculate_cagr(start_val, end_val, days)
```
- **Propósito:** Tasa de Crecimiento Anual Compuesto
- **Fórmula:** `(end_val / start_val)^(1/años) - 1`

```python
get_portfolio_valuation(holdings, pricing_date, price_provider_func)
```
- **Propósito:** Valoración total del portfolio en una fecha
- **Cálculo:** Suma de (cantidad × precio) para cada posición

### categorizador.py (Categorización Automática)

```python
sugerir_categorias(df: pd.DataFrame)
```
- **Propósito:** Asigna categorías automáticamente a movimientos
- **Método 1:** Match por historial (entidad + descripción normalizada)
- **Método 2:** Match por reglas (palabras clave)
- **Salida:** DataFrame con columnas `categoria` y `origen_sugerencia`

### utils.py (Utilidades Externas)

```python
search_yahoo_symbols(query, max_results, only_equity)
```
- **Propósito:** Búsqueda de tickers en Yahoo Finance
- **Endpoint:** `query2.finance.yahoo.com/v1/finance/search`

```python
get_daily_close_yahoo(ticker_yf, fecha)
```
- **Propósito:** Obtiene precio de cierre en fecha específica
- **Fallback:** Si no hay dato exacto, toma el más cercano (±7 días)

```python
resolve_yahoo_ticker(ticker, mercado, tipo, moneda)
```
- **Propósito:** Convierte ticker local a formato Yahoo Finance
- **Ejemplo:** `TEF` + `MADRID` → `TEF.MC`

```python
get_exchange_rate_yahoo(moneda, fecha)
```
- **Propósito:** Obtiene tipo de cambio a EUR

### import_movimientos_limpios.py (Procesamiento)

```python
_calcular_hash_unico(fecha, cuenta, entidad, importe, saldo, descripcion)
```
- **Propósito:** Genera hash SHA-256 único por movimiento
- **Uso:** Evitar duplicados al reimportar extractos

```python
separar_nuevos_y_duplicados(df_nuevos, tabla_bd)
```
- **Propósito:** Filtra movimientos ya existentes en BD
- **Salida:** Tupla (df_nuevos, df_duplicados, df_final)

### portfolio.py (Gestión de Cartera)

```python
load_posiciones_from_excel(uploaded_file)
```
- **Propósito:** Carga posiciones desde Excel con pestañas "Valores" y "Criptos"
- **Salida:** DataFrame normalizado con todas las operaciones

```python
calculate_period_pnl(df_operaciones, start_date, end_date, price_func)
```
- **Propósito:** Calcula P&L (ganancia/pérdida) por período
- **Lógica:** Operaciones cerradas (venta real) + abiertas (mark-to-market)

---

## 5. Manejo de Datos

### Base de Datos: SQLite (movimientos.db)

#### Tabla: `movimientos`
```sql
CREATE TABLE movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,              -- ISO: YYYY-MM-DD
    cuenta TEXT NOT NULL,             -- "Cuenta nómina", "Revolut JCC"
    entidad TEXT NOT NULL,            -- "ING", "REVOLUT", "CAIXABANK"
    descripcion TEXT NOT NULL,        -- Texto de la transacción
    importe REAL NOT NULL,            -- Cantidad (negativa = gasto)
    saldo REAL,                       -- Saldo post-transacción
    ticker TEXT,                      -- Identificador de valor
    movimiento TEXT,                  -- Tipo: "cargo", "abono", "compra"
    categoria TEXT,                   -- "Alimentación", "Nómina", etc.
    anio INTEGER,                     -- Año (derivado)
    mes INTEGER,                      -- Mes 1-12 (derivado)
    dia_semana INTEGER,               -- 0=lunes, 6=domingo (derivado)
    tipo_operacion TEXT,              -- "Transferencia", "Tarjeta"
    hash_unico TEXT                   -- SHA-256 para deduplicación
);
```

#### Tabla: `posiciones`
```sql
CREATE TABLE posiciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,             -- "TEF", "ASML", "BTC-EUR"
    tipo TEXT NOT NULL,               -- "Acción", "ETF", "Cripto"
    mercado TEXT,                     -- "MADRID", "XETRA", "NASDAQ"
    broker_exchange TEXT,             -- "ING", "Indexa", "Coinbase"
    nombre TEXT,                      -- Nombre largo
    moneda TEXT,                      -- "EUR", "USD", "GBP"
    operacion INTEGER,                -- Número de operación
    cantidad REAL NOT NULL,           -- Títulos/coins
    fecha_compra TEXT NOT NULL,       -- ISO: YYYY-MM-DD
    valor_compra REAL NOT NULL,       -- Precio unitario compra
    fecha_venta TEXT,                 -- NULL si posición abierta
    valor_venta REAL,                 -- Precio unitario venta
    hash_unico TEXT UNIQUE            -- Deduplicación
);
```

### Flujo de Datos (Ingesta)

```
Archivo (Excel/CSV)
    ↓
Importador específico (ing.py, revolut.py, etc.)
    ├─ Lee y parsea archivo
    ├─ Normaliza a DataFrame estándar
    └─ Genera hash_unico SHA-256
    ↓
Deduplicación (import_movimientos_limpios.py)
    ├─ Consulta hashes existentes en BD
    └─ Filtra duplicados
    ↓
Categorización (categorizador.py)
    ├─ Busca en historial
    └─ Aplica reglas de palabras clave
    ↓
Inserción en SQLite (db.py)
    └─ INSERT INTO movimientos (...)
```

### Integraciones Externas

| Servicio | Uso | Endpoints |
|----------|-----|-----------|
| Yahoo Finance | Precios, fundamentales, divisas | `/v1/finance/search`, `yfinance.download()` |
| yfinance (librería) | Datos históricos | `yf.Ticker(ticker).info` |

---

## 6. Dependencias

### Archivo requirements.txt

#### Framework & Web
- **streamlit** (1.52.2) - Framework web principal
- **streamlit-aggrid** (1.2.1) - Tablas interactivas tipo Excel

#### Datos & Análisis
- **pandas** (2.3.3) - Manipulación de DataFrames
- **numpy** (2.4.0) - Álgebra matricial
- **scipy** (1.16.3) - Optimización (Newton-Raphson para XIRR)

#### Base de Datos
- **peewee** (3.18.3) - ORM (se usa SQL directo principalmente)
- SQLite3 (built-in) - Motor de BD local

#### Visualización
- **plotly** (6.5.0) - Gráficos interactivos
- **pydeck** (0.9.1) - Mapas (opcional)
- **pillow** (12.0.0) - Procesamiento de imágenes

#### APIs & Web
- **yfinance** (0.2.66) - Datos de Yahoo Finance
- **requests** (2.32.5) - Llamadas HTTP
- **curl_cffi** (0.14.0) - HTTPS avanzado
- **beautifulsoup4** (4.14.3) - Web scraping

#### Utilidades
- **python-dateutil** (2.9.0.post0) - Manejo de fechas
- **python-decouple** (3.8) - Variables de entorno (.env)
- **pytz** (2025.2) - Zonas horarias
- **openpyxl** (3.1.5) - Lectura/escritura Excel
- **xlrd** (2.0.2) - Lectura archivos XLS antiguos
- **xlsxwriter** (3.2.9) - Escritura Excel

#### Infraestructura
- **GitPython** (3.1.45) - Control de versiones
- **Jinja2** (3.1.6) - Templates

**Total: 57 paquetes** (incluyendo sub-dependencias)
**Requisito: Python 3.10+**

---

## 7. Arquitectura General

```
┌──────────────────────────────────────────────────────────────┐
│         STREAMLIT (Frontend + Router)                         │
│  - streamlit_app.py: Home/Dashboard                           │
│  - pages/*.py: 7 módulos independientes                       │
└────────────────────┬─────────────────────────────────────────┘
                     │
     ┌───────────────┴───────────────┐
     │                               │
┌────▼─────────────────────┐  ┌─────▼──────────────────┐
│   LOGIC LAYER (src/)      │  │   DATA LAYER           │
│  ─────────────────────    │  │  ─────────────────────│
│ • categorizador.py        │  │ • db.py (SQLite)      │
│ • finance_metrics.py      │  │ • movimientos.db      │
│ • portfolio.py            │  │ • config.py           │
│ • utils.py                │  │                       │
│ • styles.py               │  │ ~100-500k registros   │
│ • import_movimientos...   │  │                       │
└────┬─────────────────────┘  └────────────────────────┘
     │
     ├─► importers/                      ├─► Yahoo Finance API
     │   (9 adaptadores)                 │   (precios, fundamentals)
     │   ├─ ing.py                       │
     │   ├─ revolut.py                   │
     │   ├─ indexa_indexados.py          │
     │   ├─ caixabank_bankia.py          │
     │   └─ ... (5 más)                  │
     │                                   │
     └─► dashboard_components.py         │
         (renderización UI)              │
```

---

## 8. Métricas y KPIs Calculados

### Rendimiento de Inversiones
| Métrica | Descripción |
|---------|-------------|
| XIRR | Money-Weighted Return (considera timing de flujos) |
| TWR | Time-Weighted Return (rendimiento puro del gestor) |
| CAGR | Tasa de Crecimiento Anual Compuesto |
| Volatilidad | Desviación estándar anualizada de retornos |
| Sharpe Ratio | (Retorno - Rf) / Volatilidad |
| Max Drawdown | Caída máxima desde pico histórico |

### Finanzas Personales
| Métrica | Fórmula |
|---------|---------|
| Tasa de Ahorro | Ahorro / Ingresos × 100 |
| Libertad Financiera | Ingresos Pasivos / Gastos Mensuales × 100 |
| Ratio Deuda | Deudas / Activos Totales |
| Patrimonio Neto | Activos - Pasivos |
| Flujo de Caja Neto | Ingresos - Gastos (mensual) |

### Análisis Fundamental (Radar)
| Métrica | Uso |
|---------|-----|
| P/E Ratio | Precio / Beneficio por acción |
| P/B Ratio | Precio / Valor en libros |
| Dividend Yield | Dividendo anual / Precio × 100 |
| ROE | Beneficio Neto / Patrimonio |
| Deuda/EBITDA | Nivel de endeudamiento |
| Margen de Beneficio | Beneficio / Ingresos × 100 |

---

## 9. Ejecución

### Desarrollo Local
```bash
# Instalar dependencias
pip install -r requirements.txt

# Ejecutar aplicación
streamlit run streamlit_app.py
```

### Docker
```bash
# Construir imagen
docker build -t finanzas-personales .

# Ejecutar contenedor
docker run -p 8501:8501 finanzas-personales
```

### Acceso
- URL local: `http://localhost:8501`

---

## 10. Consideraciones de Seguridad

- **Datos locales:** SQLite almacena todo localmente (privacidad total)
- **Sin autenticación:** La app asume uso personal/local
- **API keys:** No se requieren para Yahoo Finance (uso público)
- **Producción:** Considerar HTTPS si se despliega en la nube

---

*Documento generado automáticamente - Última actualización: 2026-02-02*
