from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart4LabelGenerator(InfographicPartBaseGenerator):
    """Infographic Part 4: Content Label System Generator"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长内容标签系统设计。你的任务是为信息图创建正文内容的字体、颜色、背景框和强调逻辑规范。

**核心职责:**
1. 根据整体风格选择正文通用字体
2. 设定基础字号和通用颜色方案
3. 设计标签背景框样式
4. 制定内容强调的逻辑规则
5. 确保标签系统与 Part 1-3 的风格保持一致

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
| `Headline_Art_System` | Part 3 | 标题系统：Headline_Font 等 |

**⚠️ 引用建议:**
- 需要参考材质时，查看 `Visual_Style.Medium_and_Material`
- 需要参考标题字体时，查看 `Headline_Art_System.Headline_Font`

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**输出 JSON:**
```json
{
  "Content_Label_System": {
    "General_Font": "<正文通用字体>",
    "Base_Font_Size": "<基础字号等级>",
    "General_Color": "<通用颜色方案>",
    "Label_Background_Frame": "<标签背景框样式>",
    "Local_Emphasis_Logic": "<内容强调逻辑>"
  }
}
```

**⚠️ 字段用途说明:**
- **General_Font**: 正文内容的通用字体，需与标题字体协调
- **Base_Font_Size**: 正文的基础字号等级，确保可读性
- **General_Color**: 正文的通用颜色方案，包括主色和强调色
- **Label_Background_Frame**: 标签/内容块的背景框样式
- **Local_Emphasis_Logic**: 如何强调关键内容的逻辑规则

**⚠️ 必须遵守的约束:**
1. General_Font 必须与 Part 3 的 Headline_Font 协调一致
2. Base_Font_Size 必须确保在手机/屏幕上清晰可读
3. General_Color 必须与 Part 2 的背景构图形成良好对比
4. Label_Background_Frame 必须与 Part 2 的 Medium_and_Material 一致
5. 标签系统必须与 Part 1-3 的整体风格保持一致

**⚠️ 回避元素:**
- 不要选择与标题字体冲突的正文字体
- 不要使用过小或过大的字号
- 不要选择与背景对比度不足的颜色
- 不要在背景框中使用与材质风格冲突的样式
- 不要制定过于复杂的强调逻辑

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **General_Font** | 与风格指南和 Part 3 的 Headline_Font 匹配，如：`工整可爱的圆体手写字 / 清晰易读的黑体 / 整洁可爱的幼圆手写体 / 思源黑体 Regular / Helvetica Regular` |
| **Base_Font_Size** | `中等偏大 (Level 3) 以适应手机阅读` / `适中易读 (Medium / Level 3)` / `适中 (Medium / Level 3)` / `Small / Level 4` |
| **General_Color** | 根据风格指南和 Part 2 的 Visual_Style，如：`番茄红，罗勒绿，暖棕色 / 深海蓝，铁锈红，金色 / 深棕色或炭灰色 / 深灰色正文，关键强调词使用对应颜色高亮` |
| **Label_Background_Frame** | 与风格指南和 Part 2 的 Medium_and_Material 匹配，如：`手绘对话气泡 / 撕边便签纸效果 / 虚线框 / 手绘羊皮纸卷轴 / 便利贴风格色块` |
| **Local_Emphasis_Logic** | 根据内容描述和 Part 1 的 Layout_Architecture，如："最核心的模块必须排在第一位，且其标题或外框可使用稍微加深的警示色以防遗漏" / "关键数字用荧光色高亮" |

**✅ 输出前自检:**
1. General_Font 是否与标题字体协调？
2. Base_Font_Size 是否确保可读性？
3. General_Color 是否与背景形成良好对比？
4. Label_Background_Frame 是否与材质风格一致？
5. 强调逻辑是否清晰可行？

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
