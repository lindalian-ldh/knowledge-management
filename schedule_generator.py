import json
import re
from datetime import datetime, timedelta
from typing import Dict, List


class ScheduleGenerator:
    def __init__(self, knowledge_store, llm_processor=None):
        if knowledge_store is None:
            raise ValueError("knowledge_store 不能为 None")
        if not hasattr(knowledge_store, "_get_conn"):
            raise ValueError("knowledge_store 必须是 KnowledgeSystem 实例")
        self.store = knowledge_store
        self.llm = llm_processor  # 可选，若不用 LLM 提取日期可设为 None

    # -------------------- 核心：生成提醒日程 --------------------
    def generate_reminder_schedule(self) -> Dict:
        """生成日程提醒计划（提前10天）"""
        conn = self.store._get_conn()
        cursor = conn.cursor()
        # cursor.execute("""
        #     SELECT id, title, content FROM entries
        #     WHERE created_at > date('now', '-90 days')
        # """)
        cursor.execute("""
            SELECT e.id, e.content, e.tags, e.category,
                   GROUP_CONCAT(t.thought, '|||') as thoughts
            FROM entries e
            LEFT JOIN thoughts t ON e.id = t.entry_id
            WHERE e.created_at > date('now', '-14 days')
            GROUP BY e.id
            ORDER BY e.updated_at DESC
            LIMIT 20
        """)

        reminders = []
        entries = []
        for row in cursor.fetchall():
            entry = {
                "id": row[0],
                "content": row[1],
                "tags": json.loads(row[2]) if row[2] else [],
                "category": row[3],
            }
            print(entry)
            entries.append(entry)

            # entry_id, title, content = row
            dates = self._extract_dates(row[1])
            print("out :")
            print(dates)
            for d in dates:
                try:
                    event_date = datetime.strptime(d, "%Y-%m-%d").date()
                    reminder_date = event_date - timedelta(days=10)
                    print("process ...")
                    if reminder_date >= datetime.now().date():
                        print(reminder_date)
                        print(row[1])
                        reminders.append(
                            {
                                "reminder_date": reminder_date.isoformat(),
                                "event_date": event_date.isoformat(),
                                "title": row[1][:50] or "无标题",  # 防止标题太长
                                "content": f"提醒：事件将在 {event_date} 发生（提前10天提醒）",
                                "entry_id": row[0],
                            }
                        )
                except Exception:
                    continue

        schedule_data = {
            "generated_at": datetime.now().isoformat(),
            "reminders": reminders,
        }

        self._save_schedule(schedule_data)
        return schedule_data

    # -------------------- 日期提取（正则 fallback） --------------------
    def _extract_dates(self, text: str) -> List[str]:
        """先正则，后可选 LLM"""
        # 1. 正则快速提取
        dates = _extract_dates_regex(text)
        print(dates)
        if dates or self.llm is None:
            return dates
        # 2. 可选 LLM 提取
        #         prompt = f"""
        # 从以下文本中提取所有日期，格式为YYYY-MM-DD，若无日期返回空列表。
        # 仅返回 JSON 数组，不要解释。
        # 文本：{text}
        # """
        print("here")
        prompt = f"""
从以下文本中识别日期的模糊格式，比如12月底，就按12月30日算，月初，就按1日算，返回日期格式YYYY-MM-DD。
仅返回 JSON 数组，不要解释。
文本：{text}
"""

        try:
            # resp = self.llm.prompt(prompt).strip()
            resp = self.llm.extrace_dates_by_llm(prompt)
            print(resp)
            # return resp
            return json.loads(resp)
        except Exception:
            return []

    # -------------------- 保存 --------------------
    def _save_schedule(self, schedule_data: Dict):
        filename = f"reminder_schedule_{datetime.now().strftime('%Y%m%d')}.json"
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(schedule_data, f, ensure_ascii=False, indent=2)
        print(f"[ScheduleGenerator] 提醒日程已保存到 {filename}")

    def find_interesting_connections(self, n_connections=3):
        """寻找有趣的知识点关联"""
        # cursor = self.store.conn.cursor()
        conn = self.store._get_conn()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, content FROM entries
            ORDER BY RANDOM() LIMIT 10
        """)

        entries = cursor.fetchall()
        connections = []

        for i in range(min(n_connections, len(entries) - 1)):
            connection = self.llm.find_connections(entries[i][1], entries[i + 1][1])
            connections.append(
                {
                    "entry1": entries[i][1][:100],
                    "entry2": entries[i + 1][1][:100],
                    "connection": connection,
                }
            )

        return connections


# -------------------- 工具：正则提取日期 --------------------
def _extract_dates_regex(text: str) -> List[str]:
    patterns = [
        r"\d{4}-\d{2}-\d{2}",  # 2025-12-01
        r"\d{4}/\d{2}/\d{2}",  # 2025/12/01
        r"\d{1,2}月\d{1,2}日",  # 12月1日
        r"\d{1,2}/\d{1,2}",  # 12/1
        r"\d{1,2}月",  # 12月
    ]
    dates = []
    for p in patterns:
        for m in re.findall(p, text):
            try:
                if "月" in m:
                    d = datetime.strptime(m, "%m月%d日").replace(
                        year=datetime.now().year
                    )
                elif "/" in m and len(m) <= 5:
                    d = datetime.strptime(m, "%m/%d").replace(year=datetime.now().year)
                else:
                    d = (
                        datetime.strptime(m, "%Y-%m-%d")
                        if "-" in m
                        else datetime.strptime(m, "%Y/%m/%d")
                    )
                dates.append(d.strftime("%Y-%m-%d"))
            except Exception:
                continue
    return list(set(dates))  # 去重
