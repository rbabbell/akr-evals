"""Streamlit dashboard for AKR-Evals."""

import streamlit as st

from akr_evals.core.config import load_config
from akr_evals.dashboard.pages import (
    comparison,
    cost,
    executive_summary,
    introduction,
    methodology,
    overview,
    run_detail,
)

# Load configuration
config = load_config()

# Define all pages: (display_name, module, is_static)
# Static pages are educational/marketing content
# Dynamic pages show real evaluation data from the database
ALL_PAGES = [
    ("Executive Summary", executive_summary, True),
    ("Problem & Solution", introduction, True),
    ("Technical Architecture", methodology, True),
    ("Results Dashboard", overview, False),
    ("Run Analysis", run_detail, False),
    ("Regression Detection", comparison, False),
    ("Cost Analytics", cost, False),
]

# Filter pages based on configuration
# By default, hide static pages to focus on data visualization
if config.dashboard.show_static_pages:
    visible_pages = [(name, mod) for name, mod, _ in ALL_PAGES]
else:
    visible_pages = [(name, mod) for name, mod, is_static in ALL_PAGES if not is_static]

# Page configuration
st.set_page_config(
    page_title="AKR-Evals | AI Evaluation Infrastructure",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Enhanced Professional CSS
st.markdown(
    """
    <style>
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    /* Professional spacing and typography */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 1400px;
    }

    /* Enhanced sidebar with gradient */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
        border-right: 1px solid #334155;
    }

    /* Professional navigation styling */
    .stRadio > label {
        font-size: 1.1rem;
        font-weight: 600;
        color: #f1f5f9;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-bottom: 0.5rem;
    }

    /* Radio button items */
    [data-testid="stSidebar"] .stRadio > div {
        background-color: transparent;
        padding: 0;
    }

    [data-testid="stSidebar"] label {
        transition: all 0.3s ease;
        padding: 0.75rem 1rem;
        border-radius: 8px;
        margin: 0.25rem 0;
    }

    [data-testid="stSidebar"] label:hover {
        background-color: rgba(96, 165, 250, 0.1);
        color: #60a5fa;
    }

    /* Selected state */
    [data-testid="stSidebar"] div[role="radiogroup"] label[data-selected="true"] {
        background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
        color: white;
        font-weight: 700;
    }

    /* Headers styling */
    h1 {
        color: #f1f5f9;
        font-weight: 800;
        letter-spacing: -0.5px;
    }

    h2 {
        color: #e2e8f0;
        font-weight: 700;
        margin-top: 2rem;
    }

    h3 {
        color: #cbd5e1;
        font-weight: 600;
    }

    /* Metric cards enhancement */
    [data-testid="metric-container"] {
        background: linear-gradient(135deg, #1e293b 0%, #334155 100%);
        padding: 1rem;
        border-radius: 12px;
        border: 1px solid #475569;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }

    /* Info/Success/Warning boxes */
    .stAlert {
        border-radius: 12px;
        border-left-width: 4px;
    }

    /* Expander enhancement */
    .streamlit-expanderHeader {
        background: linear-gradient(135deg, #1e293b 0%, #334155 100%);
        border-radius: 8px;
        font-weight: 600;
    }

    /* Professional link styling */
    a {
        color: #60a5fa;
        text-decoration: none;
        transition: color 0.2s;
    }

    a:hover {
        color: #93bbfc;
        text-decoration: underline;
    }

    /* Button enhancement */
    .stButton > button {
        background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
        color: white;
        border: none;
        padding: 0.75rem 2rem;
        font-weight: 600;
        border-radius: 8px;
        transition: transform 0.2s, box-shadow 0.2s;
    }

    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(59, 130, 246, 0.4);
    }

    /* Code block enhancement */
    code {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 4px;
        padding: 0.2rem 0.4rem;
    }

    .stCodeBlock {
        background-color: #0f172a;
        border: 1px solid #334155;
        border-radius: 8px;
    }

    /* Professional scrollbar */
    ::-webkit-scrollbar {
        width: 10px;
        height: 10px;
    }

    ::-webkit-scrollbar-track {
        background: #1e293b;
    }

    ::-webkit-scrollbar-thumb {
        background: #475569;
        border-radius: 5px;
    }

    ::-webkit-scrollbar-thumb:hover {
        background: #64748b;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Enhanced sidebar navigation
st.sidebar.markdown(
    """
    <div style='text-align: center; padding: 1.5rem 0; border-bottom: 2px solid #334155;'>
        <h1 style='margin: 0; font-size: 2rem; background: linear-gradient(135deg, #60a5fa, #a78bfa);
                   -webkit-background-clip: text; -webkit-text-fill-color: transparent;'>
            AKR-Evals
        </h1>
        <p style='margin: 0.5rem 0 0 0; color: #94a3b8; font-size: 0.9rem;'>
            AI Evaluation Platform
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.sidebar.markdown("---")

# Navigation with better organization
# Use dynamically filtered page list based on config
page = st.sidebar.radio(
    "📍 Navigation",
    [name for name, _ in visible_pages],
    index=0,
)

# Scroll to top when page changes
st.markdown(
    """
    <script>
        window.parent.document.querySelector('section.main').scrollTo(0, 0);
    </script>
    """,
    unsafe_allow_html=True,
)

# Route to appropriate page dynamically
for page_name, page_module in visible_pages:
    if page == page_name:
        page_module.render()
        break
