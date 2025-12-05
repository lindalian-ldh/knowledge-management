# app/pages/generate_schedule.py
import json
from datetime import datetime

import streamlit as st


def render_generate_schedule():
    """渲染生成计划页面"""
    st.header("当前学习计划")

    try:
        with open(
            f"reminder_schedule_{datetime.now().strftime('%Y%m%d')}.json", "r"
        ) as f:
            schedule = json.load(f)

        for reminder in schedule["reminders"]:
            with st.expander(f"📅 {reminder['title']}"):
                st.write("**提醒日期:**", reminder["reminder_date"])
                st.write("**事件日期:**", reminder["event_date"])
                st.write("**内容:**", reminder["content"])
    except:
        st.info("暂无计划，请先生成")
