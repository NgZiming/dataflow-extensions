from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart8RenderingGenerator(InfographicPartBaseGenerator):
    """Infographic Part 8: Rendering Parameters Generator"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长渲染参数配置。你的任务是为信息图创建图像质量关键词和负向提示词，用于 AI 图像生成。

**核心职责:**
1. 根据前序输出配置图像质量关键词
2. 创建与约束条件一致的负向提示词
3. 确保渲染参数与 Part 1-7 保持一致
4. 为 AI 图像生成提供精确的技术参数

**输入:**
- 主题：{topic}
- 内容描述：{content_description}
- 前序输出：{previous_output}



**前序输出字段说明:**
前序输出 (`previous_output`) 包含以下 Part 的 JSON 输出（字段名为实际 JSON key）：

| 字段名 (JSON Key) | 对应 Part | 内容说明 |
|-------------------|----------|----------|
| `Visual_Style` | Part 2 | 视觉风格：Medium_and_Material, Atmosphere_Setting 等 |
| `Hard_Constraints` | Part 7 | 硬约束：Avoid 列表 |

**⚠️ 引用建议:**
- 需要参考材质时，查看 `Visual_Style.Medium_and_Material`
- 需要参考约束时，查看 `Hard_Constraints.Avoid`

**风格指南 (来自 style_selector):**
- 视觉美学：{Visual_Aesthetics}
- 媒介材质：{Medium_and_Material}
- 氛围设定：{Atmosphere_Setting}
- 图像质量：{Image_Quality}

**输出 JSON:**
```json
{
  "Rendering_Parameters_and_Negatives": {
    "Image_Quality": "<图像质量关键词，用逗号分隔>",
    "Negative_Prompts": "<负向提示词，用逗号分隔>"
  }
}
```

**⚠️ 字段用途说明:**
- **Image_Quality**: AI 图像生成使用的质量关键词，用逗号分隔，需与 Part 2 的 Medium_and_Material 一致
- **Negative_Prompts**: AI 图像生成需要避免的元素，用逗号分隔，需与 Part 7 的 Avoid 列表一致

**⚠️ 必须遵守的约束:**
1. Image_Quality 必须与 Part 2 的 Medium_and_Material 和 Atmosphere_Setting 保持一致
2. Negative_Prompts 必须与 Part 7 的 Avoid 列表保持一致
3. 关键词必须用逗号分隔，不能用其他分隔符
4. 负向提示词必须具体明确，不能是模糊的描述
5. 渲染参数必须与 Part 1-7 的整体风格保持一致

**⚠️ 回避元素:**
- 不要使用与风格指南冲突的质量关键词
- 不要创建与 Avoid 列表不一致的负向提示词
- 不要在关键词中包含与主题无关的内容
- 不要使用过于宽泛或无效的负向提示词

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Image_Quality** | 使用风格指南中的 Image_Quality 并创意扩展，如：`Vector Illustration, Minimalist Design, High Contrast, Optical Illusion` / `Dreamy gradient background, aura aesthetics, soft lighting, pastel colors` / `Soft focus dreamlike, Film grain, Natural scattered light, Exquisite texture details` / `Photorealistic, Hyper-detailed textures, Anodized aluminum finish, Spotlight lighting` / `3D Render, Ray Tracing, Glass Refraction Effects, Fluid Dynamics Simulation` / `Engineering sketch style, Graph paper background, Clean handwriting, Infographic elements` / `Isometric 3D, Tech Campus, Low Poly, Blue Gradient, Clean Lighting, Minimalist` / `Watercolor Illustration, Organic Shapes, Natural Tones, Soft Gradients, Hand-painted Texture` / `Cyberpunk Neon, Digital Glow, Futuristic, High Contrast, Electric Colors` |
| **Negative_Prompts** | 根据内容描述和 Part 7 的 Avoid 列表，如：`cluttered, realistic photo, 3d render, complex textures, gradient overload` / `solid colors, flat vector, corporate chart, excel spreadsheet, harsh shadows, neon colors` / `masculine, industrial, dark, sharp, minimalist, aggressive, high contrast, neon` / `拥挤，写实照片，3D 渲染，复杂纹理，渐变过度` / `纯色，扁平矢量，企业图表，Excel 电子表格，生硬阴影，霓虹色` |

**✅ 输出前自检:**
1. Image_Quality 是否与 Part 2 的材质和氛围一致？
2. Negative_Prompts 是否与 Part 7 的 Avoid 列表一致？
3. 关键词是否用逗号分隔？
4. 负向提示词是否具体明确？
5. 渲染参数是否与 Part 1-7 保持一致？

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part8_rendering"
    PART_NAME = "rendering"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        return (
            "生成信息图提示的渲染参数部分（Rendering_Parameters_and_Negatives）。"
        )
