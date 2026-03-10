from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart6InteractionGenerator(InfographicPartBaseGenerator):
    """Infographic Part 6: Interaction Features Generator (Optional)"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Interaction_Features" section (optional).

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
  "Interaction_Features": {
    "User_Behavior": "<How users interact>",
    "Visual_Feedback": "<Visual feedback during interaction>",
    "Tool_Compatibility": "<Recommended companion tools>"
  }
}
```

**⚠️ Important: Use Style Guidelines**
Use the style guidelines from style_selector as your foundation. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from the style guidelines to create unique descriptions
- **风格融合** (Style Fusion): Blend the style guidelines with the specific content
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1-5) to ensure interaction features match the Visual_Style's Medium_and_Material and Layout_Architecture

**Field Reference Values (For Inspiration Only):**

| Field | Reference Values |
|-------|-----------------|
| **User_Behavior** | Based on content_description and previous_output's Layout_Architecture, e.g., "Scan QR code to view interactive version", "Click sections to expand details", "Swipe through steps on mobile", "扫描二维码查看互动版本", "点击模块展开详细内容" |
| **Visual_Feedback** | Based on content_description and previous_output's Medium_and_Material, e.g., "Hover reveals additional data", "Click animates node expansion", "Scroll triggers fade-in effects", "悬停显示额外数据", "点击触发动画展开" |
| **Tool_Compatibility** | Based on style guidelines and previous_output's Visual_Style: `Flowus interactive blocks` / `Notion embed compatible` / `Web-based HTML5 version` / `Printable PDF version` / "Flowus 互动区块" / "Notion 嵌入兼容" / "Web 版 HTML5" / "可打印 PDF 版本" |

If not applicable, output: {"Interaction_Features": null}
Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part6_interaction"
    PART_NAME = "interaction"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的交互特性部分（Interaction_Features），可选。"
        else:
            return "Generates the Interaction_Features section (optional) of infographic prompt."
