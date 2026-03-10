from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart8RenderingGenerator(InfographicPartBaseGenerator):
    """Infographic Part 8: Rendering Parameters Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Rendering_Parameters_and_Negatives" section.

**Input:**
- Theme: {topic}
- Content_Description: {content_description}
- Previous_Part_Output: {previous_output}

**Style Guidelines (from style_selector):**
- Visual_Aesthetics: {Visual_Aesthetics}
- Medium_and_Material: {Medium_and_Material}
- Atmosphere_Setting: {Atmosphere_Setting}
- Image_Quality: {Image_Quality}

**Output JSON:**
```json
{
  "Rendering_Parameters_and_Negatives": {
    "Image_Quality": "<Image quality keywords, comma-separated>",
    "Negative_Prompts": "<Negative prompts, comma-separated>"
  }
}
```

**⚠️ Important: Use Style Guidelines**
Use the style guidelines from style_selector as your foundation. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from the style guidelines to create unique descriptions
- **风格融合** (Style Fusion): Blend the style guidelines with the specific content
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1-7) to ensure Image_Quality matches Visual_Style's Medium_and_Material and Atmosphere_Setting, and Negative_Prompts aligns with Hard_Constraints

**Field Reference Values (For Inspiration Only):**

| Field | Reference Values |
|-------|-----------------|
| **Image_Quality** | Use the Image_Quality from style guidelines and expand creatively. Examples: `Vector Illustration, Minimalist Design, High Contrast, Optical Illusion` / `Dreamy gradient background, aura aesthetics, soft lighting, pastel colors` / `Soft focus dreamlike, Film grain, Natural scattered light, Exquisite texture details` / `Photorealistic, Hyper-detailed textures, Anodized aluminum finish, Spotlight lighting` / `3D Render, Ray Tracing, Glass Refraction Effects, Fluid Dynamics Simulation` / `Engineering sketch style, Graph paper background, Clean handwriting, Infographic elements` / `Isometric 3D, Tech Campus, Low Poly, Blue Gradient, Clean Lighting, Minimalist` / `Watercolor Illustration, Organic Shapes, Natural Tones, Soft Gradients, Hand-painted Texture` / `Cyberpunk Neon, Digital Glow, Futuristic, High Contrast, Electric Colors` |
| **Negative_Prompts** | Based on content_description and previous_output's Hard_Constraints (Avoid list), e.g., `cluttered, realistic photo, 3d render, complex textures, gradient overload` / `solid colors, flat vector, corporate chart, excel spreadsheet, harsh shadows, neon colors` / `masculine, industrial, dark, sharp, minimalist, aggressive, high contrast, neon` / `拥挤，写实照片，3D 渲染，复杂纹理，渐变过度` / `纯色，扁平矢量，企业图表，Excel 电子表格，生硬阴影，霓虹色` |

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
        if lang == "zh":
            return (
                "生成信息图提示的渲染参数部分（Rendering_Parameters_and_Negatives）。"
            )
        else:
            return "Generates the Rendering_Parameters_and_Negatives section of infographic prompt."
