# app/pages/add_knowledge.py
import streamlit as st


def render_add_knowledge(store):
    """渲染添加知识页面"""
    st.header("添加新知识")

    content = st.text_area("知识内容", height=150)
    tags = st.text_input("标签（用逗号分隔）")
    category = st.selectbox("分类", ["技术", "生活", "学习", "工作", "其他"])

    if st.button("保存"):
        if content:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            entry_id = store.add_entry(content, tag_list, category)
            st.success(f"保存成功！ID: {entry_id}")
