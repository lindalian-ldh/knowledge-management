# app/pages/twenty_six_rule.py
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import streamlit as st


def render_two_six_rule():
    """渲染二六法则页面"""

    st.header("📊 股市二六法则计算器")

    st.markdown("""
    ### 什么是二六法则？
    **二六法则**是股市交易中的风险控制原则：
    - **2%法则**：单笔交易最大亏损不超过账户总资金的2%
    - **6%法则**：每月最大亏损不超过账户总资金的6%

    这两个法则帮助交易者有效控制风险，避免重大损失。
    """)

    # 创建两列布局
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🔢 输入参数")

        # 账户信息
        account_value = st.number_input(
            "账户总资金（元）",
            min_value=1000.0,
            max_value=10000000.0,
            value=100000.0,
            step=1000.0,
        )

        # 股票信息
        stock_price = st.number_input(
            "股票买入价（元）", min_value=0.01, max_value=1000.0, value=50.0, step=0.1
        )

        stop_loss_price = st.number_input(
            "止损价（元）", min_value=0.01, max_value=1000.0, value=45.0, step=0.1
        )

        # 风险参数
        risk_per_trade_percent = st.slider(
            "单笔交易风险比例（%）", min_value=0.1, max_value=5.0, value=2.0, step=0.1
        )

        monthly_risk_percent = st.slider(
            "每月最大风险比例（%）", min_value=1.0, max_value=20.0, value=6.0, step=0.5
        )

        # 交易频率
        trades_per_month = st.number_input(
            "预计每月交易次数", min_value=1, max_value=100, value=10, step=1
        )

    suggested_position = 0
    with col2:
        st.subheader("📈 计算结果")

        # 计算单笔风险
        risk_per_trade_amount = account_value * (risk_per_trade_percent / 100)

        # 计算每股风险
        risk_per_share = stock_price - stop_loss_price
        if risk_per_share <= 0:
            st.error("⚠️ 止损价必须低于买入价！")
            risk_per_share = 0.01  # 默认值避免除零错误
        else:
            # 计算基于2%法则的仓位
            position_size_by_2_percent = int(risk_per_trade_amount / risk_per_share)

            # 计算基于6%法则的仓位
            monthly_risk_amount = account_value * (monthly_risk_percent / 100)
            risk_per_trade_by_6_percent = monthly_risk_amount / trades_per_month
            position_size_by_6_percent = int(
                risk_per_trade_by_6_percent / risk_per_share
            )

            # 取较小值作为建议仓位
            suggested_position = min(
                position_size_by_2_percent, position_size_by_6_percent
            )

            # 计算结果展示
            st.info(f"### 🎯 建议仓位：**{suggested_position}股**")

            # 详细计算
            st.markdown("---")
            st.markdown("#### 详细计算：")

            # 创建结果表格
            results_data = {
                "指标": [
                    "单笔最大亏损金额（2%法则）",
                    "每股风险金额",
                    "基于2%法则的可买股数",
                    "每月最大亏损金额（6%法则）",
                    "平均每笔亏损金额（6%法则）",
                    "基于6%法则的可买股数",
                ],
                "数值": [
                    f"¥{risk_per_trade_amount:,.2f}",
                    f"¥{risk_per_share:.2f}",
                    f"{position_size_by_2_percent}股",
                    f"¥{monthly_risk_amount:,.2f}",
                    f"¥{risk_per_trade_by_6_percent:,.2f}",
                    f"{position_size_by_6_percent}股",
                ],
            }

            results_df = pd.DataFrame(results_data)
            st.table(results_df)

            # 风险管理建议
            st.markdown("---")
            st.markdown("#### 📝 风险管理建议：")

            if suggested_position == 0:
                st.warning("⚠️ 建议仓位为0，请调整参数！")
            else:
                total_investment = suggested_position * stock_price
                investment_percent = (total_investment / account_value) * 100

                st.success(f"""
                1. **建议买入数量**：{suggested_position}股
                2. **总投资金额**：¥{total_investment:,.2f}（占账户{investment_percent:.1f}%）
                3. **最大亏损金额**：¥{(suggested_position * risk_per_share):,.2f}
                4. **止损比例**：{(risk_per_share / stock_price * 100):.1f}%
                """)

    # 添加图表展示
    st.markdown("---")
    st.subheader("📊 风险分布图")

    # 创建图表数据
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        # 仓位分布饼图
        if suggested_position > 0:
            labels = ["建议仓位", "剩余资金"]
            sizes = [total_investment, account_value - total_investment]

            chart_data = pd.DataFrame({"类型": labels, "金额": sizes})

            st.bar_chart(chart_data.set_index("类型")["金额"])

    with chart_col2:
        # 风险对比
        risk_data = pd.DataFrame(
            {
                "风险类型": ["单笔风险", "月度风险"],
                "金额": [risk_per_trade_amount, monthly_risk_amount],
                "百分比": [risk_per_trade_percent, monthly_risk_percent],
            }
        )

        st.line_chart(risk_data.set_index("风险类型")["百分比"])

    # 添加示例说明
    st.markdown("---")
    st.subheader("📚 法则应用示例")

    with st.expander("查看应用实例"):
        st.markdown("""
        ### 实例1：保守型交易者
        - **账户资金**：10万元
        - **买入价**：50元
        - **止损价**：48元
        - **结果**：
          - 每股风险：2元
          - 2%法则限制：可亏损2000元 → 可买1000股
          - 总投资：5万元

        ### 实例2：激进型交易者
        - **账户资金**：5万元
        - **买入价**：100元
        - **止损价**：95元
        - **结果**：
          - 每股风险：5元
          - 2%法则限制：可亏损1000元 → 可买200股
          - 总投资：2万元

        ### 注意事项：
        1. 根据市场波动调整止损位
        2. 考虑交易手续费和滑点
        3. 结合其他技术指标确认入场点
        4. 定期回顾和调整风险参数
        """)

    return None
