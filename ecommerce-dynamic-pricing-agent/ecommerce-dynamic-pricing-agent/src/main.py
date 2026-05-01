"""
E-Commerce Dynamic Pricing Agent - 主流水线编排器
实现多 Agent 长链推理：采集 → 洞察 → 策略 → 执行
"""

import json
import time
import signal
import sys
from typing import Dict, Any, Optional

from src.agents.collector_agent import CollectorAgent
from src.agents.insight_agent import InsightAgent
from src.agents.strategy_agent import StrategyAgent
from src.agents.executor_agent import ExecutorAgent
from src.utils.redis_client import RedisStreamClient
from src.utils.logger import get_logger

logger = get_logger("main")

class PipelineOrchestrator:
    """流水线编排器：管理状态机与 Agent 协作"""

    STATES = ["IDLE", "CRAWLING", "INSIGHTING", "STRATEGIZING", "EXECUTING", "DONE", "FAILED"]

    def __init__(self, config_path: str = "config/config.yaml"):
        self.config_path = config_path
        self.redis = RedisStreamClient()
        self.collector = CollectorAgent(config_path)
        self.insight = InsightAgent(config_path)
        self.strategy = StrategyAgent(config_path)
        self.executor = ExecutorAgent(config_path)
        self.running = True

        signal.signal(signal.SIGINT, self._shutdown)
        signal.signal(signal.SIGTERM, self._shutdown)

    def _shutdown(self, signum, frame):
        logger.info("收到终止信号，正在优雅关闭...")
        self.running = False
        sys.exit(0)

    def _update_state(self, task_id: str, state: str, payload: Optional[Dict] = None):
        """更新任务状态到 Redis Hash"""
        data = {"state": state, "timestamp": time.time()}
        if payload:
            data["payload"] = json.dumps(payload, ensure_ascii=False)
        self.redis.hset(f"edpa:task:{task_id}", mapping=data)
        logger.info(f"任务 {task_id} 状态更新: {state}")

    def run_pipeline(self, sku_id: str, task_id: str) -> Dict[str, Any]:
        """
        执行完整的长链推理流水线
        各 Agent 必须严格按顺序执行，前一 Agent 输出作为后一 Agent 输入
        """
        result = {"task_id": task_id, "sku_id": sku_id, "state": "IDLE"}

        try:
            # Step 1: 采集 Agent (感知层)
            self._update_state(task_id, "CRAWLING")
            snapshot = self.collector.crawl(sku_id)
            if not snapshot:
                raise RuntimeError("采集 Agent 返回空数据")
            result["snapshot"] = snapshot
            logger.info(f"[{task_id}] 采集完成: {snapshot.get('platform')} 当前价 {snapshot.get('price', {}).get('current')}")

            # Step 2: 洞察 Agent (认知层) - 依赖采集结果
            self._update_state(task_id, "INSIGHTING")
            swot = self.insight.analyze(sku_id, snapshot)
            result["swot"] = swot
            logger.info(f"[{task_id}] 洞察完成: 情感趋势 {swot.get('sentiment_trend', {})}")

            # Step 3: 策略 Agent (决策层) - 依赖采集 + 洞察结果
            self._update_state(task_id, "STRATEGIZING")
            strategy = self.strategy.decide(sku_id, snapshot, swot)
            result["strategy"] = strategy
            logger.info(f"[{task_id}] 策略生成: {strategy.get('strategy')} 建议价 {strategy.get('suggested_price')}")

            # Step 4: 执行 Agent (执行层) - 依赖策略结果
            self._update_state(task_id, "EXECUTING")
            report = self.executor.execute(task_id, sku_id, snapshot, swot, strategy)
            result["report"] = report
            logger.info(f"[{task_id}] 执行完成: 报告已生成 {report.get('report_path')}")

            # 完成
            self._update_state(task_id, "DONE", result)
            result["state"] = "DONE"

        except Exception as e:
            logger.error(f"[{task_id}] 流水线执行失败: {e}", exc_info=True)
            self._update_state(task_id, "FAILED", {"error": str(e)})
            result["state"] = "FAILED"
            result["error"] = str(e)

        return result

    def run_consumer(self):
        """Redis Stream 消费者模式：持续监听任务队列"""
        logger.info("流水线消费者已启动，等待任务...")
        while self.running:
            try:
                messages = self.redis.read_group(count=1, block=5000)
                for msg_id, fields in messages:
                    task_id = fields.get("task_id", "unknown")
                    sku_id = fields.get("sku_id", "unknown")
                    logger.info(f"接收到任务: {task_id} | SKU: {sku_id}")

                    # 执行流水线
                    self.run_pipeline(sku_id, task_id)

                    # ACK 消息
                    self.redis.ack(msg_id)

            except Exception as e:
                logger.error(f"消费者循环异常: {e}", exc_info=True)
                time.sleep(5)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--sku", type=str, default="DEMO_001", help="测试 SKU ID")
    parser.add_argument("--mode", type=str, default="single", choices=["single", "consumer"], help="运行模式")
    args = parser.parse_args()

    orchestrator = PipelineOrchestrator()

    if args.mode == "single":
        # 单次测试模式
        task_id = f"TASK_{int(time.time())}"
        result = orchestrator.run_pipeline(args.sku, task_id)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        # 消费者模式（生产环境）
        orchestrator.run_consumer()
