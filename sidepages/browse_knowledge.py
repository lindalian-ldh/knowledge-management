# app/pages/browse_knowledge.py
import streamlit as st


def render_browse_knowledge(store):
    """渲染浏览知识页面"""
    st.header("知识库浏览")

    search_query = st.text_input("搜索知识")
    if search_query:
        results = store.search_entries(search_query)

        for item in results:  # 每条就是一个 dict
            with st.expander(f"{item['content'][:100]}…"):
                st.write(item["content"])
                # tags 本身也是 list，转成字符串展示
                st.caption(f"标签: {', '.join(item['tags'])}")
