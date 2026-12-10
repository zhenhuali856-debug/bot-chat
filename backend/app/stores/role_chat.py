import sqlite3
import time
import uuid
from typing import Any, Dict, List, Optional
from app.core.role_context import (
    build_role_llm_messages,
    build_role_system_prompt,
    extract_role_fact_layer,
    resolve_anchor_and_chapters,
)
from app.models import CreateChapterRequest, CreateCharacterRequest, CreateWorkRequest
from app.stores.base import BaseStore


def _infer_role_avatar(name: str, role_type: str, traits: str = "") -> str:
    """根据角色身份与特征智能匹配富有辨识度的头像徽标（对齐原型视觉）"""
    combined = f"{name} {role_type} {traits}"
    if any(k in combined for k in ("魏公", "帝", "王", "主公", "皇", "曹操")):
        return "👑"
    if any(k in combined for k in ("领航", "宇航", "舰", "星际", "太空")):
        return "🧑‍🚀"
    if any(k in combined for k in ("靖安", "侦探", "捕", "查", "刑", "主事")):
        return "🕵️"
    if any(k in combined for k in ("科学", "研究", "医", "博士", "实验")):
        return "🔬"
    if any(k in combined for k in ("剑", "侠", "将军", "战", "武")):
        return "⚔️"
    if any(k in combined for k in ("谋", "军师", "书", "文", "师")):
        return "📜"
    if "反派" in role_type:
        return "🎭"
    if "主角" in role_type:
        return "🌟"
    return (name or "角")[0]


class RoleChatStore(BaseStore):
    """
    角色素材平台 Store：
    - 人格数据 100% 复用 characters 表（is_active=1），不重复建角色定义表（AS-04）
    - 会话与消息独立存储于 role_chat_sessions / role_chat_messages，与创作态彻底隔离（AS-03）
    """

    def list_role_contacts(self, user_id: str) -> List[Dict[str, Any]]:
        """获取当前用户全部启用角色卡的微信式会话列表"""
        uid = self._resolve_user_id(user_id)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    c.*,
                    w.title AS work_title,
                    s.id AS session_id,
                    s.anchor_chapter_id AS anchor_chapter_id,
                    s.unread_count AS unread_count,
                    s.last_message AS last_message,
                    s.updated_at AS session_updated_at
                FROM characters c
                JOIN works w ON c.work_id = w.id
                LEFT JOIN role_chat_sessions s
                    ON s.character_id = c.id AND s.user_id = ?
                WHERE c.user_id = ? AND c.is_active = 1
                """,
                (uid, uid),
            )
            rows = cursor.fetchall()

            # 一次性查询该用户各作品的章节目录（轻量不含长正文，加速列表渲染）
            cursor.execute(
                """
                SELECT id, work_id, title, sort_order, created_at
                FROM chapters
                WHERE user_id = ?
                ORDER BY sort_order ASC, created_at ASC
                """,
                (uid,),
            )
            chap_rows = cursor.fetchall()

        chaps_by_work: Dict[str, List[Dict[str, Any]]] = {}
        for cr in chap_rows:
            wid = cr["work_id"]
            chaps_by_work.setdefault(wid, []).append(
                {
                    "id": cr["id"],
                    "title": cr["title"],
                    "sort_order": cr["sort_order"],
                }
            )

        contacts: List[Dict[str, Any]] = []
        for r in rows:
            wid = r["work_id"]
            w_chaps = chaps_by_work.get(wid, [])
            anchor_id = r["anchor_chapter_id"]
            anchor_chap, anchor_title, _ = resolve_anchor_and_chapters(w_chaps, anchor_id)

            traits = r["traits"] or ""
            speech_style = r["speech_style"] or ""
            is_sparse = not bool(traits.strip() and speech_style.strip())
            last_msg = (r["last_message"] or "").strip()
            sess_ts = r["session_updated_at"]
            char_ts = r["updated_at"] or r["created_at"] or 0.0

            contacts.append(
                {
                    "character_id": r["id"],
                    "name": r["name"],
                    "avatar": (r["avatar"] if "avatar" in r.keys() and r["avatar"] else "")
                    or _infer_role_avatar(r["name"], r["role_type"] or "", traits),
                    "work_id": wid,
                    "work_title": r["work_title"] or "未命名作品",
                    "role_type": r["role_type"] or "配角",
                    "traits": traits,
                    "appearance": r["appearance"] or "",
                    "speech_style": speech_style,
                    "background": r["background"] or "",
                    "relationships": r["relationships"] or "",
                    "notes": r["notes"] or "",
                    "is_sparse": is_sparse,
                    "session_id": r["session_id"] or "",
                    "anchor_chapter_id": anchor_id or (anchor_chap["id"] if anchor_chap else ""),
                    "is_custom_anchor": bool(anchor_id),
                    "anchor_title": anchor_title,
                    "last_message": last_msg or "点击开启第一人称亲历对话…",
                    "has_chat": bool(last_msg),
                    "unread_count": int(r["unread_count"] or 0),
                    "updated_at": float(sess_ts if last_msg and sess_ts else char_ts),
                    "chapters": w_chaps,
                }
            )

        # 已聊过的角色按最后对话时间倒序置顶，未聊过的按角色更新时间倒序
        contacts.sort(key=lambda x: (1 if x["has_chat"] else 0, x["updated_at"]), reverse=True)
        return contacts

    def _get_character_and_work(
        self, character_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        uid = self._resolve_user_id(user_id)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT c.*, w.title AS work_title
                FROM characters c
                JOIN works w ON c.work_id = w.id
                WHERE c.id = ? AND c.user_id = ?
                """,
                (character_id, uid),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def _list_work_full_chapters(
        self, work_id: str, user_id: str
    ) -> List[Dict[str, Any]]:
        uid = self._resolve_user_id(user_id)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, work_id, title, content, sort_order, created_at
                FROM chapters
                WHERE work_id = ? AND user_id = ?
                ORDER BY sort_order ASC, created_at ASC
                """,
                (work_id, uid),
            )
            return [dict(r) for r in cursor.fetchall()]

    def get_or_init_role_session_detail(
        self, character_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """打开某个角色的聊天会话（若首次打开则初始化会话与静态引导语），并返回完整角色态上下文"""
        uid = self._resolve_user_id(user_id)
        char_data = self._get_character_and_work(character_id, uid)
        if not char_data:
            return None

        work_id = char_data["work_id"]
        work_title = char_data["work_title"] or "这个故事"
        full_chapters = self._list_work_full_chapters(work_id, uid)

        now = time.time()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT * FROM role_chat_sessions
                WHERE user_id = ? AND character_id = ?
                """,
                (uid, character_id),
            )
            sess_row = cursor.fetchone()

            if not sess_row:
                sess_id = str(uuid.uuid4())
                _, anchor_title, _ = resolve_anchor_and_chapters(full_chapters, None)
                cursor.execute(
                    """
                    INSERT INTO role_chat_sessions (
                        id, user_id, character_id, work_id, anchor_chapter_id,
                        unread_count, last_message, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, NULL, 0, '', ?, ?)
                    """,
                    (sess_id, uid, character_id, work_id, now, now),
                )
                # §7.4 静态引导气泡：不消耗 LLM 调用，自然入场
                cursor.execute(
                    """
                    INSERT INTO role_chat_messages (session_id, user_id, sender, content, tag, created_at)
                    VALUES (?, ?, 'sys', ?, 'sys', ?),
                           (?, ?, 'role', '……有事？', 'static', ?)
                    """,
                    (
                        sess_id,
                        uid,
                        f"—— 认知锚点：{anchor_title} ——",
                        now,
                        sess_id,
                        uid,
                        now + 0.001,
                    ),
                )
                conn.commit()
                anchor_chapter_id = None
            else:
                sess_id = sess_row["id"]
                anchor_chapter_id = sess_row["anchor_chapter_id"]
                if sess_row["unread_count"]:
                    cursor.execute(
                        "UPDATE role_chat_sessions SET unread_count = 0 WHERE id = ?",
                        (sess_id,),
                    )
                    conn.commit()

            cursor.execute(
                """
                SELECT id, sender, content, tag, created_at
                FROM role_chat_messages
                WHERE session_id = ?
                ORDER BY created_at ASC, id ASC
                """,
                (sess_id,),
            )
            messages = [dict(m) for m in cursor.fetchall()]

        anchor_chap, anchor_title, upto_chaps = resolve_anchor_and_chapters(
            full_chapters, anchor_chapter_id
        )
        fact_layer, has_real_facts = extract_role_fact_layer(
            char_name=char_data["name"],
            chapters_up_to_anchor=upto_chaps,
            char_background=char_data.get("background") or "",
        )
        system_prompt = build_role_system_prompt(
            character=char_data,
            work_title=work_title,
            anchor_title=anchor_title,
            fact_layer=fact_layer,
        )

        traits = char_data.get("traits") or ""
        speech_style = char_data.get("speech_style") or ""

        return {
            "session_id": sess_id,
            "character": {
                "character_id": char_data["id"],
                "name": char_data["name"],
                "avatar": (char_data.get("avatar") or "").strip()
                or _infer_role_avatar(
                    char_data["name"], char_data.get("role_type") or "", traits
                ),
                "work_id": work_id,
                "work_title": work_title,
                "role_type": char_data.get("role_type") or "配角",
                "traits": traits,
                "appearance": char_data.get("appearance") or "",
                "speech_style": speech_style,
                "background": char_data.get("background") or "",
                "relationships": char_data.get("relationships") or "",
                "notes": char_data.get("notes") or "",
                "is_sparse": not bool(traits.strip() and speech_style.strip()),
            },
            "anchor": {
                "anchor_chapter_id": anchor_chapter_id or (anchor_chap["id"] if anchor_chap else ""),
                "is_custom_anchor": bool(anchor_chapter_id),
                "anchor_title": anchor_title,
                "chapters": [
                    {"id": c["id"], "title": c["title"], "sort_order": c["sort_order"]}
                    for c in full_chapters
                ],
            },
            "fact_layer": fact_layer,
            "has_real_facts": has_real_facts,
            "system_prompt": system_prompt,
            "messages": messages,
        }

    def append_role_chat_message(
        self,
        session_id: str,
        sender: str,
        content: str,
        tag: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """追加一条角色对话消息并更新会话摘要"""
        uid = self._resolve_user_id(user_id)
        now = time.time()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO role_chat_messages (session_id, user_id, sender, content, tag, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, uid, sender, content, tag or "", now),
            )
            msg_id = cursor.lastrowid
            if sender in ("user", "role") and tag != "static":
                preview = content.replace("\n", " ").strip()[:60]
                cursor.execute(
                    """
                    UPDATE role_chat_sessions
                    SET last_message = ?, updated_at = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (preview, now, session_id, uid),
                )
            conn.commit()
        return {
            "id": msg_id,
            "sender": sender,
            "content": content,
            "tag": tag or "",
            "created_at": now,
        }

    def clear_role_chat_messages(
        self, character_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """清空当前角色对话记录（认知锚点保持不变）"""
        uid = self._resolve_user_id(user_id)
        detail = self.get_or_init_role_session_detail(character_id, uid)
        if not detail:
            return None

        sess_id = detail["session_id"]
        anchor_title = detail["anchor"]["anchor_title"]
        now = time.time()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM role_chat_messages WHERE session_id = ? AND user_id = ?",
                (sess_id, uid),
            )
            cursor.execute(
                """
                INSERT INTO role_chat_messages (session_id, user_id, sender, content, tag, created_at)
                VALUES (?, ?, 'sys', ?, 'sys', ?),
                       (?, ?, 'role', '……有事？', 'static', ?)
                """,
                (
                    sess_id,
                    uid,
                    f"—— 会话已清空 · 认知锚点：{anchor_title} ——",
                    now,
                    sess_id,
                    uid,
                    now + 0.001,
                ),
            )
            cursor.execute(
                """
                UPDATE role_chat_sessions
                SET last_message = '', updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (now, sess_id, uid),
            )
            conn.commit()

        return self.get_or_init_role_session_detail(character_id, uid)

    def switch_role_chat_anchor(
        self,
        character_id: str,
        anchor_chapter_id: Optional[str],
        user_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        切换角色会话的认知锚点章节（方案 B）：
        - anchor_chapter_id 为空/None 时，恢复默认跟随最新已写章节（方案 A）
        - 切换后清空超锚点旧历史并重建角色态上下文（§7.5）
        """
        uid = self._resolve_user_id(user_id)
        detail = self.get_or_init_role_session_detail(character_id, uid)
        if not detail:
            return None

        work_id = detail["character"]["work_id"]
        full_chapters = self._list_work_full_chapters(work_id, uid)
        clean_anchor_id = (anchor_chapter_id or "").strip() or None

        if clean_anchor_id:
            valid_ids = {c["id"] for c in full_chapters}
            if clean_anchor_id not in valid_ids:
                raise ValueError("所选认知锚点章节不存在或不属于该作品")

        _, new_anchor_title, _ = resolve_anchor_and_chapters(full_chapters, clean_anchor_id)
        sess_id = detail["session_id"]
        now = time.time()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE role_chat_sessions
                SET anchor_chapter_id = ?, last_message = '', updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (clean_anchor_id, now, sess_id, uid),
            )
            cursor.execute(
                "DELETE FROM role_chat_messages WHERE session_id = ? AND user_id = ?",
                (sess_id, uid),
            )
            cursor.execute(
                """
                INSERT INTO role_chat_messages (session_id, user_id, sender, content, tag, created_at)
                VALUES (?, ?, 'sys', ?, 'sys', ?),
                       (?, ?, 'role', '……有事？', 'static', ?)
                """,
                (
                    sess_id,
                    uid,
                    f"—— 认知锚点已切换：{new_anchor_title} ——",
                    now,
                    sess_id,
                    uid,
                    now + 0.001,
                ),
            )
            conn.commit()

        return self.get_or_init_role_session_detail(character_id, uid)

    def build_role_stream_context(
        self, character_id: str, max_rounds: int, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """构造供 LLM 流式调用的完整角色态上下文（严格隔离创作态）"""
        detail = self.get_or_init_role_session_detail(character_id, user_id)
        if not detail:
            return None

        llm_messages = build_role_llm_messages(
            system_prompt=detail["system_prompt"],
            history_messages=detail["messages"],
            max_rounds=max_rounds,
        )
        return {
            "session_id": detail["session_id"],
            "has_real_facts": detail["has_real_facts"],
            "llm_messages": llm_messages,
        }

    def seed_demo_role_data(self, user_id: str) -> Dict[str, Any]:
        """
        一键载入《三国演义（我的改编本）》与角色卡「曹操」演示数据（对齐文档 §7.3 示例）：
        - 包含三回章节（第49回火烧赤壁、第50回华容道、第68回定汉中）
        - 默认将认知锚点锁定在「第四十九回 · 火烧赤壁」，方便直接测试解读层与 B-1 防剧透边界
        """
        uid = self._resolve_user_id(user_id)
        create_work_fn = getattr(self, "create_work")
        create_chap_fn = getattr(self, "create_chapter")
        create_char_fn = getattr(self, "create_character")

        work = create_work_fn(
            CreateWorkRequest(
                title="三国演义（我的改编本）",
                genre="古典历史改编",
                summary="虚构改编演示作品，用于体验角色亲历者对话与认知锚点边界。",
                target_words=50000,
            ),
            user_id=uid,
        )

        ch49 = create_chap_fn(
            work.id,
            CreateChapterRequest(
                title="第四十九回 · 火烧赤壁",
                content=(
                    "建安十三年冬十一月，曹操率大军南下，屯于赤壁北岸。"
                    "因北军将士不习水战，颠簸生疾，曹操采纳连环之计，命铁匠以大铁索锁连战船，铺设木板，往来如履平地。\n"
                    "谋士程昱、荀攸曾入帐进谏，言船皆连锁，倘江东用火攻，难以回避。"
                    "曹操仰面大笑，谓隆冬之际只有西北风，安有东南风？遂未采纳。\n"
                    "至十一月二十日甲子夜，江上忽起东南大风。黄盖打诈降旗号引火船顺风撞入水寨，"
                    "火借风势，风助火威，连锁战船尽数延烧，北军大乱，曹操在张辽护卫下登岸突围。"
                ),
            ),
            user_id=uid,
        )
        create_chap_fn(
            work.id,
            CreateChapterRequest(
                title="第五十回 · 华容道",
                content=(
                    "曹操引残兵败将自乌林向北奔逃，一路历尽泥泞险阻，三次仰天大笑却接连引出赵云、张飞伏兵。\n"
                    "行至华容狭道，烟火突起，关羽提青龙刀立马横截去路。曹军人心惶惶，程昱献计以昔日恩义动之，"
                    "曹操亲自向前欠身叙旧，关羽念及往日厚恩与五关之情，终长叹一声拨马让开去路，曹操遂得脱险归南郡。"
                ),
            ),
            user_id=uid,
        )
        create_chap_fn(
            work.id,
            CreateChapterRequest(
                title="第六十八回 · 定汉中",
                content=(
                    "曹操整顿北方兵马后西征张鲁，入南郑，收降庞德，定汉中之地。群臣劝进，曹操进位魏王。"
                ),
            ),
            user_id=uid,
        )

        char = create_char_fn(
            work.id,
            CreateCharacterRequest(
                name="曹操",
                role_type="主角 · 魏公",
                traits="雄猜多疑、决断极快、败而不馁、好以诗文自遣、极重体面",
                appearance="身材不高，眉目细长，善察人颜色",
                speech_style="简峻有力，偶引诗句，喜用反问，对敌轻慢、对己人直率",
                background="起于陈留，挟天子以令诸侯，破袁绍、定北方，今举兵南下屯兵赤壁",
                relationships="与荀攸、程昱为心腹谋士；昔日厚待关羽；视孙权、刘备、周瑜为江东劲敌",
                notes="极重体面，兵败后常以「天意」自解，不肯轻认谋略失算",
                is_active=True,
            ),
            user_id=uid,
        )

        # 默认把曹操的认知锚点定在第 49 回「火烧赤壁」，完美体验 B-1 时间边界（不知道第 50 回华容道遇关羽！）
        if ch49 and char:
            self.switch_role_chat_anchor(char.id, ch49.id, uid)

        return {"character_id": char.id, "work_id": work.id}

