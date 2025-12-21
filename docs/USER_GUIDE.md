# Guía de Usuario 📘

Bienvenido a tu aplicación de **Finanzas Personales**. Esta guía te ayudará a navegar y aprovechar al máximo las funcionalidades de la herramienta.

## 1. Primeros Pasos

Al iniciar la aplicación, verás el **Panel de Control**.
Desde aquí tienes acceso directo a las secciones principales mediante tarjetas interactivas.
La barra lateral izquierda (Sidebar) está siempre disponible para navegar entre páginas.

## 2. Importar tus Datos Bancarios 📥

Esta es la tarea más importante para mantener tu sistema al día.

1.  Navega a **Importar Extracto**.
2.  **Paso 1**: Selecciona tu banco y cuenta en el desplegable (ej. `ING – Cuenta nómina`).
    *   *Nota*: Si tu banco no está en la lista, tendrás que configurar un nuevo "Importer" en el código o usar el importador Genérico.
3.  **Paso 2**: Arrastra o selecciona el archivo Excel/CSV descargado de tu banco.
    *   La aplicación leerá el archivo y te mostrará una vista previa.
    *   Automáticamente detectará qué movimientos son **NUEVOS** y cuáles ya existen (duplicados), descartando estos últimos.
4.  **Paso 3**: Revisa la tabla de "Vista previa de movimientos NUEVOS".
    *   Puedes editar la **Categoría** directamente en la tabla antes de guardar.
    *   Selecciona las filas que quieres guardar (o todas).
5.  Pulsa el botón **"Guardar en base de datos"**.

## 3. Gestionar y Categorizar Movimientos 🔖

Para ver todo tu historial y corregir detalles:

1.  Navega a la página **Movimientos**.
2.  Verás una tabla completa tipo Excel (AgGrid).
3.  **Filtrado**: Usa los filtros en las cabeceras de columna (Fecha, Importe, Descripción) para encontrar transacciones específicas.
4.  **Edición**:
    *   Haz doble clic en una celda de la columna **Categoría** para cambiarla.
    *   Puedes editar también el **Ticker** (para inversiones) o el tipo de **Movimiento**.
5.  Los cambios se pueden guardar (dependiendo de la configuración, puede requerir un botón de confirmación o ser automático si se implementa así, revisa los botones de acción disponibles).

## 4. Importar Inversiones 📈

Para que el sistema rastree tu patrimonio en bolsa/cripto:

1.  Ve a **Importar Valores**.
2.  Selecciona la entidad (ej. `INDEXA`, `DEGIRO`, `COINBASE`).
3.  Sube el fichero de movimientos/operaciones de esa entidad.
4.  El sistema procesará **Compras**, **Ventas** y **Dividendos**.
    *   *Importante*: Asegúrate de que el campo "Ticker" se identifique correctamente para que luego la app pueda buscar el precio actual en Yahoo Finance.

## 5. Analizar tu Situación Financiera 📊

La joya de la corona es la página **Resumen Mensualizado**.

*   **Filtros**: Selecciona el "Periodo de análisis" (ej. `YTD` para lo que va de año, o `2Y` para los últimos 2 años) y la frecuencia (`Mensual` o `Anual`).
*   **Bloques de Información**:
    *   **Efectivo**: Evolución de tus saldos en cuentas corrientes.
    *   **Valores**: Evolución del valor de mercado de tus inversiones.
    *   **Ingresos vs Gastos**: Tabla detallada de entradas y salidas.
    *   **Métricas**: Tasa de ahorro, ahorro líquido total, peso de los gastos fijos.
    *   **Resumen Patrimonial**: Tu **Patrimonio Neto** (Activos - Deudas) y su incremento mes a mes.

## 6. Radar de Empresas 📡

Herramienta de análisis para inversores individuales.

1.  Navega a **Radar**.
2.  Escribe el **Ticker** de una empresa (ej. `ITX.MC` para Inditex, `AAPL` para Apple).
3.  La app descarga datos en tiempo real y muestra:
    *   **Semáforo de Valoración**: Ratios clave (PER, Yield) comparados con umbrales ideales.
    *   **Gráfico Radar**: Perfil visual de la calidad de la inversión.
    *   **Histórico**: Gráficos de precio, velas y dividendos.

## Preguntas Frecuentes

**¿Dónde están mis datos?**
En la carpeta del proyecto, en un archivo llamado `finanzas.db`. Puedes hacer una copia de seguridad copiando ese archivo.

**¿Qué pasa si me equivoco al importar?**
Puedes ir a la página de Movimientos, buscar las transacciones erróneas y (si la funcionalidad de borrado está habilitada en tu versión) eliminarlas, o borrarlas directamente de la BBDD con un gestor SQLite externo.

**¿Cómo añado una nueva categoría?**
Simplemente escríbela en la celda de categoría al editar un movimiento. El sistema la recordará para el futuro.
