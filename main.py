# app/main.py
from datetime import datetime

import streamlit as st

# 页面配置必须是第一个Streamlit命令
st.set_page_config(
    page_title="个人知识管理系统",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

from components.sidebar import render_sidebar
from knowledge_system import KnowledgeSystem
from llm_processor import LLMProcessor
from schedule_generator import ScheduleGenerator
from sidepages.add_knowledge import render_add_knowledge
from sidepages.browse_knowledge import render_browse_knowledge
from sidepages.data_cleanup import render_data_cleanup
from sidepages.discover_connections import render_discover_connections
from sidepages.generate_schedule import render_generate_schedule
from sidepages.pyramid_averaging import render_pyramid_averaging
from sidepages.two_six_rule import render_two_six_rule


# 初始化（保持原逻辑不变）
@st.cache_resource
def init_system():
    store = KnowledgeSystem()
    llm = LLMProcessor()
    generator = ScheduleGenerator(knowledge_store=store, llm_processor=llm)
    return store, llm, generator


store, llm, generator = init_system()

st.title("🧠 个人知识管理系统")

# 侧边栏
menu = render_sidebar(generator)

# 主内容区路由
if menu == "添加知识":
    render_add_knowledge(store)
elif menu == "浏览知识":
    render_browse_knowledge(store)
elif menu == "生成计划":
    render_generate_schedule()
elif menu == "发现关联":
    render_discover_connections(generator)
elif menu == "清理数据":
    render_data_cleanup(store)
elif menu == "二六法则":
    render_two_six_rule()
elif menu == "倒金字塔":
    render_pyramid_averaging()

# 添加底部信息（保持不变）
st.divider()
st.caption(
    f"系统状态: 正常运行 | 最后更新: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)
