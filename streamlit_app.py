import streamlit as st
from src.styles import get_monarch_css, COLORS, get_section_header_html, vertical_space

# para arrancar en terminal
# Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process
# .\.venv\Scripts\Activate.ps1
# streamlit run streamlit_app.py

st.set_page_config(
    page_title="Finanzas Personales",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Aplicar estilos globales Monarch Money
st.markdown(get_monarch_css(), unsafe_allow_html=True)

# Header minimalista
st.markdown(f'''
<div style="
    display: flex;
    align-items: center;
    gap: 1rem;
    margin-bottom: 2rem;
    padding-bottom: 1.5rem;
    border-bottom: 1px solid {COLORS["card_border"]};
">
    <div style="
        background: linear-gradient(135deg, {COLORS["primary"]} 0%, {COLORS["primary_light"]} 100%);
        border-radius: 12px;
        padding: 0.75rem;
        display: flex;
        align-items: center;
        justify-content: center;
    ">
        <span style="font-size: 1.75rem;">💰</span>
    </div>
    <div>
        <h1 style="margin: 0 !important; font-size: 1.75rem !important;">Finanzas Personales</h1>
        <p style="color: {COLORS["text_muted"]}; margin: 0.25rem 0 0 0; font-size: 0.875rem;">
            Tu centro de control financiero
        </p>
    </div>
</div>
''', unsafe_allow_html=True)

# Cards de navegación principal
st.markdown(get_section_header_html(
    "Panel de Control",
    "Accede a todas las herramientas desde aquí",
    "🏠"
), unsafe_allow_html=True)

# Grid de cards de navegación
col1, col2, col3 = st.columns(3)

with col1:
    st.markdown(f'''
    <div class="monarch-card" style="height: 180px; cursor: pointer;">
        <div style="display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem;">
            <span style="font-size: 1.5rem;">📥</span>
            <h3 style="margin: 0; font-size: 1rem; color: {COLORS["text_primary"]};">Importar Extracto</h3>
        </div>
        <p style="color: {COLORS["text_muted"]}; font-size: 0.875rem; line-height: 1.5;">
            Importa movimientos bancarios desde extractos PDF o Excel de tus entidades financieras.
        </p>
    </div>
    ''', unsafe_allow_html=True)

with col2:
    st.markdown(f'''
    <div class="monarch-card" style="height: 180px; cursor: pointer;">
        <div style="display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem;">
            <span style="font-size: 1.5rem;">📈</span>
            <h3 style="margin: 0; font-size: 1rem; color: {COLORS["text_primary"]};">Importar Valores</h3>
        </div>
        <p style="color: {COLORS["text_muted"]}; font-size: 0.875rem; line-height: 1.5;">
            Carga tu cartera de inversiones incluyendo acciones, fondos y criptomonedas.
        </p>
    </div>
    ''', unsafe_allow_html=True)

with col3:
    st.markdown(f'''
    <div class="monarch-card" style="height: 180px; cursor: pointer;">
        <div style="display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem;">
            <span style="font-size: 1.5rem;">📊</span>
            <h3 style="margin: 0; font-size: 1rem; color: {COLORS["text_primary"]};">Resumen Mensual</h3>
        </div>
        <p style="color: {COLORS["text_muted"]}; font-size: 0.875rem; line-height: 1.5;">
            Dashboard completo con la evolución de tu patrimonio mes a mes.
        </p>
    </div>
    ''', unsafe_allow_html=True)

col4, col5, col6 = st.columns(3)

with col4:
    st.markdown(f'''
    <div class="monarch-card" style="height: 180px; cursor: pointer;">
        <div style="display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem;">
            <span style="font-size: 1.5rem;">📉</span>
            <h3 style="margin: 0; font-size: 1rem; color: {COLORS["text_primary"]};">Análisis Rentabilidad</h3>
        </div>
        <p style="color: {COLORS["text_muted"]}; font-size: 0.875rem; line-height: 1.5;">
            Métricas avanzadas de rendimiento: TWR, MWR, CAGR y análisis por activo.
        </p>
    </div>
    ''', unsafe_allow_html=True)

with col5:
    st.markdown(f'''
    <div class="monarch-card" style="height: 180px; cursor: pointer;">
        <div style="display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem;">
            <span style="font-size: 1.5rem;">📡</span>
            <h3 style="margin: 0; font-size: 1rem; color: {COLORS["text_primary"]};">Radar de Empresas</h3>
        </div>
        <p style="color: {COLORS["text_muted"]}; font-size: 0.875rem; line-height: 1.5;">
            Analiza cualquier empresa con métricas de Value Investing y dividendos.
        </p>
    </div>
    ''', unsafe_allow_html=True)

with col6:
    st.markdown(f'''
    <div class="monarch-card" style="height: 180px; cursor: pointer;">
        <div style="display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem;">
            <span style="font-size: 1.5rem;">🔖</span>
            <h3 style="margin: 0; font-size: 1rem; color: {COLORS["text_primary"]};">Movimientos</h3>
        </div>
        <p style="color: {COLORS["text_muted"]}; font-size: 0.875rem; line-height: 1.5;">
            Consulta y gestiona todos tus movimientos bancarios registrados.
        </p>
    </div>
    ''', unsafe_allow_html=True)

# Espaciador
st.markdown(vertical_space(2), unsafe_allow_html=True)

# Mensaje de bienvenida en card
st.markdown(f'''
<div class="section-container">
    <div style="display: flex; align-items: flex-start; gap: 1rem;">
        <div style="
            background-color: {COLORS["info_bg"]};
            border-radius: 50%;
            padding: 0.75rem;
            display: flex;
            align-items: center;
            justify-content: center;
        ">
            <span style="font-size: 1.25rem;">💡</span>
        </div>
        <div>
            <h3 style="margin: 0 0 0.5rem 0; color: {COLORS["text_primary"]};">Comienza aquí</h3>
            <p style="color: {COLORS["text_secondary"]}; margin: 0; line-height: 1.6;">
                Usa el <strong>menú lateral izquierdo</strong> para navegar entre las diferentes secciones. 
                Te recomendamos empezar importando tus extractos bancarios para tener una visión completa 
                de tu situación financiera.
            </p>
        </div>
    </div>
</div>
''', unsafe_allow_html=True)

# Footer minimalista
st.markdown(f'''
<div style="
    margin-top: 3rem;
    padding-top: 1.5rem;
    border-top: 1px solid {COLORS["card_border"]};
    text-align: center;
    color: {COLORS["text_muted"]};
    font-size: 0.75rem;
">
    Hecho con ❤️ para una mejor gestión financiera
</div>
''', unsafe_allow_html=True)
