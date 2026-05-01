"""
Redis Stream 消息总线：支持多 Agent 异步协作
提供 Consumer Group、ACK、状态持久化能力
"""

import json
import redis
from typing import Dict, List, Tuple, Optional
from src.utils.logger import get_logger

logger = get_logger("redis")

class RedisStreamClient:
    """Redis Stream 客户端"""

    def __init__(self, host: str = "localhost", port: int = 6379, db: int = 0,
                 stream_key: str = "edpa:pipeline", group: str = "edpa_workers"):
        self.client = redis.Redis(host=host, port=port, db=db, decode_responses=True)
        self.stream_key = stream_key
        self.group = group
        self.consumer = f"consumer_{id(self)}"
        self._init_group()

    def _init_group(self):
        """初始化 Consumer Group"""
        try:
            self.client.xgroup_create(self.stream_key, self.group, id="0", mkstream=True)
        except redis.exceptions.ResponseError as e:
            if "already exists" not in str(e):
                raise

    def publish(self, task_id: str, sku_id: str, priority: int = 1) -> str:
        """发布任务到 Stream"""
        msg_id = self.client.xadd(self.stream_key, {
            "task_id": task_id,
            "sku_id": sku_id,
            "priority": priority,
            "timestamp": str(time.time())
        })
        logger.info(f"任务已发布: {task_id} | msg_id: {msg_id}")
        return msg_id

    def read_group(self, count: int = 1, block: int = 5000) -> List[Tuple[str, Dict]]:
        """Consumer Group 读取"""
        messages = self.client.xreadgroup(
            self.group, self.consumer,
            {self.stream_key: ">"},
            count=count, block=block
        )
        results = []
        for stream_name, msgs in messages:
            for msg_id, fields in msgs:
                results.append((msg_id, fields))
        return results

    def ack(self, msg_id: str):
        """ACK 消息"""
        self.client.xack(self.stream_key, self.group, msg_id)

    def hset(self, key: str, mapping: Dict):
        """Hash 存储（用于状态机）"""
        self.client.hset(key, mapping=mapping)

    def hgetall(self, key: str) -> Dict:
        """Hash 读取"""
        return self.client.hgetall(key)

    def get_task_status(self, task_id: str) -> Dict:
        """获取任务状态"""
        data = self.hgetall(f"edpa:task:{task_id}")
        if data and "payload" in data:
            try:
                data["payload"] = json.loads(data["payload"])
            except:
                pass
        return data
