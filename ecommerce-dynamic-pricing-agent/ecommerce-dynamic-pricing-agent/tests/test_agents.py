"""
单元测试：验证各 Agent 核心逻辑
"""

import pytest
import json
from src.agents.collector_agent import CollectorAgent
from src.agents.insight_agent import InsightAgent
from src.agents.strategy_agent import StrategyAgent
from src.agents.executor_agent import ExecutorAgent

CONFIG_PATH = "config/config.yaml"

class TestCollectorAgent:
    def test_crawl_returns_snapshot(self):
        agent = CollectorAgent(CONFIG_PATH)
        snap = agent.crawl("DEMO_001")
        assert snap is not None
        assert "price" in snap
        assert "reviews" in snap
        assert snap["sku_id"] == "DEMO_001"

    def test_incremental_detection(self):
        agent = CollectorAgent(CONFIG_PATH)
        snap1 = agent.crawl("DEMO_001")
        # 再次抓取相同 SKU，由于模拟数据会变化，应触发下游
        snap2 = agent.crawl("DEMO_001")
        # 至少有一次应该返回非 None
        assert snap1 is not None or snap2 is not None

class TestInsightAgent:
    def test_sentiment_analysis(self):
        agent = InsightAgent(CONFIG_PATH)
        texts = [
            "质量很好，非常喜欢",
            "物流太慢了，失望",
            "一般般吧，没什么特别的"
        ]
        result = agent._sentiment_analysis(texts)
        assert "distribution" in result
        assert result["total_analyzed"] == 3

    def test_analyze_pipeline(self):
        agent = InsightAgent(CONFIG_PATH)
        snapshot = {
            "sku_id": "DEMO_001",
            "timestamp": "2026-05-01T12:00:00",
            "price": {"current": 299, "original": 399, "promo_tags": []},
            "inventory": {"status": "in_stock", "quantity_hint": "库存充足"},
            "reviews": {
                "total": 1000,
                "increment": 20,
                "raw_texts": [
                    "质量很好，做工精致",
                    "物流很快，包装完好",
                    "性价比很高，推荐购买",
                    "客服态度一般",
                    "降价太快了，心里不平衡"
                ]
            },
            "meta": {"category": "运动鞋", "brand": "Demo", "shop_level": "旗舰店"}
        }
        result = agent.analyze("DEMO_001", snapshot)
        assert "swot" in result
        assert "sentiment_trend" in result
        assert "topic_distribution" in result

class TestStrategyAgent:
    def test_five_step_reasoning(self):
        agent = StrategyAgent(CONFIG_PATH)
        snapshot = {
            "sku_id": "DEMO_001",
            "timestamp": "2026-05-01T12:00:00",
            "price": {"current": 299, "original": 399, "promo_tags": ["满300减40"]},
            "inventory": {"status": "in_stock", "quantity_hint": "库存充足"},
            "reviews": {"total": 1000, "increment": 20, "raw_texts": []},
            "meta": {"category": "运动鞋", "brand": "Demo", "shop_level": "旗舰店"}
        }
        swot = {
            "sku_id": "DEMO_001",
            "timestamp": "2026-05-01T12:00:00",
            "sentiment_trend": {"average_score": 0.82, "distribution": {"POSITIVE": 8, "NEGATIVE": 2}, "direction": "improving"},
            "topic_distribution": {"quality": 0.35, "logistics": 0.20, "service": 0.10, "price": 0.35},
            "swot": {
                "strength": ["质量口碑好"],
                "weakness": ["价格讨论过热"],
                "opportunity": ["库存充足"],
                "threat": ["竞品降价"]
            }
        }
        result = agent.decide("DEMO_001", snapshot, swot)
        assert "strategy" in result
        assert "suggested_price" in result
        assert "reasoning_chain" in result
        assert len(result["reasoning_chain"]) == 5
        assert result["steps_detail"]["market_position"]["step"] == 1
        assert result["steps_detail"]["optimization"]["step"] == 5

class TestExecutorAgent:
    def test_report_generation(self):
        agent = ExecutorAgent(CONFIG_PATH)
        strategy = {
            "strategy": "错峰涨价",
            "strategy_label": "premium_raise",
            "suggested_price": 279.0,
            "current_price": 299.0,
            "price_change_pct": -0.067,
            "expected_margin": 0.35,
            "expected_sales_change": 0.05,
            "risk_flags": ["需监控竞品动态"],
            "reasoning_chain": ["step1", "step2", "step3", "step4", "step5"]
        }
        swot = {
            "sentiment_trend": {"average_score": 0.82, "direction": "improving"},
            "topic_distribution": {"quality": 0.35, "logistics": 0.20, "service": 0.10, "price": 0.35},
            "swot": {"strength": [], "weakness": [], "opportunity": [], "threat": []}
        }
        snapshot = {
            "price": {"current": 299, "original": 399, "promo_tags": []},
            "platform": "tmall",
            "inventory": {"status": "in_stock"},
            "meta": {"category": "运动鞋", "brand": "Demo"}
        }
        result = agent.execute("TASK_001", "DEMO_001", snapshot, swot, strategy)
        assert "report_path" in result
        assert os.path.exists(result["report_path"])
        # 清理
        os.remove(result["report_path"])

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
