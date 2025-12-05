# llm_processor.py
import json
import re
from datetime import datetime, timedelta
from multiprocessing import process
from typing import Dict, List

import ollama


class LLMProcessor:
    def __init__(self, model_name="qwen2.5:7b"):  # 可更换其他轻量模型
        self.model_name = model_name

    def generate_schedule(self, entries: List[Dict], thoughts: List[Dict]) -> Dict:
        """根据知识和想法生成学习/思考计划"""

        # 构建提示词
        prompt = f"""基于以下知识条目和关联想法，生成一个接下来7天的学习/思考计划：

知识条目：
{json.dumps(entries[:10], indent=2, ensure_ascii=False)}

关联想法：
{json.dumps(dict(list(thoughts.items())[:10]), indent=2, ensure_ascii=False)}


请按以下格式输出JSON：
{{
  "schedule": [
    {{
      "day": 1,
      "focus_topics": ["主题1", "主题2"],
      "tasks": ["具体任务1", "具体任务2"],
      "connections": ["知识点之间的关联说明"]
    }}
  ],
  "weekly_theme": "本周核心主题",
  "learning_goals": ["目标1", "目标2"]
}}
"""

        try:
            client = ollama.Client(host="http://localhost:11434")
            response = client.chat(
                model=self.model_name, messages=[{"role": "user", "content": prompt}]
            )
            return json.loads(response["message"]["content"])
        except:
            # 备用简单逻辑
            return self._fallback_schedule(entries, thoughts)

    def find_connections(self, entry1: str, entry2: str) -> str:
        """寻找两个知识点之间的关联"""
        prompt = f"""分析以下两个知识点之间的联系：

知识点1: {entry1}
知识点2: {entry2}

请总结它们之间的关联性、共同点或可能的组合应用："""
        client = ollama.Client(host="http://localhost:11434")
        response = client.chat(
            model=self.model_name, messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"]

    def _fallback_schedule(self, entries, thoughts):
        """备用计划生成逻辑"""
        # 简化的规则引擎
        return {
            "schedule": [
                {
                    "day": i + 1,
                    "focus_topics": [
                        e["category"] for e in entries[i * 2 : (i + 1) * 2]
                    ],
                    "tasks": [
                        f"复习: {e['content'][:50]}..."
                        for e in entries[i * 2 : (i + 1) * 2]
                    ],
                }
                for i in range(7)
            ]
        }

    def extract_fuzzy_dates(self, text: str) -> List[str]:
        """
        从文本中识别日期的模糊格式并返回 YYYY-MM-DD 列表。
        规则：
            - "X月底"  → X月30日（非30天的月份按最后一天）
            - "X月初"  → X月1日
            - "X月中"  → X月15日
            - "X月上旬" → X月10日
            - "X月中旬" → X月15日
            - "X月下旬" → X月25日
            - "本月底"  → 当月最后一天
            - "下月初"  → 下月1日
        仅返回 JSON 数组，无额外解释。
        """
        # 统一替换
        text = (
            text.replace("月底", "月30日")
            .replace("月初", "月1日")
            .replace("月中", "月15日")
            .replace("上旬", "月10日")
            .replace("中旬", "月15日")
            .replace("下旬", "月25日")
        )

        # 捕获 “本月底” / “下月初” 等相对表达
        today = datetime.today()
        year = today.year

        # 本月底
        if "本月底" in text:
            last_day = (
                today.replace(month=today.month % 12 + 1, day=1) - timedelta(days=1)
            ).day
            text = text.replace("本月底", f"{today.month}月{last_day}日")
        # 下月初
        if "下月初" in text:
            next_month = today.replace(month=today.month % 12 + 1, day=1)
            text = text.replace("下月初", f"{next_month.month}月1日")

        # 匹配 “X月Y日”
        pattern = re.compile(r"(\d{1,2})月(\d{1,2})日")
        dates = []
        for m in pattern.finditer(text):
            month, day = int(m.group(1)), int(m.group(2))
            # 校正30/31天月份
            max_day = (datetime(year, month % 12 + 1, 1) - timedelta(days=1)).day
            day = min(day, max_day)
            dates.append(datetime(year, month, day).strftime("%Y-%m-%d"))

        return json.dumps(dates, ensure_ascii=False)

    def extrace_dates_by_llm(self, text: str) -> Dict:
        prompt = f"""
从以下文本中识别日期的模糊格式，比如12月底，就按12月30日算，月初，就按1日算，返回日期格式2025-MM-DD。
仅返回 JSON 数组，不要解释。
文本：{text}
"""

        client = ollama.Client(host="http://127.0.0.1:11434")
        response = client.chat(
            model=self.model_name, messages=[{"role": "user", "content": prompt}]
        )
        return response["message"]["content"]


if __name__ == "__main__":
    demo = "项目预计在12月底交付，下月初启动评审，3月中完成测试，6月下旬上线。"
    processor = LLMProcessor()

    print(processor.extrace_dates_by_llm(demo))
    # print(processor.extract_fuzzy_dates(demo))
    # 输出：["2025-12-30", "2025-01-01", "2025-03-15", "2025-06-25"]
