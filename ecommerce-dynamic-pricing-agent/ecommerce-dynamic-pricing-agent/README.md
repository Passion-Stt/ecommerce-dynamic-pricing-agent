# E-Commerce Dynamic Pricing Agent

基于多 Agent 深度协作与长链推理的电商竞品情报与动态定价系统。

## 核心痛点
- 人工监控竞品价格滞后，错过促销窗口期
- 定价决策缺乏数据支撑，凭经验拍脑袋
- 海量评价无法提炼有效洞察，口碑短板感知迟钝

## 系统架构（多 Agent 长链推理）

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│  采集 Agent   │───▶│  洞察 Agent   │───▶│  策略 Agent   │───▶│  执行 Agent   │
│  Collector   │    │   Insight    │    │   Strategy   │    │   Executor   │
└──────────────┘    └──────────────┘    └──────────────┘    └──────────────┘
     7×24h爬虫          BERT+LDA          五步长链推理         报告/推送/看板
   淘宝/京东/天猫      情感+主题建模        多目标优化           日报/预警
```

| Agent | 核心职责 | 关键技术 | 输出物 |
|-------|---------|---------|--------|
| **采集 Agent** | 多平台异构数据抓取与清洗 | Selenium, Playwright, Redis, 代理池 | 标准化 SKU 快照 |
| **洞察 Agent** | 评价语义挖掘与竞品画像生成 | BERT, LDA, jieba, FAISS | 竞品 SWOT 向量 |
| **策略 Agent** | 五步长链推理生成定价决策 | PuLP, 规则引擎, 状态机 | 定价指令包 |
| **执行 Agent** | 报告渲染、推送与反馈闭环 | FastAPI, PyQt5, ECharts, SMTP | 日报/预警/看板 |

## 长链推理流程（五步递进）
1. **市场卡位分析**：K-Means 价格带聚类，计算价格弹性
2. **成本结构核算**：对接 ERP，核算保本价与目标利润带
3. **库存周转评估**：基于 WMS 数据评估清库/缺货压力
4. **大促窗口匹配**：匹配平台大促日历与竞品促销节奏
5. **多目标优化**：PuLP 线性规划输出帕累托最优定价

## 快速开始

### 环境要求
- Python 3.10+
- Redis 6.0+
- Chrome / Edge 浏览器（用于 Playwright）

### 安装依赖

```bash
git clone https://github.com/daishuailin/ecommerce-dynamic-pricing-agent.git
cd ecommerce-dynamic-pricing-agent
pip install -r requirements.txt
playwright install
```

### 配置
复制配置文件并修改：
```bash
cp config/config.yaml.example config/config.yaml
# 编辑 config/config.yaml 填入你的 Redis、SMTP、代理池等信息
```

### 启动服务

**方式一：本地开发模式**
```bash
# 启动 Redis
redis-server

# 启动主流水线
python -m src.main

# 启动 FastAPI 后台（可选）
uvicorn src.web.api:app --reload --port 8000
```

**方式二：Docker 一键部署**
```bash
docker-compose up -d
```

## 核心指标

| 指标 | 数值 |
|------|------|
| 采集延迟 P95 | < 5 分钟 |
| 洞察延迟（单 SKU） | < 30 秒 |
| 策略延迟（单 SKU） | < 3 秒 |
| 端到端延迟 | < 8 分钟 |
| 促销窗口捕捉率提升 | +60% |
| 定价建议采纳率 | ~78% |

## 项目结构

```
.
├── README.md
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
├── config/
│   └── config.yaml              # 主配置文件
├── src/
│   ├── main.py                  # 流水线编排入口
│   ├── agents/
│   │   ├── collector_agent.py   # 采集 Agent（爬虫/反爬/清洗）
│   │   ├── insight_agent.py     # 洞察 Agent（BERT/LDA/SWOT）
│   │   ├── strategy_agent.py  # 策略 Agent（五步长链推理/优化）
│   │   └── executor_agent.py    # 执行 Agent（报告/推送/看板）
│   ├── models/
│   │   └── pricing_optimizer.py # 多目标定价优化器
│   ├── utils/
│   │   ├── redis_client.py      # Redis Stream 消息总线
│   │   └── logger.py            # 结构化日志
│   └── web/
│       └── api.py               # FastAPI 运营后台接口
├── data/                        # 本地数据存储
├── tests/
│   └── test_agents.py           # 单元测试
└── docs/
    └── arch.png                 # 架构图
```

## API 接口

启动后访问 `http://localhost:8000/docs`

| 接口 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/pipeline/trigger` | POST | 手动触发定价流水线 |
| `/pipeline/status/{task_id}` | GET | 查询任务状态 |
| `/sku/list` | GET | 获取监控 SKU 列表 |
| `/reports/daily` | GET | 获取最新日报 |

## 协作机制

- **消息总线**：Redis Stream，每个 Agent 订阅专属 Consumer Group
- **状态机**：`IDLE → CRAWLING → INSIGHTING → STRATEGIZING → EXECUTING → DONE`
- **错误回退**：采集失败 3 次降级静态数据；策略无解时回退规则引擎
- **熔断机制**：单平台 429 错误 10 次触发 30 分钟熔断

## 演示截图

![pipeline](docs/arch.png)

## License

MIT License
