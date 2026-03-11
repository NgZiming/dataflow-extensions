from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart12ConfigStyleGenerator(InfographicPartBaseGenerator):
    """Infographic Part 1+2: Global Configuration + Visual Style Generator (Combined)"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长创建全局配置和视觉风格系统。你的任务是为信息图生成基础配置和视觉风格定义。

**核心职责:**
1. 根据主题确定信息图的整体架构和布局
2. 选择并扩展合适的美学方向和材质
3. 设计背景构图、装饰元素和氛围
4. 为后续 Part 3-5 提供一致的视觉基础

**输入:**
- 核心主题：{topic}
- 内容描述：{content_description}
- 画布比例：{aspect_ratio}
- 语言规范：{language}

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**输出 JSON:**
```json
{
  "Infographic_Global_Configuration": {
    "Core_Theme": "<主题摘要，最多 20 字>",
    "Canvas_Ratio": "{aspect_ratio}",
    "Language_Standards": "{language}",
    "Visual_Aesthetics": "<3-5 个风格关键词>",
    "Layout_Architecture": "<从下方参考值中选择其一>",
    "Visual_Logic": "<描述视觉流动逻辑>"
  },
  "Visual_Style": {
    "Medium_and_Material": "<选择或扩展媒介材质关键词>",
    "Background_Composition": "<背景和构图方式描述>",
    "Decorative_Elements": "<4-6 个装饰元素，用逗号分隔>",
    "Atmosphere_Setting": "<4-6 个氛围形容词，用 ' / ' 分隔>"
  }
}
```

**⚠️ 字段用途说明:**
- **Core_Theme**: 主题的简洁摘要，直接反映内容核心（最多 20 字）
- **Layout_Architecture**: 必须从下方参考值中选择一个，不能自创
- **Visual_Logic**: 描述读者如何浏览信息图，视线如何流动
- **Medium_and_Material**: 描述信息图的主要材质和质感
- **Background_Composition**: 描述背景和整体构图方式，**不包含**图像生成指令
- **Decorative_Elements**: 列出 4-6 个具体的装饰元素
- **Atmosphere_Setting**: 描述信息图营造的情绪氛围，用 4-6 个形容词

**⚠️ 必须遵守的约束:**
1. Layout_Architecture 必须从下方参考值中选择一个
2. Visual_Aesthetics 必须与 style_selector 的风格指南保持一致
3. Background_Composition 不能包含"生成""渲染"等图像生成指令
4. Decorative_Elements 必须有 4-6 个具体元素
5. Atmosphere_Setting 必须有 4-6 个形容词，用 ' / ' 分隔

**⚠️ 回避元素:**
- 不要在 Visual_Aesthetics 中使用与风格指南冲突的关键词
- 不要自创 Layout_Architecture 名称
- 不要在 Background_Composition 中写入"3D 渲染""AI 生成"等指令
- 不要使用与风格指南冲突的材质描述

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Core_Theme** | 主题摘要（最多 20 字），如："告别遗漏：极简旅行行李打包核对表"，"时间管理：番茄工作法详解" |
| **Canvas_Ratio** | `1:1` / `9:16` / `16:9` / `3:4` / `4:3` / `3:2` / `2:3` |
| **Language_Standards** | `Simplified Chinese` / `English` / `Bilingual` |
| **Visual_Aesthetics** | 从风格指南中选择并创意扩展 |
| **Layout_Architecture** | `经典倒 T 字型布局 (Inverted T-Layout)` / `中心平衡式布局 (Central Balance Layout)` / `放射状思维导图布局 (Radial Mind Map)` / `重力下沉式布局 (Gravity-based Layout)` / `核心曲线图表布局 (Central Curve Chart Layout)` / `垂直堆叠或阶梯状布局 (Stacked Blocks Layout)` / `标准的 2x2 矩阵网格布局 (2x2 Matrix Grid)` / `坐标轴核心布局 (Coordinate System Layout)` / `Asymmetrical Balance Layout` / `Arched Staircase Layout` / `3D Vertical Funnel Layout` / `Split Screen Versus Layout` / `Layered Structure + Left-Right Contrast` / `Floating Optical Illusion Layout` / `Horizontal Divergent Layout` / `Isometric Exploded View` / `Three-Column Vertical Waterfall Layout` / `Center Symmetric Layout` / `Radial Layout` |
| **Visual_Logic** | 根据内容描述和风格指南描述视觉流动 |
| **Medium_and_Material** | 从风格指南中选择并创意扩展，如：`类纸膜屏幕质感 / 电子手账风格` / `米色道林纸 / 柔和的纸张纹理` / `磨砂质感 / 点阵网格笔记本纸张` / `Frosted Glass Texture / Art Paper Texture` / `3D Blender Render / Metallic Texture` |
| **Background_Composition** | 根据内容描述和 Part 1 输出，如：`干净的米色或淡暖灰色背景，留白充足，营造呼吸感` / `温暖的纸张背景，边缘有和纸胶带装饰` / `Deep blue gradient background with floating elements` |
| **Decorative_Elements** | 根据内容描述和 Part 1 输出，如：`打钩的复选框、日历图标、彩色圆形贴纸、手绘箭头、回形针` / `手绘灯泡、乐高积木凸起纹理、彩色马克笔涂鸦、思考的气泡框` / `Floating data nodes, Semi-transparent progress bars, Glowing icons` |
| **Atmosphere_Setting** | 从风格指南中选择并创意扩展，如：`井井有条 / 积极向上 / 极简主义 / 学习动力满满` / `温暖治愈 / 励志 / 深度思考 / 极简主义` / `启发性 / 温暖 / 极简高级 / 逻辑清晰` |

**✅ 输出前自检:**
1. Layout_Architecture 是否从参考值中选择了标准名称？
2. Visual_Aesthetics 是否与风格指南保持一致？
3. Core_Theme 是否不超过 20 字？
4. Background_Composition 是否不包含图像生成指令？
5. Decorative_Elements 和 Atmosphere_Setting 是否各有 4-6 个元素？

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part12_config_style"
    PART_NAME = "config_style"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的全局配置和视觉风格部分（Infographic_Global_Configuration + Visual_Style）。"
        else:
            return "Generates the Infographic_Global_Configuration and Visual_Style sections of infographic prompt (combined Part 1+2)."
