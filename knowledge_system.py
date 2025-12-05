# knowledge_system_threadsafe.py
# 线程安全版的知识管理系统
# 修复了 SQLite 在多线程下的连接问题

import json
import os
import sqlite3
import threading
from datetime import datetime

os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

import chromadb
import numpy as np
from chromadb.utils import embedding_functions
from sentence_transformers import SentenceTransformer


class KnowledgeSystem:
    """
    线程安全的知识管理系统
    使用 threading.local() 保证每个线程拥有独立的 SQLite 连接
    """

    def __init__(self, db_path: str = "knowledge.db"):
        self.db_path = db_path
        # 线程本地存储：每个线程独立拥有 SQLite 连接
        self._local = threading.local()

        # 初始化组件
        self._init_sqlite()
        self._init_vector_db()
        self._init_embedding_model()

        print("✅ 知识系统初始化完成（线程安全版）")

    # ------------------------------------------------------------------
    # 初始化
    # ------------------------------------------------------------------
    def _init_sqlite(self) -> None:
        """
        建表逻辑（仅建表，不保留连接）
        真正的连接由 _get_conn() 在每个线程首次访问时创建
        """
        conn = self._get_conn()
        cur = conn.cursor()

        # 主表：知识条目
        cur.execute("""
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                summary TEXT,
                tags TEXT DEFAULT '[]',
                category TEXT DEFAULT 'general',
                priority INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 想法表
        cur.execute("""
            CREATE TABLE IF NOT EXISTS thoughts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_id INTEGER,
                thought TEXT NOT NULL,
                type TEXT CHECK(type IN ('question','insight','connection','todo')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (entry_id) REFERENCES entries(id) ON DELETE CASCADE
            )
        """)

        # 手动关联表
        cur.execute("""
            CREATE TABLE IF NOT EXISTS manual_connections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER,
                target_id INTEGER,
                relation TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(source_id, target_id),
                FOREIGN KEY (source_id) REFERENCES entries(id),
                FOREIGN KEY (target_id) REFERENCES entries(id)
            )
        """)
        conn.commit()

    def _init_vector_db(self) -> None:
        """初始化 Chroma 向量库（线程安全，只读操作）"""
        self.chroma_client = chromadb.PersistentClient(path="./chroma_db")
        emb_func = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
        self.entries_collection = self.chroma_client.get_or_create_collection(
            name="entries_vectors", embedding_function=emb_func
        )
        self.thoughts_collection = self.chroma_client.get_or_create_collection(
            name="thoughts_vectors", embedding_function=emb_func
        )

    def _init_embedding_model(self) -> None:
        """初始化 SentenceTransformer（纯内存，线程安全）"""
        self.embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    # ------------------------------------------------------------------
    # 线程安全的 SQLite 连接获取
    # ------------------------------------------------------------------
    def _get_conn(self) -> sqlite3.Connection:
        """每个线程首次调用时创建独立连接，后续复用"""
        if not hasattr(self._local, "conn"):
            self._local.conn = sqlite3.connect(self.db_path)
        return self._local.conn

    # ------------------------------------------------------------------
    # 核心 CRUD
    # ------------------------------------------------------------------
    def add_entry(
        self,
        content: str,
        tags: list[str] | None = None,
        category: str = "general",
        summary: str | None = None,
    ) -> int:
        """添加知识条目（线程安全）"""
        conn = self._get_conn()
        cur = conn.cursor()
        tags_json = json.dumps(tags or [])
        cur.execute(
            """
            INSERT INTO entries (content, summary, tags, category)
            VALUES (?,?,?,?)
        """,
            (content, summary, tags_json, category),
        )
        entry_id = cur.lastrowid
        conn.commit()

        # 向量库写入（只读/写操作，无连接共享）
        self._add_entry_to_vector_db(entry_id, content, tags, category)
        print(f"📝 添加条目 #{entry_id}")
        return entry_id

    def _add_entry_to_vector_db(
        self, entry_id: int, content: str, tags: list[str] | None, category: str
    ) -> None:
        self.entries_collection.add(
            documents=[content],
            metadatas=[
                {
                    "id": entry_id,
                    "tags": json.dumps(tags or []),
                    "category": category,
                    "type": "entry",
                }
            ],
            ids=[f"entry_{entry_id}"],
        )

    def add_thought(
        self, entry_id: int, thought: str, thought_type: str = "insight"
    ) -> int:
        """添加想法（线程安全）"""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO thoughts (entry_id, thought, type)
            VALUES (?,?,?)
        """,
            (entry_id, thought, thought_type),
        )
        thought_id = cur.lastrowid
        conn.commit()

        if thought_type in {"insight", "connection"}:
            self.thoughts_collection.add(
                documents=[thought],
                metadatas=[
                    {"id": thought_id, "entry_id": entry_id, "type": thought_type}
                ],
                ids=[f"thought_{thought_id}"],
            )
        print(f"💭 为条目 #{entry_id} 添加想法")
        return thought_id

    # ------------------------------------------------------------------
    # 清理函数
    # ------------------------------------------------------------------
    def clear_all_data(self) -> dict:
        """
        清理所有数据（包括 SQLite 和向量库）
        一键恢复干净状态
        """
        stats = {}

        # 1. 清理 SQLite 数据
        conn = self._get_conn()
        cur = conn.cursor()

        # 禁用外键约束以便快速删除
        cur.execute("PRAGMA foreign_keys = OFF")

        # 获取删除前的统计数据
        cur.execute("SELECT COUNT(*) FROM entries")
        stats["entries_deleted"] = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM thoughts")
        stats["thoughts_deleted"] = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM manual_connections")
        stats["connections_deleted"] = cur.fetchone()[0]

        # 删除所有数据
        cur.execute("DELETE FROM entries")
        cur.execute("DELETE FROM thoughts")
        cur.execute("DELETE FROM manual_connections")

        # 重置自增ID
        cur.execute(
            "DELETE FROM sqlite_sequence WHERE name IN ('entries', 'thoughts', 'manual_connections')"
        )

        # 启用外键约束
        cur.execute("PRAGMA foreign_keys = ON")
        conn.commit()

        # 2. 清理向量数据库
        try:
            # 删除并重建集合
            self.chroma_client.delete_collection(name="entries_vectors")
            self.chroma_client.delete_collection(name="thoughts_vectors")

            # 重新创建集合
            emb_func = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name="sentence-transformers/all-MiniLM-L6-v2"
            )
            self.entries_collection = self.chroma_client.get_or_create_collection(
                name="entries_vectors", embedding_function=emb_func
            )
            self.thoughts_collection = self.chroma_client.get_or_create_collection(
                name="thoughts_vectors", embedding_function=emb_func
            )

            stats["vector_collections_cleared"] = True
        except Exception as e:
            stats["vector_collections_error"] = str(e)

        stats["success"] = True
        stats["message"] = "所有数据已清理"
        print(f"🗑️ 已清理所有数据: {stats}")
        return stats

    def clear_by_category(self, category: str) -> dict:
        """
        清理指定类别的所有数据
        """
        conn = self._get_conn()
        cur = conn.cursor()

        # 获取要删除的条目ID
        cur.execute("SELECT id FROM entries WHERE category = ?", (category,))
        entry_ids = [row[0] for row in cur.fetchall()]

        if not entry_ids:
            return {"success": False, "message": f"类别 '{category}' 下没有数据"}

        # 删除相关数据
        stats = {
            "category": category,
            "entries_deleted": 0,
            "thoughts_deleted": 0,
            "connections_deleted": 0,
        }

        # 1. 删除手动关联
        cur.execute(
            """
            DELETE FROM manual_connections
            WHERE source_id IN ({}) OR target_id IN ({})
        """.format(",".join("?" * len(entry_ids)), ",".join("?" * len(entry_ids))),
            entry_ids * 2,
        )
        stats["connections_deleted"] = cur.rowcount

        # 2. 删除想法
        cur.execute(
            """
            DELETE FROM thoughts WHERE entry_id IN ({})
        """.format(",".join("?" * len(entry_ids))),
            entry_ids,
        )
        stats["thoughts_deleted"] = cur.rowcount

        # 3. 删除条目
        cur.execute("DELETE FROM entries WHERE category = ?", (category,))
        stats["entries_deleted"] = cur.rowcount

        conn.commit()

        # 4. 清理向量数据库中的相关数据
        try:
            # 删除条目向量
            entry_ids_to_delete = [f"entry_{eid}" for eid in entry_ids]
            self.entries_collection.delete(ids=entry_ids_to_delete)

            # 查找并删除相关的想法向量（需要额外查询）
            # 由于想法ID不确定，这里简化处理：重新索引
            self._rebuild_thoughts_vector_collection()

            stats["vector_cleaned"] = True
        except Exception as e:
            stats["vector_error"] = str(e)

        stats["success"] = True
        stats["message"] = f"类别 '{category}' 的数据已清理"
        print(f"🗑️ 已清理类别 '{category}' 的数据: {stats}")
        return stats

    def clear_old_data(self, days_old: int = 30) -> dict:
        """
        清理指定天数前的旧数据
        """
        conn = self._get_conn()
        cur = conn.cursor()

        # 计算截止日期
        from datetime import datetime, timedelta

        cutoff_date = (datetime.now() - timedelta(days=days_old)).strftime("%Y-%m-%d")

        # 获取要删除的条目ID
        cur.execute("SELECT id FROM entries WHERE created_at < ?", (cutoff_date,))
        old_entry_ids = [row[0] for row in cur.fetchall()]

        stats = {
            "cutoff_date": cutoff_date,
            "entries_deleted": 0,
            "thoughts_deleted": 0,
            "connections_deleted": 0,
        }

        if old_entry_ids:
            # 删除相关数据
            cur.execute(
                """
                DELETE FROM manual_connections
                WHERE source_id IN ({}) OR target_id IN ({})
            """.format(
                    ",".join("?" * len(old_entry_ids)),
                    ",".join("?" * len(old_entry_ids)),
                ),
                old_entry_ids * 2,
            )
            stats["connections_deleted"] = cur.rowcount

            cur.execute(
                """
                DELETE FROM thoughts WHERE entry_id IN ({})
            """.format(",".join("?" * len(old_entry_ids))),
                old_entry_ids,
            )
            stats["thoughts_deleted"] = cur.rowcount

            cur.execute("DELETE FROM entries WHERE created_at < ?", (cutoff_date,))
            stats["entries_deleted"] = cur.rowcount

            # 清理向量数据库
            try:
                entry_ids_to_delete = [f"entry_{eid}" for eid in old_entry_ids]
                self.entries_collection.delete(ids=entry_ids_to_delete)
                stats["vector_cleaned"] = True
            except Exception as e:
                stats["vector_error"] = str(e)
        else:
            stats["message"] = f"没有找到 {days_old} 天前的数据"

        conn.commit()
        stats["success"] = True
        print(f"🗑️ 已清理 {days_old} 天前的数据: {stats}")
        return stats

    def clear_test_data(self) -> dict:
        """
        清理测试数据（类别为 'test' 或包含 'demo' 标签的数据）
        """
        conn = self._get_conn()
        cur = conn.cursor()

        # 查找测试数据
        cur.execute("""
            SELECT id FROM entries
            WHERE category = 'test' OR tags LIKE '%"demo"%'
        """)
        test_entry_ids = [row[0] for row in cur.fetchall()]

        if not test_entry_ids:
            return {"success": False, "message": "没有找到测试数据"}

        stats = {
            "test_entries_deleted": len(test_entry_ids),
            "thoughts_deleted": 0,
            "connections_deleted": 0,
        }

        # 删除相关数据
        cur.execute(
            """
            DELETE FROM manual_connections
            WHERE source_id IN ({}) OR target_id IN ({})
        """.format(
                ",".join("?" * len(test_entry_ids)), ",".join("?" * len(test_entry_ids))
            ),
            test_entry_ids * 2,
        )
        stats["connections_deleted"] = cur.rowcount

        cur.execute(
            """
            DELETE FROM thoughts WHERE entry_id IN ({})
        """.format(",".join("?" * len(test_entry_ids))),
            test_entry_ids,
        )
        stats["thoughts_deleted"] = cur.rowcount

        cur.execute("""
            DELETE FROM entries
            WHERE category = 'test' OR tags LIKE '%"demo"%'
        """)

        conn.commit()

        # 清理向量数据库
        try:
            entry_ids_to_delete = [f"entry_{eid}" for eid in test_entry_ids]
            self.entries_collection.delete(ids=entry_ids_to_delete)
            stats["vector_cleaned"] = True
        except Exception as e:
            stats["vector_error"] = str(e)

        stats["success"] = True
        stats["message"] = "测试数据已清理"
        print(f"🧪 已清理测试数据: {stats}")
        return stats

    def _rebuild_thoughts_vector_collection(self) -> None:
        """
        重建想法向量集合（辅助函数）
        在批量删除后调用，确保向量库与数据库同步
        """
        try:
            # 删除并重建集合
            self.chroma_client.delete_collection(name="thoughts_vectors")

            emb_func = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name="sentence-transformers/all-MiniLM-L6-v2"
            )
            self.thoughts_collection = self.chroma_client.get_or_create_collection(
                name="thoughts_vectors", embedding_function=emb_func
            )

            # 重新添加所有想法（insight 和 connection 类型）
            conn = self._get_conn()
            cur = conn.cursor()
            cur.execute("""
                SELECT t.id, t.entry_id, t.thought, t.type
                FROM thoughts t
                WHERE t.type IN ('insight', 'connection')
            """)

            thoughts_to_add = []
            for thought_id, entry_id, thought, thought_type in cur.fetchall():
                thoughts_to_add.append(
                    {
                        "id": f"thought_{thought_id}",
                        "document": thought,
                        "metadata": {
                            "id": thought_id,
                            "entry_id": entry_id,
                            "type": thought_type,
                        },
                    }
                )

            if thoughts_to_add:
                self.thoughts_collection.add(
                    documents=[item["document"] for item in thoughts_to_add],
                    metadatas=[item["metadata"] for item in thoughts_to_add],
                    ids=[item["id"] for item in thoughts_to_add],
                )

            print(f"🔄 想法向量集合已重建，共 {len(thoughts_to_add)} 条想法")
        except Exception as e:
            print(f"⚠️ 重建想法向量集合时出错: {e}")

    # ------------------------------------------------------------------
    # 检索
    # ------------------------------------------------------------------
    def search_entries(
        self, query: str, search_type: str = "semantic", limit: int = 10
    ) -> list[dict]:
        if search_type == "semantic":
            return self._semantic_search(query, limit)
        if search_type == "keyword":
            return self._keyword_search(query, limit)
        # hybrid
        semantic = self._semantic_search(query, limit // 2)
        keyword = self._keyword_search(query, limit // 2)
        return self._merge_results(semantic, keyword)

    def _semantic_search(self, query: str, limit: int) -> list[dict]:
        results = self.entries_collection.query(
            query_texts=[query],
            n_results=limit,
            include=["documents", "metadatas", "distances"],
        )
        return self._format_vector_results(results)

    def _keyword_search(self, query: str, limit: int) -> list[dict]:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, content, tags, category, created_at
            FROM entries
            WHERE content LIKE ? OR tags LIKE ?
            ORDER BY created_at DESC
            LIMIT ?
        """,
            (f"%{query}%", f"%{query}%", limit),
        )
        rows = cur.fetchall()
        return [
            {
                "id": row[0],
                "content": row[1],
                "tags": json.loads(row[2]),
                "category": row[3],
                "created_at": row[4],
                "score": 1.0,
                "match_type": "keyword",
            }
            for row in rows
        ]

    # ------------------------------------------------------------------
    # 相似/关联
    # ------------------------------------------------------------------
    def find_similar_entries(
        self, entry_id_or_text: int | str, top_k: int = 5, threshold: float = 0.3
    ) -> list[dict]:
        if isinstance(entry_id_or_text, int):
            entry = self.get_entry(entry_id_or_text)
            if not entry:
                return []
            query_text = entry["content"]
        else:
            query_text = entry_id_or_text

        results = self.entries_collection.query(
            query_texts=[query_text],
            n_results=top_k + 3,
            include=["documents", "metadatas", "distances"],
        )
        similar = []
        for doc, meta, distance in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            if isinstance(entry_id_or_text, int) and meta.get("id") == entry_id_or_text:
                continue
            sim_score = 1.0 / (1.0 + distance)
            if sim_score < threshold:
                continue
            info = self.get_entry(meta.get("id"))
            if info:
                similar.append({**info, "similarity": sim_score, "distance": distance})
            if len(similar) >= top_k:
                break
        return similar

    def find_cross_domain_connections(
        self, category1: str, category2: str, top_k: int = 3
    ) -> list[dict]:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, content FROM entries WHERE category = ? LIMIT 10", (category1,)
        )
        cat1 = cur.fetchall()
        cur.execute(
            "SELECT id, content FROM entries WHERE category = ? LIMIT 10", (category2,)
        )
        cat2 = cur.fetchall()

        cross = []
        for id1, cont1 in cat1:
            for id2, cont2 in cat2:
                emb1 = self.embedder.encode(cont1)
                emb2 = self.embedder.encode(cont2)
                sim = float(
                    np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
                )
                if sim > 0.4:
                    cross.append(
                        {
                            "entry1_id": id1,
                            "entry2_id": id2,
                            "content1": cont1[:100],
                            "content2": cont2[:100],
                            "similarity": sim,
                            "categories": f"{category1} ↔ {category2}",
                        }
                    )
        cross.sort(key=lambda x: x["similarity"], reverse=True)
        return cross[:top_k]

    # ------------------------------------------------------------------
    # 统计 / 图谱
    # ------------------------------------------------------------------
    def get_entry_stats(self, entry_id: int) -> dict | None:
        entry = self.get_entry(entry_id)
        if not entry:
            return None
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM thoughts WHERE entry_id = ?", (entry_id,))
        thought_cnt = cur.fetchone()[0]
        similar = self.find_similar_entries(entry_id, top_k=20, threshold=0.2)
        categories = {sim["category"] for sim in similar[:5]}
        return {
            "entry": entry,
            "thought_count": thought_cnt,
            "similar_entry_count": len(similar),
            "connected_categories": list(categories),
            "first_thought_at": self._get_first_thought_date(entry_id),
            "last_updated": entry["created_at"],
        }

    def get_knowledge_graph(
        self, center_entry_id: int | None = None, depth: int = 1
    ) -> dict:
        if center_entry_id:
            center = self.get_entry(center_entry_id)
            if not center:
                return {}
            links = self.find_similar_entries(center_entry_id, top_k=10)
            return {
                "center": center,
                "nodes": [center] + links,
                "links": [
                    {
                        "source": center_entry_id,
                        "target": ln["id"],
                        "strength": ln["similarity"],
                    }
                    for ln in links
                ],
            }
        # 整体简化图谱
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute("SELECT id, content FROM entries LIMIT 20")
        nodes = [{"id": row[0], "name": row[1][:50]} for row in cur.fetchall()]
        links = []
        for i in range(min(10, len(nodes))):
            for j in range(i + 1, min(i + 4, len(nodes))):
                links.append(
                    {
                        "source": nodes[i]["id"],
                        "target": nodes[j]["id"],
                        "strength": 0.5 + np.random.rand() * 0.3,
                    }
                )
        return {"nodes": nodes, "links": links}

    # ------------------------------------------------------------------
    # 辅助
    # ------------------------------------------------------------------
    def get_entry(self, entry_id: int) -> dict | None:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, content, summary, tags, category, created_at
            FROM entries WHERE id = ?
        """,
            (entry_id,),
        )
        row = cur.fetchone()
        if row:
            return {
                "id": row[0],
                "content": row[1],
                "summary": row[2],
                "tags": json.loads(row[3]),
                "category": row[4],
                "created_at": row[5],
            }
        return None

    def _format_vector_results(self, results) -> list[dict]:
        formatted = []
        for doc, meta, distance in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            similarity = 1.0 / (1.0 + distance)
            formatted.append(
                {
                    "id": meta.get("id"),
                    "content": doc,
                    "tags": json.loads(meta.get("tags", "[]")),
                    "category": meta.get("category"),
                    "score": similarity,
                    "distance": distance,
                    "match_type": "semantic",
                }
            )
        return formatted

    def _merge_results(self, semantic: list[dict], keyword: list[dict]) -> list[dict]:
        seen = set()
        merged = []
        for res in semantic:
            if res["id"] and res["id"] not in seen:
                merged.append(res)
                seen.add(res["id"])
        for res in keyword:
            if res["id"] not in seen:
                merged.append(res)
                seen.add(res["id"])
        merged.sort(key=lambda x: x.get("score", 0), reverse=True)
        return merged

    def _get_first_thought_date(self, entry_id: int) -> str | None:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT MIN(created_at) FROM thoughts WHERE entry_id = ?", (entry_id,)
        )
        return cur.fetchone()[0]

    # ------------------------------------------------------------------
    # 关闭
    # ------------------------------------------------------------------
    def close(self) -> None:
        """关闭当前线程的 SQLite 连接（如使用线程池可手动调用）"""
        if hasattr(self._local, "conn"):
            self._local.conn.close()
            delattr(self._local, "conn")


# ----------------------------------------------------------------------
# 使用示例（多线程安全）
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import concurrent.futures

    print("🧪 测试数据库清理功能...")

    # 创建知识系统实例
    store = KnowledgeSystem("knowledge.db")

    # 添加一些测试数据
    def add_test_data():
        print("\n📥 添加测试数据...")
        test_ids = []
        test_ids.append(
            store.add_entry(
                "Python的多线程编程基础",
                tags=["python", "threading", "demo"],
                category="test",
            )
        )
        test_ids.append(
            store.add_entry(
                "机器学习的基本概念", tags=["ml", "ai", "demo"], category="test"
            )
        )
        test_ids.append(
            store.add_entry(
                "数据库设计原则", tags=["database", "design"], category="general"
            )
        )

        # 添加一些想法
        for entry_id in test_ids[:2]:
            store.add_thought(entry_id, "这是一个测试想法", "insight")

        print(f"✅ 添加了 {len(test_ids)} 条测试数据")
        return test_ids

    test_ids = add_test_data()

    # 测试清理功能
    print("\n🧹 测试清理功能...")

    # 1. 清理测试数据
    print("\n1. 清理测试数据:")
    result = store.clear_test_data()
    print(f"   结果: {result}")

    # 2. 重新添加一些数据
    print("\n2. 重新添加一些数据:")
    new_ids = add_test_data()

    # 3. 按类别清理
    print("\n3. 按类别清理 ('test' 类别):")
    result = store.clear_by_category("test")
    print(f"   结果: {result}")

    # 4. 清理旧数据（假设没有旧数据）
    print("\n4. 清理30天前的旧数据:")
    result = store.clear_old_data(30)
    print(f"   结果: {result}")

    # 5. 清理所有数据（一键恢复干净状态）
    print("\n5. 一键清理所有数据:")
    result = store.clear_all_data()
    print(f"   结果: {result}")

    # 验证清理结果
    print("\n🔍 验证清理结果:")
    results = store.search_entries("测试", search_type="keyword", limit=5)
    print(f"   剩余条目数: {len(results)}")

    # 多线程测试
    print("\n🧵 多线程添加测试数据...")

    def worker(text: str) -> int:
        return store.add_entry(text, tags=["demo"], category="test")

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as exe:
        futures = [exe.submit(worker, f"多线程内容{i}") for i in range(10)]
        for f in concurrent.futures.as_completed(futures):
            print(f"   新增条目 ID: {f.result()}")

    # 再次一键清理
    print("\n🧹 再次一键清理所有数据:")
    result = store.clear_all_data()
    print(f"   结果: {result}")

    store.close()
    print("\n✅ 所有测试完成！")
