"""
FastAPI 运营后台接口
提供任务触发、状态查询、SKU 管理、日报下载
"""

import os
import time
import json
from typing import Dict, List, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from src.main import PipelineOrchestrator
from src.utils.redis_client import RedisStreamClient
from src.utils.logger import get_logger

logger = get_logger("api")
app = FastAPI(title="E-Commerce Dynamic Pricing Agent", version="1.0.0")

# 全局实例
orchestrator = PipelineOrchestrator()
redis_client = RedisStreamClient()

class TriggerRequest(BaseModel):
    sku_id: str
    priority: int = 1

class TaskResponse(BaseModel):
    task_id: str
    sku_id: str
    status: str
    message: str

@app.get("/health")
def health_check() -> Dict:
    """健康检查"""
    return {"status": "ok", "service": "edpa", "version": "1.0.0"}

@app.post("/pipeline/trigger", response_model=TaskResponse)
def trigger_pipeline(req: TriggerRequest, background_tasks: BackgroundTasks):
    """手动触发定价流水线"""
    task_id = f"TASK_{int(time.time() * 1000)}"

    # 发布到 Redis Stream（异步执行）
    redis_client.publish(task_id, req.sku_id, req.priority)

    # 或者同步执行（演示用）
    # background_tasks.add_task(orchestrator.run_pipeline, req.sku_id, task_id)

    return TaskResponse(
        task_id=task_id,
        sku_id=req.sku_id,
        status="QUEUED",
        message="任务已加入队列，请通过 /pipeline/status/{task_id} 查询进度"
    )

@app.get("/pipeline/status/{task_id}")
def get_task_status(task_id: str) -> Dict:
    """查询任务状态与结果"""
    status = redis_client.get_task_status(task_id)
    if not status:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {
        "task_id": task_id,
        "state": status.get("state", "UNKNOWN"),
        "timestamp": status.get("timestamp"),
        "payload": status.get("payload")
    }

@app.get("/sku/list")
def list_skus() -> List[Dict]:
    """获取监控 SKU 列表"""
    import yaml
    with open("config/config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return cfg.get("monitor", {}).get("sku_registry", [])

@app.get("/reports/daily")
def get_daily_reports() -> List[Dict]:
    """获取最新日报列表"""
    report_dir = "./data/reports"
    if not os.path.exists(report_dir):
        return []

    files = []
    for f in sorted(os.listdir(report_dir), reverse=True)[:10]:
        if f.endswith(".html"):
            files.append({
                "filename": f,
                "path": f"/reports/{f}",
                "size": os.path.getsize(os.path.join(report_dir, f))
            })
    return files

@app.get("/reports/{filename}")
def download_report(filename: str):
    """下载报告文件"""
    report_path = os.path.join("./data/reports", filename)
    if not os.path.exists(report_path):
        raise HTTPException(status_code=404, detail="报告不存在")
    return FileResponse(report_path, media_type="text/html", filename=filename)

@app.get("/", response_class=HTMLResponse)
def index():
    """API 首页"""
    return """
    <html>
    <head><title>EDPA API</title></head>
    <body>
        <h1>E-Commerce Dynamic Pricing Agent</h1>
        <p>API 文档: <a href='/docs'>/docs</a></p>
        <p>健康检查: <a href='/health'>/health</a></p>
        <p>SKU 列表: <a href='/sku/list'>/sku/list</a></p>
        <p>日报列表: <a href='/reports/daily'>/reports/daily</a></p>
    </body>
    </html>
    """
