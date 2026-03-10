from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart4LabelGenerator(InfographicPartBaseGenerator):
    """Infographic Part 4: Content Label System Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Content_Label_System" section.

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
  "Content_Label_System": {
    "General_Font": "<Body font>",
    "Base_Font_Size": "<Font size level>",
    "General_Color": "<Color scheme>",
    "Label_Background_Frame": "<Label background style>",
    "Local_Emphasis_Logic": "<How to emphasize key content>"
  }
}
```

**⚠️ Important: Use Style Guidelines**
Use the style guidelines from style_selector as your foundation. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from the style guidelines to create unique descriptions
- **风格融合** (Style Fusion): Blend the style guidelines with the specific content
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output to maintain consistency with Part 1-3

**Field Reference Values (For Inspiration Only):**

| Field | Reference Values |
|-------|-----------------|
| **General_Font** | Match with style guidelines and previous_output's Headline_Font: `工整可爱的圆体手写字 / 清晰易读的黑体 / 整洁可爱的幼圆手写体 / 思源黑体 Regular / Helvetica Regular` |
| **Base_Font_Size** | `中等偏大 (Level 3) 以适应手机阅读` / `适中易读 (Medium / Level 3)` / `适中 (Medium / Level 3)` / `Small / Level 4` |
| **General_Color** | Based on style guidelines and previous_output's Visual_Style: `番茄红，罗勒绿，暖棕色 / 深海蓝，铁锈红，金色 / 深棕色或炭灰色 / 深灰色正文，关键强调词使用对应颜色高亮` |
| **Label_Background_Frame** | Match with style guidelines and previous_output's Medium_and_Material: `手绘对话气泡 / 撕边便签纸效果 / 虚线框 / 手绘羊皮纸卷轴 / 便利贴风格色块` |
| **Local_Emphasis_Logic** | Based on content_description and previous_output's Layout_Architecture, e.g., "最核心的模块必须排在第一位，且其标题或外框可使用稍微加深的警示色以防遗漏" / "关键数字用荧光色高亮" |

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part4_label"
    PART_NAME = "label"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的内容标签系统部分（Content_Label_System）。"
        else:
            return "Generates the Content_Label_System section of infographic prompt."
