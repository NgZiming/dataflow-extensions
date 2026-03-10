from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart3HeadlineGenerator(InfographicPartBaseGenerator):
    """Infographic Part 3: Headline Art System Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Headline_Art_System" section.

**Input:**
- Theme: {topic}
- Content_Description: {content_description}
- Style Preference: {style_preference}
- Previous_Part_Output: {previous_output}

**Output JSON:**
```json
{
  "Headline_Art_System": {
    "Headline_Text_Content": "<Actual headline text>",
    "Art_Style": "<Headline art style>",
    "Headline_Font": "<Font style>",
    "Headline_Decoration": "<Headline decorative elements>",
    "Headline_Font_Size": "<Size level>"
  }
}
```

**⚠️ Important: Creative Freedom**
Do NOT limit yourself to the Field Reference Values below. Use them as inspiration and starting points. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from different reference values to create unique style descriptions
- **风格融合** (Style Fusion): If style_preference is provided, blend it with the theme to create custom aesthetics
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence of the visual style
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1 & 2) to maintain visual consistency with Visual_Style's Medium_and_Material and Atmosphere_Setting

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
| **Headline_Text_Content** | Based on content_description, create a catchy headline (max 15 characters), e.g., "告别遗漏：极简旅行行李打包核对表", "时间管理：番茄工作法详解" |
| **Art_Style** | Match with previous_output's Medium_and_Material: `多彩积木拼接字体 (Colorful Block Lettering)` / `方块字标题 (Block Letters)` / `衬线体与手写体结合 (Serif & Script Mix)` / `圆润可爱的衬线字体 (Rounded Serif) 搭配手写英文` / `复古衬线手写体 (Vintage Serif Hand-lettering)` / `现代衬线体与手写体混排 (Modern Serif & Script Mix)` |
| **Headline_Font** | Match with previous_output's Atmosphere_Setting: `加粗艺术字，带有水波纹装饰` / `手写体 (Handwritten Font) / 类似'方正静蕾体'` / `粗体马克笔字 (Bold Marker Font)` / `圆润的无衬线字体 (Rounded Sans Serif)` / `思源黑体 Bold / 阿里巴巴普惠体` / `Helvetica Bold / Montserrat / Roboto Black` |
| **Headline_Decoration** | Based on content_description and previous_output's Background_Composition, e.g., `标题下方有一条金色的渐变笔刷线条，旁边画着一个闪闪发光的'靶心'图标` / `标题下方有一条波浪线装饰，右侧画着一个正在思考的灯泡图标` / `标题下方有一条由虚线和剪刀图标组成的分割线` / `标题下方有一本打开的书籍插画，书页中飞出知识的符号` |
| **Headline_Font_Size** | `醒目且优雅 (Large / Level 1)` / `超大醒目 (Level 1)` / `醒目且具有亲和力 (Large / Level 1)` / `Medium / Level 3` / `Small / Level 4` |

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part3_headline"
    PART_NAME = "headline"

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
            return "生成信息图提示的标题艺术系统部分（Headline_Art_System）。"
        else:
            return "Generates the Headline_Art_System section of infographic prompt."
