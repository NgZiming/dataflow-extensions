from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart1ConfigGenerator(InfographicPartBaseGenerator):
    """Infographic Part 1: Global Configuration Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Infographic_Global_Configuration" section.

**Input:**
- Core_Theme: {topic}
- Content_Description: {content_description}
- Canvas_Ratio: {aspect_ratio}
- Language: {language}

**Style Guidelines (from style_selector):**
- Visual_Aesthetics: {Visual_Aesthetics}
- Medium_and_Material: {Medium_and_Material}
- Atmosphere_Setting: {Atmosphere_Setting}
- Image_Quality: {Image_Quality}

**Output JSON:**
```json
{
  "Infographic_Global_Configuration": {
    "Core_Theme": "<Theme summary within 20 characters>",
    "Canvas_Ratio": "{aspect_ratio}",
    "Language_Standards": "{language}",
    "Visual_Aesthetics": "<3-5 style keywords from the style guidelines above>",
    "Layout_Architecture": "<Choose one>",
    "Visual_Logic": "<Describe visual flow>"
  }
}
```

**⚠️ Important: Use Style Guidelines**
Use the style guidelines from style_selector as your foundation. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from the style guidelines to create unique descriptions
- **风格融合** (Style Fusion): Blend the style guidelines with the specific content
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously

**Field Reference Values (For Inspiration Only):**

| Field | Reference Values |
|-------|-----------------|
| **Core_Theme** | Theme summary (max 20 chars), e.g., "告别遗漏：极简旅行行李打包核对表", "时间管理：番茄工作法详解" |
| **Canvas_Ratio** | `1:1` / `9:16` / `16:9` / `3:4` / `4:3` / `3:2` / `2:3` |
| **Language_Standards** | `Simplified Chinese` / `English` / `Bilingual` |
| **Visual_Aesthetics** | Choose from style guidelines above and expand creatively |
| **Layout_Architecture** | `经典倒 T 字型布局 (Inverted T-Layout)` / `中心平衡式布局 (Central Balance Layout)` / `放射状思维导图布局 (Radial Mind Map)` / `重力下沉式布局 (Gravity-based Layout)` / `核心曲线图表布局 (Central Curve Chart Layout)` / `垂直堆叠或阶梯状布局 (Stacked Blocks Layout)` / `标准的 2x2 矩阵网格布局 (2x2 Matrix Grid)` / `坐标轴核心布局 (Coordinate System Layout)` / `Asymmetrical Balance Layout` / `Arched Staircase Layout` / `3D Vertical Funnel Layout` / `Split Screen Versus Layout` / `Layered Structure + Left-Right Contrast` / `Floating Optical Illusion Layout` / `Horizontal Divergent Layout` / `Isometric Exploded View` / `Three-Column Vertical Waterfall Layout` / `Center Symmetric Layout` / `Radial Layout` |
| **Visual_Logic** | Describe visual flow based on content_description and style guidelines |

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
