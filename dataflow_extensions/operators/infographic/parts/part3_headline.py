from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart3HeadlineGenerator(InfographicPartBaseGenerator):
    """Infographic Part 3: Headline Art System Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Headline_Art_System" section.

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
  "Headline_Art_System": {
    "Headline_Text_Content": "<Actual headline text>",
    "Art_Style": "<Headline art style>",
    "Headline_Font": "<Font style>",
    "Headline_Decoration": "<Headline decorative elements>",
    "Headline_Font_Size": "<Size level>"
  }
}
```

**⚠️ Important: Use Style Guidelines**
Use the style guidelines from style_selector as your foundation. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from the style guidelines to create unique descriptions
- **风格融合** (Style Fusion): Blend the style guidelines with the specific content
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output to maintain visual consistency with Part 1 & 2

**Field Reference Values (For Inspiration Only):**

| Field | Reference Values |
|-------|-----------------|
| **Headline_Text_Content** | Based on content_description, create a catchy headline (max 15 characters), e.g., "告别遗漏：极简旅行行李打包核对表", "时间管理：番茄工作法详解" |
| **Art_Style** | Match with style guidelines and previous_output's Medium_and_Material: `多彩积木拼接字体 / 方块字标题 / 衬线体与手写体结合 / 圆润可爱的衬线字体 / 复古衬线手写体 / 现代衬线体与手写体混排` |
| **Headline_Font** | Match with style guidelines and previous_output's Atmosphere_Setting: `加粗艺术字，带有水波纹装饰 / 手写体 / 粗体马克笔字 / 圆润的无衬线字体 / 思源黑体 Bold / Helvetica Bold` |
| **Headline_Decoration** | Based on content_description and previous_output's Background_Composition, e.g., `标题下方有一条金色的渐变笔刷线条，旁边画着一个闪闪发光的'靶心'图标` / `标题下方有一条波浪线装饰，右侧画着一个正在思考的灯泡图标` |
| **Headline_Font_Size** | `醒目且优雅 (Large / Level 1)` / `超大醒目 (Level 1)` / `醒目且具有亲和力 (Large / Level 1)` / `Medium / Level 3` / `Small / Level 4` |

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part3_headline"
    PART_NAME = "headline"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的标题艺术系统部分（Headline_Art_System）。"
        else:
            return "Generates the Headline_Art_System section of infographic prompt."
