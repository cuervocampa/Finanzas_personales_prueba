# Finanzas Personales 💰

Aplicación integral de gestión financiera personal construida con **Streamlit**. Permite el seguimiento de ingresos, gastos, inversiones (acciones, fondos, criptomonedas) y patrimonio neto, con un enfoque en la privacidad (datos locales) y un diseño moderno estilo "Monarch Money".

## 🚀 Características Principales

*   **Importación Multifuente**: Carga extractos bancarios (PDF/Excel) de entidades como ING, Caixabank, Revolut, Bankinter, y plataformas de inversión como Indexa, MyInvestor, Trade Republic, etc.
*   **Gestión de Movimientos**: Normalización automática de datos, detección de duplicados y categorización inteligente.
*   **Dashboard Financiero**:
    *   **Resumen Mensualizado**: Estado de flujos de caja (Ingresos vs Gastos).
    *   **Evolución Patrimonial**: Seguimiento de activos (Efectivo, Valores, Inmuebles) vs Pasivos (Deudas).
    *   **KPIs Avanzados**: Tasa de ahorro, libertad financiera (% cubierto por ingresos pasivos), métricas de inversión (MWR, TWR, CAGR).
*   **Radar de Inversiones**: Análisis fundamental de acciones con datos de Yahoo Finance y visualización de métricas de Value Investing (PER, Price/Book, Dividend Yield).
*   **Privacidad Total**: Base de datos SQLite local. Tus datos financieros no salen de tu ordenador.

## 📋 Requisitos

*   Python 3.10+
*   Dependencias listadas en `requirements.txt`

## 🛠️ Instalación

1.  **Clonar el repositorio**:
    ```bash
    git clone https://github.com/tu-usuario/finanzas-personales.git
    cd finanzas-personales
    ```

2.  **Crear un entorno virtual** (recomendado):
    ```bash
    python -m venv .venv
    # Windows
    .\.venv\Scripts\activate
    # Linux/Mac
    source .venv/bin/activate
    ```

3.  **Instalar dependencias**:
    ```bash
    pip install -r requirements.txt
    ```

## ▶️ Ejecución

Para iniciar la aplicación localmente:

```bash
streamlit run streamlit_app.py
```

La aplicación se abrirá automáticamente en tu navegador predeterminado en `http://localhost:8501`.

## 📂 Estructura del Proyecto

*   `streamlit_app.py`: Punto de entrada principal.
*   `pages/`: Módulos de las diferentes páginas de la app (Importación, Movimientos, Resumen, etc.).
*   `src/`:
    *   `importers/`: Lógica específica para leer ficheros de cada banco.
    *   `db.py`: Gestión de la base de datos SQLite (`finanzas.db`).
    *   `finance_metrics.py`: Cálculos financieros complejos (XIRR, TWR).
    *   `styles.py`: Definiciones CSS y componentes UI reutilizables.
*   `data/`: Carpeta para archivos de datos (opcional).

## 📚 Documentación Adicional

*   [Guía de Usuario](docs/USER_GUIDE.md): Manual paso a paso para usar la herramienta.
*   [Arquitectura](docs/ARCHITECTURE.md): Detalles técnicos sobre el flujo de datos y diseño.
*   [Despliegue](docs/DEPLOYMENT.md): Cómo desplegar en Docker o Streamlit Cloud.

---
Hecho con ❤️ para una mejor salud financiera.
