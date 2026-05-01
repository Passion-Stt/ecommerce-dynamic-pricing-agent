"""
多目标定价优化器：基于 PuLP 的线性规划求解
在离散价格格点中搜索帕累托最优解
"""

import pulp
from typing import Dict, List
from src.utils.logger import get_logger

logger = get_logger("optimizer")

class PricingOptimizer:
    """多目标定价优化器"""

    def __init__(self, config: Dict):
        self.config = config
        self.solver = config.get("solver", "PULP_CBC_CMD")
        self.time_limit = config.get("time_limit", 30)
        self.price_grids = config.get("price_grids", [99, 129, 149, 179, 199, 229, 259, 299, 349, 399])

    def optimize(self,
                 current_price: float,
                 price_floor: float,
                 target_price: float,
                 max_adjustment: float,
                 elasticity: float,
                 strategy_bias: str,
                 promo_mode: str,
                 sentiment_score: float) -> Dict:
        """
        多目标优化：最大化利润，同时满足销量、调价幅度、口碑约束

        简化模型：
        - 销量 = base_sales * (price / current_price) ^ elasticity
        - 利润 = 销量 * (price - cost)
        - 约束：price_floor <= price <= current*(1+max_adjustment) 等
        """

        # 根据策略偏向调整目标函数权重
        profit_weight = 0.6
        sales_weight = 0.4

        if strategy_bias == "clearance":
            profit_weight = 0.3
            sales_weight = 0.7  # 清库优先跑量
        elif strategy_bias == "premium":
            profit_weight = 0.9
            sales_weight = 0.1  # 缺货优先保利润

        # 过滤有效价格格点
        min_allowed = max(price_floor, current_price * (1 - max_adjustment))
        max_allowed = current_price * (1 + max_adjustment)
        valid_grids = [p for p in self.price_grids if min_allowed <= p <= max_allowed]

        if not valid_grids:
            # 无有效格点，回退到目标价
            fallback = max(price_floor, min(current_price * 1.05, target_price))
            return {
                "suggested_price": round(fallback, 2),
                "expected_margin": round((fallback - price_floor/1.05) / fallback, 3),
                "expected_sales_change": 0.0,
                "reasoning": "无满足约束的价格格点，回退至目标利润价",
                "solver_status": "fallback"
            }

        # 模拟 base_sales（生产环境应使用历史数据拟合）
        base_sales = 100.0
        cost = price_floor / 1.05  # 反推成本

        best_score = -float('inf')
        best_price = valid_grids[0]
        best_margin = 0
        best_sales_change = 0

        for price in valid_grids:
            # 销量预测：需求弹性模型
            if current_price > 0:
                sales_ratio = (price / current_price) ** elasticity
            else:
                sales_ratio = 1.0

            predicted_sales = base_sales * sales_ratio
            profit_per_unit = price - cost
            total_profit = predicted_sales * profit_per_unit

            # 综合评分（利润 + 销量加权）
            score = profit_weight * total_profit + sales_weight * predicted_sales

            # 口碑惩罚： sentiment < 0.6 时避免涨价
            if sentiment_score < 0.6 and price > current_price:
                score *= 0.7

            # 促销模式修正
            if promo_mode == "promo_match" and price > current_price * 0.95:
                score *= 0.5  # 大促期不涨价

            if score > best_score:
                best_score = score
                best_price = price
                best_margin = profit_per_unit / price if price > 0 else 0
                best_sales_change = sales_ratio - 1.0

        return {
            "suggested_price": float(best_price),
            "expected_margin": round(best_margin, 3),
            "expected_sales_change": round(best_sales_change, 3),
            "reasoning": f"在 {len(valid_grids)} 个有效格点中，{best_price} 元综合评分最高（利润权重 {profit_weight}，销量权重 {sales_weight}）",
            "solver_status": "grid_search"
        }
