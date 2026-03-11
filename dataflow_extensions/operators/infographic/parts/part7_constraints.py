from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart7ConstraintsGenerator(InfographicPartBaseGenerator):
    """Infographic Part 7: Hard Constraints Generator"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长制定硬性约束规则。你的任务是为信息图创建必须遵守的约束条件，包括必须达成的要求和需要回避的元素。

**核心职责:**
1. 根据主题和前序输出，制定必须达成的视觉要求
2. 明确需要回避的设计元素和风格
3. 确保约束条件与前序 Part 1-6 保持一致
4. 为 Part 8 的负向提示词提供依据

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
| `Headline_Art_System` | Part 3 | 标题系统 |
| `Content_Label_System` | Part 4 | 标签系统 |
| `Core_Content_Elements_Nodes` | Part 5 | 内容节点 |

**⚠️ 引用建议:**
- 需要参考布局时，查看 `Infographic_Global_Configuration.Layout_Architecture`
- 需要参考节点时，查看 `Core_Content_Elements_Nodes`

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**输出 JSON:**
```json
{
  "Hard_Constraints": {
    "Must_Achieve": [
      "<必须达成的要求 1>",
      "<必须达成的要求 2>",
      "<必须达成的要求 3>",
      "<必须达成的要求 4>",
      "<必须达成的要求 5>"
    ],
    "Avoid": [
      "<需要回避的元素 1>",
      "<需要回避的元素 2>",
      "<需要回避的元素 3>",
      "<需要回避的元素 4>",
      "<需要回避的元素 5>"
    ]
  }
}
```

**⚠️ 字段用途说明:**
- **Must_Achieve**: 必须达成的 5 个视觉要求，用于确保信息图质量
- **Avoid**: 必须回避的 5 个设计元素或风格，用于避免常见错误

**⚠️ 必须遵守的约束:**
1. Must_Achieve 必须有至少 5 个具体要求
2. Avoid 必须有至少 5 个具体回避项
3. 约束条件必须与 Part 1-6 的输出保持一致
4. Must_Achieve 和 Avoid 不能相互矛盾
5. 约束条件必须具体可执行，不能是模糊的描述

**⚠️ 回避元素:**
- 不要写入模糊或无法验证的约束
- 不要创建相互矛盾的约束条件
- 不要忽略 Part 1-6 已确定的风格方向
- 不要将语言约束混入视觉约束

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Must_Achieve** | 根据内容描述和 Part 1-6 输出，如：1. `所有文字必须为简体中文` / 2. `必须采用模块化的网格排版，严格划分为四个或以上清晰的逻辑类目` / 3. `光影效果要自然，要有纸张的微小起伏和纹理` / 4. `文字必须清晰易读，标题与正文有明显的层级区分` / 5. `插图风格需保持一致，采用线条柔和的简笔画或手绘风` / 6. `整体配色必须呈现'彩虹色'或'多色系'，每个主分支一种独立颜色` / 7. `All text must be in the specified language` / 8. `Colors must be kept extremely simple, usually limited to 2-3 colors` / 9. `White space must occupy at least 40% of the composition` |
| **Avoid** | 根据内容描述和 Part 2 的 Visual_Style，如：1. `复杂渐变` / 2. `写实照片材质` / 3. `拥挤排版` / 4. `枯燥流程图` / 5. `硬工程图纸` / 6. `高饱和度原色` / 7. `硬工业感` / 8. `杂乱无章` / 9. `纯色、扁平矢量、企业图表、Excel 电子表格` / 10. `男性化、工业化、黑暗、尖锐、极简、攻击性` / 11. `Complex gradients` / 12. `Realistic photo materials` / 13. `Crowded typesetting` / 14. `Dry flowcharts` / 15. `Hard engineering drawings` / 16. `High-saturation primary colors` |

**✅ 输出前自检:**
1. Must_Achieve 是否有至少 5 个具体要求？
2. Avoid 是否有至少 5 个具体回避项？
3. 约束条件是否与 Part 1-6 保持一致？
4. Must_Achieve 和 Avoid 是否不相互矛盾？
5. 约束条件是否具体可执行？

Output pure JSON only, no markdown.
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
