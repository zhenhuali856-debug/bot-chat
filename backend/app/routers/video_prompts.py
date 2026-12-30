import json
import os
import time
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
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
from app.core.video_context import parse_shots_from_markdown, shots_to_markdown

router = APIRouter(prefix="/api/video-prompts", tags=["video-prompts"])


class VideoPromptPreviewRequest(BaseModel):
    chapter_id: str
    shot_count: int = Field(15, ge=1, le=30)
    shot_duration: str = "5~8 秒"
    video_style: str = "写实电影感"
    inject_characters: bool = True
    inject_materials: bool = True


class VideoPromptStreamRequest(VideoPromptPreviewRequest):
    model: Optional[str] = None
    temperature: float = Field(0.6, ge=0.0, le=1.5)


class SaveVideoShotsRequest(BaseModel):
    shots: List[Dict[str, Any]]
    requested_shot_count: Optional[int] = Field(default=None, ge=1, le=30)
    shot_duration: str = "5~8 秒"
    video_style: str = "写实电影感"
    temperature: float = Field(0.6, ge=0.0, le=1.5)
    inject_characters: bool = True
    inject_materials: bool = True


def _pick_video_model(requested_model: Optional[str]) -> str:
    """优先使用用户选定且已配置 Key 的模型，默认优先 Gemini，依次回退 DeepSeek / 智谱"""
    gemini_key = os.environ.get("GEMINI_API_KEY", GEMINI_API_KEY).strip()
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY", DEEPSEEK_API_KEY).strip()
    zhipu_key = os.environ.get("ZHIPU_API_KEY", ZHIPU_API_KEY).strip()

    if requested_model:
        low = requested_model.lower()
        if ("gemini" in low or "gemma" in low) and gemini_key:
            return requested_model
        if "deepseek" in low and deepseek_key:
            return requested_model
        if "glm" in low and zhipu_key:
            return requested_model
        if "gemini" not in low and "deepseek" not in low and "glm" not in low:
            return requested_model

    if gemini_key:
        return os.environ.get("GEMINI_DEFAULT_MODEL", GEMINI_DEFAULT_MODEL).strip() or "gemini-helium"
    if deepseek_key:
        return DEEPSEEK_DEFAULT_MODEL
    if zhipu_key:
        return ZHIPU_DEFAULT_MODEL
    return requested_model or GEMINI_DEFAULT_MODEL


@router.get("/tree")
async def get_video_work_tree(current_user=Depends(get_current_user)):
    """获取当前用户的作品/章节只读树（附带每章是否已生成分镜标记）"""
    works = memory_manager.list_video_work_tree(user_id=current_user["id"])
    return {"works": works}


@router.get("/chapters/{chapter_id}")
async def get_video_chapter_detail(
    chapter_id: str, current_user=Depends(get_current_user)
):
    """获取指定章节的短视频分镜工作区详情"""
    detail = memory_manager.get_video_chapter_detail(
        chapter_id=chapter_id, user_id=current_user["id"]
    )
    if not detail:
        raise HTTPException(status_code=404, detail="章节不存在或无权访问")
    return detail


@router.post("/preview-prompt")
async def preview_video_prompt(
    req: VideoPromptPreviewRequest, current_user=Depends(get_current_user)
):
    """根据当前参数实时预览组装后的 §7.2 System Prompt 与一致性锚"""
    info = memory_manager.preview_video_prompt(
        chapter_id=req.chapter_id,
        user_id=current_user["id"],
        shot_count=req.shot_count,
        shot_duration=req.shot_duration,
        video_style=req.video_style,
        inject_characters=req.inject_characters,
        inject_materials=req.inject_materials,
    )
    if not info:
        raise HTTPException(status_code=404, detail="章节不存在或无权访问")
    return info


@router.put("/chapters/{chapter_id}")
async def save_edited_video_shots(
    chapter_id: str,
    req: SaveVideoShotsRequest,
    current_user=Depends(get_current_user),
):
    """保存用户在前端逐镜编辑微调后的分镜脚本"""
    uid = current_user["id"]
    detail = memory_manager.get_video_chapter_detail(chapter_id=chapter_id, user_id=uid)
    if not detail:
        raise HTTPException(status_code=404, detail="章节不存在或无权访问")

    normalized_shots = []
    for idx, s in enumerate(req.shots):
        n = int(s.get("n") or (idx + 1))
        scene = (s.get("scene") or "").strip()
        shot_size = (s.get("shot_size") or "").strip()
        duration = (s.get("duration") or "").strip()
        camera = (s.get("camera") or "").strip()
        meta_parts = [p for p in (shot_size, duration, camera) if p]
        normalized_shots.append(
            {
                "n": n,
                "title": (scene or f"镜头 {n}")[:36],
                "meta": " · ".join(meta_parts) if meta_parts else "分镜",
                "shot_size": shot_size,
                "duration": duration,
                "scene": scene,
                "camera": camera,
                "pos": (s.get("pos") or "").strip(),
                "neg": (s.get("neg") or "").strip(),
                "anchor": (s.get("anchor") or "").strip(),
                "voiceover": (s.get("voiceover") or "无").strip(),
                "sfx": (s.get("sfx") or "无").strip(),
            }
        )

    raw_md = shots_to_markdown(normalized_shots)
    saved = memory_manager.save_video_prompt_script(
        work_id=detail["work"]["id"],
        chapter_id=chapter_id,
        user_id=uid,
        raw_markdown=raw_md,
        shots=normalized_shots,
        shot_count=len(normalized_shots),
        requested_shot_count=req.requested_shot_count or detail["params"].get("requested_shot_count"),
        shot_duration=req.shot_duration,
        video_style=req.video_style,
        temperature=req.temperature,
        inject_characters=req.inject_characters,
        inject_materials=req.inject_materials,
        model=detail["script"].get("model") or "",
    )
    return {"script": saved}


@router.post("/stream")
async def generate_video_prompt_stream(
    req: VideoPromptStreamRequest, current_user=Depends(get_current_user)
):
    """
    流式将章节正文改写为结构化短视频分镜提示词（§7.2）：
    - 正文为空直接拒绝 400（§7.5）
    - 支持中断停止、模型回退可见、三态运营监控埋点（零金额）
    """
    uid = current_user["id"]
    info = memory_manager.preview_video_prompt(
        chapter_id=req.chapter_id,
        user_id=uid,
        shot_count=req.shot_count,
        shot_duration=req.shot_duration,
        video_style=req.video_style,
        inject_characters=req.inject_characters,
        inject_materials=req.inject_materials,
    )
    if not info:
        raise HTTPException(status_code=404, detail="章节不存在或无权访问")
    if not info["chapter_has_content"]:
        raise HTTPException(status_code=400, detail="请先在写作 tab 写完本章正文后再生成分镜提示词")

    chosen_model = _pick_video_model(req.model)
    client, target_model = get_llm_client(chosen_model)
    provider = detect_provider(target_model)

    messages = [
        {"role": "system", "content": info["system_prompt"]},
        {
            "role": "user",
            "content": (
                f"请严格按照上述输出格式、防割裂连贯规则与铁律，将《{info['chapter_title']}》"
                f"改写为 {info['shot_count']} 个短视频分镜提示词块（每镜时长控制在 {info['shot_duration']} 内并写明具体整数秒数）。"
            ),
        },
    ]

    async def event_generator():
        full_text = ""
        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0
        t0 = time.perf_counter()
        logged = False

        try:
            meta_payload = {
                "model": target_model,
                "prompt_preview": info["system_prompt"],
                "truncated": info["truncated"],
                "content_length": info["content_length"],
                "included_length": info["included_length"],
                "max_content_chars": info["max_content_chars"],
            }
            yield f"data: {json.dumps(meta_payload, ensure_ascii=False)}\n\n"

            try:
                response = await client.chat.completions.create(
                    model=target_model,
                    messages=messages,
                    temperature=req.temperature,
                    stream=True,
                    stream_options={"include_usage": True},
                )
            except Exception:
                response = await client.chat.completions.create(
                    model=target_model,
                    messages=messages,
                    temperature=req.temperature,
                    stream=True,
                )

            async for chunk in response:
                usage = getattr(chunk, "usage", None)
                if usage:
                    prompt_tokens = getattr(usage, "prompt_tokens", 0) or prompt_tokens
                    completion_tokens = getattr(usage, "completion_tokens", 0) or completion_tokens
                    total_tokens = getattr(usage, "total_tokens", 0) or total_tokens

                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                content = getattr(delta, "content", None) or ""
                if content:
                    full_text += content
                    yield f"data: {json.dumps({'content': content}, ensure_ascii=False)}\n\n"

            shots = parse_shots_from_markdown(full_text)
            saved_script = memory_manager.save_video_prompt_script(
                work_id=info["work_id"],
                chapter_id=req.chapter_id,
                user_id=uid,
                raw_markdown=full_text,
                shots=shots,
                shot_count=len(shots) or info["shot_count"],
                requested_shot_count=info["shot_count"],
                shot_duration=info["shot_duration"],
                video_style=info["video_style"],
                temperature=req.temperature,
                inject_characters=req.inject_characters,
                inject_materials=req.inject_materials,
                model=target_model,
            )

            duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
            try:
                memory_manager.log_call(
                    user_id=uid,
                    session_id=f"video:{req.chapter_id}",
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
            except Exception:
                pass

            yield f"data: {json.dumps({'done': True, 'script': saved_script}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        except Exception as e:
            duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
            if not logged:
                try:
                    memory_manager.log_call(
                        user_id=uid,
                        session_id=f"video:{req.chapter_id}",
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
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        finally:
            if not logged:
                duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
                try:
                    memory_manager.log_call(
                        user_id=uid,
                        session_id=f"video:{req.chapter_id}",
                        model=target_model,
                        provider=provider,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=total_tokens,
                        duration_ms=duration_ms,
                        status="aborted" if full_text else "error",
                        error_msg="用户中断短视频分镜生成" if full_text else "连接异常关闭",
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

