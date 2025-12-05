# app/pages/data_cleanup.py
import streamlit as st


def render_data_cleanup(store):
    """渲染清理数据页面"""
    st.header("🧹 数据清理与管理")

    # 当前统计数据
    st.subheader("📊 当前数据统计")

    # 获取当前数据预览
    search_results = store.search_entries("", search_type="keyword", limit=5)

    if search_results:
        st.info(f"📚 知识库中有数据，共找到 {len(search_results)} 条记录（预览前5条）")
        for item in search_results[:3]:  # 只显示前3条
            st.text(f"ID: {item['id']} - {item['content'][:50]}...")
    else:
        st.success("✅ 知识库目前是空的")

    st.divider()

    # 清理选项
    st.subheader("🔧 清理选项")

    # 1. 清理测试数据
    col1, col2 = st.columns([3, 1])
    with col1:
        st.write("**清理测试数据**")
        st.caption("自动识别并清理标签包含 'demo' 或分类为 'test' 的数据")
    with col2:
        if st.button("清理测试", type="secondary", key="clear_test"):
            with st.spinner("正在清理测试数据..."):
                result = store.clear_test_data()
                if result.get("success"):
                    st.success(
                        f"✅ 清理完成！删除了 {result.get('test_entries_deleted', 0)} 条测试数据"
                    )
                    st.rerun()
                else:
                    st.warning(result.get("message", "清理失败"))

    # 2. 按类别清理
    st.divider()

    # 获取现有类别
    existing_categories = ["技术", "生活", "学习", "工作", "其他", "test"]

    col1, col2 = st.columns([3, 1])
    with col1:
        category_to_clear = st.selectbox(
            "选择要清理的类别", options=existing_categories, key="category_select"
        )
        st.caption(f"将清理类别为 '{category_to_clear}' 的所有数据")
    with col2:
        if st.button("清理类别", type="secondary", key="clear_category"):
            if category_to_clear:
                with st.spinner(f"正在清理类别 '{category_to_clear}'..."):
                    result = store.clear_by_category(category_to_clear)
                    if result.get("success"):
                        deleted = result.get("entries_deleted", 0)
                        if deleted > 0:
                            st.success(f"✅ 清理完成！删除了 {deleted} 条数据")
                        else:
                            st.info(f"ℹ️ 类别 '{category_to_clear}' 下没有数据")
                        st.rerun()
                    else:
                        st.warning(result.get("message", "清理失败"))

    # 3. 清理旧数据
    st.divider()

    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        days_old = st.number_input(
            "清理多少天前的数据",
            min_value=1,
            max_value=365,
            value=30,
            step=7,
            key="days_old",
        )
        st.caption(f"将清理 {days_old} 天前创建的数据")
    with col2:
        if st.button("清理旧数据", type="secondary", key="clear_old"):
            with st.spinner(f"正在清理 {days_old} 天前的数据..."):
                result = store.clear_old_data(days_old)
                if result.get("success"):
                    deleted = result.get("entries_deleted", 0)
                    if deleted > 0:
                        st.success(f"✅ 清理完成！删除了 {deleted} 条旧数据")
                    else:
                        st.info(f"ℹ️ 没有找到 {days_old} 天前的数据")
                    st.rerun()
                else:
                    st.warning(result.get("message", "清理失败"))

    # 4. 一键清理所有数据（危险操作）
    st.divider()
    st.subheader("⚠️ 危险操作")

    # 添加确认机制
    if "confirm_clear_all" not in st.session_state:
        st.session_state.confirm_clear_all = False

    if not st.session_state.confirm_clear_all:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.error("**一键清理所有数据**")
            st.caption(
                "⚠️ 此操作将删除所有数据，包括条目、想法、关联和向量数据，无法恢复！"
            )
        with col2:
            if st.button("🚨 准备清理", type="primary", key="prepare_clear_all"):
                st.session_state.confirm_clear_all = True
                st.rerun()
    else:
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            st.error("**你确定要清理所有数据吗？**")
            st.caption("请输入 'DELETE ALL' 进行确认")
        with col2:
            confirm_text = st.text_input(
                "确认输入", key="confirm_text", label_visibility="collapsed"
            )
        with col3:
            if st.button(
                "✅ 确认清理", type="primary", disabled=confirm_text != "DELETE ALL"
            ):
                if confirm_text == "DELETE ALL":
                    with st.spinner("正在清理所有数据..."):
                        result = store.clear_all_data()
                        if result.get("success"):
                            st.success("✅ 所有数据已清理完成！")
                            st.session_state.confirm_clear_all = False
                            st.rerun()
                        else:
                            st.error("清理失败")
                else:
                    st.warning("请输入正确的确认文本")

            if st.button("❌ 取消", type="secondary"):
                st.session_state.confirm_clear_all = False
                st.rerun()

    # 辅助功能
    st.divider()
    st.subheader("🛠️ 辅助功能")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("重建向量索引", help="当向量库与数据库不同步时使用"):
            with st.spinner("正在重建向量索引..."):
                # 这里可以调用你的重建函数
                # 例如：store.rebuild_vector_indices()
                st.info("此功能需要你实现相应的向量重建方法")

    with col2:
        if st.button("刷新页面缓存", help="清空Streamlit缓存并刷新"):
            st.cache_resource.clear()
            st.rerun()
