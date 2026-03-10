from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart7ConstraintsGenerator(InfographicPartBaseGenerator):
    """Infographic Part 7: Hard Constraints Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Hard_Constraints" section.

**Input:**
- Theme: {topic}
- Content_Description: {content_description}
- Previous_Part_Output: {previous_output}

**Style Guidelines (from style_selector):**
- Visual_Aesthetics: {Visual_Aesthetics}
- Medium_and_Material: {Medium_and_Material}
- Atmosphere_Setting: {Atmosphere_Setting}
- Image_Quality: {Image_Quality}

**Output JSON:**
```json
{
  "Hard_Constraints": {
    "Must_Achieve": [
      "<requirement 1>",
      "<requirement 2>",
      "<requirement 3>",
      "<requirement 4>",
      "<requirement 5>"
    ],
    "Avoid": [
      "<avoid item 1>",
      "<avoid item 2>",
      "<avoid item 3>",
      "<avoid item 4>",
      "<avoid item 5>"
    ]
  }
}
```

**⚠️ Important: Use Style Guidelines**
Use the style guidelines from style_selector as your foundation. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from the style guidelines to create unique descriptions
- **风格融合** (Style Fusion): Blend the style guidelines with the specific content
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1-6) to ensure constraints align with Visual_Style's Medium_and_Material, Atmosphere_Setting, and Layout_Architecture

**Field Reference Values (For Inspiration Only):**

| Field | Reference Values |
|-------|-----------------|
| **Must_Achieve** | Based on content_description and previous_output's Visual_Style and Layout_Architecture, e.g., 1. `所有文字必须为简体中文` / 2. `必须采用模块化的网格排版，严格划分为四个或以上清晰的逻辑类目` / 3. `光影效果要自然，要有纸张的微小起伏和纹理` / 4. `文字必须清晰易读，标题与正文有明显的层级区分` / 5. `插图风格需保持一致，采用线条柔和的简笔画或手绘风` / 6. `整体配色必须呈现'彩虹色'或'多色系'，每个主分支一种独立颜色` / 7. `All text must be in the specified language` / 8. `Colors must be kept extremely simple, usually limited to 2-3 colors` / 9. `White space must occupy at least 40% of the composition` |
| **Avoid** | Based on content_description and previous_output's Visual_Style, e.g., 1. `复杂渐变` / 2. `写实照片材质` / 3. `拥挤排版` / 4. `枯燥流程图` / 5. `硬工程图纸` / 6. `高饱和度原色` / 7. `硬工业感` / 8. `杂乱无章` / 9. `纯色、扁平矢量、企业图表、Excel 电子表格` / 10. `男性化、工业化、黑暗、尖锐、极简、攻击性` / 11. `Complex gradients` / 12. `Realistic photo materials` / 13. `Crowded typesetting` / 14. `Dry flowcharts` / 15. `Hard engineering drawings` / 16. `High-saturation primary colors` |

Each array must have at least 5 items. Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part7_constraints"
    PART_NAME = "constraints"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的硬约束部分（Hard_Constraints），包含 Must_Achieve 和 Avoid。"
        else:
            return "Generates the Hard_Constraints section (Must_Achieve and Avoid) of infographic prompt."
