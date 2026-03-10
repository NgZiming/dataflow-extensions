from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart2VisualGenerator(InfographicPartBaseGenerator):
    """Infographic Part 2: Visual Style Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Visual_Style" section.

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
  "Visual_Style": {
    "Medium_and_Material": "<Choose from style guidelines or expand creatively>",
    "Background_Composition": "<Background and composition method>",
    "Decorative_Elements": "<4-6 decorative elements, comma-separated>",
    "Atmosphere_Setting": "<4-6 atmosphere adjectives, separated by ' / '>"
  }
}
```

**⚠️ Important: Use Style Guidelines**
Use the style guidelines from style_selector as your foundation. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from the style guidelines to create unique descriptions
- **风格融合** (Style Fusion): Blend the style guidelines with the specific content
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output to maintain consistency with Part 1's configuration

**Field Reference Values (For Inspiration Only):**

| Field | Reference Values |
|-------|-----------------|
| **Medium_and_Material** | Choose from style guidelines above and expand creatively. Examples: `类纸膜屏幕质感 / 电子手账风格` / `米色道林纸 / 柔和的纸张纹理` / `磨砂质感 / 点阵网格笔记本纸张` / `Frosted Glass Texture / Art Paper Texture` / `3D Blender Render / Metallic Texture` |
| **Background_Composition** | Based on content_description and previous_output (Part 1's Visual_Aesthetics and Layout_Architecture), e.g., `干净的米色或淡暖灰色背景，留白充足，营造呼吸感` / `温暖的纸张背景，边缘有和纸胶带装饰` / `Deep blue gradient background with floating elements` |
| **Decorative_Elements** | Based on content_description and previous_output, e.g., `打钩的复选框、日历图标、彩色圆形贴纸、手绘箭头、回形针` / `手绘灯泡、乐高积木凸起纹理、彩色马克笔涂鸦、思考的气泡框` / `Floating data nodes, Semi-transparent progress bars, Glowing icons` |
| **Atmosphere_Setting** | Choose from style guidelines above and expand creatively. Examples: `井井有条 / 积极向上 / 极简主义 / 学习动力满满` / `温暖治愈 / 励志 / 深度思考 / 极简主义` / `启发性 / 温暖 / 极简高级 / 逻辑清晰` |

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part2_visual"
    PART_NAME = "visual"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的视觉风格部分（Visual_Style）。"
        else:
            return "Generates the Visual_Style section of infographic prompt."
