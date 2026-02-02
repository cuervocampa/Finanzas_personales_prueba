"""
Módulo de estilos CSS globales inspirados en Monarch Money.
Proporciona un diseño minimalista y profesional para toda la aplicación.
"""

# Paleta de colores Monarch Money
COLORS = {
    # Fondos
    "background": "#F7F9FC",
    "card_bg": "#FFFFFF",
    "card_border": "#E8ECF2",
    
    # Texto
    "text_primary": "#1B4965",
    "text_secondary": "#5A6C7D",
    "text_muted": "#8B9CAB",
    
    # Accent colors
    "primary": "#1B4965",
    "primary_hover": "#2C5F7C",
    "primary_light": "#3A7CA5",
    
    # Estados
    "success": "#059669",
    "success_bg": "#ECFDF5",
    "danger": "#DC2626",
    "danger_bg": "#FEF2F2",
    "warning": "#D97706",
    "warning_bg": "#FFFBEB",
    "info": "#0284C7",
    "info_bg": "#F0F9FF",
    
    # Gráficos
    "chart_blue": "#2563EB",
    "chart_green": "#10B981",
    "chart_amber": "#F59E0B",
    "chart_purple": "#8B5CF6",
    "chart_pink": "#EC4899",
    "chart_gray": "#6B7280",
}

# Tipografía
FONT_FAMILY = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"

def get_monarch_css():
    """
    Retorna el CSS completo para estilizar la app como Monarch Money.
    """
    return f'''
    <style>
        /* ============================================= */
        /* IMPORTS Y CONFIGURACIÓN BASE                 */
        /* ============================================= */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
        
        /* ============================================= */
        /* OCULTAR ELEMENTOS DEFAULT DE STREAMLIT       */
        /* ============================================= */
        #MainMenu {{visibility: hidden;}}
        footer {{visibility: hidden;}}
        header {{visibility: hidden;}}
        .stDeployButton {{display: none !important;}}
        [data-testid="stToolbar"] {{display: none !important;}}
        .viewerBadge_container__1QSob {{display: none !important;}}
        
        /* ============================================= */
        /* ESTILOS GENERALES DE LA APP                  */
        /* ============================================= */
        .stApp {{
            background-color: {COLORS["background"]};
            font-family: {FONT_FAMILY};
        }}
        
        /* Contenedor principal */
        .main .block-container {{
            padding: 2rem 3rem !important;
            max-width: 1400px;
        }}
        
        /* ============================================= */
        /* TIPOGRAFÍA                                   */
        /* ============================================= */
        html, body, [class*="css"] {{
            font-family: {FONT_FAMILY};
        }}
        
        h1 {{
            color: {COLORS["text_primary"]} !important;
            font-weight: 700 !important;
            font-size: 2rem !important;
            margin-bottom: 0.5rem !important;
            letter-spacing: -0.02em;
        }}
        
        h2 {{
            color: {COLORS["text_primary"]} !important;
            font-weight: 600 !important;
            font-size: 1.5rem !important;
            margin-top: 2rem !important;
            margin-bottom: 1rem !important;
            letter-spacing: -0.01em;
        }}
        
        h3 {{
            color: {COLORS["text_primary"]} !important;
            font-weight: 600 !important;
            font-size: 1.125rem !important;
            margin-bottom: 0.75rem !important;
        }}
        
        p, span, label, .stMarkdown {{
            color: {COLORS["text_secondary"]};
            line-height: 1.6;
        }}
        
        /* ============================================= */
        /* CARDS Y CONTAINERS                           */
        /* ============================================= */
        .monarch-card {{
            background-color: {COLORS["card_bg"]};
            border: 1px solid {COLORS["card_border"]};
            border-radius: 12px;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06), 0 1px 2px rgba(0, 0, 0, 0.04);
            padding: 1.5rem;
            margin-bottom: 1rem;
            transition: box-shadow 0.2s ease;
        }}
        
        .monarch-card:hover {{
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08), 0 2px 4px rgba(0, 0, 0, 0.04);
        }}
        
        /* Contenedor de sección */
        .section-container {{
            background-color: {COLORS["card_bg"]};
            border: 1px solid {COLORS["card_border"]};
            border-radius: 16px;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
            padding: 1.75rem;
            margin: 1rem 0;
        }}
        
        /* ============================================= */
        /* MÉTRICAS (st.metric)                         */
        /* ============================================= */
        [data-testid="stMetricValue"] {{
            font-family: {FONT_FAMILY};
            font-weight: 600;
            font-size: 1.75rem !important;
            color: {COLORS["text_primary"]} !important;
        }}
        
        [data-testid="stMetricLabel"] {{
            font-family: {FONT_FAMILY};
            font-size: 0.875rem !important;
            color: {COLORS["text_muted"]} !important;
            font-weight: 500;
            text-transform: none;
        }}
        
        [data-testid="stMetricDelta"] {{
            font-family: {FONT_FAMILY};
            font-size: 0.8rem !important;
        }}
        
        /* Card para métricas */
        .metric-card {{
            background: linear-gradient(135deg, {COLORS["card_bg"]} 0%, #F8FAFC 100%);
            border: 1px solid {COLORS["card_border"]};
            border-radius: 12px;
            padding: 1.25rem;
            text-align: center;
        }}
        
        /* ============================================= */
        /* BOTONES                                      */
        /* ============================================= */
        .stButton > button {{
            background-color: {COLORS["primary"]} !important;
            color: white !important;
            border: none !important;
            border-radius: 8px !important;
            padding: 0.625rem 1.25rem !important;
            font-weight: 500 !important;
            font-family: {FONT_FAMILY} !important;
            font-size: 0.875rem !important;
            transition: all 0.2s ease !important;
            box-shadow: 0 1px 2px rgba(27, 73, 101, 0.1) !important;
        }}
        
        .stButton > button:hover {{
            background-color: {COLORS["primary_hover"]} !important;
            box-shadow: 0 4px 12px rgba(27, 73, 101, 0.25) !important;
            transform: translateY(-1px);
        }}
        
        .stButton > button:active {{
            transform: translateY(0px);
            box-shadow: 0 1px 2px rgba(27, 73, 101, 0.1) !important;
        }}
        
        /* Botón secundario (outline) */
        .stButton > button[kind="secondary"] {{
            background-color: transparent !important;
            color: {COLORS["primary"]} !important;
            border: 1px solid {COLORS["primary"]} !important;
        }}
        
        /* ============================================= */
        /* INPUTS Y FORMULARIOS                         */
        /* ============================================= */
        .stTextInput > div > div > input,
        .stNumberInput > div > div > input,
        .stDateInput > div > div > input {{
            border: 1px solid {COLORS["card_border"]} !important;
            border-radius: 8px !important;
            padding: 0.625rem 0.875rem !important;
            font-family: {FONT_FAMILY} !important;
            font-size: 0.875rem !important;
            transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
        }}
        
        .stTextInput > div > div > input:focus,
        .stNumberInput > div > div > input:focus {{
            border-color: {COLORS["primary"]} !important;
            box-shadow: 0 0 0 3px rgba(27, 73, 101, 0.1) !important;
        }}
        
        /* Select boxes */
        .stSelectbox > div > div {{
            border: 1px solid {COLORS["card_border"]} !important;
            border-radius: 8px !important;
        }}
        
        [data-baseweb="select"] {{
            border-radius: 8px !important;
        }}
        
        /* File uploader */
        .stFileUploader > div {{
            border: 2px dashed {COLORS["card_border"]} !important;
            border-radius: 12px !important;
            padding: 1.5rem !important;
            transition: border-color 0.2s ease !important;
        }}
        
        .stFileUploader > div:hover {{
            border-color: {COLORS["primary"]} !important;
        }}
        
        /* Labels */
        .stTextInput > label,
        .stNumberInput > label,
        .stSelectbox > label,
        .stMultiSelect > label,
        .stDateInput > label {{
            color: {COLORS["text_primary"]} !important;
            font-weight: 500 !important;
            font-size: 0.875rem !important;
            margin-bottom: 0.375rem !important;
        }}
        
        /* ============================================= */
        /* TABLAS Y DATAFRAMES                          */
        /* ============================================= */
        .stDataFrame {{
            border: 1px solid {COLORS["card_border"]} !important;
            border-radius: 12px !important;
            overflow: hidden;
        }}
        
        .stDataFrame > div {{
            border-radius: 12px !important;
        }}
        
        /* AgGrid customization */
        .ag-theme-streamlit {{
            --ag-header-background-color: {COLORS["background"]};
            --ag-header-foreground-color: {COLORS["text_primary"]};
            --ag-odd-row-background-color: #FAFBFC;
            --ag-row-hover-color: rgba(27, 73, 101, 0.04);
            --ag-border-color: {COLORS["card_border"]};
            --ag-font-family: {FONT_FAMILY};
            --ag-font-size: 13px;
            border-radius: 12px !important;
            overflow: hidden;
        }}
        
        /* ============================================= */
        /* SIDEBAR                                      */
        /* ============================================= */
        [data-testid="stSidebar"] {{
            background-color: {COLORS["card_bg"]} !important;
            border-right: 1px solid {COLORS["card_border"]};
        }}
        
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {{
            color: {COLORS["text_secondary"]};
        }}
        
        [data-testid="stSidebar"] .stButton > button {{
            width: 100%;
        }}
        
        /* Sidebar headers */
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3 {{
            color: {COLORS["text_primary"]} !important;
            font-size: 1rem !important;
            padding-top: 1rem;
            border-top: 1px solid {COLORS["card_border"]};
        }}
        
        [data-testid="stSidebar"] h1:first-of-type,
        [data-testid="stSidebar"] h2:first-of-type {{
            border-top: none;
            padding-top: 0;
        }}
        
        /* ============================================= */
        /* TABS                                         */
        /* ============================================= */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 0;
            background-color: transparent;
            border-bottom: 1px solid {COLORS["card_border"]};
        }}
        
        .stTabs [data-baseweb="tab"] {{
            padding: 0.75rem 1.25rem;
            border: none;
            background-color: transparent;
            color: {COLORS["text_muted"]};
            font-weight: 500;
            font-size: 0.875rem;
            transition: all 0.2s ease;
        }}
        
        .stTabs [data-baseweb="tab"]:hover {{
            color: {COLORS["text_primary"]};
        }}
        
        .stTabs [aria-selected="true"] {{
            color: {COLORS["primary"]} !important;
            border-bottom: 2px solid {COLORS["primary"]} !important;
            background-color: transparent !important;
        }}
        
        /* ============================================= */
        /* EXPANDERS                                    */
        /* ============================================= */
        .streamlit-expanderHeader {{
            background-color: {COLORS["card_bg"]} !important;
            border: 1px solid {COLORS["card_border"]} !important;
            border-radius: 8px !important;
            font-weight: 500;
            color: {COLORS["text_primary"]} !important;
        }}
        
        .streamlit-expanderContent {{
            border: 1px solid {COLORS["card_border"]} !important;
            border-top: none !important;
            border-radius: 0 0 8px 8px !important;
            background-color: {COLORS["card_bg"]};
        }}
        
        /* ============================================= */
        /* PROGRESS BAR                                 */
        /* ============================================= */
        .stProgress > div > div > div > div {{
            background-color: {COLORS["primary"]} !important;
            border-radius: 4px;
        }}
        
        /* ============================================= */
        /* ALERTS / MESSAGES                            */
        /* ============================================= */
        .stAlert {{
            border-radius: 8px !important;
            border-left-width: 4px !important;
        }}
        
        [data-testid="stNotificationContentSuccess"] {{
            background-color: {COLORS["success_bg"]} !important;
            border-color: {COLORS["success"]} !important;
        }}
        
        [data-testid="stNotificationContentError"] {{
            background-color: {COLORS["danger_bg"]} !important;
            border-color: {COLORS["danger"]} !important;
        }}
        
        [data-testid="stNotificationContentWarning"] {{
            background-color: {COLORS["warning_bg"]} !important;
            border-color: {COLORS["warning"]} !important;
        }}
        
        [data-testid="stNotificationContentInfo"] {{
            background-color: {COLORS["info_bg"]} !important;
            border-color: {COLORS["info"]} !important;
        }}
        
        /* ============================================= */
        /* SPINNERS                                     */
        /* ============================================= */
        .stSpinner > div {{
            border-color: {COLORS["primary"]} transparent transparent transparent !important;
        }}
        
        /* ============================================= */
        /* DIVIDERS Y ESPACIADO                         */
        /* ============================================= */
        hr {{
            border: none;
            border-top: 1px solid {COLORS["card_border"]};
            margin: 1.5rem 0;
        }}
        
        /* ============================================= */
        /* TOOLTIPS                                     */
        /* ============================================= */
        [data-testid="stTooltipIcon"] {{
            color: {COLORS["text_muted"]};
        }}
        
        /* ============================================= */
        /* RESPONSIVE                                   */
        /* ============================================= */
        @media (max-width: 768px) {{
            .main .block-container {{
                padding: 1rem 1rem !important;
            }}
            
            h1 {{
                font-size: 1.5rem !important;
            }}
            
            .monarch-card {{
                padding: 1rem;
            }}
        }}
        
        /* ============================================= */
        /* ANIMACIONES SUTILES                          */
        /* ============================================= */
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(10px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        
        .stMarkdown, .element-container {{
            animation: fadeIn 0.3s ease-out;
        }}
    </style>
    '''


def get_kpi_card_html(title: str, value: str, delta: str = None, delta_color: str = "green", icon: str = "💰"):
    """
    Genera HTML para una tarjeta de KPI estilizada.
    
    Args:
        title: Título del KPI
        value: Valor principal
        delta: Cambio/variación (opcional)
        delta_color: Color del delta ("green", "red", "gray")
        icon: Emoji o icono a mostrar
    """
    delta_colors = {
        "green": COLORS["success"],
        "red": COLORS["danger"],
        "gray": COLORS["text_muted"]
    }
    
    delta_html = ""
    if delta:
        color = delta_colors.get(delta_color, COLORS["text_muted"])
        delta_html = f'<div style="color: {color}; font-size: 0.875rem; font-weight: 500; margin-top: 0.25rem;">{delta}</div>'
    
    return f'''
    <div style="
        background: linear-gradient(135deg, {COLORS["card_bg"]} 0%, #F8FAFC 100%);
        border: 1px solid {COLORS["card_border"]};
        border-radius: 12px;
        padding: 1.25rem;
        text-align: left;
        transition: all 0.2s ease;
    ">
        <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
            <span style="font-size: 1.25rem;">{icon}</span>
            <span style="color: {COLORS["text_muted"]}; font-size: 0.75rem; font-weight: 500; text-transform: uppercase; letter-spacing: 0.05em;">{title}</span>
        </div>
        <div style="color: {COLORS["text_primary"]}; font-size: 1.5rem; font-weight: 600; font-family: {FONT_FAMILY};">{value}</div>
        {delta_html}
    </div>
    '''


def get_section_header_html(title: str, subtitle: str = None, icon: str = None):
    """
    Genera HTML para un encabezado de sección estilizado.
    """
    icon_html = f'<span style="margin-right: 0.5rem;">{icon}</span>' if icon else ''
    subtitle_html = f'<p style="color: {COLORS["text_muted"]}; font-size: 0.875rem; margin-top: 0.25rem; margin-bottom: 0;">{subtitle}</p>' if subtitle else ''
    
    return f'''
    <div style="margin-bottom: 1.5rem; padding-bottom: 1rem; border-bottom: 1px solid {COLORS["card_border"]};">
        <h2 style="color: {COLORS["text_primary"]}; font-size: 1.25rem; font-weight: 600; margin: 0; font-family: {FONT_FAMILY};">
            {icon_html}{title}
        </h2>
        {subtitle_html}
    </div>
    '''


def get_chart_theme():
    """
    Retorna la configuración del tema para gráficos Plotly coherente con Monarch Money.
    """
    return {
        "layout": {
            "font": {"family": FONT_FAMILY, "color": COLORS["text_secondary"]},
            "paper_bgcolor": COLORS["card_bg"],
            "plot_bgcolor": COLORS["card_bg"],
            "title": {
                "font": {"size": 16, "color": COLORS["text_primary"], "family": FONT_FAMILY},
                "x": 0,
                "xanchor": "left"
            },
            "xaxis": {
                "showgrid": True,
                "gridcolor": "rgba(232, 236, 242, 0.6)",
                "linecolor": COLORS["card_border"],
                "tickfont": {"size": 11, "color": COLORS["text_muted"]},
                "zeroline": False
            },
            "yaxis": {
                "showgrid": True,
                "gridcolor": "rgba(232, 236, 242, 0.6)",
                "linecolor": COLORS["card_border"],
                "tickfont": {"size": 11, "color": COLORS["text_muted"]},
                "zeroline": False
            },
            "legend": {
                "orientation": "h",
                "yanchor": "bottom",
                "y": 1.02,
                "xanchor": "left",
                "x": 0,
                "font": {"size": 11, "color": COLORS["text_secondary"]},
                "bgcolor": "rgba(255,255,255,0)"
            },
            "margin": {"l": 40, "r": 40, "t": 60, "b": 40},
            "hoverlabel": {
                "bgcolor": COLORS["card_bg"],
                "font_size": 12,
                "font_family": FONT_FAMILY,
                "bordercolor": COLORS["card_border"]
            }
        },
        "colorway": [
            COLORS["chart_blue"],
            COLORS["chart_green"],
            COLORS["chart_amber"],
            COLORS["chart_purple"],
            COLORS["chart_pink"],
            COLORS["chart_gray"]
        ]
    }


def apply_chart_theme(fig):
    """
    Aplica el tema Monarch Money a un gráfico Plotly existente.
    """
    theme = get_chart_theme()
    fig.update_layout(**theme["layout"])
    return fig


def format_currency(value: float, symbol: str = "€", decimals: int = 0) -> str:
    """Formatea un número como moneda (o solo número si symbol='')
       - Usa punto para miles.
       - Usa coma para decimales (si decimals > 0).
       - No usa notación K/M.
    """
    if value is None:
        return "—"
    try:
        # Formato estándar python: coma=miles, punto=decimal
        s = f"{value:,.{decimals}f}"
        # Invertir separadores para formato europeo (ES): 
        # , -> . y . -> ,
        trans_table = s.maketrans(",.", ".,")
        s = s.translate(trans_table)
        
        return f"{s} {symbol}"
    except:
        return "—"


def format_percent(value: float, decimals: int = 1) -> str:
    """Formatea un número como porcentaje."""
    if value is None:
        return "—"
    try:
        s = f"{value:,.{decimals}f}"
        trans_table = s.maketrans(",.", ".,")
        s = s.translate(trans_table)
        return f"{s}%"
    except:
        return "—"


# Espaciadores
def vertical_space(height: int = 2):
    """Retorna HTML para espaciado vertical."""
    return f'<div style="height: {height}rem;"></div>'
