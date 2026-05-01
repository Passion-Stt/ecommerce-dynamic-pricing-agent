"""
策略 Agent：五步长链推理生成定价决策
核心链路：市场卡位 → 成本核算 → 库存评估 → 大促匹配 → 多目标优化
"""

import json
import random
from typing import Dict, List, Optional
from dataclasses import dataclass

from src.utils.logger import get_logger
from src.models.pricing_optimizer import PricingOptimizer

logger = get_logger("strategy")

@dataclass
class PricingContext:
    """定价上下文：聚合前序 Agent 的所有输出"""
    sku_id: str
    current_price: float
    original_price: float
    platform: str
    inventory_qty: int
    avg_daily_sales: float
    our_cost: float
    target_margin: float
    price_floor_ratio: float
    max_adjustment_ratio: float
    market_position: str
    price_elasticity: float
    sentiment_score: float
    topic_distribution: Dict[str, float]
    swot: Dict[str, List[str]]
    promo_tags: List[str]
    is_promo_period: bool
    competitor_trend: str  # "rising", "falling", "stable"

class StrategyAgent:
    """策略 Agent：五步长链推理中枢"""

    def __init__(self, config_path: str):
        self.config = self._load_config(config_path)
        self.strategy_config = self.config.get("strategy", {})
        self.pricing_config = self.strategy_config.get("pricing", {})
        self.optimizer = PricingOptimizer(self.strategy_config.get("optimization", {}))

    def _load_config(self, path: str) -> Dict:
        import yaml
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _build_context(self, sku_id: str, snapshot: Dict, swot: Dict) -> PricingContext:
        """构建定价上下文：整合采集与洞察结果"""
        registry = self.config.get("monitor", {}).get("sku_registry", [])
        sku_info = next((s for s in registry if s["sku_id"] == sku_id), {})

        price_data = snapshot.get("price", {})
        inventory = snapshot.get("inventory", {})

        # 计算库存周转天数
        avg_sales = sku_info.get("avg_daily_sales", 100)
        inv_qty = inventory.get("quantity_hint", "")
        # 模拟库存数量（生产环境对接 WMS）
        inventory_qty = sku_info.get("inventory_qty", 5000)

        # 计算价格弹性（简化模型：基于历史数据拟合，此处模拟）
        elasticity = -1.8  # 模拟值

        # 判断竞品趋势（基于 SWOT 中的 threat 和 opportunity）
        comp_trend = "stable"
        if any("降价" in w for w in swot.get("threat", [])):
            comp_trend = "falling"
        elif any("涨价" in w for w in swot.get("opportunity", [])):
            comp_trend = "rising"

        # 判断是否大促期（简化：检查促销标签）
        is_promo = len(price_data.get("promo_tags", [])) > 0

        return PricingContext(
            sku_id=sku_id,
            current_price=price_data.get("current", 299.0),
            original_price=price_data.get("original", 399.0),
            platform=snapshot.get("platform", "tmall"),
            inventory_qty=inventory_qty,
            avg_daily_sales=avg_sales,
            our_cost=sku_info.get("our_cost", 180.0),
            target_margin=self.pricing_config.get("target_margin", 0.30),
            price_floor_ratio=self.pricing_config.get("price_floor_ratio", 1.05),
            max_adjustment_ratio=self.pricing_config.get("max_adjustment_ratio", 0.20),
            market_position="中端偏上",  # 由第一步计算得出
            price_elasticity=elasticity,
            sentiment_score=swot.get("sentiment_trend", {}).get("average_score", 0.7),
            topic_distribution=swot.get("topic_distribution", {}),
            swot=swot.get("swot", {}),
            promo_tags=price_data.get("promo_tags", []),
            is_promo_period=is_promo,
            competitor_trend=comp_trend
        )

    def step1_market_position(self, ctx: PricingContext) -> Dict:
        """第一步：市场卡位分析（K-Means 价格带聚类）"""
        # 模拟价格带：低端<150, 中端150-300, 高端>300
        if ctx.current_price < 150:
            position = "低端"
            elasticity = -2.2  # 低端更敏感
        elif ctx.current_price <= 300:
            position = "中端"
            elasticity = -1.5
        else:
            position = "高端"
            elasticity = -0.8  # 高端不敏感

        ctx.market_position = position
        ctx.price_elasticity = elasticity

        return {
            "step": 1,
            "name": "市场卡位分析",
            "position": position,
            "price_elasticity": elasticity,
            "reasoning": f"当前价 {ctx.current_price} 处于{position}价格带，价格弹性系数 {elasticity}"
        }

    def step2_cost_structure(self, ctx: PricingContext) -> Dict:
        """第二步：成本结构核算"""
        # 模拟平台扣点与物流
        platform_fee_rate = 0.055 if ctx.platform == "tmall" else 0.08 if ctx.platform == "jd" else 0.03
        logistics_cost = 8.0
        after_sales_reserve = 0.02

        variable_cost = ctx.our_cost + logistics_cost
        total_cost_ratio = 1 - platform_fee_rate - after_sales_reserve

        break_even = variable_cost / total_cost_ratio if total_cost_ratio > 0 else variable_cost * 1.2
        target_price = break_even * (1 + ctx.target_margin)
        price_floor = break_even * ctx.price_floor_ratio

        return {
            "step": 2,
            "name": "成本结构核算",
            "break_even": round(break_even, 2),
            "target_price": round(target_price, 2),
            "price_floor": round(price_floor, 2),
            "platform_fee_rate": platform_fee_rate,
            "reasoning": f"保本价 {round(break_even, 2)}，目标利润价 {round(target_price, 2)}，绝对底线 {round(price_floor, 2)}"
        }

    def step3_inventory_pressure(self, ctx: PricingContext) -> Dict:
        """第三步：库存周转压力评估"""
        if ctx.avg_daily_sales <= 0:
            turnover_days = 999
        else:
            turnover_days = ctx.inventory_qty / ctx.avg_daily_sales

        if turnover_days > 60:
            pressure = "high"
            strategy_bias = "clearance"  # 倾向清库
        elif turnover_days < 20:
            pressure = "shortage"
            strategy_bias = "premium"  # 倾向控速涨价
        else:
            pressure = "normal"
            strategy_bias = "balanced"

        return {
            "step": 3,
            "name": "库存周转评估",
            "turnover_days": round(turnover_days, 1),
            "pressure_level": pressure,
            "strategy_bias": strategy_bias,
            "reasoning": f"库存周转天数 {round(turnover_days, 1)} 天，压力等级 {pressure}"
        }

    def step4_promo_window(self, ctx: PricingContext) -> Dict:
        """第四步：大促窗口与竞品节奏匹配"""
        # 模拟大促判断
        promo_mode = "normal"
        if ctx.is_promo_period and ctx.competitor_trend == "falling":
            promo_mode = "promo_match"  # 大促期竞品降价，需跟进
        elif ctx.competitor_trend == "falling" and ctx.inventory_qty > 3000:
            promo_mode = "price_war_defense"  # 价格战防御
        elif ctx.competitor_trend == "rising":
            promo_mode = "premium_opportunity"  # 竞品涨价窗口

        return {
            "step": 4,
            "name": "大促窗口匹配",
            "promo_mode": promo_mode,
            "is_promo_period": ctx.is_promo_period,
            "competitor_trend": ctx.competitor_trend,
            "reasoning": f"当前促销模式: {promo_mode} | 竞品趋势: {ctx.competitor_trend}"
        }

    def step5_multi_objective_optimize(self, ctx: PricingContext, cost_info: Dict, inv_info: Dict, promo_info: Dict) -> Dict:
        """第五步：多目标优化输出定价建议"""
        # 构建约束
        price_floor = cost_info["price_floor"]
        target_price = cost_info["target_price"]
        current = ctx.current_price
        max_adj = ctx.max_adjustment_ratio

        # 根据策略偏向调整目标
        strategy_bias = inv_info["strategy_bias"]
        promo_mode = promo_info["promo_mode"]

        # 调用优化器
        opt_result = self.optimizer.optimize(
            current_price=current,
            price_floor=price_floor,
            target_price=target_price,
            max_adjustment=max_adj,
            elasticity=ctx.price_elasticity,
            strategy_bias=strategy_bias,
            promo_mode=promo_mode,
            sentiment_score=ctx.sentiment_score
        )

        suggested = opt_result["suggested_price"]

        # 策略标签映射
        if suggested > current * 1.05:
            strategy_label = "premium_raise"
            strategy_name = "错峰涨价"
        elif suggested < current * 0.95:
            strategy_label = "follow_down"
            strategy_name = "跟降抢量"
        else:
            strategy_label = "maintain"
            strategy_name = "维持观望"

        # 风险标记
        risk_flags = []
        if promo_mode == "price_war_defense" and suggested >= current:
            risk_flags.append("价格战期间未降价，存在销量下滑风险")
        if strategy_label == "premium_raise" and ctx.sentiment_score < 0.6:
            risk_flags.append("口碑下滑期涨价可能加剧负面舆情")

        return {
            "step": 5,
            "name": "多目标优化",
            "strategy": strategy_name,
            "strategy_label": strategy_label,
            "suggested_price": suggested,
            "current_price": current,
            "price_change_pct": round((suggested - current) / current, 3),
            "expected_margin": opt_result.get("expected_margin"),
            "expected_sales_change": opt_result.get("expected_sales_change"),
            "risk_flags": risk_flags,
            "reasoning": opt_result["reasoning"]
        }

    def decide(self, sku_id: str, snapshot: Dict, swot: Dict) -> Dict:
        """主入口：执行五步长链推理"""
        logger.info(f"开始策略推理 SKU: {sku_id}")

        # 构建上下文（必须等待前两 Agent 输出）
        ctx = self._build_context(sku_id, snapshot, swot)

        # 五步递进推理（每一步依赖前序结果）
        step1 = self.step1_market_position(ctx)
        step2 = self.step2_cost_structure(ctx)
        step3 = self.step3_inventory_pressure(ctx)
        step4 = self.step4_promo_window(ctx)
        step5 = self.step5_multi_objective_optimize(ctx, step2, step3, step4)

        # 组装推理链
        reasoning_chain = [
            f"① {step1['name']}: {step1['reasoning']}",
            f"② {step2['name']}: {step2['reasoning']}",
            f"③ {step3['name']}: {step3['reasoning']}",
            f"④ {step4['name']}: {step4['reasoning']}",
            f"⑤ {step5['name']}: {step5['reasoning']}"
        ]

        result = {
            "sku_id": sku_id,
            "timestamp": snapshot.get("timestamp"),
            "strategy": step5["strategy"],
            "strategy_label": step5["strategy_label"],
            "suggested_price": step5["suggested_price"],
            "current_price": step5["current_price"],
            "price_change_pct": step5["price_change_pct"],
            "expected_margin": step5["expected_margin"],
            "expected_sales_change": step5["expected_sales_change"],
            "risk_flags": step5["risk_flags"],
            "reasoning_chain": reasoning_chain,
            "steps_detail": {
                "market_position": step1,
                "cost_structure": step2,
                "inventory_pressure": step3,
                "promo_window": step4,
                "optimization": step5
            }
        }

        logger.info(f"策略生成完成: {sku_id} | 建议策略 {result['strategy']} | 建议价 {result['suggested_price']}")
        return result
