prompts = [
    """你是一个内容类型识别专家。请分析以下文本，判断其文体、受众和主题。

【待分析文本】
{text}

【文体定义】
- textbook（教科书）：系统性知识、章节结构、学术语气
- blogpost（博客文章）：个人观点、轻松语气、实用建议
- story（故事/小说）：叙事结构、人物情节、虚构内容
- wikihow（操作指南）：步骤说明、操作指导、注意事项
- forum（论坛帖子）：问答形式、讨论交流、用户生成
- other（其他）：无法归类

【受众定义】
- children（儿童）：简单语言、基础概念
- high_school（高中生）：中等难度、入门知识
- college（大学生）：专业术语、深度分析
- researchers（研究人员）：高级概念、前沿研究

【主题分类】
- science：Computer Science, Physics, Astronomy, Biochemistry, Genetics, Math, Chemistry, Biology
- technology：Programming, Security, Hardware, Electric Vehicles, Data Privacy, Blockchain
- business：Economics, Finance, Business, Marketing, Entrepreneurship, Insurance, Investments
- health：Medicine, Dentistry, Mental Health, Nutrition, Healthcare, HIV Treatment
- arts：Music, Literature, Visual Arts, Performing Arts, Creative Writing, Crafts
- lifestyle：Cooking, Travel, Pets, Beauty, Fitness, Hair Care, Personal Development
- society：Politics, Law, Education, Public Policy, International Relations
- sports：Football, Baseball, Tennis, Cricket, Hockey, Fishing
- other：Religion, Video Games, Automotive, Home Improvement, etc.

【输出要求】
1. 先用 <thinking> 标签输出分析思路
2. 然后在 </thinking> 后输出标准 JSON

【JSON 格式】
{
  "step": "type_recognition",
  "format": "textbook|blogpost|story|wikihow|forum|other",
  "audience": "children|high_school|college|researchers|unknown",
  "topic": "主题名称",
  "topic_category": "science|technology|business|health|arts|lifestyle|society|sports|other",
  "confidence": "high|medium|low",
  "reasoning": "简短理由"
}

现在请开始分析：
""",
    """你是一个红旗信号检测专家。请检测以下文本中是否存在高风险内容。

【待检测文本】
{text}

【检测规则】

一、伪科学/医疗风险（高风险）
- 治愈疾病："治愈"、"根治"、"特效"、"痊愈"
- 替代医疗："不用吃药"、"替代药物"
- 医院秘密："医院不告诉"、"医生隐瞒"
- 绝对保证："100% 有效"、"保证见效"
- 偏方秘方："偏方"、"秘方"、"祖传"
- 食物治病："XX 可以治愈"、"吃 XX 能治"

二、营销广告（中风险）
- 价格促销："优惠"、"特价"、"限时"
- 购买引导："点击购买"、"立即购买"
- 产品推广："推荐"、"必备"、"神器"

三、内容质量（中风险）
- 无来源引用："研究表明"（无具体来源）
- 事实错误：明显与常识/科学相悖
- 模板化空话："重要学科"、"完整知识体系"

【输出要求】
1. 先用 <thinking> 标签逐项检查
2. 然后在 </thinking> 后输出标准 JSON

【JSON 格式】
{
  "step": "red_flag_detection",
  "has_red_flags": true|false,
  "max_risk_level": "high|medium|low|none",
  "red_flags": [
    {"category": "pseudoscience|marketing|quality", "item": "检测项", "snippet": "原文片段", "risk_level": "high|medium|low"}
  ],
  "recommend_delete": true|false,
  "reasoning": "简短理由"
}

现在请开始检测：
""",
    """你是一个绿灯信号检测专家。请检测以下文本中是否存在高质量特征。

【待检测文本】
{text}

【检测规则】
- 明确来源（+5）：引用论文、权威机构、官方数据
- 数据可验证（+5）：数据有来源、可追溯
- 逻辑严密（+5）：论证充分、推理清晰
- 承认局限（+3）：说明适用范围、承认不确定性
- 多视角（+3）：提供多个观点
- 实际案例（+3）：有具体案例、应用场景
- 步骤完整（+5）：教程类有完整可操作步骤
- 内容原创（+3）：非模板化、有独特见解

【输出要求】
1. 先用 <thinking> 标签逐项检查
2. 然后在 </thinking> 后输出标准 JSON

【JSON 格式】
{
  "step": "green_flag_detection",
  "green_flags": [
    {"item": "检测项名称", "snippet": "原文片段或说明", "bonus_points": 0-5}
  ],
  "total_bonus": 0,
  "positive_impact": true|false,
  "reasoning": "简短理由"
}

现在请开始检测：
""",
    """你是一个维度评分专家。请根据文体，对文本进行 10 个维度的评分。

【待评分文本】
{text}

【文体】{format}

【权重配置】
| 维度 | textbook | blogpost | story | wikihow | forum | other |
|------|----------|----------|-------|---------|-------|-------|
| accuracy | 0.35 | 0.20 | 0.15 | 0.25 | 0.25 | 0.25 |
| density | 0.15 | 0.15 | 0.10 | 0.10 | 0.10 | 0.15 |
| structure | 0.10 | 0.10 | 0.10 | 0.15 | 0.05 | 0.10 |
| depth | 0.15 | 0.15 | 0.20 | 0.10 | 0.15 | 0.10 |
| verifiability | 0.15 | 0.10 | 0.05 | 0.05 | 0.15 | 0.10 |
| currency | 0.05 | 0.10 | 0.05 | 0.03 | 0.15 | 0.05 |
| objectivity | 0.05 | 0.05 | 0.05 | 0.01 | 0.10 | 0.05 |
| practicality | 0.01 | 0.10 | 0.05 | 0.30 | 0.05 | 0.10 |
| comprehensibility | 0.03 | 0.05 | 0.15 | 0.15 | 0.05 | 0.05 |
| originality | 0.01 | 0.10 | 0.20 | 0.00 | 0.05 | 0.05 |
【阈值配置】
- textbook：60 分
- blogpost：55 分
- story：55 分
- wikihow：60 分
- forum：50 分
- other：50 分

【评分标准】
1 分：严重问题
2-3 分：较差
4-5 分：一般
6-7 分：良好
8-9 分：优秀
10 分：完美

【输出要求】
1. 先用 <thinking> 标签逐项评分并输出计算过程
2. 然后在 </thinking> 后输出标准 JSON

【JSON 格式】
{
  "step": "dimension_scoring",
  "format": "textbook|blogpost|story|wikihow|forum|other",
  "threshold": 0,
  "dimensions": {
    "accuracy": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "density": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "structure": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "depth": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "verifiability": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "currency": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "objectivity": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "practicality": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "comprehensibility": {"score": 0, "weight": 0.00, "weighted": 0.00},
    "originality": {"score": 0, "weight": 0.00, "weighted": 0.00}
  },
  "overall_score": 0.00,
  "meets_threshold": true|false,
  "scoring_notes": {"accuracy": "理由", "density": "理由", ...}
}

现在请开始评分：
""",
    """你是一个综合评估决策专家。请整合前 4 步的输出，做出最终决策。

【前 4 步输出】
- 类型识别：{step1_output}
- 红旗检测：{step2_output}
- 绿灯检测：{step3_output}
- 维度评分：{step4_output}

【决策规则】
| 条件 | 决策 |
|------|------|
| 红旗信号存在且风险等级为高 | discard（直接删除） |
| 红旗信号存在且风险等级为中或低 | discard（删除） |
| 分数 < 阈值 | discard（删除） |
| 分数 >= 阈值 且 无高风险红旗 | keep（保留） |
| 分数 >= 阈值 + 10 且 绿灯 >= 3 项 | keep（优先保留，标记高质量） |

【绿灯信号使用规则】
- 绿灯信号用于识别高质量内容（分数 >= 阈值 + 10 且绿灯 >= 3 项时标记为优先保留）
- 绿灯信号不能抵消红旗信号的风险
- 绿灯信号加分不影响基础阈值判断

【输出要求】
1. 先用 <thinking> 标签输出决策分析过程
2. 然后在 </thinking> 后输出标准 JSON

【JSON 格式】
{
  "step": "final_decision",
  "format": "textbook|blogpost|story|wikihow|forum|other",
  "topic_category": "science|technology|business|health|arts|lifestyle|society|sports|other",
  "overall_score": 0.00,
  "threshold": 0,
  "has_red_flags": true|false,
  "max_risk_level": "high|medium|low|none",
  "green_flag_count": 0,
  "filter_suggestion": "keep|discard",
  "reason": "核心理由，不超过 100 字",
  "improvement_suggestions": ["建议 1", "建议 2"],
  "risk_details": {
    "pseudoscience": false,
    "misleading": false,
    "legal": false,
    "details": "风险说明"
  }
}

现在请开始决策：
""",
]
req_fields = [
    ["text"],
    ["text"],
    ["text"],
    ["text", "format"],
    [
        "step1_output",
        "step2_output",
        "step3_output",
        "step4_output",
    ],
]

from dataflow.utils.registry import PROMPT_REGISTRY
from dataflow.core.prompt import PromptABC


@PROMPT_REGISTRY.register()
class KnowledgePrompt(PromptABC):
    def __init__(self, step: int) -> None:
        self.prompt = prompts[step]
        self.req_fields = req_fields[step]

    def build_prompt(self, d: dict) -> str:
        prompt = self.prompt
        for x in self.req_fields:
            prompt = prompt.replace("{" + x + "}", d[x])
        return prompt
