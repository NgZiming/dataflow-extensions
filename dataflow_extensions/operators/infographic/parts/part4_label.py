from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart4LabelGenerator(InfographicPartBaseGenerator):
    """Infographic Part 4: Content Label System Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Content_Label_System" section.

**Input:**
- Theme: {topic}
- Content_Description: {content_description}
- Style Preference: {style_preference}
- Previous_Part_Output: {previous_output}

**Output JSON:**
```json
{
  "Content_Label_System": {
    "General_Font": "<Body font>",
    "Base_Font_Size": "<Font size level>",
    "General_Color": "<Color scheme>",
    "Label_Background_Frame": "<Label background style>",
    "Local_Emphasis_Logic": "<How to emphasize key content>"
  }
}
```

**⚠️ Important: Creative Freedom**
Do NOT limit yourself to the Field Reference Values below. Use them as inspiration and starting points. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from different reference values to create unique style descriptions
- **风格融合** (Style Fusion): If style_preference is provided, blend it with the theme to create custom aesthetics
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence of the visual style
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1-3) to maintain consistency with Visual_Style's Medium_and_Material and Headline_Art_System's Art_Style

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
| **General_Font** | Match with previous_output's Headline_Font style: `工整可爱的圆体手写字 (Rounded Handwriting)` / `清晰易读的黑体 (Readable Sans-serif)` / `整洁可爱的幼圆手写体 (Cute Rounded Handwriting)` / `整洁的硬笔手写体 (Neat Penmanship)` / `思源黑体 Regular / 阿里巴巴普惠体 Light` / `Helvetica Regular / Roboto / Open Sans` |
| **Base_Font_Size** | `中等偏大 (Level 3) 以适应手机阅读` / `适中易读 (Medium / Level 3)` / `适中 (Medium / Level 3)` / `Small / Level 4` / `Exquisite Small / Level 3` |
| **General_Color** | Based on previous_output's Visual_Style atmosphere: `番茄红 (Tomato Red), 罗勒绿 (Basil Green), 暖棕色 (Warm Brown)` / `深海蓝 (Navy Blue), 铁锈红 (Rust Red), 金色 (Gold)` / `深棕色 (Dark Brown) 或 炭灰色 (Charcoal Grey)` / `深灰色正文，关键强调词使用对应颜色高亮` |
| **Label_Background_Frame** | Match with previous_output's Medium_and_Material: `手绘对话气泡 / 撕边便签纸效果 / 虚线框` / `手绘羊皮纸卷轴 / 漂流瓶轮廓 / 气泡框` / `虚线框 / 括号标注 / 简单的矩形高亮` / `极简线条框 / 半透明色块 / 括号标注` / `便利贴风格色块 (Sticky Note Style Blocks)` |
| **Local_Emphasis_Logic** | Based on content_description and previous_output's Layout_Architecture, e.g., "最核心的证件与资金模块必须排在第一位，且其标题或外框可使用稍微加深的警示色以防遗漏" / "关键数字用荧光色高亮" / "每个分类用不同颜色区分" |

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part4_label"
    PART_NAME = "label"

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
            return "生成信息图提示的内容标签系统部分（Content_Label_System）。"
        else:
            return "Generates the Content_Label_System section of infographic prompt."
