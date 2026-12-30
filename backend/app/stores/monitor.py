import datetime
import json
import time
import uuid
from typing import Any, Dict, List, Optional
from app.stores.base import BaseStore

DEFAULT_ALERT_THRESHOLDS: Dict[str, Any] = {
    "error_rate": 5.0,
    "duration_ms": 8000,
}

MODEL_COLOR_MAP = {
    "deepseek-chat": "linear-gradient(135deg,#3b82f6,#8b5cf6)",
    "deepseek-reasoner": "linear-gradient(135deg,#6366f1,#a855f7)",
    "glm-4-flash": "linear-gradient(135deg,#10b981,#059669)",
    "glm-4": "linear-gradient(135deg,#059669,#047857)",
    "gemini-helium": "linear-gradient(135deg,#a855f7,#ec4899)",
    "gemini-4-hydrogen": "linear-gradient(135deg,#38bdf8,#0284c7)",
    "gemini-4-neon": "linear-gradient(135deg,#2dd4bf,#0d9488)",
    "gemini-4-argon": "linear-gradient(135deg,#fb923c,#ea580c)",
    "gemini-4-carbon": "linear-gradient(135deg,#f43f5e,#e11d48)",
    "gemini-3.8-flash": "linear-gradient(135deg,#f59e0b,#d97706)",
    "gemini-2.5": "linear-gradient(135deg,#f59e0b,#d97706)",
    "gemini-2.0-flash": "linear-gradient(135deg,#fbbf24,#f59e0b)",
}
DEFAULT_MODEL_COLOR = "linear-gradient(135deg,#64748b,#475569)"


class MonitorStore(BaseStore):
    """运营监控中心 Store (API 流水日志、Token 统计、模型分布、错误率与耗时聚合)"""

    def log_call(
        self,
        user_id: Optional[str],
        session_id: Optional[str],
        model: str,
        provider: Optional[str] = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        duration_ms: int = 0,
        status: str = "success",
        error_msg: Optional[str] = None,
    ) -> str:
        """记录一次模型 API 调用流水 (安全持久化，从不阻断业务主流程)"""
        record_id = str(uuid.uuid4())
        now = time.time()
        resolved_total = total_tokens or (prompt_tokens + completion_tokens)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO api_call_logs (
                    id, user_id, session_id, model, provider,
                    prompt_tokens, completion_tokens, total_tokens,
                    duration_ms, status, error_msg, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record_id,
                    user_id,
                    session_id,
                    model,
                    provider or "unknown",
                    prompt_tokens,
                    completion_tokens,
                    resolved_total,
                    max(0, int(duration_ms)),
                    status,
                    error_msg or None,
                    now,
                ),
            )
            conn.commit()
        return record_id

    def get_monitor_overview(
        self,
        range_type: str = "7d",
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取运营监控概览统计及每日趋势折线数据 (近 7 日或近 30 日)"""
        days = 30 if range_type == "30d" else 7
        now = time.time()
        since_time = now - days * 86400

        where_clauses = ["created_at >= ?"]
        params: List[Any] = [since_time]

        if user_id:
            where_clauses.append("user_id = ?")
            params.append(user_id)

        where_sql = "WHERE " + " AND ".join(where_clauses)

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 聚合基础指标
            cursor.execute(
                f"""
                SELECT
                    COUNT(*) AS total_calls,
                    SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) AS success_calls,
                    SUM(CASE WHEN status IN ('error', 'aborted') THEN 1 ELSE 0 END) AS error_calls,
                    COALESCE(SUM(total_tokens), 0) AS total_tokens,
                    COALESCE(AVG(duration_ms), 0) AS avg_duration_ms
                FROM api_call_logs
                {where_sql}
                """,
                tuple(params),
            )
            row = cursor.fetchone()
            total_calls = int(row["total_calls"] or 0)
            success_calls = int(row["success_calls"] or 0)
            error_calls = int(row["error_calls"] or 0)
            total_tokens = int(row["total_tokens"] or 0)
            avg_duration_ms = int(round(row["avg_duration_ms"] or 0))

            failure_rate = (
                round((error_calls / total_calls * 100), 1) if total_calls > 0 else 0.0
            )

            # 按天聚合趋势数据
            cursor.execute(
                f"""
                SELECT
                    strftime('%m-%d', datetime(created_at, 'unixepoch', 'localtime')) AS day_str,
                    COUNT(*) AS day_calls,
                    SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) AS day_success,
                    COALESCE(SUM(total_tokens), 0) AS day_tokens
                FROM api_call_logs
                {where_sql}
                GROUP BY day_str
                ORDER BY created_at ASC
                """,
                tuple(params),
            )
            trend_rows = {r["day_str"]: r for r in cursor.fetchall()}

        # 补齐连续日期的标签与数值，确保 SVG 渲染平滑连续
        labels: List[str] = []
        calls_list: List[int] = []
        success_list: List[int] = []
        tokens_list: List[int] = []

        for i in range(days - 1, -1, -1):
            day_dt = datetime.datetime.fromtimestamp(now - i * 86400)
            day_label = day_dt.strftime("%m-%d")
            labels.append(day_label)
            if day_label in trend_rows:
                r = trend_rows[day_label]
                calls_list.append(int(r["day_calls"] or 0))
                success_list.append(int(r["day_success"] or 0))
                tokens_list.append(int(r["day_tokens"] or 0))
            else:
                calls_list.append(0)
                success_list.append(0)
                tokens_list.append(0)

        return {
            "scope": "mine" if user_id else "all",
            "range": range_type,
            "total_calls": total_calls,
            "success_calls": success_calls,
            "error_calls": error_calls,
            "failure_rate": failure_rate,
            "total_tokens": total_tokens,
            "avg_duration_ms": avg_duration_ms,
            "trend": {
                "labels": labels,
                "calls": calls_list,
                "success": success_list,
                "tokens": tokens_list,
            },
        }

    def get_monitor_model_distribution(
        self,
        range_type: str = "7d",
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """获取指定时间范围内的模型调用分布比例"""
        days = 30 if range_type == "30d" else 7
        now = time.time()
        since_time = now - days * 86400

        where_clauses = ["created_at >= ?"]
        params: List[Any] = [since_time]

        if user_id:
            where_clauses.append("user_id = ?")
            params.append(user_id)

        where_sql = "WHERE " + " AND ".join(where_clauses)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT
                    model,
                    provider,
                    COUNT(*) AS call_count,
                    COALESCE(SUM(total_tokens), 0) AS total_tokens,
                    COALESCE(AVG(duration_ms), 0) AS avg_duration_ms
                FROM api_call_logs
                {where_sql}
                GROUP BY model
                ORDER BY call_count DESC
                """,
                tuple(params),
            )
            rows = cursor.fetchall()

        total_sum = sum(int(r["call_count"] or 0) for r in rows)
        total_tokens_sum = sum(int(r["total_tokens"] or 0) for r in rows)
        result: List[Dict[str, Any]] = []

        for r in rows:
            count = int(r["call_count"] or 0)
            tokens = int(r["total_tokens"] or 0)
            call_pct = round(count / total_sum * 100, 1) if total_sum > 0 else 0.0
            token_pct = (
                round(tokens / total_tokens_sum * 100, 1)
                if total_tokens_sum > 0
                else 0.0
            )
            model_name = r["model"] or "unknown"
            color = MODEL_COLOR_MAP.get(model_name, DEFAULT_MODEL_COLOR)
            result.append(
                {
                    "model": model_name,
                    "provider": r["provider"] or "unknown",
                    "call_count": count,
                    "total_tokens": tokens,
                    "avg_duration_ms": int(round(r["avg_duration_ms"] or 0)),
                    "percent": token_pct,  # 默认按 Token 占比
                    "token_percent": token_pct,
                    "call_percent": call_pct,
                    "color": color,
                }
            )

        return result

    def get_token_summary(
        self,
        range_type: str = "7d",
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取 Token 用量总览（按输入 Prompt / 输出 Completion / Total 聚合，无金额）"""
        days = 30 if range_type == "30d" else 7
        now = time.time()
        since_time = now - days * 86400

        where_clauses = ["created_at >= ?"]
        params: List[Any] = [since_time]

        if user_id:
            where_clauses.append("user_id = ?")
            params.append(user_id)

        where_sql = "WHERE " + " AND ".join(where_clauses)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT
                    COALESCE(SUM(prompt_tokens), 0) AS total_prompt,
                    COALESCE(SUM(completion_tokens), 0) AS total_completion,
                    COALESCE(SUM(total_tokens), 0) AS total_tokens,
                    COUNT(*) AS total_calls
                FROM api_call_logs
                {where_sql}
                """,
                tuple(params),
            )
            row = cursor.fetchone()
            total_prompt = int(row["total_prompt"] or 0)
            total_completion = int(row["total_completion"] or 0)
            total_tokens = int(row["total_tokens"] or 0)
            total_calls = int(row["total_calls"] or 0)

            cursor.execute(
                f"""
                SELECT
                    model,
                    provider,
                    COUNT(*) AS calls,
                    COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                    COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                    COALESCE(SUM(total_tokens), 0) AS total_tokens
                FROM api_call_logs
                {where_sql}
                GROUP BY model
                ORDER BY total_tokens DESC
                """,
                tuple(params),
            )
            model_rows = cursor.fetchall()

        by_model = []
        for mr in model_rows:
            mtok = int(mr["total_tokens"] or 0)
            pct = round(mtok / total_tokens * 100, 1) if total_tokens > 0 else 0.0
            by_model.append(
                {
                    "model": mr["model"],
                    "provider": mr["provider"] or "unknown",
                    "calls": int(mr["calls"] or 0),
                    "prompt_tokens": int(mr["prompt_tokens"] or 0),
                    "completion_tokens": int(mr["completion_tokens"] or 0),
                    "total_tokens": mtok,
                    "percent": pct,
                }
            )

        return {
            "scope": "mine" if user_id else "all",
            "range": range_type,
            "total_tokens": total_tokens,
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "total_calls": total_calls,
            "by_model": by_model,
        }

    def get_slow_calls(
        self,
        range_type: str = "7d",
        threshold_ms: int = 3000,
        limit: int = 20,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取慢调用排行列表（按 duration_ms 降序，超阈值标红）"""
        days = 30 if range_type == "30d" else 7
        now = time.time()
        since_time = now - days * 86400
        limit = min(50, max(1, int(limit)))

        where_clauses = ["created_at >= ?"]
        params: List[Any] = [since_time]

        if user_id:
            where_clauses.append("user_id = ?")
            params.append(user_id)

        where_sql = "WHERE " + " AND ".join(where_clauses)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT
                    id, user_id, session_id, model, provider,
                    prompt_tokens, completion_tokens, total_tokens,
                    duration_ms, status, error_msg, created_at
                FROM api_call_logs
                {where_sql}
                ORDER BY duration_ms DESC
                LIMIT ?
                """,
                tuple(params + [limit]),
            )
            rows = cursor.fetchall()

        items = []
        for idx, r in enumerate(rows):
            created_ts = float(r["created_at"])
            dt = datetime.datetime.fromtimestamp(created_ts)
            dur = int(r["duration_ms"] or 0)
            items.append(
                {
                    "rank": idx + 1,
                    "id": r["id"],
                    "session_id": r["session_id"] or "",
                    "user_id": r["user_id"] or "",
                    "model": r["model"],
                    "provider": r["provider"],
                    "duration_ms": dur,
                    "prompt_tokens": int(r["prompt_tokens"] or 0),
                    "completion_tokens": int(r["completion_tokens"] or 0),
                    "total_tokens": int(r["total_tokens"] or 0),
                    "status": r["status"],
                    "error_msg": r["error_msg"] or "",
                    "created_at": created_ts,
                    "time_str": dt.strftime("%m-%d %H:%M:%S"),
                    "is_slow": dur > threshold_ms,
                }
            )

        return {
            "scope": "mine" if user_id else "all",
            "range": range_type,
            "threshold_ms": threshold_ms,
            "count": len(items),
            "items": items,
        }

    def get_user_breakdown(
        self,
        range_type: str = "7d",
        limit: int = 20,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取用户维度下钻聚合排行（按总 Token 降序，仅调用数与 Token，无成本）"""
        days = 30 if range_type == "30d" else 7
        now = time.time()
        since_time = now - days * 86400
        limit = min(50, max(1, int(limit)))

        where_clauses = ["c.created_at >= ?"]
        params: List[Any] = [since_time]

        if user_id:
            where_clauses.append("c.user_id = ?")
            params.append(user_id)

        where_sql = "WHERE " + " AND ".join(where_clauses)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT
                    c.user_id,
                    COALESCE(u.display_name, u.username, c.user_id) AS display_name,
                    u.username,
                    COUNT(*) AS calls,
                    COALESCE(SUM(c.prompt_tokens), 0) AS prompt_tokens,
                    COALESCE(SUM(c.completion_tokens), 0) AS completion_tokens,
                    COALESCE(SUM(c.total_tokens), 0) AS total_tokens
                FROM api_call_logs c
                LEFT JOIN users u ON c.user_id = u.id
                {where_sql}
                GROUP BY c.user_id
                ORDER BY total_tokens DESC, calls DESC
                LIMIT ?
                """,
                tuple(params + [limit]),
            )
            rows = cursor.fetchall()

        max_calls = max((int(r["calls"] or 0) for r in rows), default=1)
        max_tokens = max((int(r["total_tokens"] or 0) for r in rows), default=1)

        users_list = []
        for idx, r in enumerate(rows):
            calls_cnt = int(r["calls"] or 0)
            tok_cnt = int(r["total_tokens"] or 0)
            users_list.append(
                {
                    "rank": idx + 1,
                    "user_id": r["user_id"] or "",
                    "name": r["display_name"] or r["username"] or "未知用户",
                    "username": r["username"] or "",
                    "calls": calls_cnt,
                    "prompt_tokens": int(r["prompt_tokens"] or 0),
                    "completion_tokens": int(r["completion_tokens"] or 0),
                    "total_tokens": tok_cnt,
                    "call_ratio": round(calls_cnt / max_calls * 100, 1),
                    "token_ratio": round(tok_cnt / max_tokens * 100, 1),
                }
            )

        return {
            "scope": "mine" if user_id else "all",
            "range": range_type,
            "users": users_list,
        }

    def get_session_breakdown(
        self,
        range_type: str = "7d",
        limit: int = 20,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取会话维度下钻聚合排行（展示会话标题与作品名，按 Token 降序）"""
        days = 30 if range_type == "30d" else 7
        now = time.time()
        since_time = now - days * 86400
        limit = min(50, max(1, int(limit)))

        where_clauses = ["c.created_at >= ?"]
        params: List[Any] = [since_time]

        if user_id:
            where_clauses.append("c.user_id = ?")
            params.append(user_id)

        where_sql = "WHERE " + " AND ".join(where_clauses)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT
                    c.session_id,
                    COALESCE(
                        s.title,
                        CASE
                            WHEN ch.name IS NOT NULL THEN '🎭 ' || ch.name || '（角色对话）'
                            WHEN vch.title IS NOT NULL THEN '🎬 短视频分镜 · ' || vch.title
                            ELSE '未命名会话'
                        END
                    ) AS session_title,
                    COALESCE(w.title, rw.title, vw.title, '独立会话') AS work_title,
                    c.user_id,
                    COUNT(*) AS calls,
                    COALESCE(SUM(c.prompt_tokens), 0) AS prompt_tokens,
                    COALESCE(SUM(c.completion_tokens), 0) AS completion_tokens,
                    COALESCE(SUM(c.total_tokens), 0) AS total_tokens
                FROM api_call_logs c
                LEFT JOIN sessions s ON c.session_id = s.id
                LEFT JOIN works w ON s.work_id = w.id
                LEFT JOIN role_chat_sessions rcs ON c.session_id = rcs.id
                LEFT JOIN characters ch ON rcs.character_id = ch.id
                LEFT JOIN works rw ON rcs.work_id = rw.id
                LEFT JOIN chapters vch ON c.session_id = 'video:' || vch.id
                LEFT JOIN works vw ON vch.work_id = vw.id
                {where_sql}
                GROUP BY c.session_id
                ORDER BY total_tokens DESC, calls DESC
                LIMIT ?
                """,
                tuple(params + [limit]),
            )
            rows = cursor.fetchall()

        max_tokens = max((int(r["total_tokens"] or 0) for r in rows), default=1)
        sessions_list = []
        for idx, r in enumerate(rows):
            tok_cnt = int(r["total_tokens"] or 0)
            sessions_list.append(
                {
                    "rank": idx + 1,
                    "session_id": r["session_id"] or "",
                    "title": r["session_title"],
                    "work_title": r["work_title"],
                    "user_id": r["user_id"] or "",
                    "calls": int(r["calls"] or 0),
                    "prompt_tokens": int(r["prompt_tokens"] or 0),
                    "completion_tokens": int(r["completion_tokens"] or 0),
                    "total_tokens": tok_cnt,
                    "token_ratio": round(tok_cnt / max_tokens * 100, 1),
                }
            )

        return {
            "scope": "mine" if user_id else "all",
            "range": range_type,
            "sessions": sessions_list,
        }

    def cleanup_logs(self, retention_days: int = 90) -> Dict[str, Any]:
        """按照保留策略清理旧日志（0 = 关闭，>0 = 删除 N 天前记录）"""
        if retention_days <= 0:
            return {
                "deleted": 0,
                "cutoff_date": None,
                "retention_days": 0,
                "message": "已关闭自动清理，未删除任何记录",
            }

        now = time.time()
        cutoff_ts = now - retention_days * 86400
        cutoff_dt = datetime.datetime.fromtimestamp(cutoff_ts)
        cutoff_date_str = cutoff_dt.strftime("%Y-%m-%d %H:%M:%S")

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM api_call_logs WHERE created_at < ?",
                (cutoff_ts,),
            )
            deleted = cursor.rowcount
            conn.commit()

        return {
            "deleted": max(0, deleted),
            "cutoff_date": cutoff_date_str,
            "retention_days": retention_days,
            "message": f"成功清理 {deleted} 条过期调用日志（保留最近 {retention_days} 天）",
        }

    def get_monitor_calls(
        self,
        page: int = 1,
        size: int = 20,
        status: Optional[str] = None,
        model: Optional[str] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取调用流水明细列表（支持按状态/模型/用户/会话筛选与分页）"""
        page = max(1, int(page))
        size = min(100, max(1, int(size)))
        offset = (page - 1) * size

        where_clauses: List[str] = []
        params: List[Any] = []

        if user_id:
            where_clauses.append("user_id = ?")
            params.append(user_id)

        if session_id:
            where_clauses.append("session_id = ?")
            params.append(session_id)

        if status and status != "all":
            where_clauses.append("status = ?")
            params.append(status)

        if model and model != "all":
            where_clauses.append("model = ?")
            params.append(model)

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"SELECT COUNT(*) AS total FROM api_call_logs {where_sql}",
                tuple(params),
            )
            total = int(cursor.fetchone()["total"] or 0)

            cursor.execute(
                f"""
                SELECT
                    id, user_id, session_id, model, provider,
                    prompt_tokens, completion_tokens, total_tokens,
                    duration_ms, status, error_msg, created_at
                FROM api_call_logs
                {where_sql}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                tuple(params + [size, offset]),
            )
            rows = cursor.fetchall()

        total_pages = max(1, (total + size - 1) // size) if total > 0 else 1
        items = []
        for r in rows:
            created_ts = float(r["created_at"])
            dt = datetime.datetime.fromtimestamp(created_ts)
            items.append(
                {
                    "id": r["id"],
                    "user_id": r["user_id"],
                    "session_id": r["session_id"],
                    "model": r["model"],
                    "provider": r["provider"],
                    "prompt_tokens": int(r["prompt_tokens"] or 0),
                    "completion_tokens": int(r["completion_tokens"] or 0),
                    "total_tokens": int(r["total_tokens"] or 0),
                    "duration_ms": int(r["duration_ms"] or 0),
                    "status": r["status"],
                    "error_msg": r["error_msg"] or "",
                    "created_at": created_ts,
                    "time_str": dt.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )

        return {
            "total": total,
            "page": page,
            "size": size,
            "total_pages": total_pages,
            "items": items,
        }

    # ---------- 迭代 3：阈值告警配置与实时评估 ----------

    def get_alert_config(self) -> Dict[str, Any]:
        """读取全局告警阈值配置（bot_settings.monitor_alert_thresholds），异常时回退默认值"""
        try:
            with self._get_conn() as conn:
                row = conn.execute(
                    "SELECT value FROM bot_settings WHERE user_id = '__global__' AND key = 'monitor_alert_thresholds'"
                ).fetchone()
                if row and row["value"]:
                    parsed = json.loads(row["value"])
                    return {
                        "error_rate": float(parsed.get("error_rate", DEFAULT_ALERT_THRESHOLDS["error_rate"])),
                        "duration_ms": int(parsed.get("duration_ms", DEFAULT_ALERT_THRESHOLDS["duration_ms"])),
                        "using_default": False,
                    }
        except Exception:
            pass
        return {**DEFAULT_ALERT_THRESHOLDS, "using_default": True}

    def update_alert_config(
        self,
        error_rate: Optional[float] = None,
        duration_ms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """更新全局告警阈值配置，持久化至 bot_settings"""
        current = self.get_alert_config()
        new_error_rate = float(current["error_rate"]) if error_rate is None else float(error_rate)
        new_duration_ms = int(current["duration_ms"]) if duration_ms is None else int(duration_ms)

        if not (0.0 <= new_error_rate <= 100.0):
            raise ValueError("错误率阈值必须在 0 到 100 之间")
        if new_duration_ms != 0 and not (1000 <= new_duration_ms <= 120000):
            raise ValueError("平均耗时阈值必须为 0（关闭）或在 1000 到 120000 ms 之间")

        payload = {
            "error_rate": round(new_error_rate, 1),
            "duration_ms": new_duration_ms,
        }
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO bot_settings (user_id, key, value)
                VALUES ('__global__', 'monitor_alert_thresholds', ?)
                ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value
                """,
                (json.dumps(payload),),
            )
            conn.commit()
        return {**payload, "using_default": False}

    def evaluate_alerts(
        self,
        overview: Dict[str, Any],
        range_type: str = "7d",
        is_admin_all_scope: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        基于 /overview 实时评估告警（方案 A）：
        - 仅 admin 全站视图判定；member 个人视图返回 []
        - 调用数为 0 时不判定告警
        - 严格大于（>）阈值才触发；阈值为 0 表示关闭
        """
        if not is_admin_all_scope or int(overview.get("total_calls") or 0) == 0:
            return []

        cfg = self.get_alert_config()
        alerts: List[Dict[str, Any]] = []

        err_thr = float(cfg.get("error_rate", 5.0))
        cur_err = float(overview.get("failure_rate") or 0.0)
        if err_thr > 0 and cur_err > err_thr:
            exceed_pct = round(((cur_err - err_thr) / err_thr) * 100, 1)
            alerts.append(
                {
                    "type": "error_rate",
                    "label": "错误率",
                    "current": cur_err,
                    "threshold": err_thr,
                    "unit": "%",
                    "window": range_type,
                    "exceed_pct": exceed_pct,
                    "severity": "red",
                }
            )

        dur_thr = int(cfg.get("duration_ms", 8000))
        cur_dur = int(overview.get("avg_duration_ms") or 0)
        if dur_thr > 0 and cur_dur > dur_thr:
            exceed_pct = round(((cur_dur - dur_thr) / dur_thr) * 100, 1)
            alerts.append(
                {
                    "type": "duration_ms",
                    "label": "平均耗时",
                    "current": cur_dur,
                    "threshold": dur_thr,
                    "unit": "ms",
                    "window": range_type,
                    "exceed_pct": exceed_pct,
                    "severity": "amber",
                }
            )

        return alerts

    # ---------- 迭代 4（3-二期）：Markdown 周期报表生成 ----------

    def generate_markdown_report(
        self,
        range_type: str = "7d",
        user_id: Optional[str] = None,
    ) -> str:
        """
        复用现有 MonitorStore 方法生成固定 7 章节 Markdown 周期报告（全程零金额）
        """
        clean_range = "30d" if range_type == "30d" else "7d"
        window_label = "近 30 日" if clean_range == "30d" else "近 7 日"
        scope_label = "全站汇总" if user_id is None else "我的调用"
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        overview = self.get_monitor_overview(range_type=clean_range, user_id=user_id)
        total_calls = int(overview.get("total_calls") or 0)

        lines: List[str] = [
            f"# 运营监控中心周期报告（{window_label}）",
            "",
            f"- **生成时间**：{now_str}",
            f"- **统计窗口**：{window_label}（`{clean_range}`）",
            f"- **数据维度**：{scope_label}",
            "",
        ]

        if total_calls == 0:
            lines.extend([
                "## 1. 核心指标概览",
                "",
                "> 当前统计窗口暂无调用记录。",
                "",
                "## 2. 口径说明",
                "",
                "- Token 数据来自模型 API 返回；标注「未取到用量」的记录表示接口未提供统计。",
                "- **本报告按 Token 口径统计，不含金额；如需成本估算请自行按单价核算。**",
                "",
            ])
            return "\n".join(lines)

        token_summary = self.get_token_summary(range_type=clean_range, user_id=user_id)
        slow_res = self.get_slow_calls(range_type=clean_range, threshold_ms=3000, limit=10, user_id=user_id)
        dist_res = self.get_monitor_model_distribution(range_type=clean_range, user_id=user_id)

        # 2. 核心指标概览
        lines.extend([
            "## 1. 核心指标概览",
            "",
            "| 指标 | 数值 |",
            "|---|---|",
            f"| 调用总数 | {total_calls} |",
            f"| 成功数 | {overview.get('success_calls', 0)} |",
            f"| 失败数 | {overview.get('error_calls', 0)} |",
            f"| 错误率 | {overview.get('failure_rate', 0)}% |",
            f"| 平均耗时 | {overview.get('avg_duration_ms', 0)} ms |",
            f"| 总 Token | {overview.get('total_tokens', 0)} |",
            "",
        ])

        # 3. 调用趋势
        trend = overview.get("trend") or {}
        labels = trend.get("labels") or []
        calls_arr = trend.get("calls") or []
        succ_arr = trend.get("success") or []
        tok_arr = trend.get("tokens") or []
        lines.extend([
            "## 2. 调用趋势",
            "",
            "| 日期 | 调用总数 | 成功数 | Token 用量 |",
            "|---|---|---|---|",
        ])
        for idx, lbl in enumerate(labels):
            c_v = calls_arr[idx] if idx < len(calls_arr) else 0
            s_v = succ_arr[idx] if idx < len(succ_arr) else 0
            t_v = tok_arr[idx] if idx < len(tok_arr) else 0
            t_str = str(t_v) if t_v > 0 or c_v == 0 else "未取到用量"
            lines.append(f"| {lbl} | {c_v} | {s_v} | {t_str} |")
        lines.append("")

        # 4. Token 用量（按模型）
        lines.extend([
            "## 3. Token 用量（按模型）",
            "",
            "| 模型 | 调用数 | 输入 Token | 输出 Token | 总 Token |",
            "|---|---|---|---|---|",
        ])
        for m in token_summary.get("by_model") or []:
            tot = int(m.get("total_tokens") or 0)
            tot_str = str(tot) if tot > 0 else "未取到用量"
            lines.append(
                f"| {m.get('model')} | {m.get('calls', 0)} | {m.get('prompt_tokens', 0)} | {m.get('completion_tokens', 0)} | {tot_str} |"
            )
        lines.append("")

        # 5. 慢调用 Top
        lines.extend([
            "## 4. 慢调用 Top",
            "",
            "| 时间 | 模型 | 耗时 (ms) | 状态 | Token |",
            "|---|---|---|---|---|",
        ])
        slow_items = slow_res.get("items") or []
        if slow_items:
            for item in slow_items:
                tok = int(item.get("total_tokens") or 0)
                tok_str = str(tok) if tok > 0 else "未取到用量"
                lines.append(
                    f"| {item.get('time_str', '')} | {item.get('model', '')} | {item.get('duration_ms', 0)} | {item.get('status', '')} | {tok_str} |"
                )
        else:
            lines.append("| - | 暂无慢调用记录 | - | - | - |")
        lines.append("")

        # 6. 模型调用分布
        lines.extend([
            "## 5. 模型调用分布",
            "",
            "| 模型 | 调用次数 | 调用占比 | Token 用量 | Token 占比 |",
            "|---|---|---|---|---|",
        ])
        dist_models = dist_res if isinstance(dist_res, list) else (dist_res.get("models") or [])
        for m in dist_models:
            tot = int(m.get("total_tokens") or 0)
            tot_str = str(tot) if tot > 0 else "未取到用量"
            lines.append(
                f"| {m.get('model')} | {m.get('call_count', 0)} | {m.get('call_percent', 0)}% | {tot_str} | {m.get('token_percent', 0)}% |"
            )
        lines.append("")

        # 7. 口径说明
        lines.extend([
            "## 6. 口径说明",
            "",
            "- Token 数据来自模型 API 返回；标注「未取到用量」的记录表示接口未提供统计。",
            "- **本报告按 Token 口径统计，不含金额；如需成本估算请自行按单价核算。**",
            "",
        ])

        return "\n".join(lines)

