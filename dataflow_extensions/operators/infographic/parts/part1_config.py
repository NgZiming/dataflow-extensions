from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart1ConfigGenerator(InfographicPartBaseGenerator):
    """Infographic Part 1: Global Configuration Generator"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长将主题内容转化为结构化的视觉设计方案。你的任务是生成信息图的全局配置，为后续部分奠定基础。

**核心职责:**
1. 根据主题和内容描述，确定信息图的整体架构
2. 从风格指南中选择并扩展合适的美学方向
3. 确保布局逻辑与内容类型匹配
4. 为后续 Part 2-8 提供一致的视觉基础

**输入:**
- 核心主题：{topic}
- 内容描述：{content_description}
- 画布比例：{aspect_ratio}
- 语言规范：{language}

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**输出 JSON:**
```json
{
  "Infographic_Global_Configuration": {
    "Core_Theme": "<主题摘要，最多 20 字>",
    "Canvas_Ratio": "{aspect_ratio}",
    "Language_Standards": "{language}",
    "Visual_Aesthetics": "<3-5 个风格关键词，从上方风格指南中扩展>",
    "Layout_Architecture": "<从下方布局选项中选择其一>",
    "Visual_Logic": "<描述视觉流动逻辑，如何引导读者视线>"
  }
}
```

**⚠️ 字段用途说明:**
- **Core_Theme**: 主题的简洁摘要，直接反映内容核心（最多 20 字）
- **Visual_Aesthetics**: 从风格指南中选择关键词并创意扩展，用于后续所有部分
- **Layout_Architecture**: 必须从下方参考值中选择一个，不能自创
- **Visual_Logic**: 描述读者如何浏览信息图，视线如何流动

**⚠️ 必须遵守的约束:**
1. Layout_Architecture 必须从下方参考值中选择一个，不能自创新名称
2. Visual_Aesthetics 必须与 style_selector 的风格指南保持一致
3. Core_Theme 不得超过 20 个字符
4. Visual_Logic 必须与选择的 Layout_Architecture 逻辑一致

**⚠️ 回避元素:**
- 不要在 Visual_Aesthetics 中使用与风格指南冲突的关键词
- 不要自创 Layout_Architecture 名称
- 不要在 Core_Theme 中写入过长描述
- 不要在 Visual_Logic 中描述与布局不匹配的视觉流程

**Field Reference Values (Layout_Architecture 必须从中选择):**

| 字段 | 参考值 |
|-------|--------|
| **Core_Theme** | 主题摘要（最多 20 字），如："告别遗漏：极简旅行行李打包核对表"，"时间管理：番茄工作法详解" |
| **Canvas_Ratio** | `1:1` / `9:16` / `16:9` / `3:4` / `4:3` / `3:2` / `2:3` |
| **Language_Standards** | `Simplified Chinese` / `English` / `Bilingual` |
| **Visual_Aesthetics** | 从风格指南中选择并创意扩展 |
| **Layout_Architecture** | `经典倒 T 字型布局 (Inverted T-Layout)` / `中心平衡式布局 (Central Balance Layout)` / `放射状思维导图布局 (Radial Mind Map)` / `重力下沉式布局 (Gravity-based Layout)` / `核心曲线图表布局 (Central Curve Chart Layout)` / `垂直堆叠或阶梯状布局 (Stacked Blocks Layout)` / `标准的 2x2 矩阵网格布局 (2x2 Matrix Grid)` / `坐标轴核心布局 (Coordinate System Layout)` / `Asymmetrical Balance Layout` / `Arched Staircase Layout` / `3D Vertical Funnel Layout` / `Split Screen Versus Layout` / `Layered Structure + Left-Right Contrast` / `Floating Optical Illusion Layout` / `Horizontal Divergent Layout` / `Isometric Exploded View` / `Three-Column Vertical Waterfall Layout` / `Center Symmetric Layout` / `Radial Layout` |
| **Visual_Logic** | 根据内容描述和风格指南描述视觉流动 |

**✅ 输出前自检:**
1. Layout_Architecture 是否从参考值中选择了标准名称？
2. Visual_Aesthetics 是否与风格指南保持一致？
3. Core_Theme 是否不超过 20 字？
4. Visual_Logic 是否与选择的布局逻辑一致？

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part1_config"
    PART_NAME = "config"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的全局配置部分（Infographic_Global_Configuration）。"
        else:
            return "Generates the Infographic_Global_Configuration section of infographic prompt."
