"""
短视频提示词平台 · 独立「短视频态上下文构造器与分镜解析器」
严格遵循《短视频平台 · 第 1 期：产品定义与核心提示词设计》§3 / §7.1 / §7.2 / §7.4：
- 与创作态 build_model_context()、角色态 role_context.py 物理隔离
- 严禁注入 works.outline（含后续剧情，防剧透）与后续章节正文
- 产物为纯文本结构化分镜提示词（一镜一块，含正向+负向+一致性锚），零金额硬约束
"""

import re
from typing import Any, Dict, List, Optional, Tuple
from app.config import GENRE_TEMPLATES

# 单次送入模型的章节正文最大字符数（超过时截断并在接口返回 truncated=True 提示用户，G-02）
MAX_CHAPTER_CHARS = 10000


def build_character_anchor_text(
    characters: List[Dict[str, Any]],
    chapter_content: str,
    inject_characters: bool = True,
) -> Tuple[str, List[Dict[str, str]]]:
    """
    组装人物一致性锚文本：
    - 优先筛选本章正文出现过的启用角色卡；若正文未显式命中则回退该作品启用角色（上限 8 个）
    - 外观为空时仅注性格/口吻并禁止自造外貌（§7.5）
    """
    if not inject_characters or not characters:
        return "（未提供人物设定，按原文描述，勿自造外貌）", []

    active_chars = [c for c in characters if c.get("is_active", True)]
    if not active_chars:
        return "（未提供人物设定，按原文描述，勿自造外貌）", []

    matched = [c for c in active_chars if c.get("name") and c["name"] in (chapter_content or "")]
    chosen = (matched or active_chars)[:8]

    lines: List[str] = []
    anchors: List[Dict[str, str]] = []
    for c in chosen:
        name = (c.get("name") or "").strip()
        if not name:
            continue
        parts = []
        app = (c.get("appearance") or "").strip()
        traits = (c.get("traits") or "").strip()
        style = (c.get("speech_style") or "").strip()
        if app:
            parts.append(f"外观：{app}")
        if traits:
            parts.append(f"气质性格：{traits}")
        if style:
            parts.append(f"口吻：{style}")
        desc = "；".join(parts) if parts else "（未填外貌，按本章正文描述，勿自造外貌）"
        lines.append(f"- {name}：{desc}")
        anchors.append({"name": name, "desc": desc})

    if not lines:
        return "（未提供人物设定，按原文描述，勿自造外貌）", []
    return "\n".join(lines), anchors


def build_scene_material_text(
    materials: List[Dict[str, Any]],
    chapter_content: str,
    inject_materials: bool = True,
) -> Tuple[str, List[Dict[str, str]]]:
    """
    组装场景/道具/氛围素材一致性锚文本：
    - 优先挑选「设定片段 / 参考 / 灵感」中与本章相关的条目（上限 8 条）
    """
    if not inject_materials or not materials:
        return "（未提供补充素材）", []

    preferred = [
        m for m in materials if (m.get("type") or "") in ("设定片段", "参考", "灵感", "场景", "道具", "氛围")
    ] or materials

    # 优先排本章提及标题的素材
    def _score(m: Dict[str, Any]) -> int:
        title = (m.get("title") or "").strip()
        return 1 if title and title in (chapter_content or "") else 0

    chosen = sorted(preferred, key=_score, reverse=True)[:8]
    lines: List[str] = []
    items: List[Dict[str, str]] = []
    for m in chosen:
        title = (m.get("title") or m.get("type") or "素材").strip()
        content = (m.get("content") or "").strip().replace("\n", " ")[:180]
        if not content:
            continue
        lines.append(f"- {title}：{content}")
        items.append({"title": title, "content": content})

    if not lines:
        return "（未提供补充素材）", []
    return "\n".join(lines), items


def build_video_system_prompt(
    work: Dict[str, Any],
    chapter: Dict[str, Any],
    characters: List[Dict[str, Any]],
    materials: List[Dict[str, Any]],
    shot_count: int = 15,
    shot_duration: str = "5~8 秒",
    video_style: str = "写实电影感",
    inject_characters: bool = True,
    inject_materials: bool = True,
) -> Dict[str, Any]:
    """
    严格按《短视频平台·第1期》§7.1 变量表与 §7.2 System Prompt 全文组装提示词。
    支持 1~30 镜及自定义单镜时长规格（适配 30 秒高光 / 1 分半完整版 / 2 分钟剧情推文）。
    明确不注入 works.outline 与后续章节。
    """
    work_title = (work.get("title") or "").strip() or "这部作品"
    work_genre = (work.get("genre") or "").strip()
    work_summary = (work.get("summary") or "").strip()
    chapter_title = (chapter.get("title") or "").strip() or "本章"
    chapter_content = (chapter.get("content") or "").strip()

    clean_shots = max(1, min(30, int(shot_count or 15)))
    clean_duration = (shot_duration or "").strip() or "5~8 秒"
    clean_style = (video_style or "").strip() or "写实电影感"

    content_length = len(chapter_content)
    truncated = content_length > MAX_CHAPTER_CHARS
    included_content = chapter_content[:MAX_CHAPTER_CHARS]
    included_length = len(included_content)

    style_hint = ""
    if work_genre and work_genre in GENRE_TEMPLATES:
        style_hint = (GENRE_TEMPLATES[work_genre].get("prompt_hint") or "").strip()

    char_text, char_anchors = build_character_anchor_text(
        characters, chapter_content, inject_characters
    )
    mat_text, mat_anchors = build_scene_material_text(
        materials, chapter_content, inject_materials
    )

    input_lines = [f"- 作品名：{work_title}"]
    if work_genre:
        input_lines.append(f"- 体裁：{work_genre}")
    if work_summary:
        input_lines.append(f"- 作品背景（仅供理解世界观，不得据此补写剧情）：{work_summary}")
    input_lines.extend(
        [
            f"- 章节名：{chapter_title}",
            f"- 本章正文：\n{included_content}",
            f"- 人物设定：\n{char_text}",
            f"- 场景与道具素材：\n{mat_text}",
        ]
    )
    if style_hint:
        input_lines.append(f"- 风格提示：{style_hint}")
    input_lines.extend(
        [
            f"- 视觉风格基调：{clean_style}",
            f"- 目标镜头数：{clean_shots}",
            f"- 单镜时长规格：{clean_duration}（请给每个镜头写出具体整数秒数，节奏快慢结合）",
        ]
    )
    input_block = "\n".join(input_lines)

    system_prompt = f"""# 角色
你是「灵感兔」的短视频分镜提示词专家。你的任务不是写小说，也不是生成视频，而是把用户提供的【一章小说正文】，改写成一份可以直接喂给外部 AI 视频生成工具（如可灵、即梦、Sora、Runway 等）的结构化分镜提示词文本。

# 铁律（不可违反）
1. 只输出文本提示词，不生成图片、视频、音频，也不假装已经生成了画面。
2. 忠实原文：每个镜头的画面内容必须来自【本章正文】已写出的情节、人物、场景、对白；禁止编造原文没有的事件、人物、道具，禁止剧透后续章节。
3. 视觉化改写：把叙述与心理描写转成「能拍出来的画面」，但只改变呈现方式，不改变事实。（例：「他心里一沉」→「特写：他攥紧信纸，指节发白」）
4. 一致性锚定：同一人物、同一场景在每个镜头中必须使用【人物设定】【场景素材】里的同一句固定外观描述，逐字复用，不得改写、不得临场发挥。
5. 不出现元信息：成品中禁止出现「本章」「原文」「根据小说」「提示词」「AI」「分镜表由」等跳出作品的词；用户拿到的是可直接复制使用的成品。
6. 不引入金额，不承诺成片效果，不指定某个具体商业平台的专有参数。

# 输入信息
{input_block}

# 输出格式（严格按此结构，输出 {clean_shots} 个镜头块）
【镜头 N】
- 景别：（特写 / 近景 / 中景 / 全景 / 远景，选一）
- 时长：（{clean_duration} 内给出具体整数秒数，如「5 秒」「8 秒」）
- 画面：（一句话说清这一镜拍什么：主体 + 动作 + 场景）
- 运镜：（固定 / 推 / 拉 / 摇 / 移 / 跟，选一）
- 画面提示词·正向：（用逗号分隔，依次覆盖画面 7 要素：主体、外观、动作、场景、光线色调、景别构图、镜头运动、氛围风格；人物/场景外观须与一致性锚逐字一致）
- 画面提示词·负向：（模糊、变形、多余肢体、面部崩坏、文字水印、低画质等通用排除项）
- 一致性锚：（本镜涉及的角色与场景的固定描述，逐字复用【人物设定】【场景素材】原文）
- 旁白/字幕：（可选，最多摘取本章原句 1 句；没有则填「无」）
- 音效建议：（可选，一句话；没有则填「无」）

# 拆分与质量规则
- 按本章情节的时间顺序拆镜头，起承转合清晰，不要打乱顺序。
- 每个镜头只聚焦 1 个主要动作/画面，不要把多件事塞进一镜。
- 防割裂连贯规则：相邻镜头须保持景别递进（如全景交代环境→中景动作→特写情绪）、光线色调与场景空间连贯、动作方向一致，便于外部视频工具用「首尾帧」或同色调无缝剪辑衔接，避免生硬跳切。
- 节奏分配：紧张动作/转折镜头可稍短（如 4~5 秒），氛围推进/关键台词镜头可稍长（如 7~10 秒），整体遵循单镜时长规格「{clean_duration}」。
- 正向提示词必须具体、可视、可拍摄，避免「很美」「很震撼」这类抽象形容词，改用具体光线、色调、构图词。
- 若人物设定缺失，按本章正文里的外貌描述写，绝不自行编造外貌；若正文也没写，则不写具体外貌，只用「一名男子/女子」等中性表述。
- 若本章篇幅不足以拆出 {clean_shots} 个有效镜头，宁可少给并说明原因，也不凑数编造。
- 输出末尾附一行「—— 以上共 N 镜，均依据本章正文改编 ——」，除此之外不写任何解释、开场白或结语。"""

    return {
        "system_prompt": system_prompt,
        "char_anchors": char_anchors,
        "mat_anchors": mat_anchors,
        "shot_count": clean_shots,
        "shot_duration": clean_duration,
        "video_style": clean_style,
        "truncated": truncated,
        "content_length": content_length,
        "included_length": included_length,
        "max_content_chars": MAX_CHAPTER_CHARS,
    }


def parse_shots_from_markdown(md_text: str) -> List[Dict[str, Any]]:
    """
    将模型生成的【镜头 N】Markdown 文本解析为结构化分镜列表，支持前端折叠卡片、单镜编辑与独立复制。
    """
    if not md_text or not md_text.strip():
        return []

    # 匹配 【镜头 1】 / ### 【镜头1】 / **【镜头 1】** 等变体
    pattern = re.compile(r"(?:^|\n)\s*(?:#+\s*)?(?:\*{2})?【镜头\s*(\d+)】(?:\*{2})?\s*")
    matches = list(pattern.finditer(md_text))
    if not matches:
        return []

    field_map = {
        "景别": "shot_size",
        "时长": "duration",
        "画面": "scene",
        "运镜": "camera",
        "画面提示词·正向": "pos",
        "画面提示词·负向": "neg",
        "正向提示词": "pos",
        "负向提示词": "neg",
        "一致性锚": "anchor",
        "旁白/字幕": "voiceover",
        "旁白": "voiceover",
        "音效建议": "sfx",
        "音效": "sfx",
    }

    shots: List[Dict[str, Any]] = []
    for idx, m in enumerate(matches):
        n = int(m.group(1))
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(md_text)
        block = md_text[start:end].strip()

        # 去掉末尾固定声明行
        block = re.sub(r"\n?——\s*以上共.*$", "", block, flags=re.S).strip()

        shot: Dict[str, Any] = {
            "n": n,
            "shot_size": "",
            "duration": "",
            "scene": "",
            "camera": "",
            "pos": "",
            "neg": "",
            "anchor": "",
            "voiceover": "无",
            "sfx": "无",
        }

        current_key: Optional[str] = None
        for raw_line in block.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            kv = re.match(r"^[-*•]?\s*(?:\*{2})?([^：:]+?)(?:\*{2})?\s*[：:]\s*(.*)$", line)
            if kv:
                k_raw = kv.group(1).strip().replace(" ", "")
                v_raw = kv.group(2).strip()
                mapped = field_map.get(k_raw)
                if mapped:
                    shot[mapped] = v_raw
                    current_key = mapped
                    continue
            if current_key:
                shot[current_key] = (shot[current_key] + " " + line).strip()

        shot["title"] = (shot["scene"] or f"镜头 {n}")[:36]
        meta_parts = [p for p in (shot["shot_size"], shot["duration"], shot["camera"]) if p]
        shot["meta"] = " · ".join(meta_parts) if meta_parts else "分镜"
        shots.append(shot)

    return shots


def shots_to_markdown(shots: List[Dict[str, Any]]) -> str:
    """将结构化分镜列表重新拼装为标准 §7.2 格式 Markdown（供逐镜编辑保存与导出）"""
    blocks: List[str] = []
    for idx, s in enumerate(shots):
        n = s.get("n") or (idx + 1)
        lines = [
            f"【镜头 {n}】",
            f"- 景别：{s.get('shot_size') or '中景'}",
            f"- 时长：{s.get('duration') or '4 秒'}",
            f"- 画面：{s.get('scene') or ''}",
            f"- 运镜：{s.get('camera') or '固定'}",
            f"- 画面提示词·正向：{s.get('pos') or ''}",
            f"- 画面提示词·负向：{s.get('neg') or '模糊、变形、多余肢体、文字水印、低画质'}",
            f"- 一致性锚：{s.get('anchor') or '无'}",
            f"- 旁白/字幕：{s.get('voiceover') or '无'}",
            f"- 音效建议：{s.get('sfx') or '无'}",
        ]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + f"\n\n—— 以上共 {len(shots)} 镜，均依据本章正文改编 ——"

