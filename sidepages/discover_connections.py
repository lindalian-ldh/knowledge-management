# app/pages/discover_connections.py
import streamlit as st


def render_discover_connections(generator):
    """渲染发现关联页面"""
    st.header("知识点关联发现")

    if st.button("发现新关联"):
        connections = generator.find_interesting_connections(3)
        for conn in connections:
            with st.expander(f"🔗 {conn['entry1']} ↔ {conn['entry2']}"):
                st.write(conn["connection"])
