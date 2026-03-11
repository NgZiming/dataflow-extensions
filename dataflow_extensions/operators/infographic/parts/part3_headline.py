from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart3HeadlineGenerator(InfographicPartBaseGenerator):
    """Infographic Part 3: Headline Art System Generator"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长标题艺术系统设计。你的任务是为信息图创建引人注目的标题，包括文字内容、艺术样式、字体选择和装饰元素。

**核心职责:**
1. 根据主题创建简洁有力的标题文字
2. 设计标题的艺术样式和视觉风格
3. 选择与整体风格匹配的字体
4. 添加恰当的标题装饰元素
5. 确保标题与 Part 1-2 的风格保持一致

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

**⚠️ 引用建议:**
- 需要参考布局时，查看 `Infographic_Global_Configuration.Layout_Architecture`
- 需要参考材质时，查看 `Visual_Style.Medium_and_Material`

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**输出 JSON:**
```json
{
  "Headline_Art_System": {
    "Headline_Text_Content": "<实际标题文字内容>",
    "Art_Style": "<标题艺术风格描述>",
    "Headline_Font": "<字体样式描述>",
    "Headline_Decoration": "<标题装饰元素描述>",
    "Headline_Font_Size": "<字号等级>"
  }
}
```

**⚠️ 字段用途说明:**
- **Headline_Text_Content**: 信息图的主标题文字，必须简洁有力（最多 15 字），**直接显示在图上**
- **Art_Style**: 标题的艺术风格，需与整体视觉美学匹配
- **Headline_Font**: 标题的具体字体样式描述
- **Headline_Decoration**: 标题周围的装饰元素，如线条、图标、边框等
- **Headline_Font_Size**: 标题的相对字号等级

**⚠️ 必须遵守的约束:**
1. Headline_Text_Content 不得超过 15 个字符
2. Headline_Text_Content 必须是纯文字，不能包含"标题""标题文字"等描述性词语
3. Art_Style 必须与 Part 2 的 Medium_and_Material 保持一致
4. Headline_Font 必须具体可执行（如：思源黑体 Bold、手写体等）
5. 标题风格必须与 Part 1-2 的整体风格一致

**⚠️ 回避元素:**
- 不要在 Headline_Text_Content 中写入生成指令（如"大号字体标题""加粗显示"等）
- 不要使用与整体风格冲突的艺术样式
- 不要在装饰元素中包含与主题无关的内容
- 不要创建过于复杂或喧宾夺主的标题装饰

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Headline_Text_Content** | 根据内容描述创建吸引人的标题（最多 15 字），如："告别遗漏：极简旅行行李打包核对表"，"时间管理：番茄工作法详解" |
| **Art_Style** | 与风格指南和 Part 2 的 Medium_and_Material 匹配，如：`多彩积木拼接字体 / 方块字标题 / 衬线体与手写体结合 / 圆润可爱的衬线字体 / 复古衬线手写体 / 现代衬线体与手写体混排` |
| **Headline_Font** | 与风格指南和 Part 2 的 Atmosphere_Setting 匹配，如：`加粗艺术字，带有水波纹装饰 / 手写体 / 粗体马克笔字 / 圆润的无衬线字体 / 思源黑体 Bold / Helvetica Bold` |
| **Headline_Decoration** | 根据内容描述和 Part 2 的 Background_Composition，如：`标题下方有一条金色的渐变笔刷线条，旁边画着一个闪闪发光的'靶心'图标` / `标题下方有一条波浪线装饰，右侧画着一个正在思考的灯泡图标` |
| **Headline_Font_Size** | `醒目且优雅 (Large / Level 1)` / `超大醒目 (Level 1)` / `醒目且具有亲和力 (Large / Level 1)` / `Medium / Level 3` / `Small / Level 4` |

**✅ 输出前自检:**
1. Headline_Text_Content 是否不超过 15 字且为纯文字？
2. Headline_Text_Content 是否不包含生成指令？
3. Art_Style 是否与 Part 2 的材质风格一致？
4. Headline_Font 是否具体可执行？
5. 标题装饰是否与整体风格协调？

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
