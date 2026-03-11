from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart2VisualGenerator(InfographicPartBaseGenerator):
    """Infographic Part 2: Visual Style Generator"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长定义视觉风格系统。你的任务是为信息图创建详细的视觉风格描述，包括媒介材质、背景构图、装饰元素和氛围设定。

**核心职责:**
1. 根据主题和全局配置，定义具体的视觉风格
2. 选择并扩展媒介材质和纹理描述
3. 设计背景构图和装饰元素
4. 营造与内容匹配的氛围情绪
5. 确保风格与 Part 1 的布局架构一致

**输入:**
- 主题：{topic}
- 内容描述：{content_description}
- 前序输出：{previous_output}




**前序输出字段说明:**
前序输出 (`previous_output`) 包含以下 Part 的 JSON 输出（字段名为实际 JSON key）：

| 字段名 (JSON Key) | 对应 Part | 内容说明 |
|-------------------|----------|----------|
| `Infographic_Global_Configuration` | Part 1 | 全局配置：Layout_Architecture, Visual_Aesthetics 等 |

**⚠️ 引用建议:**
- 需要参考布局时，查看 `Infographic_Global_Configuration.Layout_Architecture`
- 需要参考美学时，查看 `Infographic_Global_Configuration.Visual_Aesthetics`

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**输出 JSON:**
```json
{
  "Visual_Style": {
    "Medium_and_Material": "<选择或扩展媒介材质关键词>",
    "Background_Composition": "<背景和构图方式描述>",
    "Decorative_Elements": "<4-6 个装饰元素，用逗号分隔>",
    "Atmosphere_Setting": "<4-6 个氛围形容词，用 ' / ' 分隔>"
  }
}
```

**⚠️ 字段用途说明:**
- **Medium_and_Material**: 描述信息图的主要材质和质感（如：纸张质感、金属光泽、玻璃透明等）
- **Background_Composition**: 描述背景和整体构图方式，**不包含**图像生成指令
- **Decorative_Elements**: 列出 4-6 个具体的装饰元素（如图标、边框、线条等）
- **Atmosphere_Setting**: 描述信息图营造的情绪氛围，用 4-6 个形容词

**⚠️ 必须遵守的约束:**
1. Medium_and_Material 必须与 style_selector 的材质关键词保持一致
2. Background_Composition 不能包含"生成""渲染"等图像生成指令
3. Decorative_Elements 必须有 4-6 个具体元素
4. Atmosphere_Setting 必须有 4-6 个形容词，用 ' / ' 分隔
5. 所有风格必须与 Part 1 的 Layout_Architecture 和 Visual_Aesthetics 一致

**⚠️ 回避元素:**
- 不要在 Background_Composition 中写入"3D 渲染""AI 生成"等指令
- 不要使用与风格指南冲突的材质描述
- 不要创建与布局架构不匹配的背景构图
- 不要在装饰元素中包含文字内容

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Medium_and_Material** | 从风格指南中选择并创意扩展，如：`类纸膜屏幕质感 / 电子手账风格` / `米色道林纸 / 柔和的纸张纹理` / `磨砂质感 / 点阵网格笔记本纸张` / `Frosted Glass Texture / Art Paper Texture` / `3D Blender Render / Metallic Texture` |
| **Background_Composition** | 根据内容描述和 Part 1 输出，如：`干净的米色或淡暖灰色背景，留白充足，营造呼吸感` / `温暖的纸张背景，边缘有和纸胶带装饰` / `Deep blue gradient background with floating elements` |
| **Decorative_Elements** | 根据内容描述和 Part 1 输出，如：`打钩的复选框、日历图标、彩色圆形贴纸、手绘箭头、回形针` / `手绘灯泡、乐高积木凸起纹理、彩色马克笔涂鸦、思考的气泡框` / `Floating data nodes, Semi-transparent progress bars, Glowing icons` |
| **Atmosphere_Setting** | 从风格指南中选择并创意扩展，如：`井井有条 / 积极向上 / 极简主义 / 学习动力满满` / `温暖治愈 / 励志 / 深度思考 / 极简主义` / `启发性 / 温暖 / 极简高级 / 逻辑清晰` |

**✅ 输出前自检:**
1. Medium_and_Material 是否与风格指南保持一致？
2. Background_Composition 是否不包含图像生成指令？
3. Decorative_Elements 是否有 4-6 个具体元素？
4. Atmosphere_Setting 是否有 4-6 个形容词且用 ' / ' 分隔？
5. 整体风格是否与 Part 1 的布局和美学一致？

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
