from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow import get_logger

from dataflow.utils.storage import DataFlowStorage
from dataflow.core import OperatorABC
from dataflow.core import LLMServingABC

import json
import random
import re

import pandas as pd

# 完整的 Generated Prompt 模版（基于 flowus_json 真实数据）
INFROGRAPHIC_PROMPT_TEMPLATE = """
你是一位专业的信息图（Infographic）视觉设计专家，精通视觉传达、排版设计和 AI 图像生成提示工程。请根据以下输入信息，生成一个详细、结构化的中文信息图设计提示。

## 输入信息

**主题 (Core Theme):** {topic}

**画布比例 (Canvas Ratio):** {aspect_ratio}

**语言规范 (Language):** {language}

**内容描述 (Content Description):**
{content_description}

**设计风格偏好（可选）:**
{style_preference}

---

## 输出 JSON 结构及完整参考值

请生成一个完整的 JSON 对象，使用以下精确的中文键名。每个字段下方列出了所有可能的参考值，请根据主题选择合适的值：

### 1. 信息图全局配置

```json
{
  "核心主题": "<20 字以内的主题概括>",
  "画布比例": "<从下方参考值中选择>",
  "语言规范": "<从下方参考值中选择>",
  "视觉美学": "<3-5 个风格关键词，用' / '分隔>",
  "布局架构": "<从下方参考值中选择>",
  "视觉逻辑": "<描述视线引导方式>",
  "视错觉机制": "<如适用，描述视觉技巧>"
}
```

**【画布比例】参考值：**
- `3:4`（标准竖版）
- `16:9`（横版宽屏）
- `9:16`（手机全屏）
- `1:1`（正方形）
- `3:2`（经典照片比例）

**【语言规范】参考值：**
- `简体中文`
- `英语`
- `英语 (关键词) / 留白供用户书写`
- `双语（中英对照）`

**【布局架构】参考值：**
- `非对称平衡布局 (Asymmetrical Balance) / 留白主导构图`
- `拱门阶梯布局 (Arched Staircase Layout)`
- `3D 垂直漏斗布局 (3D Vertical Funnel Layout)`
- `左右对决分屏布局 (Split Screen Versus Layout)`
- `上下分层结构 (Layered Structure) + 左右对比 (Contrast)`
- `坐标轴核心布局 (Coordinate System Layout)`
- `悬浮视错觉布局 (Floating Optical Illusion Layout)`
- `水平线性发散布局 (Horizontal Divergent Layout)`
- `等轴测爆炸图布局 (Isometric Exploded View)`
- `纵向三列瀑布流布局 (Three-Column Vertical Waterfall Layout)`
- `中心对称布局`
- `放射状布局 (Radial Layout)`

---

### 2. 视觉风格系统 (Visual_Style)

```json
{
  "媒介材质": "<材质和渲染风格描述>",
  "背景/构图": "<背景和构图方式>",
  "装饰元素": "<4-6 个装饰元素>",
  "氛围设定": "<4-6 个氛围形容词>",
  "打印优化属性": "<如适用，打印相关优化>"
}
```

**【媒介材质】参考值：**
- `高磅数哑光纸 / 丝网印刷 (Screen Printing) / 纯色矢量色块`
- `磨砂玻璃质感 (Frosted Glass) / 艺术纸纹理 / 柔和喷枪 (Airbrush)`
- `精细蕾丝、丝滑缎带、圆润珍珠、柔软针织、复古碎花布、透光薄纱`
- `3D Blender Render / 磨砂玻璃 / 金属质感`
- `深绿色黑板纹理 / 粉笔线条 / 粉笔灰`
- `亚麻纹理 / 烤焦毛毡 / 粗麻布 / 珠饰`
- `霓虹灯 / 数字渲染 / 发光效果`
- `印刷纸张 / 清晰线条 / 标准图表`
- `胶片颗粒感 / 柔焦纹理 / 雨夜玻璃折射`
- `线条画 / 技术绘图 / 建筑渲染`

**【氛围设定】参考值：**
- `机智幽默 / 视觉谜题 / 现代冷峻 / 极简而深刻`
- `灵性 / 梦幻 / 充满希望 / 能量流动 / 适合愿景板 (Vision Board)`
- `甜美 / 俏皮 / 复古浪漫 / 极致女性化 / 梦幻且私密`
- `专业 / 理性 / 高效 / 结果导向 / 靠谱`
- `严谨科学 / 逻辑缜密 / 深度分析 / 侦探式推理`
- `呼吸感 / 仪式感 / 极致纯净 / 工业浪漫`
- `纯净 / 高效 / 科技感 / 具有流动性的美`
- `孤独 / 治愈 / 深邃 / 静谧 / 电影感`
- `学术 / 清晰 / 易懂 / 专业`
- `充满活力 / 前卫 / 数字乌托邦`

---

### 3. 标题艺术系统 (Headline_Art_System)

```json
{
  "标题文字内容": "<实际标题文字>",
  "艺术样式": "<标题艺术风格>",
  "标题字体": "<字体风格，建议含中英文字体名>",
  "标题装饰": "<标题装饰元素>",
  "标题字号": "<Huge/Level 1 或 Large/Level 2 或 Medium/Level 3 或 Small/Level 4>"
}
```

**【标题字号】参考值：**
- `巨大 (Huge / Level 1) - 作为画面的主视觉一部分`
- `中大 (Medium-Large / Level 2)`
- `最大醒目 (Extreme Large / Level 1)`
- `显著 (Large / Level 1)`
- `稳重有力 (Large / Level 1)`
- `精致小巧 (Exquisite Small / Level 3)`

---

### 4. 内容标签系统 (Content_Label_System)

```json
{
  "通用字体": "<正文字体>",
  "基础字号": "<字号级别>",
  "通用颜色": "<颜色方案>",
  "标签背景框": "<标签背景样式>",
  "局部强调逻辑": "<如何强调关键内容>"
}
```

**【基础字号】参考值：**
- `小 (Small / Level 4)`
- `小巧精致 (Small / Level 3) - 不抢夺画面主体`
- `清晰 (Medium / Level 3)`
- `精细 (Small / Level 4)`
- `适中 (Medium / Level 3)`

---

### 5. 核心内容要素 (Nodes)

创建一个包含 4-8 个节点的数组，每个节点结构如下：

```json
{
  "节点 ID": "<唯一标识符，如 MAIN_VISUAL, ZONE_VISION, STEP_1>",
  "视觉锚点描述": "<详细的视觉描述，包含位置、形状、特征>",
  "文字标签内容": {
    "标题": "<节点标题>",
    "描述": "<50-100 字的详细描述>",
    "文字颜色标注": {
      "强调词": "<需要强调的词语>",
      "颜色值": "<颜色描述>"
    }
  },
  "排版微调": {
    "字体大小": "<Level 1-4>",
    "位置/引线": "<位置和引导线描述>"
  }
}
```

**【节点 ID 前缀】参考值：**
- `MAIN_VISUAL` - 主视觉元素
- `ZONE_VISION` - 愿景区域
- `STEP_1/2/3...` - 步骤节点
- `NODE_1/2/3...` - 通用节点
- `01/02/03...` - 简单编号

**【字体大小】参考值：**
- `Level 1` - 最大
- `Level 2` - 次大
- `Level 3` - 中等
- `Level 4` - 最小

---

### 6. 交互与功能扩展 (Interaction_Features)（可选）

```json
{
  "用户行为": "<用户如何与信息图互动>",
  "视觉反馈": "<互动时的视觉反馈>",
  "工具兼容性": "<推荐的配套工具>"
}
```

---

### 7. 硬性指令约束 (Hard_Constraints)

```json
{
  "必须达成": [
    "<至少 5 项必须实现的要求>"
  ],
  "回避": [
    "<至少 5 项必须避免的元素>"
  ]
}
```

**【必须达成】参考值：**
1. `所有文字必须为'简体中文'`
2. `色彩必须保持极致的简约，通常限制在 2-3 种颜色以内`
3. `主体图形必须能够被解读为两种不同的图像`
4. `留白必须占据画面的至少 40%`
5. `必须使用高对比度的黑白配色`
6. `整体布局必须呈现向上攀升的视觉动线`
7. `每个功能区块必须有清晰的视觉分隔`
8. `文字必须清晰可读，避免过度艺术化导致难以辨认`
9. `所有装饰元素必须具有复古或手作质感`
10. `必须体现'从...到...'的演变逻辑`

**【回避】参考值：**
1. `复杂的渐变色`
2. `写实照片素材`
3. `拥挤的排版`
4. `枯燥的流程图`
5. `硬朗的工程制图`
6. `高饱和度原色`
7. `繁体字`
8. `硬朗的工业感`
9. `男性化元素`
10. `现代极简主义`
11. `荧光色或霓虹色`
12. `cluttered, realistic photo, 3d render, complex textures`
13. `solid colors, flat vector, corporate chart, excel spreadsheet`
14. `masculine, industrial, dark, sharp, minimalist, aggressive`

---

### 8. 渲染参数与负向

```json
{
  "画质": "<图像质量关键词，逗号分隔>",
  "负向提示词": "<负面提示词，逗号分隔>"
}
```

**【画质】参考值：**
- `Vector Illustration, Minimalist Design, High Contrast, Optical Illusion, 8K Resolution`
- `Dreamy gradient background, aura aesthetics, manifestation journal, soft lighting, pastel colors, 8K`
- `8K, 柔焦梦幻感 (Soft focus dreamlike), 胶片颗粒，自然散射光，精致纹理细节，珠光效果`
- `8K, Photorealistic, Hyper-detailed textures, Anodized aluminum finish, Spotlight lighting`
- `8K, 3D 渲染，光线追踪 (Ray Tracing), 玻璃折射效果，液体动力学模拟`
- `Engineering sketch style, Graph paper background, Clean handwriting, Infographic elements, 8K`
- `Isometric 3D, Tech Campus, Low Poly, Blue Gradient, Clean Lighting, Minimalist, 8K`
- `Watercolor Illustration, Organic Shapes, Natural Tones, Soft Gradients, Hand-painted Texture, 8K`
- `Cyberpunk Neon, Digital Glow, Futuristic, High Contrast, Electric Colors, 8K`

**【负向提示词】参考值：**
- `cluttered, realistic photo, 3d render, complex textures, gradient overload`
- `solid colors, flat vector, corporate chart, excel spreadsheet, harsh shadows, neon colors`
- `masculine, industrial, dark, sharp, minimalist, aggressive, high contrast, neon`
- `2D, flat, opaque solid funnel, messy layout outside funnel, indistinct layers`
- `blurred, inconsistent character, low resolution, messy, plastic look`
- `childish, messy, graffiti, dark horror, neon, complex textures`

---

## 风格参考库

| 主题类型 | 视觉美学 | 媒介材质 | 氛围设定 | 画质关键词 |
|----------|----------|----------|----------|------------|
| 设计/艺术 | 极简主义 / 格式塔心理学 / 正负形反转 | 高磅数哑光纸 / 丝网印刷 / 纯色矢量色块 | 机智幽默 / 视觉谜题 / 现代冷峻 | Vector Illustration, Minimalist Design, High Contrast |
| 个人成长 | 弥散光感 / 梦幻噪点 / 极简几何 | 磨砂玻璃质感 / 艺术纸纹理 / 柔和喷枪 | 灵性 / 梦幻 / 充满希望 / 能量流动 | Dreamy gradient, aura aesthetics, soft lighting |
| 少女风 | 少女风 / 娇媚美学 / 复古甜美主义 | 精细蕾丝、丝滑缎带、圆润珍珠、柔软针织 | 甜美 / 俏皮 / 复古浪漫 / 极致女性化 | Soft focus dreamlike, fabric texture，珠光效果 |
| 科技/数据 | 3D 等距 / 数据可视化 / 科技感 | 3D Blender Render / 磨砂玻璃 / 金属质感 | 专业 / 未来感 / 分析 / 精英美学 | Isometric, Tech-Blue, Data Visualization, 8K |
| 经济/商业 | 黑板手绘 / 教育风格 / 怀旧教室 | 深绿色黑板纹理 / 粉笔线条 / 粉笔灰 | 分析 / 教育 / 专业且手工制作 | Chalkboard Art, Hand-drawn, Educational, 8K |
| 生活/美食 | 织物拼贴 / 烘焙美学 / 混合媒体纹理 | 亚麻纹理 / 烤焦毛毡 / 粗麻布 / 珠饰 | 乡村厨房温暖 / 手工面包店氛围 | Mixed Media Textile Art, Macro Fabric Texture |
| 音乐/活动 | 赛博朋克 / 霓虹发光 / 未来感 | 霓虹灯 / 数字渲染 / 发光效果 | 充满活力 / 前卫 / 数字乌托邦 | Cyberpunk Neon, Digital Glow, Futuristic |
| 教育/知识 | 教科书风格 / 清晰图解 / 教育插图 | 印刷纸张 / 清晰线条 / 标准图表 | 学术 / 清晰 / 易懂 / 专业 | Engineering sketch, Graph paper, Clean handwriting |
| 心理/情感 | 情感主义 / 氛围感文字设计 | 胶片颗粒感 / 柔焦纹理 / 雨夜玻璃折射 | 孤独 / 治愈 / 深邃 / 静谧 / 电影感 | Soft focus dreamlike, Film grain, Mood lighting |
| 建筑/空间 | 线框图 / 结构逻辑 / 建筑解剖 | 线条画 / 技术绘图 / 建筑渲染 | 精确 / 结构性 / 分析性 / 专业 | Wireframe, Architectural Anatomy, Structural Logic |

---

## 输出格式要求

1. **纯 JSON 格式** - 不要包含 ```json 代码块标记
2. **使用中文键名** - 所有字段名必须使用中文
3. **双引号** - 所有字符串使用双引号
4. **完整结构** - 包含上述所有 8 个主要模块
5. **节点数量** - `核心内容要素 (Nodes)` 必须包含 4-8 个节点
6. **约束数量** - `必须达成` 和 `回避` 各至少 5 项

---

## 开始生成

现在请根据上述输入信息和参考值，生成完整的中文信息图设计提示 JSON 对象：
"""


@OPERATOR_REGISTRY.register()
class InfographicPromptGenerator(OperatorABC):
    """
    信息图 Prompt 生成算子

    根据输入的主题、画布比例、语言、内容描述等信息，使用完整的参考值模版，
    生成结构化的中文信息图设计提示（generated_prompt），用于指导 AI 图像生成模型。
    """

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "简体中文",
        style_preference: str = "",
    ):
        """
        初始化算子

        Args:
            llm_serving: LLM 服务对象，需实现 LLMServingABC 接口
            aspect_ratio: 画布比例，默认 "3:4"（可选：3:4, 16:9, 9:16, 1:1, 3:2）
            language: 语言规范，默认 "简体中文"（可选：简体中文、英语、双语）
            style_preference: 风格偏好（可选），如 "科技/数据风格"、"少女风" 等
        """
        self.logger = get_logger()
        self.llm_serving = llm_serving
        self.aspect_ratios = [
            {"ratio": "1:1", "weight": 0.2},
            {"ratio": "9:16", "weight": 0.2},
            {"ratio": "16:9", "weight": 0.2},
            {"ratio": "3:4", "weight": 0.06},
            {"ratio": "4:3", "weight": 0.06},
            {"ratio": "3:2", "weight": 0.06},
            {"ratio": "2:3", "weight": 0.06},
            {"ratio": "5:4", "weight": 0.06},
            {"ratio": "4:5", "weight": 0.06},
            {"ratio": "21:9", "weight": 0.04},
        ]
        self.language = language
        self.style_preference = style_preference

    @staticmethod
    def get_desc(lang: str = "zh"):
        """提供算子描述"""
        if lang == "zh":
            return (
                "根据主题和内容描述生成结构化的信息图设计提示（generated_prompt）。"
                "使用包含完整参考值的模版，确保输出符合 flowus_json 的标准格式。\n"
                "输入参数：\n"
                "- llm_serving：LLM 服务对象\n"
                "- aspect_ratio：画布比例，默认 '3:4'\n"
                "- language：语言规范，默认 '简体中文'\n"
                "- style_preference：风格偏好（可选）\n"
                "- input_topic_key：输入主题字段名，默认为 'topic'\n"
                "- input_content_key：输入内容描述字段名，默认为 'content_description'\n"
                "- output_key：输出生成 prompt 字段名，默认为 'generated_prompt'\n"
                "输出参数：\n"
                "- 包含 generated_prompt JSON 对象的 DataFrame\n"
                "- 返回输出字段名，用于后续算子引用"
            )
        elif lang == "en":
            return (
                "Generate structured infographic design prompts (generated_prompt) from topic and content description.\n"
                "Uses a template with complete reference values to ensure output matches flowus_json standard format."
            )
        else:
            return "Generate infographic prompts from topic and content."

    def _clean_json_output(self, text: str) -> str:
        """
        清理 LLM 输出，移除 Markdown 代码块标记

        Args:
            text: LLM 返回的原始文本

        Returns:
            清理后的纯 JSON 字符串
        """
        if not text or not isinstance(text, str):
            return ""
        # 移除 ```json 开头的标记
        cleaned = re.sub(r"^```\s*json\s*\n?", "", text, flags=re.IGNORECASE)
        # 移除结尾的 ``` 标记
        cleaned = re.sub(r"\n?```$", "", cleaned, flags=re.IGNORECASE)
        # 移除首尾空白
        cleaned = cleaned.strip()
        return cleaned

    def _validate_json_structure(self, data: dict) -> tuple[bool, str]:
        """
        验证生成的 JSON 是否符合预期的结构

        Args:
            data: 解析后的 JSON 数据

        Returns:
            (是否有效，错误信息)
        """
        if not isinstance(data, dict):
            return False, "输出不是字典类型"

        # 检查必需的核心模块
        required_keys = [
            "信息图全局配置",
            "视觉风格系统 (Visual_Style)",
            "标题艺术系统 (Headline_Art_System)",
            "内容标签系统 (Content_Label_System)",
            "核心内容要素 (Nodes)",
            "硬性指令约束 (Hard_Constraints)",
            "渲染参数与负向",
        ]

        missing_keys = [key for key in required_keys if key not in data]
        if missing_keys:
            return False, f"缺少必需字段：{', '.join(missing_keys)}"

        # 检查 信息图全局配置
        config = data.get("信息图全局配置", {})
        if not isinstance(config, dict):
            return False, "信息图全局配置必须是字典类型"
        if "核心主题" not in config or not config.get("核心主题"):
            return False, "信息图全局配置缺少核心主题"
        if "画布比例" not in config or not config.get("画布比例"):
            return False, "信息图全局配置缺少画布比例"

        # 检查 核心内容要素 (Nodes)
        nodes = data.get("核心内容要素 (Nodes)", [])
        if not isinstance(nodes, list):
            return False, "核心内容要素必须是数组类型"
        if len(nodes) < 4:
            return False, f"核心内容要素节点数量不足 (至少 4 个，实际{len(nodes)}个)"
        if len(nodes) > 8:
            self.logger.warning(
                f"核心内容要素节点数量过多 ({len(nodes)}个)，建议 4-8 个"
            )

        # 检查每个节点的结构
        for i, node in enumerate(nodes):
            if not isinstance(node, dict):
                return False, f"节点 {i} 必须是字典类型"
            if "节点 ID" not in node:
                return False, f"节点 {i} 缺少节点 ID"
            if "视觉锚点描述" not in node:
                return False, f"节点 {i} 缺少视觉锚点描述"
            if "文字标签内容" not in node:
                return False, f"节点 {i} 缺少文字标签内容"

        # 检查 硬性指令约束
        constraints = data.get("硬性指令约束 (Hard_Constraints)", {})
        if not isinstance(constraints, dict):
            return False, "硬性指令约束必须是字典类型"
        must_achieve = constraints.get("必须达成", [])
        avoid = constraints.get("回避", [])
        if not isinstance(must_achieve, list) or len(must_achieve) < 5:
            return (
                False,
                f"必须达成至少需要 5 项 (实际{len(must_achieve) if isinstance(must_achieve, list) else 0}项)",
            )
        if not isinstance(avoid, list) or len(avoid) < 5:
            return (
                False,
                f"回避至少需要 5 项 (实际{len(avoid) if isinstance(avoid, list) else 0}项)",
            )

        # 检查 渲染参数与负向
        render_params = data.get("渲染参数与负向", {})
        if not isinstance(render_params, dict):
            return False, "渲染参数与负向必须是字典类型"
        if "画质" not in render_params or not render_params.get("画质"):
            return False, "渲染参数与负向缺少画质"
        if "负向提示词" not in render_params or not render_params.get("负向提示词"):
            return False, "渲染参数与负向缺少负向提示词"

        return True, "验证通过"

    def get_aspect_ratio(self) -> str:
        return random.choices(
            k=1,
            population=[x["ratio"] for x in self.aspect_ratios],
            weights=[x["weight"] for x in self.aspect_ratios],
        )[0]

    def get_topic(self, x: pd.Series) -> str:
        ks = [k for k in self.input_topic_key.split(".")]
        y = x[ks[0]]
        for k in ks[1:]:
            if not k:
                y = y[k]
        return y

    def run(
        self,
        storage: DataFlowStorage,
        input_topic_key: str = "topic",
        input_content_key: str = "content_description",
        output_key: str = "generated_prompt",
    ):
        """
        核心执行方法

        Args:
            storage: DataFlowStorage 实例，用于读写数据
            input_topic_key: 输入主题字段名，默认为 "topic"
            input_content_key: 输入内容描述字段名，默认为 "content_description"
            output_key: 输出字段名，默认为 "generated_prompt"

        Returns:
            list[str]: 输出 key 列表
        """
        self.input_topic_key = input_topic_key
        self.input_content_key = input_content_key
        self.output_key = output_key
        class_name = self.__class__.__name__
        self.logger.info(f"Running {class_name}...")

        # 读取数据
        dataframe: pd.DataFrame = storage.read("dataframe")
        self.logger.info(f"Loaded dataframe with {len(dataframe)} rows")

        # 准备 LLM 输入
        llm_inputs = []
        input_indices = []  # 记录每个输入对应的原始索引
        for index, row in dataframe.iterrows():
            topic = self.get_topic(row)
            # 从 input_content_key 获取内容描述
            content_description = row.get(self.input_content_key, "")
            # 使用完整模版格式化输入
            llm_input = INFROGRAPHIC_PROMPT_TEMPLATE.format(
                topic=str(topic),
                aspect_ratio=self.get_aspect_ratio(),
                language=self.language,
                content_description=(
                    str(content_description) if content_description else ""
                ),
                style_preference=self.style_preference,
            )
            llm_inputs.append(llm_input)
            input_indices.append(index)

        if not llm_inputs:
            self.logger.warning(
                f"No valid topics found in input dataframe (input_topic_key='{self.input_topic_key}')"
            )
            return output_key

        # 调用 LLM 生成
        try:
            self.logger.info(f"Generating prompts for {len(llm_inputs)} topics...")
            generated_outputs = self.llm_serving.generate_from_input(
                user_inputs=llm_inputs,
                system_prompt="You are a professional infographic design expert. Output pure JSON only.",
                json_schema=None,
            )
            self.logger.info("Prompt generation completed.")
        except Exception as e:
            self.logger.error(f"Error during prompt generation: {e}")
            return output_key

        # 清理、解析并验证 JSON
        valid_outputs = {}  # 存储有效的输出 {原始索引：解析后的 JSON}
        filtered_count = 0

        for i, output in enumerate(generated_outputs):
            original_idx = input_indices[i]
            try:
                # 清理 Markdown 标记
                cleaned = self._clean_json_output(output)
                if not cleaned:
                    self.logger.warning(
                        f"Row {original_idx}: Cleaned output is empty, filtering out"
                    )
                    filtered_count += 1
                    continue

                # 解析 JSON
                parsed = json.loads(cleaned)

                # 验证 JSON 结构
                is_valid, message = self._validate_json_structure(parsed)
                if not is_valid:
                    self.logger.warning(
                        f"Row {original_idx}: JSON validation failed - {message}"
                    )
                    self.logger.debug(f"Raw output: {output[:200]}...")
                    filtered_count += 1
                    continue

                valid_outputs[original_idx] = parsed
                self.logger.debug(f"Row {original_idx}: JSON validation passed")

            except json.JSONDecodeError as e:
                self.logger.warning(f"Row {original_idx}: JSON parsing failed - {e}")
                self.logger.debug(f"Raw output: {output[:200]}...")
                filtered_count += 1
            except Exception as e:
                self.logger.warning(f"Row {original_idx}: Processing failed - {e}")
                self.logger.debug(f"Raw output: {output[:200]}...")
                filtered_count += 1

        # 记录过滤统计
        total_inputs = len(llm_inputs)
        valid_count = len(valid_outputs)
        self.logger.info(
            f"JSON parsing and validation complete: {valid_count}/{total_inputs} valid, {filtered_count} filtered out"
        )

        # 将结果添加回 dataframe（只保留有效条目）
        if valid_count == 0:
            self.logger.error("No valid outputs generated, clearing dataframe")
            dataframe = dataframe.head(0)  # 清空 dataframe
        else:
            # 过滤 dataframe，只保留有效条目
            valid_indices = sorted(valid_outputs.keys())
            dataframe = dataframe.iloc[valid_indices].copy()
            dataframe[self.output_key] = [valid_outputs[idx] for idx in valid_indices]

        # 保存并返回
        output_file = storage.write(dataframe)
        self.logger.info(f"Saved {len(dataframe)} rows to {output_file}")
        return output_key
