# Arquitectura del Sistema 🏗️

Este documento describe la arquitectura técnica de la aplicación **Finanzas Personales**, su flujo de datos y los componentes principales.

## 🧩 Visión General

La aplicación sigue un patrón de arquitectura monolítica modular basada en **Streamlit**. La lógica de presentación y la lógica de negocio están desacopladas en la medida de lo posible a través del directorio `src/`, manteniendo las vistas en `pages/`.

### Tech Stack

*   **Frontend/Framework**: [Streamlit](https://streamlit.io/) (Python puro).
*   **Base de Datos**: SQLite 3 (Archivo local `finanzas.db`).
*   **Manipulación de Datos**: Pandas, NumPy.
*   **Visualización**: Plotly Express/Graph Objects, Streamlit AgGrid.
*   **Datos Externos**: `yfinance` para datos de mercado, `requests` para APIs auxiliares.

## 📐 Diagrama Conceptual (Data Flow)

```mermaid
graph TD
    User[Usuario] -->|Sube Ficheros con Extractos| ImporterUI[Page: Importar Extracto]
    User -->|Sube Ficheros de Inversión| InvestUI[Page: Importar Valores]
    User -->|Consulta/Edita| MovsUI[Page: Movimientos]
    User -->|Visualiza| DashUI[Page: Resumen Mensual]
    
    subgraph "Data Ingestion Layer (src.importers)"
        ImporterUI -->|Detecta Entidad| LogicImp{Selector Importador}
        LogicImp -->|ING| ImpING[Importer: ING]
        LogicImp -->|Revolut| ImpRev[Importer: Revolut]
        LogicImp -->|Bankinter| ImpBKT[Importer: Bankinter]
        LogicImp -->|Genérico| ImpGen[Importer: Genérico]
        
        ImpING -->|Pandas DF Normalizado| HashCalc[Generador Hash Único]
        ImpRev -->|Pandas DF Normalizado| HashCalc
        
        InvestUI --> InvestImp[Importers: Inversiones]
    end
    
    subgraph "Persistence Layer (src.db)"
        HashCalc -->|Deduplicación| DBManager[DB Manager]
        InvestImp --> DBManager
        MovsUI -->|Update Categoría| DBManager
        
        DBManager <-->|Read/Write| SQLite[(SQLite: finanzas.db)]
    end
    
    subgraph "Logic & Analysis Layer (src)"
        SQLite -->|Load Data| DataLoader[Data Loader]
        DataLoader -->|Process| MetricsEngine[src.finance_metrics]
        
        MetricsEngine -->|Calc: XIRR, TWR, CAGR| DashUI
        MetricsEngine -->|Calc: Savings Rate, Net Worth| DashUI
        
        ExternalAPI[Yahoo Finance API] -->|Market Data| MetricsEngine
    end
```

## 📦 Componentes Principales

### 1. Capa de Ingesta (`src/importers/`)
Responsable de transformar los archivos heterogéneos (Excel, CSV con formatos propietarios de cada banco) en un esquema común (`pandas.DataFrame`).
*   **Normalización**: Convierte nombres de columnas, formatea fechas a ISO y limpia importes numéricos.
*   **Hashing (`src.import_movimientos_limpios.py`)**: Genera un `hash_unico` SHA-256 basado en `fecha + importe + descripción + saldo` para evitar duplicados al subir el mismo extracto varias veces.

### 2. Capa de Datos (`src/db.py`)
Gestiona la conexión con SQLite.
*   **`TABLE_MOVIMIENTOS`**: Tabla única desnormalizada que almacena tanto gastos/ingresos como movimientos de inversión.
*   Diseño sin ORM pesado: Se utiliza SQL directo y Pandas `read_sql` / `to_sql` optimizados para el volumen de datos personal (típicamente < 100k registros).

### 3. Motor Financiero (`src/finance_metrics.py`)
Núcleo matemático de la aplicación.
*   **Cashflow Engine**: Convierte operaciones de compra/venta en flujos de caja.
*   **XIRR (Tasa Interna de Retorno)**: Implementación de Newton-Raphson para calcular rentabilidad ponderada por dinero.
*   **TWR (Time-Weighted Return)**: Cálculo de rentabilidad eliminando el efecto de las aportaciones/retiradas externas.

### 4. Interfaz de Usuario (`pages/` y `src/styles.py`)
*   **Estilo "Monarch"**: Sistema de diseño centralizado en `src/styles.py` que inyecta CSS para dar un look & feel profesional (tarjetas, sombras, tipografía).
*   **Streamlit AgGrid**: Integración de tablas interactivas para la gestión masiva de datos ("Excel-like experience").

## 🔄 Flujo de Trabajo Típico

1.  **Ingesta**: El usuario descarga el Excel de su banco y lo sube en *Importar Extracto*.
2.  **Procesamiento**: Python normaliza el Excel y compara los Hashes con la BBDD. Solo se insertan los nuevos.
3.  **Categorización**: El usuario revisa la tabla de movimientos y asigna/corrige categorías.
4.  **Análisis**: Al navegar a *Resumen Mensual*, la app:
    *   Lee todos los movimientos.
    *   Agrega por mes y categoría.
    *   Reconstruye el saldo histórico (Patrimonio) basándose en los movimientos y saldos reportados.
    *   Conecta con Yahoo Finance para valorar la cartera de inversiones a precio de mercado actual.
    *   Renderiza los gráficos Plotly.

## 🛡️ Consideraciones de Seguridad
*   **Local-first**: No hay envío de datos bancarios a la nube. Todo reside en `finanzas.db` en el disco del usuario.
*   **API Keys**: Las claves para servicios de terceros (AlphaVantage, FMP) se manejan como variables o constantes en el código (se recomienda mover a `.env` para producción).
