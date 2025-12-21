import io

import streamlit as st
import pandas as pd
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode

from src.db import get_connection, init_db
from src.config import TABLE_MOVIMIENTOS
from src.styles import get_monarch_css, COLORS, get_section_header_html, vertical_space


st.set_page_config(
    page_title="Movimientos | Finanzas",
    layout="wide",
    page_icon="🔖",
    initial_sidebar_state="expanded"
)

# Aplicar estilos globales Monarch Money
st.markdown(get_monarch_css(), unsafe_allow_html=True)


def cargar_movimientos_df() -> pd.DataFrame:
    """
    Carga todos los movimientos desde la BBDD en un DataFrame.
    """
    init_db()  # por si acaso, asegura que la tabla existe

    with get_connection() as conn:
        df = pd.read_sql_query(
            f"SELECT * FROM {TABLE_MOVIMIENTOS} ORDER BY fecha DESC, id DESC",
            conn,
        )

    return df


def eliminar_movimientos_por_id(ids: list[int]) -> int:
    """
    Elimina de la tabla de movimientos todas las filas cuyo id esté en la lista ids.
    Devuelve el número de filas eliminadas.
    """
    if not ids:
        return 0

    init_db()
    with get_connection() as conn:
        conn.executemany(
            f"DELETE FROM {TABLE_MOVIMIENTOS} WHERE id = ?",
            [(int(i),) for i in ids],
        )

    return len(ids)


def actualizar_campos_editables(df_original: pd.DataFrame, df_editado: pd.DataFrame) -> int:
    """
    Actualiza en la BBDD los campos ticker, movimiento y categoria
    para las filas cuyo id esté en df_editado y que hayan cambiado.

    Devuelve el número de filas actualizadas.
    """
    if df_editado.empty:
        return 0

    # Nos quedamos solo con las columnas relevantes
    cols_edit = ["id", "ticker", "movimiento", "categoria"]
    df_edit = df_editado.copy()
    faltan = [c for c in cols_edit if c not in df_edit.columns]
    if faltan:
        # Si falta alguna columna clave, no hacemos nada
        return 0

    df_edit = df_edit[cols_edit].copy()

    # Original: mismas columnas, pero filtrado a ids presentes en df_edit
    df_orig = df_original.copy()
    if "id" not in df_orig.columns:
        return 0

    df_orig = df_orig[cols_edit].copy()
    df_orig = df_orig[df_orig["id"].isin(df_edit["id"])]

    # Unimos por id para comparar
    merged = df_orig.merge(df_edit, on="id", suffixes=("_orig", "_edit"))

    # Función auxiliar para comparar con NaN/None
    def _changed(col: str) -> pd.Series:
        o = merged[f"{col}_orig"]
        e = merged[f"{col}_edit"]
        # Distintos si (uno es NaN y otro no) o (ambos no NaN y valor distinto)
        return (~o.eq(e)) & ~(o.isna() & e.isna())

    mask_ticker = _changed("ticker")
    mask_mov = _changed("movimiento")
    mask_cat = _changed("categoria")

    mask_any = mask_ticker | mask_mov | mask_cat

    cambios = merged.loc[mask_any, ["id", "ticker_edit", "movimiento_edit", "categoria_edit"]]

    if cambios.empty:
        return 0

    registros = cambios.to_dict(orient="records")

    init_db()
    with get_connection() as conn:
        for row in registros:
            conn.execute(
                f"""
                UPDATE {TABLE_MOVIMIENTOS}
                SET ticker = ?,
                    movimiento = ?,
                    categoria = ?
                WHERE id = ?
                """,
                (
                    row["ticker_edit"],
                    row["movimiento_edit"],
                    row["categoria_edit"],
                    int(row["id"]),
                ),
            )

    return len(registros)


def mostrar_tabla_aggrid(df: pd.DataFrame):
    """
    Muestra el DataFrame en un AgGrid con filtros, ordenación y paginación.
    Devuelve:
        - df_mostrado: DataFrame con los datos tal como se ven en la tabla (tras filtros y EDICIONES).
        - selected_ids: lista de ids (columna 'id') de las filas seleccionadas.
    """
    st.subheader("Tabla de movimientos")

    # Filtro rápido
    quick_filter = st.text_input("Filtro rápido (busca en todas las columnas):", "")

    # Configuración de AgGrid
    gb = GridOptionsBuilder.from_dataframe(df)

    # Configuración por defecto de columnas
    gb.configure_default_column(
        filter=True,
        sortable=True,
        resizable=True,
        floatingFilter=True,  # pequeño filtro bajo el encabezado
    )

    # Hacemos ticker, movimiento y categoria editables
    for col in ["ticker", "movimiento", "categoria"]:
        if col in df.columns:
            gb.configure_column(col, editable=True)

    # Paginación
    gb.configure_pagination(
        paginationAutoPageSize=False,
        paginationPageSize=50,
    )

    # Barra lateral con herramientas de filtro/ordenación
    gb.configure_side_bar()

    # Selección múltiple (para borrar/exportar lo seleccionado)
    gb.configure_selection(
        selection_mode="multiple",
        use_checkbox=True,
    )

    # Filtro rápido global
    if quick_filter:
        gb.configure_grid_options(quickFilterText=quick_filter)

    grid_options = gb.build()

    grid_response = AgGrid(
        df,
        gridOptions=grid_options,
        update_mode=GridUpdateMode.MODEL_CHANGED,  # <- recoge ediciones
        enable_enterprise_modules=False,
        height=600,
        fit_columns_on_grid_load=True,
        key="grid_movimientos",
    )

    # Datos tal como se ven en el grid (tras filtros Y EDICIONES)
    data_grid = grid_response.get("data", None)
    if isinstance(data_grid, pd.DataFrame):
        df_mostrado = data_grid
    else:
        df_mostrado = pd.DataFrame(data_grid) if data_grid is not None else df

    # Filas seleccionadas
    selected_rows = grid_response.get("selected_rows", None)
    selected_ids: list[int] = []

    if selected_rows is not None:
        if isinstance(selected_rows, pd.DataFrame):
            if "id" in selected_rows.columns:
                selected_ids = [int(x) for x in selected_rows["id"].tolist()]
        else:
            # asumimos lista de dicts
            for row in selected_rows:
                if isinstance(row, dict) and "id" in row:
                    selected_ids.append(int(row["id"]))

    return df_mostrado, selected_ids


def main():
    # Header profesional
    st.markdown(f'''
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; color: {COLORS["text_primary"]};">🔖 Movimientos</h1>
        <p style="color: {COLORS["text_muted"]}; margin: 0.25rem 0 0 0;">
            Consulta, edita y gestiona todos tus movimientos bancarios
        </p>
    </div>
    ''', unsafe_allow_html=True)

    st.markdown(f'''
    <div class="section-container" style="margin-bottom: 1.5rem;">
        <p style="color: {COLORS["text_secondary"]}; margin: 0; line-height: 1.8;">
            Usa el <strong>filtro rápido</strong> para buscar en todas las columnas, 
            o los filtros individuales de cada columna (icono de embudo). 
            Puedes <strong>editar ticker, movimiento y categoría</strong> directamente en la tabla (doble click en la celda).
        </p>
    </div>
    ''', unsafe_allow_html=True)

    df = cargar_movimientos_df()

    if df.empty:
        st.warning(
            "No hay movimientos en la base de datos. "
            "Importa primero algún extracto desde la página 'Importar extracto'."
        )
        return

    # df_mostrado incluye los cambios que el usuario haga en el grid
    df_mostrado, selected_ids = mostrar_tabla_aggrid(df)

    st.markdown("---")

    col1, col2, col3 = st.columns(3)

    # Botón para eliminar movimientos seleccionados
    with col1:
        st.markdown("### Operaciones sobre selección")
        if st.button("Eliminar seleccionados de la BBDD"):
            if not selected_ids:
                st.warning(
                    "No hay ninguna fila seleccionada. "
                    "Marca las filas con la casilla de la izquierda."
                )
            else:
                num = eliminar_movimientos_por_id(selected_ids)
                st.success(f"Se han eliminado {num} movimientos de la base de datos.")
                st.rerun()

    # Botón para guardar cambios en ticker/movimiento/categoría
    with col2:
        st.markdown("### Edición de campos")
        if st.button("Guardar cambios (ticker, movimiento, categoría)"):
            num_upd = actualizar_campos_editables(df_original=df, df_editado=df_mostrado)
            if num_upd == 0:
                st.info("No se han detectado cambios en ticker/movimiento/categoría.")
            else:
                st.success(f"Se han actualizado {num_upd} movimientos en la base de datos.")
                st.rerun()

    # Botón para exportar a Excel la vista filtrada
    with col3:
        st.markdown("### Exportar")
        # Exportamos lo que se está viendo (df_mostrado)
        excel_buffer = io.BytesIO()
        df_mostrado.to_excel(excel_buffer, index=False, sheet_name="Movimientos")
        excel_buffer.seek(0)

        st.download_button(
            "Exportar a Excel (vista filtrada)",
            data=excel_buffer,
            file_name="movimientos.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


if __name__ == "__main__":
    main()
