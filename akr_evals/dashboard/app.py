"""Streamlit dashboard for AKR-Evals."""

import streamlit as st

from akr_evals.dashboard.pages import overview, run_detail

# Page configuration
st.set_page_config(
    page_title="AKR-Evals Dashboard",
    page_icon="=,",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Sidebar navigation
st.sidebar.title("AKR-Evals Dashboard")
page = st.sidebar.radio(
    "Navigation",
    ["Overview", "Run Details"],
    index=0,
)

# Route to appropriate page
if page == "Overview":
    overview.render()
elif page == "Run Details":
    run_detail.render()
