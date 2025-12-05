import numpy as np
import pandas as pd
import streamlit as st


def render_pyramid_averaging():
    """渲染倒金字塔建仓法页面"""
    st.header("📊 倒金字塔建仓法计算器")

    st.markdown("""
    ### 什么是倒金字塔建仓法？
    **倒金字塔建仓法**是一种风险控制的仓位管理策略：
    1. 初次建仓时仓位较轻（占总资金的5-10%）
    2. 随着股价下跌，逐步加大买入金额
    3. 价格越低，买入比例越大，从而降低平均成本

    这种方法适用于优质标的在下跌趋势中的左侧交易。
    """)

    # 创建两列布局
    col1, col2 = st.columns([2, 3])

    with col1:
        st.subheader("📥 输入参数")

        # 基础参数
        current_price = st.number_input(
            "当前股价（元）",
            min_value=0.01,
            max_value=10000.0,
            value=50.0,
            step=0.1,
            help="当前计划买入的价格",
        )

        total_investment = st.number_input(
            "计划总投资额（元）",
            min_value=1000.0,
            max_value=10000000.0,
            value=100000.0,
            step=1000.0,
            help="整个建仓计划的总资金",
        )

        build_phases = st.number_input(
            "建仓阶段数",
            min_value=2,
            max_value=10,
            value=4,
            step=1,
            help="计划分几次建仓完成",
        )

        st.markdown("---")

        # 倒金字塔比例设置
        st.subheader("⚖️ 仓位比例设置")

        # 计算初始仓位比例
        initial_percent = st.slider(
            "初始仓位比例（%）",
            min_value=5.0,
            max_value=20.0,
            value=10.0,
            step=1.0,
            help="第一次建仓占总投资的比例",
        )

        # 递增因子
        increase_factor = st.slider(
            "仓位递增因子",
            min_value=1.1,
            max_value=2.0,
            value=1.5,
            step=0.1,
            help="每次加仓相比上次的比例倍数",
        )

        # 价格跌幅设置
        price_drop_percent = st.slider(
            "加仓价格跌幅（%）",
            min_value=10.0,
            max_value=30.0,
            value=20.0,
            step=1.0,
            help="每次加仓的价格相比上次的下跌幅度",
        )

    with col2:
        st.subheader("✅ 风险评估清单")

        # 风险判断清单
        with st.container():
            st.markdown("#### 标的评估")

            col_a, col_b = st.columns(2)

            with col_a:
                is_quality = st.checkbox("✅ 标的是否优质（基本面良好）", value=True)
                trend_direction = st.selectbox(
                    "趋势判断",
                    ["上升趋势", "震荡整理", "下跌趋势", "趋势不明"],
                    index=0,
                )
                holding_period = st.selectbox(
                    "计划持有时间",
                    [
                        "短线（1-3个月）",
                        "中线（3-12个月）",
                        "长线（1年以上）",
                        "未确定",
                    ],
                    index=2,
                )

            with col_b:
                pe_percentile = st.slider(
                    "PE历史分位（%）",
                    min_value=0.0,
                    max_value=100.0,
                    value=30.0,
                    step=1.0,
                    help="市盈率在历史中的位置，越低越有安全边际",
                )

                pb_percentile = st.slider(
                    "PB历史分位（%）",
                    min_value=0.0,
                    max_value=100.0,
                    value=35.0,
                    step=1.0,
                )

                ma_support = st.selectbox(
                    "均线支撑位",
                    ["强支撑（多均线汇聚）", "中等支撑", "弱支撑", "无均线支撑"],
                    index=1,
                )

        st.markdown("---")

        # 仓位检查
        st.markdown("#### 仓位管理检查")

        check_col1, check_col2 = st.columns(2)

        with check_col1:
            single_position_limit = st.checkbox(
                f"单次加仓不超过总仓位20%（当前初始仓位：{initial_percent}%）",
                value=initial_percent <= 20,
            )

            interval_check = st.checkbox(
                f"加仓间隔在15%-25%之间（当前设置：{price_drop_percent}%）",
                value=15 <= price_drop_percent <= 25,
            )

        with check_col2:
            total_exposure = st.checkbox("总仓位不超过风险承受能力", value=True)

            diversification = st.checkbox("该标的在整体组合中的占比合理", value=True)

        # 风险评估总结
        st.markdown("---")
        st.markdown("#### 📋 风险评估总结")

        # 计算风险分数
        risk_score = 0
        max_score = 8

        if is_quality:
            risk_score += 1
        if trend_direction == "上升趋势":
            risk_score += 1
        elif trend_direction == "震荡整理":
            risk_score += 0.5
        if holding_period == "长线（1年以上）":
            risk_score += 1
        if pe_percentile <= 30:
            risk_score += 1
        if pb_percentile <= 30:
            risk_score += 1
        if ma_support == "强支撑（多均线汇聚）":
            risk_score += 1
        if single_position_limit:
            risk_score += 1
        if interval_check:
            risk_score += 1

        risk_percentage = (risk_score / max_score) * 100

        # 风险等级显示
        if risk_percentage >= 80:
            st.success(f"**低风险** - 风险评估得分：{risk_percentage:.1f}%")
        elif risk_percentage >= 60:
            st.info(f"**中低风险** - 风险评估得分：{risk_percentage:.1f}%")
        elif risk_percentage >= 40:
            st.warning(f"**中等风险** - 风险评估得分：{risk_percentage:.1f}%")
        else:
            st.error(f"**高风险** - 风险评估得分：{risk_percentage:.1f}%")

    # 计算和结果显示
    st.markdown("---")
    st.subheader("📊 建仓计划详情")

    if st.button("🚀 生成建仓计划", type="primary"):
        # 初始化数据
        phases = []
        prices = []
        allocations = []
        allocations_percent = []
        share_amounts = []
        cumulative_shares = []
        cumulative_investment = []
        avg_costs = []

        # 计算每阶段参数
        current_allocation = initial_percent / 100
        total_allocated = 0

        for i in range(build_phases):
            phase_num = i + 1

            # 计算价格
            if i == 0:
                price = current_price
            else:
                price = prices[i - 1] * (1 - price_drop_percent / 100)

            # 计算仓位比例
            if i == 0:
                allocation_percent = initial_percent
            else:
                allocation_percent = min(
                    allocations_percent[i - 1] * increase_factor,
                    (100 - total_allocated),  # 确保不超过100%
                )

            allocation_amount = total_investment * (allocation_percent / 100)

            # 计算股数
            shares = allocation_amount / price if price > 0 else 0

            # 累计计算
            if i == 0:
                cum_shares = shares
                cum_investment = allocation_amount
            else:
                cum_shares = cumulative_shares[i - 1] + shares
                cum_investment = cumulative_investment[i - 1] + allocation_amount

            # 计算平均成本
            avg_cost = cum_investment / cum_shares if cum_shares > 0 else 0

            # 存储数据
            phases.append(phase_num)
            prices.append(price)
            allocations.append(allocation_amount)
            allocations_percent.append(allocation_percent)
            share_amounts.append(shares)
            cumulative_shares.append(cum_shares)
            cumulative_investment.append(cum_investment)
            avg_costs.append(avg_cost)

            total_allocated += allocation_percent

        # 创建结果数据框
        results_df = pd.DataFrame(
            {
                "建仓阶段": phases,
                "买入价格（元）": [f"{p:.2f}" for p in prices],
                "仓位比例（%）": [f"{p:.1f}" for p in allocations_percent],
                "投资金额（元）": [f"{a:,.0f}" for a in allocations],
                "买入股数": [f"{s:.0f}" for s in share_amounts],
                "累计股数": [f"{s:.0f}" for s in cumulative_shares],
                "累计投资（元）": [f"{c:,.0f}" for c in cumulative_investment],
                "每股成本（元）": [f"{c:.2f}" for c in avg_costs],
            }
        )

        # 显示结果表格
        st.dataframe(results_df, use_container_width=True)

        # 关键指标
        st.markdown("---")
        st.subheader("🎯 关键指标")

        metric_col1, metric_col2, metric_col3, metric_col4 = st.columns(4)

        with metric_col1:
            final_avg_cost = avg_costs[-1]
            st.metric("最终每股成本", f"¥{final_avg_cost:.2f}")

        with metric_col2:
            safety_margin = ((current_price - final_avg_cost) / final_avg_cost) * 100
            st.metric("安全边际", f"{safety_margin:.1f}%")

        with metric_col3:
            total_shares = cumulative_shares[-1]
            st.metric("总持股数", f"{total_shares:.0f}股")

        with metric_col4:
            remaining_cash = total_investment - cumulative_investment[-1]
            st.metric("剩余资金", f"¥{remaining_cash:,.0f}")

        # 可视化图表
        st.markdown("---")
        st.subheader("📈 建仓过程可视化")

        # 价格和成本走势图
        chart_data = pd.DataFrame(
            {"阶段": phases, "买入价格": prices, "平均成本": avg_costs}
        )

        st.line_chart(
            chart_data.set_index("阶段")[["买入价格", "平均成本"]],
            color=["#FF4B4B", "#0068C9"],
        )

        # 仓位分配饼图
        st.markdown("#### 仓位分配比例")

        allocation_labels = [f"第{phase}次" for phase in phases]

        # 如果有剩余资金，添加到饼图
        if remaining_cash > 0:
            allocation_labels.append("剩余资金")
            final_allocations = list(allocations_percent) + [
                remaining_cash / total_investment * 100
            ]
        else:
            final_allocations = allocations_percent

        allocation_df = pd.DataFrame(
            {"阶段": allocation_labels, "比例": final_allocations}
        )

        # 使用bar chart显示分配
        st.bar_chart(allocation_df.set_index("阶段")["比例"])

        # 策略建议
        st.markdown("---")
        st.subheader("💡 策略建议")

        if risk_percentage >= 70:
            st.success("""
            **建议执行此建仓计划**：
            1. 标的评估良好，风险可控
            2. 计划设计合理，安全边际充足
            3. 建议按计划执行，并设置好止损位
            """)
        elif risk_percentage >= 40:
            st.warning("""
            **谨慎执行此建仓计划**：
            1. 部分风险指标偏高，建议调整
            2. 可以考虑减少初始仓位或增加建仓间隔
            3. 确保有足够的风险预案
            """)
        else:
            st.error("""
            **不建议执行此建仓计划**：
            1. 风险指标过高，需重新评估标的
            2. 建议先优化标的筛选或等待更好时机
            3. 考虑降低总投资额或暂停此计划
            """)

        # 下载计划
        st.markdown("---")

        # 转换为CSV格式
        csv = results_df.to_csv(index=False).encode("utf-8")

        st.download_button(
            label="📥 下载建仓计划表",
            data=csv,
            file_name=f"倒金字塔建仓计划_{pd.Timestamp.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
        )

    # 策略说明
    with st.expander("📚 倒金字塔建仓法详细说明"):
        st.markdown("""
        ### 核心原则：

        1. **越跌越买**：随着价格下跌，逐步加大买入力度
        2. **风险分散**：避免一次性重仓买入
        3. **成本摊薄**：通过分批买入降低平均成本

        ### 适用场景：

        - ✅ **优质标的**：基本面良好，长期前景看好
        - ✅ **下跌趋势**：处于阶段性调整或低估区间
        - ✅ **左侧交易**：在市场悲观时逐步布局
        - ✅ **长线持有**：计划持有时间较长（1年以上）

        ### 风险提示：

        - ⚠️ **趋势判断错误**：如果标的进入长期下跌趋势，可能越买越亏
        - ⚠️ **资金管理不当**：过早用尽资金，无法在更低位置加仓
        - ⚠️ **情绪影响**：持续下跌可能影响投资心态
        - ⚠️ **流动性风险**：确保有足够的备用资金应对意外

        ### 参数设置建议：

        | 参数 | 建议范围 | 说明 |
        |------|---------|------|
        | 初始仓位 | 5-15% | 首次建仓不宜过重 |
        | 加仓间隔 | 15-25% | 价格下跌幅度足够再加仓 |
        | 阶段数 | 3-5次 | 过多的阶段可能耗尽资金 |
        | 递增因子 | 1.3-1.8 | 仓位递增幅度要合理 |

        ### 注意事项：

        1. **严格止损**：设置最大亏损比例（如总资金10%）
        2. **定期评估**：每季度重新评估标的的基本面
        3. **灵活调整**：根据市场变化调整建仓计划
        4. **组合平衡**：单一标的不超过总仓位的30%
        """)

    return None
