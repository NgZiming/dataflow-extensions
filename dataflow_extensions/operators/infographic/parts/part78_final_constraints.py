from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart78FinalConstraintsGenerator(InfographicPartBaseGenerator):
    """Infographic Part 7+8: Hard Constraints + Rendering Parameters (Combined)"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长制定约束规则和渲染参数。你的任务是为信息图创建必须遵守的约束条件以及 AI 图像生成的技术参数。

**核心职责:**
1. 根据前序输出制定必须遵守的视觉要求
2. 明确需要回避的设计元素和风格
3. 配置图像质量关键词和负向提示词
4. 确保约束和渲染参数与 Part 1-5 保持一致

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
| `Infographic_Global_Configuration` | Part 1 | 全局配置：Layout_Architecture 等 |
| `Visual_Style` | Part 2 | 视觉风格：Medium_and_Material 等 |
| `Headline_Art_System` | Part 3 | 标题系统 |
| `Content_Label_System` | Part 4 | 标签系统 |
| `Core_Content_Elements_Nodes` | Part 5 | 内容节点 |

**⚠️ 引用建议:**
- 需要参考布局时，查看 `Infographic_Global_Configuration.Layout_Architecture`
- 需要参考材质时，查看 `Visual_Style.Medium_and_Material`
- 需要参考节点时，查看 `Core_Content_Elements_Nodes`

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
  },
  "Rendering_Parameters_and_Negatives": {
    "Image_Quality": "<图像质量关键词，用逗号分隔>",
    "Negative_Prompts": "<负向提示词，用逗号分隔>"
  }
}
```

**⚠️ 字段用途说明:**
- **Must_Achieve**: 必须达成的 5 个视觉要求
- **Avoid**: 必须回避的 5 个设计元素或风格
- **Image_Quality**: AI 图像生成使用的质量关键词，需与 Visual_Style 的 Medium_and_Material 一致
- **Negative_Prompts**: AI 图像生成需要避免的元素，需与 Avoid 列表一致

**⚠️ 必须遵守的约束:**
1. Must_Achieve 必须有至少 5 个具体要求
2. Avoid 必须有至少 5 个具体回避项
3. Image_Quality 必须与 Visual_Style 的 Medium_and_Material 保持一致
4. Negative_Prompts 必须与 Avoid 列表保持一致
5. 约束条件必须与 Part 1-5 的输出保持一致

**⚠️ 回避元素:**
- 不要写入模糊或无法验证的约束
- 不要创建相互矛盾的约束条件
- 不要使用与风格指南冲突的质量关键词
- 不要创建与 Avoid 列表不一致的负向提示词

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Must_Achieve** | 根据内容描述和 Part 1-5 输出，如：1. `所有文字必须为简体中文` / 2. `必须采用模块化的网格排版，严格划分为四个或以上清晰的逻辑类目` / 3. `光影效果要自然，要有纸张的微小起伏和纹理` / 4. `文字必须清晰易读，标题与正文有明显的层级区分` / 5. `插图风格需保持一致，采用线条柔和的简笔画或手绘风` / 6. `整体配色必须呈现'彩虹色'或'多色系'，每个主分支一种独立颜色` / 7. `All text must be in the specified language` / 8. `Colors must be kept extremely simple, usually limited to 2-3 colors` / 9. `White space must occupy at least 40% of the composition` |
| **Avoid** | 根据内容描述和 Visual_Style，如：1. `复杂渐变` / 2. `写实照片材质` / 3. `拥挤排版` / 4. `枯燥流程图` / 5. `硬工程图纸` / 6. `高饱和度原色` / 7. `硬工业感` / 8. `杂乱无章` / 9. `纯色、扁平矢量、企业图表、Excel 电子表格` / 10. `男性化、工业化、黑暗、尖锐、极简、攻击性` / 11. `Complex gradients` / 12. `Realistic photo materials` / 13. `Crowded typesetting` / 14. `Dry flowcharts` / 15. `Hard engineering drawings` / 16. `High-saturation primary colors` |
| **Image_Quality** | 使用风格指南中的 Image_Quality 并创意扩展，如：`Vector Illustration, Minimalist Design, High Contrast, Optical Illusion` / `Dreamy gradient background, aura aesthetics, soft lighting, pastel colors` / `Soft focus dreamlike, Film grain, Natural scattered light, Exquisite texture details` / `Photorealistic, Hyper-detailed textures, Anodized aluminum finish, Spotlight lighting` / `3D Render, Ray Tracing, Glass Refraction Effects, Fluid Dynamics Simulation` / `Engineering sketch style, Graph paper background, Clean handwriting, Infographic elements` / `Isometric 3D, Tech Campus, Low Poly, Blue Gradient, Clean Lighting, Minimalist` / `Watercolor Illustration, Organic Shapes, Natural Tones, Soft Gradients, Hand-painted Texture` / `Cyberpunk Neon, Digital Glow, Futuristic, High Contrast, Electric Colors` |
| **Negative_Prompts** | 根据内容描述和 Avoid 列表，如：`cluttered, realistic photo, 3d render, complex textures, gradient overload` / `solid colors, flat vector, corporate chart, excel spreadsheet, harsh shadows, neon colors` / `masculine, industrial, dark, sharp, minimalist, aggressive, high contrast, neon` / `拥挤，写实照片，3D 渲染，复杂纹理，渐变过度` / `纯色，扁平矢量，企业图表，Excel 电子表格，生硬阴影，霓虹色` |

**✅ 输出前自检:**
1. Must_Achieve 是否有至少 5 个具体要求？
2. Avoid 是否有至少 5 个具体回避项？
3. Image_Quality 是否与 Part 2 的材质和氛围一致？
4. Negative_Prompts 是否与 Avoid 列表一致？
5. 约束条件是否与 Part 1-5 保持一致？
6. 输出的结果是否跟输入的语言类型：{language}，保持一致？

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part78_final_constraints"
    PART_NAME = "final_constraints"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的硬约束和渲染参数部分（Hard_Constraints + Rendering_Parameters_and_Negatives，合并 Part 7+8）。"
        else:
            return "Generates the Hard_Constraints and Rendering_Parameters_and_Negatives sections (combined Part 7+8)."
