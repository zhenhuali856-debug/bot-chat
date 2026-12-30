import json
import time
import uuid
from typing import Any, Dict, List, Optional
from app.core.video_context import (
    build_video_system_prompt,
    parse_shots_from_markdown,
    shots_to_markdown,
)
from app.stores.base import BaseStore


class VideoPromptsStore(BaseStore):
    """
    短视频提示词平台 Store：
    - 复用 works / chapters / characters / materials 数据，只读拉取作品章节树
    - 独立持久化于 video_prompt_scripts 表，按 (user_id, chapter_id) 隔离
    """

    def list_video_work_tree(self, user_id: str) -> List[Dict[str, Any]]:
        """返回当前用户的「作品 → 章节」只读树，附带每章字数与是否已生成分镜标记"""
        uid = self._resolve_user_id(user_id)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, title, genre, summary, updated_at
                FROM works
                WHERE user_id = ?
                ORDER BY updated_at DESC, created_at DESC
                """,
                (uid,),
            )
            works = [dict(r) for r in cursor.fetchall()]

            cursor.execute(
                """
                SELECT
                    c.id, c.work_id, c.title, c.word_count, c.sort_order,
                    v.id AS script_id, v.shot_count AS script_shots, v.updated_at AS script_updated_at
                FROM chapters c
                LEFT JOIN video_prompt_scripts v
                    ON v.chapter_id = c.id AND v.user_id = ?
                WHERE c.user_id = ?
                ORDER BY c.sort_order ASC, c.created_at ASC
                """,
                (uid, uid),
            )
            chap_rows = cursor.fetchall()

        chaps_by_work: Dict[str, List[Dict[str, Any]]] = {}
        for r in chap_rows:
            chaps_by_work.setdefault(r["work_id"], []).append(
                {
                    "id": r["id"],
                    "work_id": r["work_id"],
                    "title": r["title"],
                    "word_count": int(r["word_count"] or 0),
                    "sort_order": int(r["sort_order"] or 0),
                    "has_script": bool(r["script_id"]),
                    "script_shots": int(r["script_shots"] or 0),
                    "script_updated_at": r["script_updated_at"],
                }
            )

        tree: List[Dict[str, Any]] = []
        for w in works:
            tree.append(
                {
                    "id": w["id"],
                    "title": w["title"],
                    "genre": w["genre"] or "",
                    "chapters": chaps_by_work.get(w["id"], []),
                }
            )
        return tree

    def _load_chapter_bundle(
        self, chapter_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        uid = self._resolve_user_id(user_id)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM chapters WHERE id = ? AND user_id = ?",
                (chapter_id, uid),
            )
            chap_row = cursor.fetchone()
            if not chap_row:
                return None
            chapter = dict(chap_row)

            cursor.execute(
                "SELECT * FROM works WHERE id = ? AND user_id = ?",
                (chapter["work_id"], uid),
            )
            work_row = cursor.fetchone()
            if not work_row:
                return None
            work = dict(work_row)

            cursor.execute(
                """
                SELECT * FROM characters
                WHERE work_id = ? AND user_id = ? AND is_active = 1
                ORDER BY created_at ASC
                """,
                (work["id"], uid),
            )
            characters = [dict(r) for r in cursor.fetchall()]

            cursor.execute(
                """
                SELECT * FROM materials
                WHERE work_id = ? AND user_id = ?
                ORDER BY updated_at DESC
                """,
                (work["id"], uid),
            )
            materials = [dict(r) for r in cursor.fetchall()]

            cursor.execute(
                """
                SELECT * FROM video_prompt_scripts
                WHERE chapter_id = ? AND user_id = ?
                """,
                (chapter_id, uid),
            )
            script_row = cursor.fetchone()
            script = dict(script_row) if script_row else None

        return {
            "work": work,
            "chapter": chapter,
            "characters": characters,
            "materials": materials,
            "script": script,
        }

    def get_video_chapter_detail(
        self, chapter_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """获取指定章节的短视频工作区详情：章节摘要、已保存分镜脚本与默认实时提示词"""
        bundle = self._load_chapter_bundle(chapter_id, user_id)
        if not bundle:
            return None

        work = bundle["work"]
        chapter = bundle["chapter"]
        script = bundle["script"]

        requested_shot_count = (
            int(script.get("requested_shot_count") or script.get("shot_count") or 15)
            if script
            else 15
        )
        shot_duration = (script.get("shot_duration") if script else None) or "5~8 秒"
        video_style = script["video_style"] if script else "写实电影感"
        temperature = float(script.get("temperature")) if (script and script.get("temperature") is not None) else 0.6
        inject_chars = bool(script["inject_characters"]) if script else True
        inject_mats = bool(script["inject_materials"]) if script else True

        prompt_info = build_video_system_prompt(
            work=work,
            chapter=chapter,
            characters=bundle["characters"],
            materials=bundle["materials"],
            shot_count=requested_shot_count,
            shot_duration=shot_duration,
            video_style=video_style,
            inject_characters=inject_chars,
            inject_materials=inject_mats,
        )

        shots: List[Dict[str, Any]] = []
        raw_md = ""
        model_used = ""
        updated_at = None
        if script:
            raw_md = script.get("raw_markdown") or ""
            model_used = script.get("model") or ""
            updated_at = script.get("updated_at")
            try:
                shots = json.loads(script.get("shots_json") or "[]")
            except Exception:
                shots = parse_shots_from_markdown(raw_md)

        content_text = (chapter.get("content") or "").strip()
        return {
            "work": {"id": work["id"], "title": work["title"], "genre": work.get("genre") or ""},
            "chapter": {
                "id": chapter["id"],
                "title": chapter["title"],
                "word_count": int(chapter.get("word_count") or 0),
                "has_content": bool(content_text),
                "excerpt": content_text[:240],
                "truncated": prompt_info["truncated"],
                "content_length": prompt_info["content_length"],
                "included_length": prompt_info["included_length"],
                "max_content_chars": prompt_info["max_content_chars"],
            },
            "params": {
                "shot_count": requested_shot_count,
                "requested_shot_count": requested_shot_count,
                "shot_duration": shot_duration,
                "video_style": video_style,
                "temperature": temperature,
                "inject_characters": inject_chars,
                "inject_materials": inject_mats,
            },
            "script": {
                "has_script": bool(script and (shots or raw_md)),
                "shots": shots,
                "actual_shot_count": len(shots),
                "requested_shot_count": requested_shot_count,
                "raw_markdown": raw_md,
                "model": model_used,
                "updated_at": updated_at,
            },
            "prompt_preview": prompt_info["system_prompt"],
            "char_anchors": prompt_info["char_anchors"],
            "mat_anchors": prompt_info["mat_anchors"],
        }

    def preview_video_prompt(
        self,
        chapter_id: str,
        user_id: str,
        shot_count: int = 15,
        shot_duration: str = "5~8 秒",
        video_style: str = "写实电影感",
        inject_characters: bool = True,
        inject_materials: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """按用户当前参数实时构造 System Prompt 与注入锚点清单"""
        bundle = self._load_chapter_bundle(chapter_id, user_id)
        if not bundle:
            return None

        info = build_video_system_prompt(
            work=bundle["work"],
            chapter=bundle["chapter"],
            characters=bundle["characters"],
            materials=bundle["materials"],
            shot_count=shot_count,
            shot_duration=shot_duration,
            video_style=video_style,
            inject_characters=inject_characters,
            inject_materials=inject_materials,
        )
        return {
            "chapter_has_content": bool((bundle["chapter"].get("content") or "").strip()),
            "work_id": bundle["work"]["id"],
            "chapter_title": bundle["chapter"]["title"],
            **info,
        }

    def save_video_prompt_script(
        self,
        work_id: str,
        chapter_id: str,
        user_id: str,
        raw_markdown: str,
        shots: Optional[List[Dict[str, Any]]] = None,
        shot_count: int = 15,
        requested_shot_count: Optional[int] = None,
        shot_duration: str = "5~8 秒",
        video_style: str = "写实电影感",
        temperature: float = 0.6,
        inject_characters: bool = True,
        inject_materials: bool = True,
        model: str = "",
    ) -> Dict[str, Any]:
        """保存或更新某章的分镜提示词脚本（区分用户设定目标镜头数与实际生成镜头数，G-05）"""
        uid = self._resolve_user_id(user_id)
        final_shots = shots if shots is not None else parse_shots_from_markdown(raw_markdown)
        final_md = raw_markdown.strip() if raw_markdown else shots_to_markdown(final_shots)
        actual_count = len(final_shots) or int(shot_count or 15)
        req_count = max(1, min(30, int(requested_shot_count or shot_count or actual_count)))
        clean_temp = max(0.0, min(1.5, float(temperature if temperature is not None else 0.6)))
        now = time.time()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id FROM video_prompt_scripts WHERE user_id = ? AND chapter_id = ?",
                (uid, chapter_id),
            )
            row = cursor.fetchone()
            if row:
                script_id = row["id"]
                cursor.execute(
                    """
                    UPDATE video_prompt_scripts
                    SET shot_count = ?, requested_shot_count = ?, shot_duration = ?,
                        video_style = ?, temperature = ?, inject_characters = ?,
                        inject_materials = ?, raw_markdown = ?, shots_json = ?,
                        model = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        actual_count,
                        req_count,
                        shot_duration or "5~8 秒",
                        video_style,
                        clean_temp,
                        1 if inject_characters else 0,
                        1 if inject_materials else 0,
                        final_md,
                        json.dumps(final_shots, ensure_ascii=False),
                        model or "",
                        now,
                        script_id,
                    ),
                )
            else:
                script_id = str(uuid.uuid4())
                cursor.execute(
                    """
                    INSERT INTO video_prompt_scripts (
                        id, user_id, work_id, chapter_id, shot_count, requested_shot_count,
                        shot_duration, video_style, temperature, inject_characters,
                        inject_materials, raw_markdown, shots_json, model, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        script_id,
                        uid,
                        work_id,
                        chapter_id,
                        actual_count,
                        req_count,
                        shot_duration or "5~8 秒",
                        video_style,
                        clean_temp,
                        1 if inject_characters else 0,
                        1 if inject_materials else 0,
                        final_md,
                        json.dumps(final_shots, ensure_ascii=False),
                        model or "",
                        now,
                        now,
                    ),
                )
            conn.commit()

        return {
            "id": script_id,
            "has_script": True,
            "shots": final_shots,
            "actual_shot_count": len(final_shots),
            "requested_shot_count": req_count,
            "temperature": clean_temp,
            "raw_markdown": final_md,
            "model": model or "",
            "updated_at": now,
        }

