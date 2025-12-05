# app/components/sidebar.py
import json
from datetime import datetime

import streamlit as st


# app/components/sidebar.py
def render_sidebar(generator):
    """渲染侧边栏菜单"""
    with st.sidebar:
        st.header("功能菜单")
        menu = st.radio(
            "选择功能",
            [
                "添加知识",
                "浏览知识",
                "生成计划",
                "发现关联",
                "清理数据",
                "二六法则",
                "倒金字塔",
            ],
            label_visibility="collapsed",  # 隐藏标签
        )

        st.divider()

        if st.button("🔄 重新生成计划"):
            with st.spinner("正在生成计划..."):
                schedule = generator.generate_reminder_schedule()
                st.success("计划生成完成！")
                st.json(schedule)

    return menu
