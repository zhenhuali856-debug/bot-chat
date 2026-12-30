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
from app.core.sync import local_sync_manager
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


class ImportVideoArticleRequest(BaseModel):
    book_title: str = Field(..., min_length=1, max_length=80)
    chapter_title: str = Field(..., min_length=1, max_length=120)
    content: str = ""
    work_id: Optional[str] = None
    source_format: str = "paste"  # paste / md / txt


class UpdateVideoSourceRequest(BaseModel):
    book_title: Optional[str] = None
    chapter_title: Optional[str] = None
    content: Optional[str] = None


class SyncVideoRequest(BaseModel):
    chapter_id: Optional[str] = None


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
    """获取当前用户的双分组作品/章节树（创作台作品 + 导入文章，附带已生成与本地同步标记）"""
    synced_ids = local_sync_manager.get_synced_video_chapter_ids()
    works = memory_manager.list_video_work_tree(
        user_id=current_user["id"], synced_chapter_ids=synced_ids
    )
    return {"works": works}


@router.get("/chapters/{chapter_id}")
async def get_video_chapter_detail(
    chapter_id: str, current_user=Depends(get_current_user)
):
    """获取指定章节的短视频分镜工作区详情"""
    synced_ids = local_sync_manager.get_synced_video_chapter_ids()
    detail = memory_manager.get_video_chapter_detail(
        chapter_id=chapter_id,
        user_id=current_user["id"],
        synced_chapter_ids=synced_ids,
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
    sync_status = local_sync_manager.auto_sync_video_script_if_enabled(
        chapter_id=chapter_id, user_id=uid
    )
    saved["is_synced"] = bool(sync_status.get("synced"))
    return {"script": saved, "sync_status": sync_status}


@router.post("/import")
async def import_video_article(
    req: ImportVideoArticleRequest, current_user=Depends(get_current_user)
):
    """IC-06：导入外部文章（.md / .txt / 粘贴文本）自动创建书名+章节并触发正文同步"""
    uid = current_user["id"]
    book_title = (req.book_title or "").strip()
    chapter_title = (req.chapter_title or "").strip()
    if not book_title or not chapter_title:
        raise HTTPException(status_code=400, detail="书名与章节名均不能为空")

    res = memory_manager.import_video_article(
        user_id=uid,
        book_title=book_title,
        chapter_title=chapter_title,
        content=req.content or "",
        work_id=req.work_id,
    )
    synced = False
    try:
        settings = local_sync_manager.get_sync_settings()
        if settings.get("auto_sync") and settings.get("sync_dir"):
            local_sync_manager.sync_work(res["work"]["id"])
            synced = True
    except Exception as e:
        print(f"[VideoImport] 自动同步导入正文失败: {e}")

    return {**res, "synced": synced}


@router.put("/chapters/{chapter_id}/source")
async def update_video_source(
    chapter_id: str,
    req: UpdateVideoSourceRequest,
    current_user=Depends(get_current_user),
):
    """IC-07：编辑书名、章节名或正文内容，保存后自动迁移同步文件名并更新分镜文件"""
    uid = current_user["id"]
    updated = memory_manager.update_video_source(
        chapter_id=chapter_id,
        user_id=uid,
        book_title=req.book_title,
        chapter_title=req.chapter_title,
        content=req.content,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="章节不存在或无权访问")

    synced = False
    try:
        settings = local_sync_manager.get_sync_settings()
        if settings.get("auto_sync") and settings.get("sync_dir"):
            local_sync_manager.sync_work(updated["work"]["id"])
            if updated["has_script"]:
                local_sync_manager.sync_video_script(chapter_id=chapter_id, user_id=uid)
            synced = True
    except Exception as e:
        print(f"[VideoEdit] 自动同步修改后的正文/分镜失败: {e}")

    return {
        "work": updated["work"],
        "chapter": updated["chapter"],
        "synced": synced,
    }


@router.delete("/chapters/{chapter_id}/script")
async def delete_video_script(
    chapter_id: str, current_user=Depends(get_current_user)
):
    """IA-17：仅删除某章的短视频分镜脚本及对应本地分镜 md（保留章节正文）"""
    uid = current_user["id"]
    deleted = memory_manager.delete_video_script(chapter_id=chapter_id, user_id=uid)
    if not deleted:
        raise HTTPException(status_code=404, detail="该章节尚未生成分镜或无权访问")
    cleaned = local_sync_manager.auto_sync_delete_video_script_if_enabled(
        work_id=deleted["work_id"], chapter_id=chapter_id
    )
    return {"deleted": True, "cleaned_files": cleaned}


@router.delete("/chapters/{chapter_id}")
async def delete_video_import_chapter(
    chapter_id: str, current_user=Depends(get_current_user)
):
    """IC-08：删除导入文章的章节（级联清理分镜、版本及本地正文/分镜文件；保护创作台原有章节）"""
    uid = current_user["id"]
    res = memory_manager.delete_video_import_chapter(chapter_id=chapter_id, user_id=uid)
    if res["status"] == "not_found":
        raise HTTPException(status_code=404, detail="章节不存在或无权访问")
    if res["status"] == "forbidden":
        raise HTTPException(
            status_code=403,
            detail="创作工作台的原有章节受保护，不可在此处删除（可仅删除分镜结果）",
        )

    cleaned = local_sync_manager.auto_sync_delete_video_script_if_enabled(
        work_id=res["work_id"], chapter_id=chapter_id
    )
    try:
        settings = local_sync_manager.get_sync_settings()
        if settings.get("sync_dir"):
            # 重新同步剩余章节，利用 manifest 安全移除已删章节的本地正文文件
            local_sync_manager.sync_work(res["work_id"])
    except Exception:
        pass
    return {"deleted": True, "cleaned_files": cleaned}


@router.delete("/works/{work_id}")
async def delete_video_import_work(
    work_id: str, current_user=Depends(get_current_user)
):
    """IC-09：仅允许删除导入文章作品（保护创作台原有作品，连带清理本地系统生成文件）"""
    uid = current_user["id"]
    res = memory_manager.delete_video_import_work(work_id=work_id, user_id=uid)
    if res["status"] == "not_found":
        raise HTTPException(status_code=404, detail="作品不存在或无权访问")
    if res["status"] == "forbidden":
        raise HTTPException(
            status_code=403,
            detail="创作工作台的原有作品受保护，不可从短视频页删除",
        )

    cleaned = local_sync_manager.auto_sync_delete_video_work_if_enabled(work_id=work_id)
    return {"deleted": True, "cleaned_files": cleaned}


@router.post("/sync")
async def sync_video_prompts(
    req: Optional[SyncVideoRequest] = None,
    current_user=Depends(get_current_user),
):
    """IC-11：手动同步单章或全部短视频分镜到本地 <sync_dir>/短视频分镜/ 目录"""
    uid = current_user["id"]
    try:
        if req and req.chapter_id:
            res = local_sync_manager.sync_video_script(
                chapter_id=req.chapter_id, user_id=uid
            )
            return {
                "synced_chapters": 1,
                "files": [res["file_path"]],
                "sync_dir": res["sync_dir"],
                "video_dir": res["video_dir"],
            }
        return local_sync_manager.sync_video_all(user_id=uid)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"同步到本地失败: {e}")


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

            sync_status = local_sync_manager.auto_sync_video_script_if_enabled(
                chapter_id=req.chapter_id, user_id=uid
            )
            saved_script["is_synced"] = bool(sync_status.get("synced"))

            yield f"data: {json.dumps({'done': True, 'script': saved_script, 'sync_status': sync_status}, ensure_ascii=False)}\n\n"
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

