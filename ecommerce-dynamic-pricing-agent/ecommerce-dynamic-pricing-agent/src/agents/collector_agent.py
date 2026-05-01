"""
采集 Agent：分布式异构数据抓取与实时清洗
支持 Selenium / Playwright 双引擎，内置反爬对抗与增量检测
"""

import time
import json
import hashlib
from typing import Dict, List, Optional
from datetime import datetime

from src.utils.logger import get_logger

logger = get_logger("collector")

class CollectorAgent:
    """采集 Agent：负责多平台 SKU 数据抓取"""

    def __init__(self, config_path: str):
        self.config = self._load_config(config_path)
        self.crawler_config = self.config.get("crawler", {})
        self.platforms = {p["name"]: p for p in self.crawler_config.get("platforms", [])}
        # 模拟内存中的上次快照（生产环境应使用 Redis/ClickHouse）
        self._last_snapshots: Dict[str, Dict] = {}

    def _load_config(self, path: str) -> Dict:
        import yaml
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _mock_crawl(self, sku_id: str) -> Dict:
        """
        模拟爬虫抓取（生产环境替换为真实 Selenium/Playwright 逻辑）
        此处生成逼真的模拟数据用于演示系统完整链路
        """
        import random

        # 从配置中查找 SKU 信息
        registry = self.config.get("monitor", {}).get("sku_registry", [])
        sku_info = next((s for s in registry if s["sku_id"] == sku_id), None)

        if not sku_info:
            sku_info = {
                "sku_id": sku_id,
                "platform": "tmall",
                "target_url": f"https://detail.tmall.com/item.htm?id={random.randint(100000,999999)}",
                "category": "运动鞋",
                "brand": "DemoBrand"
            }

        platform = sku_info.get("platform", "tmall")
        base_price = random.choice([199, 229, 259, 299, 349])
        promo = random.choice([["满300减40"], ["88VIP95折"], ["限时秒杀"], []])

        snapshot = {
            "sku_id": sku_id,
            "platform": platform,
            "timestamp": datetime.now().isoformat(),
            "price": {
                "current": base_price,
                "original": int(base_price * 1.3),
                "promo_tags": promo
            },
            "inventory": {
                "status": random.choice(["in_stock", "low_stock", "in_stock"]),
                "quantity_hint": random.choice(["库存充足", "库存紧张", ""])
            },
            "main_image_hash": hashlib.md5(f"{sku_id}_{time.time()}".encode()).hexdigest()[:12],
            "reviews": {
                "total": random.randint(5000, 20000),
                "increment": random.randint(10, 100),
                "raw_texts": self._generate_mock_reviews(random.randint(20, 50))
            },
            "meta": {
                "category": sku_info.get("category", "未知"),
                "brand": sku_info.get("brand", "未知"),
                "shop_level": random.choice(["旗舰店", "专卖店", "专营店"])
            }
        }
        return snapshot

    def _generate_mock_reviews(self, n: int) -> List[str]:
        """生成模拟评价文本，覆盖不同情感与主题"""
        templates = [
            "鞋子质量很好，做工精致，穿着很舒服，物流也很快，五星好评！",
            "质量一般吧，有点胶水印，不过对得起这个价格。",
            "物流太慢了，等了一周才到，包装也破损了，失望。",
            "性价比很高，比实体店便宜不少，客服态度也不错。",
            "穿了一个月开胶了，售后不给处理，避雷这家店。",
            "款式好看，材质透气，夏天穿正好，会回购。",
            "降价太快了，刚买就降价 50 块，心里不平衡。",
            "尺码偏大，建议买小一码，退换货流程太繁琐。",
            "非常划算，活动期间入手，质量超出预期。",
            "快递小哥态度很差，东西直接扔门口，投诉了。"
        ]
        import random
        return [random.choice(templates) for _ in range(n)]

    def _should_trigger_downstream(self, sku_id: str, current: Dict) -> bool:
        """增量检测：仅当关键字段变化时才触发下游计算"""
        last = self._last_snapshots.get(sku_id)
        if not last:
            return True

        # 价格变动 >= 1%
        last_price = last.get("price", {}).get("current", 0)
        curr_price = current.get("price", {}).get("current", 0)
        if last_price > 0 and abs(curr_price - last_price) / last_price >= 0.01:
            return True

        # 促销标签变更
        if last.get("price", {}).get("promo_tags") != current.get("price", {}).get("promo_tags"):
            return True

        # 库存状态切换
        if last.get("inventory", {}).get("status") != current.get("inventory", {}).get("status"):
            return True

        return False

    def crawl(self, sku_id: str) -> Optional[Dict]:
        """
        主入口：执行抓取并返回标准化 SKU 快照
        生产环境此处应启动 Selenium/Playwright 浏览器上下文
        """
        logger.info(f"开始采集 SKU: {sku_id}")

        # 模拟抓取延迟
        time.sleep(0.5)

        # 获取快照（此处为模拟数据，替换为真实爬虫）
        snapshot = self._mock_crawl(sku_id)

        # 增量检测
        if not self._should_trigger_downstream(sku_id, snapshot):
            logger.info(f"SKU {sku_id} 无显著变化，跳过下游计算")
            return None

        # 更新缓存
        self._last_snapshots[sku_id] = snapshot

        logger.info(f"采集完成: {sku_id} | 平台 {snapshot['platform']} | 当前价 {snapshot['price']['current']}")
        return snapshot

    def crawl_batch(self, sku_ids: List[str]) -> List[Dict]:
        """批量采集接口"""
        results = []
        for sku_id in sku_ids:
            snap = self.crawl(sku_id)
            if snap:
                results.append(snap)
        return results
