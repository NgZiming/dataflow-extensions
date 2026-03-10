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
- Style Preference: {style_preference}
- Previous_Part_Output: {previous_output}

**Output JSON:**
```json
{
  "Rendering_Parameters_and_Negatives": {
    "Image_Quality": "<Image quality keywords, comma-separated>",
    "Negative_Prompts": "<Negative prompts, comma-separated>"
  }
}
```

**⚠️ Important: Creative Freedom**
Do NOT limit yourself to the Field Reference Values below. Use them as inspiration and starting points. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from different reference values to create unique style descriptions
- **风格融合** (Style Fusion): If style_preference is provided, blend it with the theme to create custom aesthetics
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence of the visual style
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1-7) to ensure Image_Quality matches Visual_Style's Medium_and_Material and Atmosphere_Setting, and Negative_Prompts aligns with Hard_Constraints

**Style Reference Table (Use if style_preference is provided):**

| Theme Type | Visual_Aesthetics | Medium_and_Material | Atmosphere_Setting | Image_Quality |
|------------|------------------|---------------------|-------------------|---------------|
| 设计/艺术 | 极简主义 / 格式塔心理学 / 正负形反转 | 高磅数哑光纸 / 丝网印刷 / 纯色矢量色块 | 机智幽默 / 视觉谜题 / 现代冷峻 | Vector Illustration, Minimalist Design, High Contrast |
| 个人成长 | 弥散光感 / 梦幻噪点 / 极简几何 | 磨砂玻璃质感 / 艺术纸纹理 / 柔和喷枪 | 灵性 / 梦幻 / 充满希望 / 能量流动 | Dreamy gradient, aura aesthetics, soft lighting |
| 少女风 | 少女风 / 娇媚美学 / 复古甜美主义 | 精细蕾丝、丝滑缎带、圆润珍珠、柔软针织 | 甜美 / 俏皮 / 复古浪漫 / 极致女性化 | Soft focus dreamlike, fabric texture, 珠光效果 |
| 科技/数据 | 3D 等距 / 数据可视化 / 科技感 | 3D Blender Render / 磨砂玻璃 / 金属质感 | 专业 / 未来感 / 分析 / 精英美学 | Isometric, Tech-Blue, Data Visualization, 8K |
| 经济/商业 | 黑板手绘 / 教育风格 / 怀旧教室 | 深绿色黑板纹理 / 粉笔线条 / 粉笔灰 | 分析 / 教育 / 专业且手工制作 | Chalkboard Art, Hand-drawn, Educational, 8K |
| 生活/美食 | 织物拼贴 / 烘焙美学 / 混合媒体纹理 | 亚麻纹理 / 烤焦毛毡 / 粗麻布 / 珠饰 | 乡村厨房温暖 / 手工面包店氛围 | Mixed Media Textile Art, Macro Fabric Texture |
| 音乐/活动 | 赛博朋克 / 霓虹发光 / 未来感 | 霓虹灯 / 数字渲染 / 发光效果 | 充满活力 / 前卫 / 数字乌托邦 | Cyberpunk Neon, Digital Glow, Futuristic |
| 教育/知识 | 教科书风格 / 清晰图解 / 教育插图 | 印刷纸张 / 清晰线条 / 标准图表 | 学术 / 清晰 / 易懂 / 专业 | Engineering sketch, Graph paper, Clean handwriting |
| 心理/情感 | 情感主义 / 氛围感文字设计 | 胶片颗粒感 / 柔焦纹理 / 雨夜玻璃折射 | 孤独 / 治愈 / 深邃 / 静谧 / 电影感 | Soft focus dreamlike, Film grain, Mood lighting |
| 建筑/空间 | 线框图 / 结构逻辑 / 建筑解剖 | 线条画 / 技术绘图 / 建筑渲染 | 精确 / 结构性 / 分析性 / 专业 | Wireframe, Architectural Anatomy, Structural Logic |

**Field Reference Values (For Inspiration Only - NOT Limiting):**

| Field | Reference Values |
|-------|-----------------|
| **Image_Quality** | Based on content_description, style_preference, and previous_output's Visual_Style (Medium_and_Material, Atmosphere_Setting), choose from table above and expand. Otherwise: `Vector Illustration, Minimalist Design, High Contrast, Optical Illusion` / `Dreamy gradient background, aura aesthetics, manifestation journal, soft lighting, pastel colors` / `Soft focus dreamlike, Film grain, Natural scattered light, Exquisite texture details, Pearl effect` / `Photorealistic, Hyper-detailed textures, Anodized aluminum finish, Spotlight lighting` / `3D Render, Ray Tracing, Glass Refraction Effects, Fluid Dynamics Simulation` / `Engineering sketch style, Graph paper background, Clean handwriting, Infographic elements` / `Isometric 3D, Tech Campus, Low Poly, Blue Gradient, Clean Lighting, Minimalist` / `Watercolor Illustration, Organic Shapes, Natural Tones, Soft Gradients, Hand-painted Texture` / `Cyberpunk Neon, Digital Glow, Futuristic, High Contrast, Electric Colors` / `Immersive Studygram Aesthetic, Dot Grid Paper Texture, Hand-drawn Illustrations, Soft Lighting, 8K` |
| **Negative_Prompts** | Based on content_description and previous_output's Hard_Constraints (Avoid list), e.g., `cluttered, realistic photo, 3d render, complex textures, gradient overload` / `solid colors, flat vector, corporate chart, excel spreadsheet, harsh shadows, neon colors` / `masculine, industrial, dark, sharp, minimalist, aggressive, high contrast, neon` / `2D, flat, opaque solid funnel, messy layout outside funnel, indistinct layers` / `blurred, inconsistent character, low resolution, messy, plastic look` / `childish, messy, graffiti, dark horror, neon, complex textures` / `拥挤，写实照片，3D 渲染，复杂纹理，渐变过度` / `纯色，扁平矢量，企业图表，Excel 电子表格，生硬阴影，霓虹色` |

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part8_rendering"
    PART_NAME = "rendering"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
        style_preference: str = "",
    ):
        super().__init__(llm_serving, language, style_preference)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "生成信息图提示的渲染参数部分（Rendering_Parameters_and_Negatives）。"
            )
        else:
            return "Generates the Rendering_Parameters_and_Negatives section of infographic prompt."
