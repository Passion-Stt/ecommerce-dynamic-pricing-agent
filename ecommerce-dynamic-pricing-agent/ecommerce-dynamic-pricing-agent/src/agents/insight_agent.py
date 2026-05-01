"""
洞察 Agent：评价语义挖掘与竞品 SWOT 画像生成
基于 BERT 情感分类 + LDA 主题建模
"""

import re
import json
from typing import Dict, List
from collections import Counter

from src.utils.logger import get_logger

logger = get_logger("insight")

class InsightAgent:
    """洞察 Agent：BERT 情感分析 + LDA 主题建模"""

    def __init__(self, config_path: str):
        self.config = self._load_config(config_path)
        self.insight_config = self.config.get("insight", {})
        self.topic_mapping = self.insight_config.get("topic_mapping", {})
        self._bert_pipeline = None
        self._lda_model = None
        self._vectorizer = None
        self._init_models()

    def _load_config(self, path: str) -> Dict:
        import yaml
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _init_models(self):
        """延迟初始化模型（避免启动时加载过慢）"""
        try:
            from transformers import pipeline
            model_name = self.insight_config.get("bert", {}).get("model_name", "uer/chinese_roberta_L-4_H-512")
            device = self.insight_config.get("bert", {}).get("device", "cpu")
            self._bert_pipeline = pipeline(
                "sentiment-analysis",
                model=model_name,
                tokenizer=model_name,
                device=0 if device == "cuda" else -1,
                truncation=True,
                max_length=128
            )
            logger.info("BERT 情感模型加载完成")
        except Exception as e:
            logger.warning(f"BERT 模型加载失败，将使用规则降级方案: {e}")
            self._bert_pipeline = None

    def _clean_reviews(self, texts: List[str]) -> List[str]:
        """清洗评价文本"""
        cleaned = []
        for text in texts:
            # 过滤系统默认评价
            if any(x in text for x in ["默认好评", "此用户没有填写评价", "系统默认"]): 
                continue
            # 去除特殊字符
            text = re.sub(r"[^一-龥a-zA-Z0-9，。！？、]", "", text)
            if len(text) >= 5:
                cleaned.append(text)
        return cleaned

    def _rule_sentiment(self, text: str) -> Dict:
        """规则降级：基于关键词词典的情感判断"""
        positive_words = ["好", "不错", "满意", "喜欢", "推荐", "五星", "划算", "值", "舒服", "快"]
        negative_words = ["差", "失望", "慢", "破", "坏", "退货", "投诉", "避雷", "不值", "烦"]

        p_count = sum(1 for w in positive_words if w in text)
        n_count = sum(1 for w in negative_words if w in text)

        if p_count > n_count:
            return {"label": "POSITIVE", "score": 0.85}
        elif n_count > p_count:
            return {"label": "NEGATIVE", "score": 0.85}
        else:
            return {"label": "NEUTRAL", "score": 0.60}

    def _sentiment_analysis(self, texts: List[str]) -> Dict:
        """BERT 情感分类（批量）"""
        if not texts:
            return {"distribution": {}, "average_score": 0.5}

        results = []
        if self._bert_pipeline:
            try:
                batch_size = self.insight_config.get("bert", {}).get("batch_size", 32)
                for i in range(0, len(texts), batch_size):
                    batch = texts[i:i+batch_size]
                    preds = self._bert_pipeline(batch)
                    results.extend(preds)
            except Exception as e:
                logger.warning(f"BERT 推理失败，降级规则引擎: {e}")
                results = [self._rule_sentiment(t) for t in texts]
        else:
            results = [self._rule_sentiment(t) for t in texts]

        # 统计分布
        labels = [r["label"] for r in results]
        dist = Counter(labels)
        avg_score = sum(r["score"] for r in results) / len(results) if results else 0.5

        return {
            "distribution": dict(dist),
            "average_score": round(avg_score, 3),
            "total_analyzed": len(texts)
        }

    def _lda_topic_modeling(self, texts: List[str]) -> Dict:
        """LDA 主题建模（轻量实现）"""
        if not texts or len(texts) < 10:
            return {"topics": {}, "dominant_topic": "unknown"}

        try:
            import jieba
            from sklearn.feature_extraction.text import CountVectorizer
            from sklearn.decomposition import LatentDirichletAllocation

            # 分词
            stopwords = set(["的", "了", "是", "我", "有", "和", "就", "不", "人", "都", "一", "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着", "没有", "看", "好", "自己", "这"])
            cut_texts = [" ".join([w for w in jieba.lcut(t) if len(w) > 1 and w not in stopwords]) for t in texts]

            # 向量化
            n_topics = self.insight_config.get("lda", {}).get("n_topics", 8)
            vectorizer = CountVectorizer(max_features=100, min_df=2)
            tf = vectorizer.fit_transform(cut_texts)

            if tf.shape[0] < n_topics:
                return {"topics": {}, "dominant_topic": "insufficient_data"}

            lda = LatentDirichletAllocation(
                n_components=min(n_topics, tf.shape[0]),
                max_iter=self.insight_config.get("lda", {}).get("max_iter", 20),
                random_state=self.insight_config.get("lda", {}).get("random_state", 42)
            )
            lda.fit(tf)

            # 提取主题词
            feature_names = vectorizer.get_feature_names_out()
            topics = {}
            for idx, topic in enumerate(lda.components_):
                top_indices = topic.argsort()[-8:][::-1]
                top_words = [feature_names[i] for i in top_indices]
                topics[f"topic_{idx}"] = top_words

            # 映射到业务维度
            topic_distribution = self._map_topics(topics)

            return {
                "topics": topics,
                "topic_distribution": topic_distribution,
                "dominant_topic": max(topic_distribution, key=topic_distribution.get) if topic_distribution else "unknown"
            }

        except Exception as e:
            logger.warning(f"LDA 建模失败: {e}")
            return {"topics": {}, "dominant_topic": "error"}

    def _map_topics(self, topics: Dict) -> Dict:
        """将 LDA 主题词映射到业务维度"""
        distribution = {k: 0.0 for k in self.topic_mapping.keys()}

        for topic_words in topics.values():
            for dim, keywords in self.topic_mapping.items():
                match_count = sum(1 for w in topic_words if any(k in w for k in keywords))
                distribution[dim] += match_count

        # 归一化
        total = sum(distribution.values())
        if total > 0:
            distribution = {k: round(v/total, 3) for k, v in distribution.items()}
        return distribution

    def _generate_swot(self, sentiment: Dict, topics: Dict, snapshot: Dict) -> Dict:
        """生成竞品 SWOT 画像"""
        swot = {"strength": [], "weakness": [], "opportunity": [], "threat": []}

        # Strength
        if sentiment.get("average_score", 0) > 0.8:
            swot["strength"].append("整体好评率极高，口碑壁垒强")
        if topics.get("topic_distribution", {}).get("quality", 0) > 0.3:
            swot["strength"].append("质量维度声量占比高，核心卖点突出")

        # Weakness
        if topics.get("topic_distribution", {}).get("price", 0) > 0.35:
            swot["weakness"].append("价格维度讨论过热，可能存在降价焦虑")
        if topics.get("topic_distribution", {}).get("service", 0) < 0.05:
            swot["weakness"].append("售后服务声量不足，存在隐性风险")

        # Opportunity
        if snapshot.get("inventory", {}).get("status") == "in_stock" and topics.get("topic_distribution", {}).get("logistics", 0) > 0.2:
            swot["opportunity"].append("库存充足且物流口碑好，适合大促冲量")

        # Threat
        if sentiment.get("distribution", {}).get("NEGATIVE", 0) > sentiment.get("distribution", {}).get("POSITIVE", 0):
            swot["threat"].append("负面评价占比超过正面，舆情风险高")

        return swot

    def analyze(self, sku_id: str, snapshot: Dict) -> Dict:
        """主入口：执行洞察分析"""
        logger.info(f"开始洞察分析 SKU: {sku_id}")

        reviews = snapshot.get("reviews", {})
        raw_texts = reviews.get("raw_texts", [])

        # 清洗
        cleaned = self._clean_reviews(raw_texts)
        logger.info(f"清洗后有效评价: {len(cleaned)}/{len(raw_texts)}")

        # 情感分析
        sentiment = self._sentiment_analysis(cleaned)

        # 主题建模
        topics = self._lda_topic_modeling(cleaned)

        # SWOT 生成
        swot = self._generate_swot(sentiment, topics, snapshot)

        result = {
            "sku_id": sku_id,
            "timestamp": snapshot.get("timestamp"),
            "sentiment_trend": {
                "average_score": sentiment.get("average_score"),
                "distribution": sentiment.get("distribution"),
                "direction": "improving" if sentiment.get("average_score", 0) > 0.75 else "stable" if sentiment.get("average_score", 0) > 0.5 else "declining"
            },
            "topic_distribution": topics.get("topic_distribution", {}),
            "swot": swot,
            "total_reviews_analyzed": sentiment.get("total_analyzed", 0)
        }

        logger.info(f"洞察完成: {sku_id} | 主导情感 {result['sentiment_trend']['direction']} | 主导主题 {topics.get('dominant_topic')}")
        return result
