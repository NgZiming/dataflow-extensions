from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart2VisualGenerator(InfographicPartBaseGenerator):
    """Infographic Part 2: Visual Style Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Visual_Style" section.

**Input:**
- Theme: {topic}
- Content_Description: {content_description}
- Style Preference: {style_preference}
- Previous_Part_Output: {previous_output}

**Output JSON:**
```json
{
  "Visual_Style": {
    "Medium_and_Material": "<Choose one>",
    "Background_Composition": "<Background and composition method>",
    "Decorative_Elements": "<4-6 decorative elements, comma-separated>",
    "Atmosphere_Setting": "<4-6 atmosphere adjectives, separated by ' / '>",
    "Print_Optimization_Attributes": "<If applicable; otherwise: null>"
  }
}
```

**⚠️ Important: Creative Freedom**
Do NOT limit yourself to the Field Reference Values below. Use them as inspiration and starting points. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from different reference values to create unique style descriptions
- **风格融合** (Style Fusion): If style_preference is provided, blend it with the theme to create custom aesthetics
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence of the visual style
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output to maintain consistency with Part 1's configuration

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
| **Medium_and_Material** | If style_preference provided, choose from table above and expand. Otherwise: `类纸膜屏幕质感 (Paper-like Screen Texture) / 电子手账风格` / `米色道林纸 (Creamy Paper Texture) / 柔和的纸张纹理` / `米色护眼道林纸 (Cream Paper Texture) / 磨砂质感` / `点阵网格笔记本纸张 (Dot Grid Paper) / 牛皮纸拼贴质感` / `High-grammage Matte Paper / Screen Printing` / `Frosted Glass Texture / Art Paper Texture` / `3D Blender Render / Metallic Texture` / `Neon Lights / Digital Render / Glowing Effects` |
| **Background_Composition** | Based on content_description and previous_output (Part 1's Visual_Aesthetics and Layout_Architecture), e.g., `干净的米色或淡暖灰色背景，留白充足，营造呼吸感` / `温暖的纸张背景，边缘有和纸胶带 (Washi Tape) 装饰` / `干净的米暖色背景，留白充足，营造高端且不压抑的阅读体验` / `Deep blue gradient background with floating elements` / `Clean white space with subtle texture` |
| **Decorative_Elements** | Based on content_description and previous_output, e.g., `打钩的复选框 (Checkboxes)、日历图标、彩色圆形贴纸、手绘箭头、回形针` / `手绘灯泡（代表灵感）、乐高积木凸起纹理、彩色马克笔涂鸦、思考的气泡框` / `直尺绘制的线条、数学符号、手绘的大脑图标、闪电符号、水流波纹装饰` / `Floating data nodes, Semi-transparent progress bars, Glowing medical icons` |
| **Atmosphere_Setting** | If style_preference provided, choose from table above and expand. Otherwise: `井井有条 / 积极向上 / 极简主义 / 学习动力满满 / 清晰的逻辑感` / `理性 / 高效 / 精致 / 醒目 / 极简主义` / `温暖治愈 / 励志 / 深度思考 / 极简主义 / 情绪稳定` / `启发性 / 温暖 / 极简高级 / 逻辑清晰 / 深度思考` |
| **Print_Optimization_Attributes** | e.g., "CMYK color space, 300 DPI, Bleed margins included" or `null` |

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part2_visual"
    PART_NAME = "visual"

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
            return "生成信息图提示的视觉风格部分（Visual_Style）。"
        else:
            return "Generates the Visual_Style section of infographic prompt."
