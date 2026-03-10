from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart1ConfigGenerator(InfographicPartBaseGenerator):
    """Infographic Part 1: Global Configuration Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Infographic_Global_Configuration" section.

**Input:**
- Core_Theme: {topic}
- Content_Description: {content_description}
- Canvas_Ratio: {aspect_ratio}
- Language: {language}
- Style Preference: {style_preference}

**Output JSON:**
```json
{
  "Infographic_Global_Configuration": {
    "Core_Theme": "<Theme summary within 20 characters>",
    "Canvas_Ratio": "{aspect_ratio}",
    "Language_Standards": "{language}",
    "Visual_Aesthetics": "<3-5 style keywords>",
    "Layout_Architecture": "<Choose one>",
    "Visual_Logic": "<Describe visual flow>",
    "Visual_Illusion_Mechanism": "<If applicable; otherwise: null>"
  }
}
```

**⚠️ Important: Creative Freedom**
Do NOT limit yourself to the Field Reference Values below. Use them as inspiration and starting points. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from different reference values to create unique style descriptions
- **风格融合** (Style Fusion): If style_preference is provided, blend it with the theme to create custom aesthetics
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence of the visual style
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously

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
| **Core_Theme** | Theme summary (max 20 chars), e.g., "告别遗漏：极简旅行行李打包核对表", "时间管理：番茄工作法详解" |
| **Canvas_Ratio** | `1:1` / `9:16` / `16:9` / `3:4` / `4:3` / `3:2` / `2:3` |
| **Language_Standards** | `Simplified Chinese` / `English` / `Bilingual` |
| **Visual_Aesthetics** | If style_preference provided, choose from table above and expand. Otherwise: `沉浸式学霸书桌 / 极简 INS 风 / 奶油色调` / `iPad 手绘笔记风格 / 治愈系手账 / 莫兰迪色块` / `Studygram 学霸笔记风 / 温暖治愈系手绘` / `Notion 极简风 / MUJI 无印良品美学` |
| **Layout_Architecture** | `经典倒 T 字型布局 (Inverted T-Layout)` / `中心平衡式布局 (Central Balance Layout)` / `放射状思维导图布局 (Radial Mind Map)` / `重力下沉式布局 (Gravity-based Layout)` / `核心曲线图表布局 (Central Curve Chart Layout)` / `垂直堆叠或阶梯状布局 (Stacked Blocks Layout)` / `标准的 2x2 矩阵网格布局 (2x2 Matrix Grid)` / `坐标轴核心布局 (Coordinate System Layout)` / `Asymmetrical Balance Layout` / `Arched Staircase Layout` / `3D Vertical Funnel Layout` / `Split Screen Versus Layout` / `Layered Structure + Left-Right Contrast` / `Floating Optical Illusion Layout` / `Horizontal Divergent Layout` / `Isometric Exploded View` / `Three-Column Vertical Waterfall Layout` / `Center Symmetric Layout` / `Radial Layout` |
| **Visual_Logic** | Describe visual flow based on content_description, e.g., "画面犹如一张高级的数字手账清单。顶部为充满期待的旅行目的地与日期留白区。下方被整齐划分为四大核心模块" |
| **Visual_Illusion_Mechanism** | `Positive-Negative Reversal` / `Dual Interpretation Figure` / `Optical Depth Effect` / or `null` |

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part1_config"
    PART_NAME = "config"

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
            return "生成信息图提示的全局配置部分（Infographic_Global_Configuration）。"
        else:
            return "Generates the Infographic_Global_Configuration section of infographic prompt."
