import json
import re
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.core.auth import get_current_user
from app.core.llm import generate_chat_completion
from app.core.memory import memory_manager
from app.core.sync import local_sync_manager
from app.models import CreateWorkRequest, UpdateWorkRequest

router = APIRouter(prefix="/api/works", tags=["works"])


@router.post("")
async def create_work(req: CreateWorkRequest, current_user=Depends(get_current_user)):
    """创建新作品 (小说/剧本/文案/企划)"""
    if not req.title or not req.title.strip():
        raise HTTPException(status_code=400, detail="作品名称不能为空")
    work = memory_manager.create_work(req, user_id=current_user["id"])
    local_sync_manager.auto_sync_work_if_enabled(work.id)
    return {"work": work.model_dump()}


@router.get("")
async def list_works(current_user=Depends(get_current_user)):
    """获取当前用户的所有作品列表 (按更新时间倒序排列)"""
    works = memory_manager.list_works(user_id=current_user["id"])
    return {"works": works}


@router.get("/{work_id}")
async def get_work(work_id: str, current_user=Depends(get_current_user)):
    """获取单个作品详情 (包含体裁、大纲、简介、目标字数等设定)"""
    work = memory_manager.get_work(work_id, user_id=current_user["id"])
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")
    return {"work": work}


@router.put("/{work_id}")
async def update_work(
    work_id: str, req: UpdateWorkRequest, current_user=Depends(get_current_user)
):
    """更新作品设定"""
    work = memory_manager.update_work(work_id, req, user_id=current_user["id"])
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")
    local_sync_manager.auto_sync_work_if_enabled(work_id)
    return {"work": work}


@router.delete("/{work_id}")
async def delete_work(work_id: str, current_user=Depends(get_current_user)):
    """删除作品：将该作品下章节的 work_id 置空（移入未归类），不删除章节内容"""
    memory_manager.delete_work(work_id, user_id=current_user["id"])
    local_sync_manager.auto_sync_delete_work_if_enabled(work_id)
    return {"success": True, "message": "作品已删除，所属章节已移回未归类列表"}


@router.get("/{work_id}/sessions")
async def get_work_sessions(work_id: str, current_user=Depends(get_current_user)):
    """获取指定作品下的所有章节会话列表"""
    sessions = memory_manager.get_sessions_by_work(work_id, user_id=current_user["id"])
    return {"sessions": sessions}


class ExtractFromTextRequest(BaseModel):
    content: str
    model: Optional[str] = None


class ExtractCharacterProfileRequest(BaseModel):
    name: str
    model: Optional[str] = None


@router.post("/{work_id}/extract-from-text")
async def extract_from_text(
    work_id: str,
    req: ExtractFromTextRequest,
    current_user=Depends(get_current_user),
):
    """
    路线 C：从章节正文中 AI 提取新角色与新素材，返回给前端预览确认（不直接写库）
    """
    uid = current_user["id"]
    work = memory_manager.get_work(work_id, user_id=uid)
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")

    text = (req.content or "").strip()
    if len(text) < 30:
        raise HTTPException(status_code=400, detail="章节正文过短（至少 30 字），无法提取")

    existing_chars = memory_manager.list_characters(work_id, user_id=uid)
    existing_char_names = [c.get("name", "") for c in existing_chars if c.get("name")]

    existing_mats = memory_manager.list_materials(work_id, user_id=uid)
    existing_mat_titles = [m.get("title", "") for m in existing_mats if m.get("title")]

    prompt = f"""请仔细阅读以下小说章节正文，从中提取【新出现的重要角色】和【值得沉淀的创作素材（设定片段/金句/灵感）】。

【已有角色（请勿重复提取）】：{', '.join(existing_char_names) if existing_char_names else '无'}
【已有素材标题（请勿重复提取）】：{', '.join(existing_mat_titles) if existing_mat_titles else '无'}

【要求】：
1. 只提取有明确名字、且在剧情中有实质作用的新角色（忽略“路人甲”“士兵”等无名龙套）。
2. 素材 type 只能是 "设定片段"、"金句"、"灵感"、"参考" 之一。
3. 严格输出合法 JSON，不要包含任何多余解释文字，格式如下：
{{
  "characters": [
    {{
      "name": "角色名",
      "role_desc": "身份/外貌/性格简述（50字以内）",
      "speaking_style": "说话风格简述（如：沉稳寡言、毒舌等）"
    }}
  ],
  "materials": [
    {{
      "type": "设定片段",
      "title": "简短标题（15字以内）",
      "content": "具体内容摘录或总结",
      "tags": "标签1,标签2"
    }}
  ]
}}

【章节正文】：
{text[:6000]}"""

    try:
        raw = await generate_chat_completion(
            messages=[
                {"role": "system", "content": "你是专业的小说设定整理助手，只输出严格合法的 JSON。"},
                {"role": "user", "content": prompt},
            ],
            model_name=req.model,
            temperature=0.2,
            timeout=35.0,
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
        data = json.loads(cleaned)
        chars = data.get("characters") or []
        mats = data.get("materials") or []
        # 二次去重过滤
        existing_char_set = set(existing_char_names)
        existing_mat_set = set(existing_mat_titles)
        chars = [c for c in chars if c.get("name") and c["name"] not in existing_char_set]
        mats = [m for m in mats if m.get("title") and m["title"] not in existing_mat_set]
        return {"characters": chars, "materials": mats}
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="AI 返回格式解析失败，请重试")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"提取失败：{str(e)}")


@router.post("/{work_id}/extract-character-profile")
async def extract_character_profile(
    work_id: str,
    req: ExtractCharacterProfileRequest,
    current_user=Depends(get_current_user),
):
    """
    根据角色名从作品已有章节正文中自动提取该角色的完整设定字段（性格、外貌、说话风格、背景、关系、备注）
    """
    uid = current_user["id"]
    work = memory_manager.get_work(work_id, user_id=uid)
    if not work:
        raise HTTPException(status_code=404, detail="作品不存在")

    char_name = (req.name or "").strip()
    if not char_name:
        raise HTTPException(status_code=400, detail="请先输入角色名")

    chapters = memory_manager.list_chapters(work_id=work_id, user_id=uid)
    snippets = []
    for ch in chapters:
        content = (ch.get("content") or "").strip()
        if not content:
            continue
        paras = [p.strip() for p in re.split(r"\n+", content) if p.strip()]
        matched = [p for p in paras if char_name in p]
        if matched:
            snippets.append(f"【{ch.get('title') or '章节'}】\n" + "\n".join(matched[:6]))

    combined_text = "\n\n".join(snippets)
    if not combined_text:
        # 若正文中未出现，尝试从作品大纲/简介中找
        fallback_text = "\n".join(
            [t for t in (work.get("summary") or "", work.get("outline") or "") if char_name in t]
        )
        if not fallback_text:
            return {"found": False, "message": f"《{work.get('title')}》已有章节和大纲中暂未找到「{char_name}」的描写"}
        combined_text = fallback_text

    prompt = f"""请根据以下《{work.get('title')}》的文本片段，为角色「{char_name}」总结并填充结构化角色卡设定。

【要求】：
1. 只依据文本中真实体现的内容总结，没有提及的字段留空字符串 `""`，不要凭空编造。
2. `role_type` 只能是 `"主角"`、`"配角"`、`"反派"`、`"路人"` 之一。
3. 严格输出合法 JSON，格式如下：
{{
  "role_type": "配角",
  "traits": "性格特征（如：冷静警觉、重情重义，50字以内）",
  "appearance": "外貌特征（50字以内）",
  "speech_style": "说话风格与口吻（40字以内）",
  "background": "身世与经历背景（80字以内）",
  "relationships": "与其他人物的关系（60字以内）",
  "notes": "其他补充备注或禁忌（40字以内）"
}}

【文本片段】：
{combined_text[:5500]}"""

    try:
        raw = await generate_chat_completion(
            messages=[
                {"role": "system", "content": "你是专业的小说设定整理助手，只输出严格合法的 JSON。"},
                {"role": "user", "content": prompt},
            ],
            model_name=req.model,
            temperature=0.2,
            timeout=35.0,
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
        data = json.loads(cleaned)
        role_type = data.get("role_type") if data.get("role_type") in ("主角", "配角", "反派", "路人") else "配角"
        return {
            "found": True,
            "profile": {
                "role_type": role_type,
                "traits": str(data.get("traits") or "").strip(),
                "appearance": str(data.get("appearance") or "").strip(),
                "speech_style": str(data.get("speech_style") or "").strip(),
                "background": str(data.get("background") or "").strip(),
                "relationships": str(data.get("relationships") or "").strip(),
                "notes": str(data.get("notes") or "").strip(),
            },
        }
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="AI 返回格式解析失败，请重试")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"提取失败：{str(e)}")

