from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart5NodesGenerator(InfographicPartBaseGenerator):
    """Infographic Part 5: Core Content Elements Nodes Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Core_Content_Elements_Nodes" section.

**Input:**
- Theme: {topic}
- Content_Description: {content_description}
- Previous_Part_Output: {previous_output}

**Style Guidelines (from style_selector):**
- Visual_Aesthetics: {Visual_Aesthetics}
- Medium_and_Material: {Medium_and_Material}
- Atmosphere_Setting: {Atmosphere_Setting}
- Image_Quality: {Image_Quality}

**Output JSON (array of 4-8 nodes):**
```json
{
  "Core_Content_Elements_Nodes": [
    {
      "Node_ID": "<Unique ID>",
      "Visual_Anchor_Description": "<AI image generation instruction: describe visual elements like icons, graphics, scenes>",
      "Text_Label_Content": {
        "Headline": "<Node deadline text that displayed in image>",
        "Description": "<Detailed description text displayed in image>",
        "Text_Color_Annotation": {
          "Emphasis_Word": "<Words to emphasize>",
          "Color_Value": "<Color description>"
        }
      },
      "Typography_Fine_tuning": {
        "Font_Size": "<Level 1-4>",
        "Position_Leader_Line": "<Position and guide line description>"
      }
    }
  ]
}
```

**⚠️ Important: Use Style Guidelines**
Use the style guidelines from style_selector as your foundation. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from the style guidelines to create unique descriptions
- **风格融合** (Style Fusion): Blend the style guidelines with the specific content
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1-4) to ensure nodes match Visual_Style's Medium_and_Material, Content_Label_System's General_Color and Label_Background_Frame

**Field Reference Values (For Inspiration Only):**

| Field | Reference Values |
|-------|-----------------|
| **Node_ID** | `CATEGORY_DOCS: 证件与资金` / `CATEGORY_CLOTHING: 衣物与穿搭` / `CATEGORY_CARE: 洗漱与护肤` / `CATEGORY_TECH: 电子与杂物` / `STEP_1` / `STEP_2` / `NODE_1` / `MAIN_VISUAL` / `ZONE_VISION` |
| **Visual_Anchor_Description** | Based on content_description and previous_output's Layout_Architecture and Medium_and_Material, e.g., "左上角的首个模块，带有护照或银行卡的微型线框图标" / "中央圆形 AI 芯片图标，3D 渲染带金属质感，位于中心顶部" |
| **Text_Label_Content.Headline** | Short node title directly displayed in image (max 10 characters, NO generation instructions), e.g., "核心证件与资金", "衣物与配饰" |
| **Text_Label_Content.Description** | Description text directly displayed in image (NO generation instructions), e.g., "□ 身份证/护照及复印件\n□ 信用卡与少量现金" |
| **Text_Color_Annotation.Emphasis_Word** | Based on content_description, e.g., "核心证件", "衣物与配饰", "降噪耳机" |
| **Text_Color_Annotation.Color_Value** | Match with previous_output's General_Color: e.g., "沉稳黑", "深灰色", "活力橙", "番茄红 (Tomato Red)", "深海蓝 (Navy Blue)" |
| **Typography_Fine_tuning.Font_Size** | `Level 1` - Largest / `Level 2` - Second largest / `Level 3` - Medium / `Level 4` - Smallest |
| **Typography_Fine_tuning.Position_Leader_Line** | Based on previous_output's Layout_Architecture, e.g., "占据左上角最重要的视觉首位" / "位于右上角，列表项相对较多" / "Positioned bottom-right with curved leader line connecting to icon" |

Create 4-8 nodes based on content_description and previous_output. Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part5_nodes"
    PART_NAME = "nodes"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的核心内容节点部分（Core_Content_Elements_Nodes），包含 4-8 个节点。"
        else:
            return "Generates the Core_Content_Elements_Nodes section (4-8 nodes) of infographic prompt."
