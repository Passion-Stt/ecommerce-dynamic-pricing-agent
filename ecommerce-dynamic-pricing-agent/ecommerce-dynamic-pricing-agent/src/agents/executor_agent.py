"""
执行 Agent：报告渲染、多渠道推送与反馈闭环
生成竞品对比表、价格趋势图、利润测算表
"""

import os
import json
import time
from typing import Dict, List
from datetime import datetime

from src.utils.logger import get_logger

logger = get_logger("executor")

class ExecutorAgent:
    """执行 Agent：负责策略落地与报告生成"""

    def __init__(self, config_path: str):
        self.config = self._load_config(config_path)
        self.exec_config = self.config.get("executor", {})
        self.report_dir = self.exec_config.get("report", {}).get("output_dir", "./data/reports")
        os.makedirs(self.report_dir, exist_ok=True)

    def _load_config(self, path: str) -> Dict:
        import yaml
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _generate_competitor_table(self, snapshot: Dict, strategy: Dict) -> str:
        """生成竞品对比表（HTML/Excel）"""
        html = f"""
        <table border='1' cellpadding='8' cellspacing='0' style='border-collapse:collapse;'>
            <tr style='background:#f2f2f2;'>
                <th>指标</th><th>我方当前</th><th>建议调整</th><th>竞品参考</th>
            </tr>
            <tr>
                <td>售价</td><td>¥{strategy['current_price']}</td>
                <td style='color:{'green' if strategy['suggested_price'] <= strategy['current_price'] else 'red'};'>
                    ¥{strategy['suggested_price']} ({strategy['price_change_pct']*100:+.1f}%)
                </td>
                <td>¥{snapshot['price']['current']} ({snapshot['platform']})</td>
            </tr>
            <tr>
                <td>策略</td><td>-</td><td><b>{strategy['strategy']}</b></td><td>-</td>
            </tr>
            <tr>
                <td>预期毛利率</td><td>-</td><td>{strategy.get('expected_margin', 0)*100:.1f}%</td><td>-</td>
            </tr>
            <tr>
                <td>预期销量变动</td><td>-</td><td>{strategy.get('expected_sales_change', 0)*100:+.1f}%</td><td>-</td>
            </tr>
        </table>
        """
        return html

    def _generate_profit_table(self, strategy: Dict) -> str:
        """生成利润测算表"""
        current = strategy['current_price']
        suggested = strategy['suggested_price']
        margin = strategy.get('expected_margin', 0.25)
        sales_change = strategy.get('expected_sales_change', 0)

        # 模拟测算
        base_daily = 100
        new_daily = int(base_daily * (1 + sales_change))

        profit_current = int(base_daily * current * 0.20)  # 假设当前毛利 20%
        profit_new = int(new_daily * suggested * margin)

        html = f"""
        <table border='1' cellpadding='8' cellspacing='0' style='border-collapse:collapse;'>
            <tr style='background:#f2f2f2;'><th>测算项</th><th>当前</th><th>建议价后</th><th>变动</th></tr>
            <tr><td>预估日销量</td><td>{base_daily} 件</td><td>{new_daily} 件</td><td>{sales_change*100:+.1f}%</td></tr>
            <tr><td>预估日利润</td><td>¥{profit_current}</td><td>¥{profit_new}</td><td>{(profit_new-profit_current)/profit_current*100:+.1f}%</td></tr>
            <tr><td>单件毛利</td><td>-</td><td>{margin*100:.1f}%</td><td>-</td></tr>
        </table>
        """
        return html

    def _generate_html_report(self, task_id: str, sku_id: str, snapshot: Dict, swot: Dict, strategy: Dict) -> str:
        """生成完整 HTML 日报"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset='utf-8'>
    <title>定价 Agent 日报 - {sku_id}</title>
    <style>
        body {{ font-family: 'Microsoft YaHei', sans-serif; max-width: 900px; margin: 40px auto; padding: 20px; }}
        h1 {{ color: #1a73e8; border-bottom: 2px solid #1a73e8; padding-bottom: 10px; }}
        h2 {{ color: #333; margin-top: 30px; }}
        .highlight {{ background: #fff3cd; padding: 2px 6px; border-radius: 4px; }}
        .risk {{ color: #dc3545; font-weight: bold; }}
        .success {{ color: #28a745; font-weight: bold; }}
        pre {{ background: #f8f9fa; padding: 12px; border-radius: 6px; overflow-x: auto; }}
    </style>
</head>
<body>
    <h1>📊 电商动态定价 Agent 日报</h1>
    <p><b>任务 ID:</b> {task_id} | <b>SKU:</b> {sku_id} | <b>生成时间:</b> {timestamp}</p>

    <h2>一、策略建议</h2>
    <p>建议执行策略：<span class='{"success" if strategy["price_change_pct"] <= 0 else "highlight"}'><b>{strategy['strategy']}</b></span></p>
    <p>建议价格：<b>¥{strategy['suggested_price']}</b>（当前 ¥{strategy['current_price']}，变动 {strategy['price_change_pct']*100:+.1f}%）</p>

    <h2>二、五步推理链</h2>
    <pre>{chr(10).join(strategy['reasoning_chain'])}</pre>

    <h2>三、竞品对比</h2>
    {self._generate_competitor_table(snapshot, strategy)}

    <h2>四、利润测算</h2>
    {self._generate_profit_table(strategy)}

    <h2>五、风险标记</h2>
    <ul>
        {''.join([f'<li class="risk">{r}</li>' for r in strategy.get('risk_flags', [])]) if strategy.get('risk_flags') else '<li>无高风险标记</li>'}
    </ul>

    <h2>六、洞察摘要</h2>
    <p>情感趋势：<b>{swot.get('sentiment_trend', {}).get('direction', 'unknown')}</b>（平均分 {swot.get('sentiment_trend', {}).get('average_score', 0)}）</p>
    <p>主题分布：{json.dumps(swot.get('topic_distribution', {}), ensure_ascii=False)}</p>
    <p>SWOT 要点：</p>
    <pre>{json.dumps(swot.get('swot', {}), ensure_ascii=False, indent=2)}</pre>

    <hr>
    <p style='color:#666;font-size:12px;'>Generated by E-Commerce Dynamic Pricing Agent v1.0</p>
</body>
</html>"""
        return html

    def _send_email(self, subject: str, html_body: str) -> bool:
        """发送邮件通知（模拟/真实）"""
        email_cfg = self.exec_config.get("notification", {}).get("email", {})
        if not email_cfg.get("enabled", False):
            logger.info("邮件通知未启用，跳过")
            return False

        try:
            import yagmail
            yag = yagmail.SMTP(
                user=email_cfg["sender"],
                password=email_cfg["password"],
                host=email_cfg["smtp_host"],
                port=email_cfg["smtp_port"]
            )
            yag.send(to=email_cfg["receivers"], subject=subject, contents=html_body)
            logger.info("邮件发送成功")
            return True
        except Exception as e:
            logger.warning(f"邮件发送失败: {e}")
            return False

    def _send_webhook(self, message: Dict) -> bool:
        """发送企业微信/钉钉 Webhook（模拟/真实）"""
        webhook_cfg = self.exec_config.get("notification", {}).get("webhook", {})
        if not webhook_cfg.get("enabled", False):
            return False

        try:
            import requests
            url = webhook_cfg["url"]
            key = webhook_cfg["key"]
            payload = {
                "msgtype": "markdown",
                "markdown": {
                    "content": f"""**定价 Agent 预警**
> SKU: {message.get('sku_id')}
> 建议策略: {message.get('strategy')}
> 建议价格: ¥{message.get('suggested_price')}
> 变动: {message.get('price_change_pct', 0)*100:+.1f}%
                    """
                }
            }
            requests.post(f"{url}?key={key}", json=payload, timeout=10)
            return True
        except Exception as e:
            logger.warning(f"Webhook 发送失败: {e}")
            return False

    def execute(self, task_id: str, sku_id: str, snapshot: Dict, swot: Dict, strategy: Dict) -> Dict:
        """主入口：执行策略落地"""
        logger.info(f"开始执行策略落地 SKU: {sku_id}")

        # 生成报告
        html_report = self._generate_html_report(task_id, sku_id, snapshot, swot, strategy)
        report_filename = f"report_{sku_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        report_path = os.path.join(self.report_dir, report_filename)

        with open(report_path, "w", encoding="utf-8") as f:
            f.write(html_report)

        # 推送通知
        subject = f"[定价Agent] {sku_id} 策略建议: {strategy['strategy']} ¥{strategy['suggested_price']}"
        email_sent = self._send_email(subject, html_report)

        # 若价格变动 > 10% 或存在风险标记，触发即时消息
        webhook_sent = False
        if abs(strategy.get("price_change_pct", 0)) > 0.10 or strategy.get("risk_flags"):
            webhook_sent = self._send_webhook({
                "sku_id": sku_id,
                "strategy": strategy["strategy"],
                "suggested_price": strategy["suggested_price"],
                "price_change_pct": strategy.get("price_change_pct", 0)
            })

        result = {
            "task_id": task_id,
            "sku_id": sku_id,
            "report_path": report_path,
            "report_url": f"/reports/{report_filename}",
            "email_sent": email_sent,
            "webhook_sent": webhook_sent,
            "strategy_applied": False,  # 需运营人员确认后设为 True
            "timestamp": datetime.now().isoformat()
        }

        logger.info(f"执行完成: {sku_id} | 报告 {report_path} | 邮件 {email_sent} | Webhook {webhook_sent}")
        return result
