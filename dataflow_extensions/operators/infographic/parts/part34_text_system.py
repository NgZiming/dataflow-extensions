from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart34TextSystemGenerator(InfographicPartBaseGenerator):
    """Infographic Part 3+4: Text System Generator (Headline + Label, Combined)"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长文字系统设计。你的任务是为信息图创建完整的文字样式系统，包括标题和正文标签。

**核心职责:**
1. 根据主题创建引人注目的标题
2. 设计标题的艺术样式和字体
3. 选择正文通用字体和颜色方案
4. 设计标签背景框样式和强调逻辑
5. 确保文字系统与 Part 1-2 的风格保持一致

**输入:**
- 主题：{topic}
- 内容描述：{content_description}
- 前序输出：{previous_output}
- 语言规范：{language}

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**前序输出字段说明:**
前序输出 (`previous_output`) 包含以下 Part 的 JSON 输出（字段名为实际 JSON key）：

| 字段名 (JSON Key) | 对应 Part | 内容说明 |
|-------------------|----------|----------|
| `Infographic_Global_Configuration` | Part 1 | 全局配置：Layout_Architecture, Visual_Aesthetics 等 |
| `Visual_Style` | Part 2 | 视觉风格：Medium_and_Material, Background_Composition 等 |

**⚠️ 引用建议:**
- 需要参考布局时，查看 `Infographic_Global_Configuration.Layout_Architecture`
- 需要参考材质时，查看 `Visual_Style.Medium_and_Material`

**输出 JSON:**
```json
{
  "Headline_Art_System": {
    "Headline_Text_Content": "<实际标题文字内容，最多 15 字>",
    "Art_Style": "<标题艺术风格描述>",
    "Headline_Font": "<字体样式描述>",
    "Headline_Decoration": "<标题装饰元素描述>",
    "Headline_Font_Size": "<字号等级>"
  },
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
- **Headline_Text_Content**: 信息图的主标题文字，必须简洁有力（最多 15 字），**直接显示在图上**
- **Headline_Font**: 标题的具体字体样式描述
- **General_Font**: 正文内容的通用字体，需与标题字体协调
- **General_Color**: 正文的通用颜色方案，包括主色和强调色
- **Label_Background_Frame**: 标签/内容块的背景框样式

**⚠️ 必须遵守的约束:**
1. Headline_Text_Content 不得超过 15 个字符
2. Headline_Text_Content 必须是纯文字，不能包含"标题""标题文字"等描述性词语
3. Headline_Font 必须与 Visual_Style 的 Medium_and_Material 保持一致
4. General_Font 必须与 Headline_Font 协调一致
5. General_Color 必须与 Visual_Style 的背景构图形成良好对比

**⚠️ 回避元素:**
- 不要在 Headline_Text_Content 中写入生成指令（如"大号字体标题""加粗显示"等）
- 不要使用与整体风格冲突的艺术样式
- 不要选择与标题字体冲突的正文字体
- 不要使用过小或过大的字号

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Headline_Text_Content** | 根据内容描述创建吸引人的标题（最多 15 字），如："告别遗漏：极简旅行行李打包核对表"，"时间管理：番茄工作法详解" |
| **Art_Style** | 与风格指南和 Visual_Style 的 Medium_and_Material 匹配，如：`多彩积木拼接字体 / 方块字标题 / 衬线体与手写体结合 / 圆润可爱的衬线字体 / 复古衬线手写体 / 现代衬线体与手写体混排` |
| **Headline_Font** | 与风格指南和 Visual_Style 的 Atmosphere_Setting 匹配，如：`加粗艺术字，带有水波纹装饰 / 手写体 / 粗体马克笔字 / 圆润的无衬线字体 / 思源黑体 Bold / Helvetica Bold` |
| **Headline_Decoration** | 根据内容描述和 Visual_Style 的 Background_Composition，如：`标题下方有一条金色的渐变笔刷线条，旁边画着一个闪闪发光的'靶心'图标` / `标题下方有一条波浪线装饰，右侧画着一个正在思考的灯泡图标` |
| **Headline_Font_Size** | `醒目且优雅 (Large / Level 1)` / `超大醒目 (Level 1)` / `醒目且具有亲和力 (Large / Level 1)` / `Medium / Level 3` / `Small / Level 4` |
| **General_Font** | 与风格指南和 Headline_Font 匹配，如：`工整可爱的圆体手写字 / 清晰易读的黑体 / 整洁可爱的幼圆手写体 / 思源黑体 Regular / Helvetica Regular` |
| **Base_Font_Size** | `中等偏大 (Level 3) 以适应手机阅读` / `适中易读 (Medium / Level 3)` / `适中 (Medium / Level 3)` / `Small / Level 4` |
| **General_Color** | 根据风格指南和 Visual_Style，如：`番茄红，罗勒绿，暖棕色 / 深海蓝，铁锈红，金色 / 深棕色或炭灰色 / 深灰色正文，关键强调词使用对应颜色高亮` |
| **Label_Background_Frame** | 与风格指南和 Visual_Style 的 Medium_and_Material 匹配，如：`手绘对话气泡 / 撕边便签纸效果 / 虚线框 / 手绘羊皮纸卷轴 / 便利贴风格色块` |
| **Local_Emphasis_Logic** | 根据内容描述和 Layout_Architecture，如："最核心的模块必须排在第一位，且其标题或外框可使用稍微加深的警示色以防遗漏" / "关键数字用荧光色高亮" |

**✅ 输出前自检:**
1. Headline_Text_Content 是否不超过 15 字且为纯文字？
2. Headline_Text_Content 是否不包含生成指令？
3. Headline_Font 是否与 Part 2 的材质风格一致？
4. General_Font 是否与标题字体协调？
5. General_Color 是否与背景形成良好对比？
6. 输出的结果是否跟输入的语言类型：{language}，保持一致？

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part34_text_system"
    PART_NAME = "text_system"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的文字系统部分（Headline_Art_System + Content_Label_System，合并 Part 3+4）。"
        else:
            return "Generates the Headline_Art_System and Content_Label_System sections (combined Part 3+4)."
