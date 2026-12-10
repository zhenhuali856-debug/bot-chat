import json
import os
import time
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_DEFAULT_MODEL,
    GEMINI_API_KEY,
    GEMINI_DEFAULT_MODEL,
    ZHIPU_API_KEY,
    ZHIPU_DEFAULT_MODEL,
)
from app.core.auth import get_current_user
from app.core.llm import detect_provider, get_llm_client
from app.core.memory import memory_manager

router = APIRouter(prefix="/api/role-chat", tags=["role-chat"])


class SwitchAnchorRequest(BaseModel):
    anchor_chapter_id: Optional[str] = None


class RoleChatStreamRequest(BaseModel):
    character_id: str
    message: str
    model: Optional[str] = None
    temperature: float = 0.75
    max_history_rounds: int = 10


def _pick_available_model(requested_model: Optional[str]) -> str:
    """若前端未指定模型或默认模型无对应 Key，智能回退到已配置 Key 的可用模型"""
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY", DEEPSEEK_API_KEY).strip()
    zhipu_key = os.environ.get("ZHIPU_API_KEY", ZHIPU_API_KEY).strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", GEMINI_API_KEY).strip()

    if requested_model:
        low = requested_model.lower()
        if "deepseek" in low and deepseek_key:
            return requested_model
        if "glm" in low and zhipu_key:
            return requested_model
        if ("gemini" in low or "gemma" in low) and gemini_key:
            return requested_model
        if "deepseek" not in low and "glm" not in low and "gemini" not in low:
            return requested_model

    if deepseek_key:
        return DEEPSEEK_DEFAULT_MODEL
    if zhipu_key:
        return ZHIPU_DEFAULT_MODEL
    if gemini_key:
        return "gemini-3.5-flash-lite" or GEMINI_DEFAULT_MODEL
    return requested_model or DEEPSEEK_DEFAULT_MODEL


@router.get("/contacts")
async def list_role_contacts(current_user=Depends(get_current_user)):
    """获取微信式角色会话列表（自动同步所有启用中的角色卡）"""
    contacts = memory_manager.list_role_contacts(user_id=current_user["id"])
    works_seen = []
    seen_ids = set()
    for c in contacts:
        wid = c["work_id"]
        if wid not in seen_ids:
            seen_ids.add(wid)
            works_seen.append({"id": wid, "title": c["work_title"]})
    return {"contacts": contacts, "works": works_seen}


@router.get("/sessions/{character_id}")
async def open_role_session(character_id: str, current_user=Depends(get_current_user)):
    """打开指定角色的一对一会话，获取历史消息、认知锚点、事实层与填充后的 System Prompt"""
    detail = memory_manager.get_or_init_role_session_detail(
        character_id=character_id, user_id=current_user["id"]
    )
    if not detail:
        raise HTTPException(status_code=404, detail="角色卡不存在或无权访问")
    return detail


@router.put("/sessions/{character_id}/anchor")
async def switch_role_anchor(
    character_id: str,
    req: SwitchAnchorRequest,
    current_user=Depends(get_current_user),
):
    """切换角色认知锚点章节（重建角色态上下文并清理超锚点历史）"""
    try:
        detail = memory_manager.switch_role_chat_anchor(
            character_id=character_id,
            anchor_chapter_id=req.anchor_chapter_id,
            user_id=current_user["id"],
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    if not detail:
        raise HTTPException(status_code=404, detail="角色卡不存在或无权访问")
    return detail


@router.delete("/sessions/{character_id}/messages")
async def clear_role_messages(character_id: str, current_user=Depends(get_current_user)):
    """清空指定角色的会话消息（保持当前认知锚点不变）"""
    detail = memory_manager.clear_role_chat_messages(
        character_id=character_id, user_id=current_user["id"]
    )
    if not detail:
        raise HTTPException(status_code=404, detail="角色卡不存在或无权访问")
    return detail


@router.post("/seed-demo")
async def seed_demo_role(current_user=Depends(get_current_user)):
    """一键创建《三国演义（我的改编本）》与角色卡「曹操」（锚点：第四十九回 · 火烧赤壁）演示数据"""
    result = memory_manager.seed_demo_role_data(user_id=current_user["id"])
    return result


@router.post("/stream")
async def role_chat_stream(
    req: RoleChatStreamRequest, current_user=Depends(get_current_user)
):
    """
    角色智能体第一人称亲历对话（SSE 流式输出）：
    - 使用独立的 RoleContextBuilder，与创作态上下文完全隔离（§3.4）
    - 每轮强制完整保留 System Prompt（RK-03）
    - 调用流水同步记录至运营监控中心
    """
    uid = current_user["id"]
    user_msg = (req.message or "").strip()
    if not user_msg:
        raise HTTPException(status_code=400, detail="请输入对话内容")

    detail = memory_manager.get_or_init_role_session_detail(
        character_id=req.character_id, user_id=uid
    )
    if not detail:
        raise HTTPException(status_code=404, detail="角色卡不存在或无权访问")

    session_id = detail["session_id"]
    memory_manager.append_role_chat_message(
        session_id=session_id,
        sender="user",
        content=user_msg,
        tag="",
        user_id=uid,
    )

    ctx = memory_manager.build_role_stream_context(
        character_id=req.character_id,
        max_rounds=req.max_history_rounds or 10,
        user_id=uid,
    )
    formatted_messages = ctx["llm_messages"]
    reply_tag = "role" if ctx["has_real_facts"] else "fallback"

    chosen_model = _pick_available_model(req.model)
    client, target_model = get_llm_client(chosen_model)
    provider = detect_provider(target_model)

    async def event_generator():
        full_content = ""
        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0
        t0 = time.perf_counter()
        logged = False

        try:
            meta_payload = json.dumps(
                {"session_id": session_id, "tag": reply_tag, "model": target_model},
                ensure_ascii=False,
            )
            yield f"data: {meta_payload}\n\n"

            try:
                response = await client.chat.completions.create(
                    model=target_model,
                    messages=formatted_messages,
                    temperature=req.temperature or 0.75,
                    stream=True,
                    stream_options={"include_usage": True},
                )
            except Exception:
                response = await client.chat.completions.create(
                    model=target_model,
                    messages=formatted_messages,
                    temperature=req.temperature or 0.75,
                    stream=True,
                )

            async for chunk in response:
                usage = getattr(chunk, "usage", None)
                if usage:
                    prompt_tokens = getattr(usage, "prompt_tokens", 0) or prompt_tokens
                    completion_tokens = (
                        getattr(usage, "completion_tokens", 0) or completion_tokens
                    )
                    total_tokens = getattr(usage, "total_tokens", 0) or total_tokens

                if not chunk.choices:
                    continue

                delta = chunk.choices[0].delta
                content = getattr(delta, "content", None) or ""
                if content:
                    full_content += content
                    payload = json.dumps({"content": content}, ensure_ascii=False)
                    yield f"data: {payload}\n\n"

            if full_content.strip():
                memory_manager.append_role_chat_message(
                    session_id=session_id,
                    sender="role",
                    content=full_content.strip(),
                    tag=reply_tag,
                    user_id=uid,
                )

            duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
            try:
                memory_manager.log_call(
                    user_id=uid,
                    session_id=session_id,
                    model=target_model,
                    provider=provider,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    duration_ms=duration_ms,
                    status="success",
                    error_msg=None,
                )
                logged = True
            except Exception as log_err:
                print(f"[Monitor Log] 角色对话流水记录失败: {log_err}")

            yield "data: [DONE]\n\n"

        except Exception as e:
            duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
            if not logged:
                try:
                    memory_manager.log_call(
                        user_id=uid,
                        session_id=session_id,
                        model=target_model,
                        provider=provider,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=total_tokens,
                        duration_ms=duration_ms,
                        status="error",
                        error_msg=str(e),
                    )
                    logged = True
                except Exception:
                    pass

            err_payload = json.dumps({"error": str(e)}, ensure_ascii=False)
            yield f"data: {err_payload}\n\n"
            yield "data: [DONE]\n\n"

        finally:
            if not logged:
                duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
                try:
                    if full_content.strip():
                        memory_manager.append_role_chat_message(
                            session_id=session_id,
                            sender="role",
                            content=full_content.strip(),
                            tag=reply_tag,
                            user_id=uid,
                        )
                    memory_manager.log_call(
                        user_id=uid,
                        session_id=session_id,
                        model=target_model,
                        provider=provider,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=total_tokens,
                        duration_ms=duration_ms,
                        status="aborted" if full_content else "error",
                        error_msg="客户端中断生成" if full_content else "连接异常关闭",
                    )
                except Exception:
                    pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "text/event-stream",
            "X-Accel-Buffering": "no",
        },
    )

