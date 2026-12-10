import datetime
from urllib.parse import quote
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from app.core.auth import get_current_user, require_admin
from app.core.memory import memory_manager
from app.stores.monitor import DEFAULT_ALERT_THRESHOLDS

router = APIRouter(prefix="/api/monitor", tags=["monitor"])


class CleanupRequest(BaseModel):
    confirm: bool = Field(False, description="是否确认清理")
    retention_days: int = Field(90, ge=0, le=3650, description="日志保留天数 (0 表示关闭)")


def _resolve_monitor_user_filter(current_user: dict, scope: str = "auto") -> Optional[str]:
    """
    运营监控权限矩阵校验 (对应验收 AC-1 / AC-2 / AC-4):
    - admin 默认查看全站汇总 (返回 None 表示不按 user_id 过滤)；传 scope='mine' 时仅看自己。
    - member 强制只能查看自己的调用流水与统计 (返回 current_user['id'])，杜绝越权访问他人数据。
    """
    if current_user.get("role") == "admin":
        if scope == "mine":
            return current_user["id"]
        return None
    return current_user["id"]


@router.get("/overview")
async def monitor_overview_endpoint(
    range: str = Query("7d", description="统计时间范围：7d / 30d"),
    scope: str = Query("auto", description="admin 可选 all/mine，member 强制 mine"),
    current_user=Depends(get_current_user),
):
    """
    运营监控概览统计与趋势折线数据 (调用总数 / 成功失败 / 总 Token / 平均耗时 / 每日双线趋势)
    """
    uid = _resolve_monitor_user_filter(current_user, scope)
    clean_range = "30d" if range == "30d" else "7d"
    overview = memory_manager.get_monitor_overview(range_type=clean_range, user_id=uid)
    is_admin_all = current_user.get("role") == "admin" and uid is None
    overview["alerts"] = memory_manager.evaluate_alerts(
        overview=overview,
        range_type=clean_range,
        is_admin_all_scope=is_admin_all,
    )
    return overview


@router.get("/token-summary")
async def monitor_token_summary_endpoint(
    range: str = Query("7d", description="统计时间范围：7d / 30d"),
    scope: str = Query("auto", description="admin 可选 all/mine，member 强制 mine"),
    current_user=Depends(get_current_user),
):
    """
    Token 用量总览（按输入 Prompt / 输出 Completion / Total 聚合，无金额，对应验收 1）
    """
    uid = _resolve_monitor_user_filter(current_user, scope)
    clean_range = "30d" if range == "30d" else "7d"
    return memory_manager.get_token_summary(range_type=clean_range, user_id=uid)


@router.get("/slow-calls")
async def monitor_slow_calls_endpoint(
    range: str = Query("7d", description="统计时间范围：7d / 30d"),
    threshold_ms: int = Query(3000, ge=100, description="慢调用阈值毫秒数"),
    limit: int = Query(20, ge=1, le=50, description="返回条数"),
    scope: str = Query("auto", description="admin 可选 all/mine，member 强制 mine"),
    current_user=Depends(get_current_user),
):
    """
    慢调用排行列表（按 duration_ms 降序，超阈值标红，对应验收 3）
    """
    uid = _resolve_monitor_user_filter(current_user, scope)
    clean_range = "30d" if range == "30d" else "7d"
    return memory_manager.get_slow_calls(
        range_type=clean_range,
        threshold_ms=threshold_ms,
        limit=limit,
        user_id=uid,
    )


@router.get("/user-breakdown")
async def monitor_user_breakdown_endpoint(
    range: str = Query("7d", description="统计时间范围：7d / 30d"),
    limit: int = Query(20, ge=1, le=50, description="返回条数"),
    current_user=Depends(get_current_user),
):
    """
    用户维度下钻聚合排行（按总 Token 降序，仅调用数与 Token，无成本，admin 可看全站，member 仅看个人，对应验收 5）
    """
    clean_range = "30d" if range == "30d" else "7d"
    # member 强制隔离仅看个人数据
    uid = current_user["id"] if current_user.get("role") != "admin" else None
    return memory_manager.get_user_breakdown(
        range_type=clean_range,
        limit=limit,
        user_id=uid,
    )


@router.get("/session-breakdown")
async def monitor_session_breakdown_endpoint(
    range: str = Query("7d", description="统计时间范围：7d / 30d"),
    limit: int = Query(20, ge=1, le=50, description="返回条数"),
    user_id: Optional[str] = Query(None, description="指定用户 ID 筛选"),
    scope: str = Query("auto", description="admin 可选 all/mine，member 强制 mine"),
    current_user=Depends(get_current_user),
):
    """
    会话维度下钻聚合排行（展示会话标题与作品名，按 Token 降序，对应验收 6）
    """
    clean_range = "30d" if range == "30d" else "7d"
    # 权限校验：member 传他人 user_id 直接拒绝 403 (对应验收 4)
    if current_user.get("role") != "admin":
        if user_id and user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="无权查看其他用户的会话监控排行")
        target_uid = current_user["id"]
    else:
        target_uid = user_id or _resolve_monitor_user_filter(current_user, scope)

    return memory_manager.get_session_breakdown(
        range_type=clean_range,
        limit=limit,
        user_id=target_uid,
    )


@router.post("/cleanup")
async def monitor_cleanup_endpoint(
    req: CleanupRequest,
    admin_user=Depends(require_admin),
):
    """
    管理员手动清理过期调用日志（需二次确认 confirm=true，对应验收 9）
    """
    if not req.confirm:
        raise HTTPException(status_code=400, detail="请确认执行清理操作 (confirm=true)")

    return memory_manager.cleanup_logs(retention_days=req.retention_days)


@router.get("/model-distribution")
async def monitor_model_distribution_endpoint(
    range: str = Query("7d", description="统计时间范围：7d / 30d"),
    scope: str = Query("auto", description="admin 可选 all/mine，member 强制 mine"),
    current_user=Depends(get_current_user),
):
    """
    模型调用分布比例与 Token 消耗统计（支持按 Token 与按调用次数切换）
    """
    uid = _resolve_monitor_user_filter(current_user, scope)
    clean_range = "30d" if range == "30d" else "7d"
    models = memory_manager.get_monitor_model_distribution(range_type=clean_range, user_id=uid)
    return {
        "scope": "mine" if uid else "all",
        "range": clean_range,
        "models": models,
        "total_models": len(models),
    }


@router.get("/calls")
async def monitor_calls_endpoint(
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(20, ge=1, le=100, description="每页条数"),
    status: Optional[str] = Query(None, description="状态筛选：success / error / aborted"),
    model: Optional[str] = Query(None, description="模型名称筛选"),
    user_id: Optional[str] = Query(None, description="按用户 ID 筛选"),
    session_id: Optional[str] = Query(None, description="按会话 ID 筛选"),
    scope: str = Query("auto", description="admin 可选 all/mine，member 强制 mine"),
    current_user=Depends(get_current_user),
):
    """
    API 调用日志流水列表 (分页 + 状态/模型/用户/会话筛选 + 耗时/Token/错误信息)
    """
    # 权限校验：member 传他人 user_id 直接拒绝 403 (对应验收 4)
    if current_user.get("role") != "admin":
        if user_id and user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="无权查看其他用户的调用流水")
        target_uid = current_user["id"]
    else:
        target_uid = user_id or _resolve_monitor_user_filter(current_user, scope)

    return memory_manager.get_monitor_calls(
        page=page,
        size=size,
        status=status,
        model=model,
        user_id=target_uid,
        session_id=session_id,
    )


class AlertConfigPayload(BaseModel):
    error_rate: Optional[float] = None
    duration_ms: Optional[int] = None


@router.get("/alert-config")
async def monitor_get_alert_config_endpoint(
    current_user=Depends(get_current_user),
):
    """
    获取告警阈值配置：admin 返回真实配置，member 返回默认值（不暴露实际配置）
    """
    if current_user.get("role") != "admin":
        return {**DEFAULT_ALERT_THRESHOLDS, "using_default": True}
    return memory_manager.get_alert_config()


@router.put("/alert-config")
async def monitor_update_alert_config_endpoint(
    payload: AlertConfigPayload,
    current_admin=Depends(require_admin),
):
    """
    更新告警阈值配置（仅管理员可操作）
    """
    try:
        return memory_manager.update_alert_config(
            error_rate=payload.error_rate,
            duration_ms=payload.duration_ms,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/report")
async def monitor_export_report_endpoint(
    range: str = Query("7d", description="统计时间范围：7d / 30d"),
    scope: str = Query("auto", description="admin 可选 all/mine，member 强制 mine"),
    current_user=Depends(get_current_user),
):
    """
    导出 Markdown 周期报告（复用 MonitorStore，member 强制降级为 mine，全程零金额）
    """
    uid = _resolve_monitor_user_filter(current_user, scope)
    clean_range = "30d" if range == "30d" else "7d"
    md_text = memory_manager.generate_markdown_report(
        range_type=clean_range,
        user_id=uid,
    )
    days_label = "30" if clean_range == "30d" else "7"
    date_str = datetime.datetime.now().strftime("%Y%m%d")
    filename = f"运营监控报告_近{days_label}日_{date_str}.md"
    encoded_filename = quote(filename)
    return Response(
        content=md_text,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
        },
    )
