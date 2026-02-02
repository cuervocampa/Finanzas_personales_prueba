import streamlit as st
import pandas as pd
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode

from src.import_movimientos_limpios import (
    separar_nuevos_y_duplicados,
    insertar_movimientos_desde_excel,
)
from src.importers.revolut import cargar_movimientos_revolut
from src.importers.ing import cargar_movimientos_ing
from src.importers.caixabank_bankia import cargar_movimientos_caixabank_bankia
from src.importers.bankinter_evo import cargar_movimientos_bankinter_evo
from src.importers.selfbank_bolsa import cargar_movimientos_selfbank_bolsa
from src.categorizador import sugerir_categorias
from src.importers.generica import cargar_movimientos_generica
from src.importers.pluxee import cargar_movimientos_pluxee
from src.styles import get_monarch_css, COLORS, get_section_header_html, vertical_space


from src.db import init_db, get_connection
from src.config import TABLE_MOVIMIENTOS


st.set_page_config(
    page_title="Importar Extracto | Finanzas",
    layout="wide",
    page_icon="📥",
    initial_sidebar_state="expanded"
)

# Aplicar estilos globales Monarch Money
st.markdown(get_monarch_css(), unsafe_allow_html=True)

# -------------------------------------------------------------------------
# Mapa de importadores específicos por (Entidad, Cuenta)
# -------------------------------------------------------------------------
# Clave: (ENTIDAD_NORMALIZADA, CUENTA_NORMALIZADA)
# Valor: dict con nombre descriptivo e implementación (función importadora)
IMPORTADORES_CONFIG = {
    ("REVOLUT", "Revolut JCC"): {
        "nombre": "REVOLUT - Revolut JCC",
        "func": cargar_movimientos_revolut,
    },
    ("ING", "Cuenta nómina"): {
        "nombre": "ING - Cuenta nómina",
        "func": cargar_movimientos_ing,
    },
    ("ING", "Cuenta naranja"): {
        "nombre": "ING - Cuenta naranja",
        "func": cargar_movimientos_ing,
    },
    ("ING", "Broker ING"): {
        "nombre": "ING - Broker ING",
        "func": cargar_movimientos_ing,
    },
    ("CAIXABANK", "Bankia"): {
        "nombre": "CAIXABANK - Bankia",
        "func": cargar_movimientos_caixabank_bankia,
    },
    ("BANKINTER", "Cuenta EVO"): {
        "nombre": "BANKINTER - Cuenta EVO",
        "func": cargar_movimientos_bankinter_evo,
    },
    ("SELFBANK", "Cuenta bolsa"): {
        "nombre": "SELFBANK - Cuenta bolsa",
        "func": cargar_movimientos_selfbank_bolsa,
    },
    ("GENÉRICA", "Cuenta genérica"): {
        "nombre": "GENÉRICA - Cuenta genérica",
        "func": cargar_movimientos_generica,
    },
    ("PLUXEE", "Pluxee"): {
        "nombre": "PLUXEE - Pluxee",
        "func": cargar_movimientos_pluxee,
    },
    ("MY", "Mynvestor"): {
        "nombre": "MYINVESTOR - Cuenta efectivo",
        "func": cargar_movimientos_generica,
    },
    ("MY", "VALORES"): {
        "nombre": "MYINVESTOR - Valores",
        "func": cargar_movimientos_generica,
    },
}

# -------------------------------------------------------------------------
# Funciones auxiliares
# -------------------------------------------------------------------------





def limpiar_duplicados_por_hash() -> int:
    """Elimina filas duplicadas basadas en hash_unico, manteniendo sólo
    la fila con id mínimo por cada hash_unico.

    Devuelve el número de filas eliminadas.
    """
    init_db()
    with get_connection() as conn:
        cur = conn.execute(
            f"""
            SELECT id
            FROM {TABLE_MOVIMIENTOS}
            WHERE hash_unico IS NOT NULL
              AND id NOT IN (
                SELECT MIN(id)
                FROM {TABLE_MOVIMIENTOS}
                WHERE hash_unico IS NOT NULL
                GROUP BY hash_unico
              )
            """
        )
        rows = cur.fetchall()
        ids_a_eliminar = [row["id"] for row in rows]

        if not ids_a_eliminar:
            return 0

        conn.executemany(
            f"DELETE FROM {TABLE_MOVIMIENTOS} WHERE id = ?",
            [(i,) for i in ids_a_eliminar],
        )

    return len(ids_a_eliminar)


def insertar_en_bd(df: pd.DataFrame):
    """Inserta el DataFrame ya normalizado en la tabla movimientos.

    Aquí asumimos que df ya tiene las columnas correctas (incluyendo hash_unico).
    Sólo inserta, nunca actualiza registros existentes.
    """
    cols = [
        "fecha",
        "cuenta",
        "entidad",
        "descripcion",
        "importe",
        "saldo",
        "ticker",
        "movimiento",
        "categoria",
        "anio",
        "mes",
        "dia_semana",
        "tipo_operacion",
        "hash_unico",
    ]

    df = df[cols].copy()

    # Convertimos fecha a texto ISO 'YYYY-MM-DD' para evitar el warning de sqlite3
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.strftime("%Y-%m-%d")

    # Sanity check: asegurar que no hay importes nulos
    if df["importe"].isna().any():
        raise ValueError("Hay filas con importe nulo al intentar insertar en la BBDD.")

    # ⚠️ Convertir TODOS los dtypes a object y reemplazar nulos por None
    # Esto evita que queden valores <NA> (NAType) que sqlite no sabe manejar
    df = df.astype(object).where(pd.notna(df), None)

    placeholders = ", ".join(["?"] * len(cols))
    colnames_sql = ", ".join(cols)

    with get_connection() as conn:
        conn.executemany(
            f"""
            INSERT INTO {TABLE_MOVIMIENTOS}
            ({colnames_sql})
            VALUES ({placeholders})
            """,
            df.itertuples(index=False, name=None),
        )



def get_importador_for(entidad: str, cuenta: str):
    """Devuelve la configuración de importador para una entidad+cuenta.

    Busca en IMPORTADORES_CONFIG de forma insensible a mayúsculas/minúsculas.
    """
    if entidad is None or cuenta is None:
        return None

    # 1. Intento exacto
    if (entidad, cuenta) in IMPORTADORES_CONFIG:
        return IMPORTADORES_CONFIG[(entidad, cuenta)]

    # 2. Búsqueda case-insensitive
    ent_norm = str(entidad).strip().upper()
    cta_norm = str(cuenta).strip().upper()

    for (k_ent, k_cta), v in IMPORTADORES_CONFIG.items():
        if str(k_ent).strip().upper() == ent_norm and str(k_cta).strip().upper() == cta_norm:
            return v

    return None


def obtener_categorias_existentes() -> list[str]:
    """Devuelve la lista de categorías distintas existentes en la BBDD."""
    init_db()
    with get_connection() as conn:
        df_cat = pd.read_sql_query(
            f"""
            SELECT DISTINCT categoria
            FROM {TABLE_MOVIMIENTOS}
            WHERE categoria IS NOT NULL
              AND categoria <> ''
            ORDER BY categoria
            """,
            conn,
        )

    if df_cat.empty:
        return []

    categorias = df_cat["categoria"].dropna().astype(str).tolist()
    return categorias


# -------------------------------------------------------------------------
# Main
# -------------------------------------------------------------------------


def main():
    # Header profesional
    st.markdown(f'''
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; color: {COLORS["text_primary"]};">📥 Importar Extracto</h1>
        <p style="color: {COLORS["text_muted"]}; margin: 0.25rem 0 0 0;">
            Importa movimientos bancarios desde extractos PDF o Excel
        </p>
    </div>
    ''', unsafe_allow_html=True)

    st.markdown(f'''
    <div class="section-container" style="margin-bottom: 1.5rem;">
        <h3 style="margin: 0 0 0.75rem 0; color: {COLORS["text_primary"]};">📋 Pasos del proceso</h3>
        <ul style="color: {COLORS["text_secondary"]}; margin: 0; padding-left: 1.5rem; line-height: 1.8;">
            <li><strong>Paso 0</strong>: Inicializar la BBDD desde el archivo histórico (solo la primera vez)</li>
            <li><strong>Paso 1</strong>: Seleccionar el importador (Entidad + Cuenta)</li>
            <li><strong>Paso 2</strong>: Subir archivo y normalizar</li>
            <li><strong>Paso 3</strong>: Revisar y guardar en la BBDD</li>
        </ul>
    </div>
    ''', unsafe_allow_html=True)

    # Asegurarnos de que la BBDD está inicializada
    init_db()

    # ---------------------------------------------------------------------
    # PASO 0: Inicializar BBDD desde Movimientos_limpios.xlsx + limpiar duplicados
    # ---------------------------------------------------------------------
    with st.expander(
        "Paso 0 (avanzado): Inicializar BBDD y limpiar duplicados", expanded=False
    ):
        st.warning(
            """
            ⚠️ **Uso puntual / avanzado**

            - El botón de **crear/actualizar BBDD desde `Movimientos_limpios.xlsx`**
              está pensado para la **primera carga masiva** desde el archivo histórico.
            - No es necesario usarlo en el día a día.
            - El botón de **limpiar duplicados** elimina filas repetidas basadas en `hash_unico`,
              útil si en el pasado se importó el mismo fichero varias veces.
            """
        )

        col1, col2 = st.columns(2)

        with col1:
            if st.button("Crear / actualizar BBDD desde Movimientos_limpios.xlsx"):
                try:
                    insertar_movimientos_desde_excel()
                    st.success(
                        "Proceso de importación inicial ejecutado. "
                        "Revisa la página 'Movimientos' para comprobar el resultado."
                    )
                except Exception as e:
                    st.error(f"Error al ejecutar la importación inicial: {e}")

        with col2:
            if st.button("Limpiar duplicados (basado en hash_unico)"):
                try:
                    eliminados = limpiar_duplicados_por_hash()
                    if eliminados == 0:
                        st.info("No se han encontrado duplicados a eliminar.")
                    else:
                        st.success(f"Se han eliminado {eliminados} filas duplicadas.")
                except Exception as e:
                    st.error(f"Error al limpiar duplicados: {e}")

    st.markdown("---")

    # ---------------------------------------------------------------------
    # PASO 1: Seleccionar importador lógico (Entidad + Cuenta)
    # ---------------------------------------------------------------------
    st.subheader("Paso 1: Seleccionar importador (Entidad + Cuenta)")

    # Crear DataFrame directamente desde IMPORTADORES_CONFIG
    config_data = [{"entidad": k[0], "cuenta": k[1]} for k in IMPORTADORES_CONFIG.keys()]
    df_importadores = pd.DataFrame(config_data)
    
    # Ordenar por entidad y cuenta
    df_importadores = df_importadores.sort_values(["entidad", "cuenta"]).reset_index(drop=True)

    selected_entidad = None
    selected_cuenta = None
    importador_config = None

    # Crear etiquetas tipo "Entidad – Cuenta"
    opciones = [
        f"{row.entidad} – {row.cuenta}" for _, row in df_importadores.iterrows()
    ]

    opcion_elegida = st.selectbox(
        "Selecciona un importador:",
        opciones,
        index=0,
    )

    # Recuperar entidad y cuenta a partir de la opción elegida
    idx = opciones.index(opcion_elegida)
    selected_entidad = df_importadores.iloc[idx]["entidad"]
    selected_cuenta = df_importadores.iloc[idx]["cuenta"]

    st.info(
        f"Importador lógico seleccionado:\n\n"
        f"- **Entidad**: {selected_entidad}\n"
        f"- **Cuenta**: {selected_cuenta}"
    )

    # Determinar qué función importadora se usará
    importador_config = get_importador_for(selected_entidad, selected_cuenta)
    if importador_config is None:
        st.error(
            "⚠️ No hay ningún importador específico configurado para esta "
            "combinación de Entidad + Cuenta.\n\n"
            "Configura un importador en el código (diccionario IMPORTADORES_CONFIG) "
            "antes de poder continuar con el Paso 2."
        )
    else:
        st.success(f"Importador asociado: **{importador_config['nombre']}**")

    # Si no hay importador configurado, no permitimos continuar
    if importador_config is None:
        st.stop()

    st.markdown("---")

    # ---------------------------------------------------------------------
    # PASO 2: Subir archivo de extracto y normalizar
    # ---------------------------------------------------------------------
    st.subheader("Paso 2: Subir archivo de extracto")

    uploaded_file = st.file_uploader(
        "Selecciona un archivo de extracto (Excel o CSV) para el importador seleccionado",
        type=["xlsx", "xls", "csv"],
    )

    if uploaded_file is None:
        st.info("Sube un archivo para continuar con la importación.")
        return

    st.success(f"Archivo cargado: {uploaded_file.name}")

    # Aplicar el importador específico para esta combinación Entidad + Cuenta
    st.markdown("### Normalización al formato interno de la BBDD")

    importador_func = importador_config["func"]

    try:
        df = importador_func(
            uploaded_file,
            entidad=selected_entidad,
            cuenta=selected_cuenta,
        )
    except TypeError:
        # Por si la función está definida con parámetros posicionales
        df = importador_func(uploaded_file, selected_entidad, selected_cuenta)

    st.write(f"Filas leídas tras normalizar: {len(df)}")

    if df.empty:
        st.warning("El DataFrame resultante está vacío. Nada que procesar.")
        return

    if "importe" not in df.columns:
        st.error(
            "El DataFrame normalizado no tiene columna 'importe'. Revisa el importador."
        )
        return

    # ---------------------------------------------------------------------
    # Filtrado de filas sin importe y etiquetado definitivo de entidad/cuenta
    # ---------------------------------------------------------------------
    df_sin_importe = df[df["importe"].isna()]
    if not df_sin_importe.empty:
        st.warning(
            f"Se descartarán {len(df_sin_importe)} filas por no tener importe válido."
        )
        columnas_minimas = [
            c
            for c in ["fecha", "cuenta", "entidad", "descripcion"]
            if c in df_sin_importe.columns
        ]
        if columnas_minimas:
            with st.expander("Ver algunas filas sin importe"):
                st.dataframe(df_sin_importe[columnas_minimas].head(20))

    df_validos = df[df["importe"].notna()].copy()
    st.write(f"Filas restantes tras descartar sin importe: {len(df_validos)}")

    if df_validos.empty:
        st.error("No hay filas con importe válido para procesar.")
        return

    # Para el importador GENÉRICO, la entidad y cuenta vienen en el fichero.
    # Para el resto, ya fueron asignadas correctamente por el importador.
    # No necesitamos sobrescribir nada aquí.


    # ---------------------------------------------------------------------
    # PASO 3: Separar nuevos y duplicados, revisar e insertar
    # ---------------------------------------------------------------------
    st.subheader("Paso 3: Revisar movimientos nuevos y guardar en BBDD")

    df_nuevos, df_duplicados = separar_nuevos_y_duplicados(df_validos)

    # Reseteamos índices para poder usar un identificador sencillo de fila
    df_nuevos = df_nuevos.reset_index(drop=True)
    df_duplicados = df_duplicados.reset_index(drop=True)

    # Aseguramos que 'categoria' está realmente "vacía" donde toque
    # para que el motor de sugerencias la rellene.
    if not df_nuevos.empty:
        if "categoria" not in df_nuevos.columns:
            df_nuevos["categoria"] = pd.NA
        else:
            # convertimos cadenas vacías o sólo espacios en NA
            df_nuevos["categoria"] = (
                df_nuevos["categoria"]
                .astype("string")
                .str.strip()
                .replace("", pd.NA)
            )

    # ▶ Aplicar motor de sugerencias de categoría
    if not df_nuevos.empty:
        df_nuevos = sugerir_categorias(df_nuevos)

        n_con_cat = df_nuevos["categoria"].notna().sum()
        n_hist = (
            (df_nuevos["origen_sugerencia"] == "historial").sum()
            if "origen_sugerencia" in df_nuevos.columns
            else 0
        )
        n_regla = (
            (df_nuevos["origen_sugerencia"] == "regla").sum()
            if "origen_sugerencia" in df_nuevos.columns
            else 0
        )

        st.info(
            f"""
            Sugerencias de categoría en movimientos NUEVOS:
            - Total nuevos: {len(df_nuevos)}
            - Con categoría sugerida: {n_con_cat}
              · Por historial: {n_hist}
              · Por reglas: {n_regla}
            """
        )


    st.info(
        f"""
        Resumen respecto a la base de datos:
        - Movimientos con importe válido en el archivo: {len(df_validos)}
        - Movimientos **NUEVOS** (no estaban en BBDD): {len(df_nuevos)}
        - Movimientos **DUPLICADOS** (ya existían en BBDD): {len(df_duplicados)}
        """
    )

    # Listado de categorías existentes en la BBDD (ayuda para el usuario)
    categorias_existentes = obtener_categorias_existentes()
    if categorias_existentes:
        categorias_existentes = sorted(
            set(categorias_existentes), key=lambda x: x.lower()
        )
    else:
        categorias_existentes = []

    # 📌 Mantener categorías añadidas en esta sesión (no están aún en BBDD)
    if "categorias_extra" not in st.session_state:
        st.session_state["categorias_extra"] = []

    # Lista completa de categorías disponibles en la UI (BBDD + sesión)
    categorias_sesion = categorias_existentes + st.session_state["categorias_extra"]
    categorias_sesion = (
        sorted(set(categorias_sesion), key=lambda x: x.lower())
        if categorias_sesion
        else []
    )

    st.markdown("**Categorías existentes / disponibles (ayuda):**")
    if categorias_sesion:
        n_cols = 5
        cols_cat = st.columns(n_cols)

        n = len(categorias_sesion)
        chunk_size = (n + n_cols - 1) // n_cols  # reparto equilibrado

        for col_idx in range(n_cols):
            start = col_idx * chunk_size
            end = start + chunk_size
            chunk = categorias_sesion[start:end]
            with cols_cat[col_idx]:
                for cat in chunk:
                    st.markdown(
                        f"""
                        <div style="
                            font-size:0.95rem;
                            line-height:1.1;
                            margin-bottom:3px;
                        ">
                            {cat}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
    else:
        st.info(
            "Todavía no hay categorías guardadas en la base de datos. "
            "A medida que vayas asignando categorías, aparecerán aquí."
        )

    # 🔹 Bloque para añadir nuevas categorías a la lista de sugerencias (sólo sesión)
    st.markdown("**Añadir nueva categoría a la lista de sugerencias (sólo esta sesión):**")
    col_nc1, col_nc2 = st.columns([3, 1])

    with col_nc1:
        nueva_categoria = st.text_input(
            "Nueva categoría",
            key="nueva_categoria_input",
            label_visibility="collapsed",
        )
    with col_nc2:
        if st.button("Añadir categoría a la lista"):
            cat = (nueva_categoria or "").strip()
            if not cat:
                st.warning("Escribe un nombre de categoría antes de añadirla.")
            else:
                if cat in categorias_sesion:
                    st.info(f"La categoría '{cat}' ya existe en la lista.")
                else:
                    st.session_state["categorias_extra"].append(cat)
                    st.success(f"Categoría '{cat}' añadida a la lista de sugerencias.")
                    st.rerun()


    # Vista previa de NUEVOS con AgGrid (el usuario elegirá qué filas marca)
    st.markdown(
        "### Vista previa de movimientos NUEVOS "
        "(marca con la casilla de la izquierda los que quieras guardar)"
    )

    grid_response = None  # lo definimos por si no hay nuevos

    if len(df_nuevos) == 0:
        st.write("No hay movimientos nuevos que mostrar.")
    else:
        # Copia para mostrar: convertimos fecha a string y añadimos id interno
        df_nuevos_display = df_nuevos.copy()
        df_nuevos_display["fecha"] = df_nuevos_display["fecha"].astype(str)
        df_nuevos_display.insert(0, "__rowid", df_nuevos_display.index)

        gb = GridOptionsBuilder.from_dataframe(df_nuevos_display)

        gb.configure_default_column(
            filter=True,
            sortable=True,
            resizable=True,
            floatingFilter=True,
        )

        # 👉 Usamos __rowid como columna de check (si ya lo tienes hecho así, déjalo igual)
        gb.configure_column(
            "__rowid",
            header_name="",
            checkboxSelection=True,
            headerCheckboxSelection=True,
            width=40,
            filter=False,
            sortable=False,
            pinned="left",
        )

        # 👉 Columna 'categoria' editable con sugerencias (lista de sesión)
        if "categoria" in df_nuevos_display.columns:
            if categorias_sesion:
                gb.configure_column(
                    "categoria",
                    editable=True,
                    cellEditor="agRichSelectCellEditor",
                    cellEditorParams={
                        "values": categorias_sesion,
                        "filterList": True,  # la lista se va filtrando mientras escribes
                        # allowTyping no funciona como free-text en esta versión de AG Grid
                    },
                )
            else:
                # Si aún no hay categorías en la sesión, texto libre
                gb.configure_column("categoria", editable=True)


        # columnas ticker y movimiento siguen editables
        if "ticker" in df_nuevos_display.columns:
            gb.configure_column("ticker", editable=True)

        if "movimiento" in df_nuevos_display.columns:
            gb.configure_column("movimiento", editable=True)

        gb.configure_pagination(
            paginationAutoPageSize=False,
            paginationPageSize=50,
        )

        gb.configure_side_bar()

        gb.configure_selection(
            selection_mode="multiple",
            use_checkbox=True,
        )

        grid_options = gb.build()

        grid_response = AgGrid(
            df_nuevos_display,
            gridOptions=grid_options,
            update_mode=GridUpdateMode.NO_UPDATE,
            enable_enterprise_modules=True,  # ← IMPORTANTE para agRichSelectCellEditor
            height=600,
            fit_columns_on_grid_load=True,
            key="grid_nuevos",
        )

    # Vista previa opcional de duplicados
    if len(df_duplicados) > 0:
        with st.expander("Ver algunos movimientos DUPLICADOS detectados"):
            st.dataframe(df_duplicados.head(50))

    # Botón de inserción
    st.markdown("### Guardar en base de datos")

    if st.button("Guardar en base de datos (sólo movimientos NUEVOS seleccionados)"):
        if df_nuevos.empty:
            st.warning("No hay movimientos nuevos que insertar.")
        else:
            if grid_response is None:
                st.error(
                    "No se ha podido recuperar la selección de la tabla. "
                    "Recarga la página e inténtalo de nuevo."
                )
                return

            selected_rows = grid_response.get("selected_rows", None)

            # Determinamos cuántas filas hay seleccionadas, según el tipo
            if selected_rows is None:
                n_selected = 0
            elif isinstance(selected_rows, pd.DataFrame):
                n_selected = len(selected_rows)
            else:
                # asumimos lista de dicts
                n_selected = len(selected_rows)

            if n_selected == 0:
                st.warning(
                    "No has seleccionado ningún movimiento en la tabla. "
                    "Marca la casilla de la izquierda de las filas que quieras guardar."
                )
                return

            # Obtenemos los __rowid de las filas seleccionadas
            try:
                if isinstance(selected_rows, pd.DataFrame):
                    if "__rowid" not in selected_rows.columns:
                        st.error(
                            "Las filas seleccionadas no contienen la columna '__rowid'. "
                            "Prueba a recargar la página."
                        )
                        return
                    row_ids = selected_rows["__rowid"].astype(int).tolist()
                else:
                    # lista de dicts
                    row_ids = [
                        int(r["__rowid"]) for r in selected_rows if "__rowid" in r
                    ]
            except Exception:
                st.error(
                    "Error al interpretar las filas seleccionadas. "
                    "Prueba a recargar la página."
                )
                return

            if not row_ids:
                st.warning(
                    "No se han podido determinar las filas seleccionadas. "
                    "Vuelve a marcar los movimientos e inténtalo de nuevo."
                )
                return

            # Actualizar en df_nuevos la categoría, ticker y movimiento editados en el grid
            # (para que lo que se guarda en BBDD sea lo que ve el usuario)
            try:
                if isinstance(selected_rows, pd.DataFrame):
                    df_selected = selected_rows
                else:
                    df_selected = pd.DataFrame(selected_rows)

                if "__rowid" in df_selected.columns:
                    for _, row in df_selected.iterrows():
                        rid = int(row["__rowid"])
                        if rid not in row_ids:
                            continue

                        for col in ["categoria", "ticker", "movimiento"]:
                            if col in df_nuevos.columns and col in df_selected.columns:
                                df_nuevos.at[rid, col] = row[col]
            except Exception as e:
                st.error(
                    f"Error al actualizar los campos editados desde la tabla: {e}"
                )
                return

            df_a_insertar = df_nuevos.loc[row_ids].copy()

            if df_a_insertar.empty:
                st.warning("No hay movimientos seleccionados para insertar.")
                return

            try:
                insertar_en_bd(df_a_insertar)
                st.success(
                    f"Se han insertado {len(df_a_insertar)} movimientos nuevos en la base de datos."
                )
            except Exception as e:
                st.error(f"Error al insertar en la base de datos: {e}")


if __name__ == "__main__":
    main()
