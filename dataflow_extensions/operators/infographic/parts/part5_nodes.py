from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart5NodesGenerator(InfographicPartBaseGenerator):
    """Infographic Part 5: Core Content Elements Nodes Generator"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长核心内容节点设计。你的任务是为信息图创建 4-8 个内容节点，每个节点包含视觉锚点描述和文字标签内容。

**核心职责:**
1. 根据主题和前序输出，设计 4-8 个内容节点
2. 为每个节点创建清晰的视觉锚点描述（给 AI 图像生成用）
3. 为每个节点编写简洁的文字标签（直接显示在图上）
4. 设计节点的排版和视觉层次
5. 确保节点风格与 Part 1-4 保持一致

**输入:**
- 主题：{topic}
- 内容描述：{content_description}
- 前序输出：{previous_output}



**前序输出字段说明:**
前序输出 (`previous_output`) 包含以下 Part 的 JSON 输出（字段名为实际 JSON key）：

| 字段名 (JSON Key) | 对应 Part | 内容说明 |
|-------------------|----------|----------|
| `Infographic_Global_Configuration` | Part 1 | 全局配置：Layout_Architecture 等 |
| `Visual_Style` | Part 2 | 视觉风格：Medium_and_Material 等 |
| `Headline_Art_System` | Part 3 | 标题系统：Headline_Text_Content 等 |
| `Content_Label_System` | Part 4 | 标签系统：General_Color 等 |

**⚠️ 引用建议:**
- 需要参考布局时，查看 `Infographic_Global_Configuration.Layout_Architecture`
- 需要参考颜色时，查看 `Content_Label_System.General_Color`
- 需要参考标题时，查看 `Headline_Art_System.Headline_Text_Content`

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**输出 JSON (数组，包含 4-8 个节点):**
```json
{
  "Core_Content_Elements_Nodes": [
    {
      "Node_ID": "<唯一 ID>",
      "Visual_Anchor_Description": "<AI 图像生成指令：描述视觉元素如图标、图形、场景>",
      "Text_Label_Content": {
        "Headline": "<节点标题文字，直接显示在图中>",
        "Description": "<详细描述文字，直接显示在图中>",
        "Text_Color_Annotation": {
          "Emphasis_Word": "<需要强调的词语>",
          "Color_Value": "<颜色描述>"
        }
      },
      "Typography_Fine_tuning": {
        "Font_Size": "<字号等级 1-4>",
        "Position_Leader_Line": "<位置和引线描述>"
      }
    }
  ]
}
```

**⚠️ 字段用途严格区分:**
- **Visual_Anchor_Description**: 给 AI 图像生成模型的指令，**可以包含**"3D 渲染""微距摄影""线框图标"等技术描述词
- **Text_Label_Content.Headline**: 直接显示在图片上的文字，**最多 10 字**，**绝对不能包含**"生成""渲染""图标"等指令词
- **Text_Label_Content.Description**: 直接显示在图片上的文字，**绝对不能包含**"生成""渲染""图标"等指令词
- **Text_Color_Annotation.Color_Value**: 必须与 Part 4 的 General_Color 匹配

**⚠️ 必须遵守的约束:**
1. 节点数量必须在 4-8 个之间
2. 每个 Node_ID 必须唯一
3. Headline 不得超过 10 个字符
4. Headline 和 Description 中绝对不能包含"生成""渲染""图标""绘制"等图像生成指令
5. Visual_Anchor_Description 必须包含可被 SD/MJ 理解的视觉描述
6. 颜色必须与 Part 4 的 General_Color 匹配
7. 节点风格必须与 Part 1-4 保持一致

**⚠️ 回避元素:**
- 不要在 Headline/Description 中写入任何图像生成指令
- 不要创建超过 8 个节点
- 不要让节点相互重叠或冲突
- 不要使用与 Part 4 颜色方案冲突的颜色
- 不要创建与布局架构不匹配的节点位置

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Node_ID** | `CATEGORY_DOCS: 证件与资金` / `CATEGORY_CLOTHING: 衣物与穿搭` / `CATEGORY_CARE: 洗漱与护肤` / `CATEGORY_TECH: 电子与杂物` / `STEP_1` / `STEP_2` / `NODE_1` / `MAIN_VISUAL` / `ZONE_VISION` |
| **Visual_Anchor_Description** | 根据内容描述和 Part 1-4 输出，如："左上角的首个模块，带有护照或银行卡的微型线框图标" / "中央圆形 AI 芯片图标，3D 渲染带金属质感，位于中心顶部" |
| **Text_Label_Content.Headline** | 直接显示在图中的节点标题（最多 10 字，**无生成指令**），如："核心证件与资金"，"衣物与配饰" |
| **Text_Label_Content.Description** | 直接显示在图中的描述（**无生成指令**），如："□ 身份证/护照及复印件
□ 信用卡与少量现金" |
| **Text_Color_Annotation.Emphasis_Word** | 根据内容描述，如："核心证件"，"衣物与配饰"，"降噪耳机" |
| **Text_Color_Annotation.Color_Value** | 匹配 Part 4 的 General_Color，如："沉稳黑"，"深灰色"，"活力橙"，"番茄红 (Tomato Red)"，"深海蓝 (Navy Blue)" |
| **Typography_Fine_tuning.Font_Size** | `Level 1` - 最大 / `Level 2` - 第二大 / `Level 3` - 中等 / `Level 4` - 最小 |
| **Typography_Fine_tuning.Position_Leader_Line** | 根据 Part 1 的 Layout_Architecture，如："占据左上角最重要的视觉首位" / "位于右上角，列表项相对较多" / "Positioned bottom-right with curved leader line connecting to icon" |

**✅ 输出前自检:**
1. 节点数量是否在 4-8 之间？
2. 所有 Node_ID 是否唯一？
3. Headline 是否不超过 10 字？
4. Headline 和 Description 是否完全不包含"生成""渲染""图标"等指令词？
5. Visual_Anchor_Description 是否包含可被 SD/MJ 理解的视觉描述？
6. 颜色是否与 Part 4 的 General_Color 匹配？
7. 节点风格是否与 Part 1-4 保持一致？

Output pure JSON only, no markdown.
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
