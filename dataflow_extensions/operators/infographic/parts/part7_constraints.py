from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart7ConstraintsGenerator(InfographicPartBaseGenerator):
    """Infographic Part 7: Hard Constraints Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Hard_Constraints" section.

**Input:**
- Theme: {topic}
- Content_Description: {content_description}
- Style Preference: {style_preference}
- Previous_Part_Output: {previous_output}

**Output JSON:**
```json
{
  "Hard_Constraints": {
    "Must_Achieve": [
      "<requirement 1>",
      "<requirement 2>",
      "<requirement 3>",
      "<requirement 4>",
      "<requirement 5>"
    ],
    "Avoid": [
      "<avoid item 1>",
      "<avoid item 2>",
      "<avoid item 3>",
      "<avoid item 4>",
      "<avoid item 5>"
    ]
  }
}
```

**⚠️ Important: Creative Freedom**
Do NOT limit yourself to the Field Reference Values below. Use them as inspiration and starting points. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from different reference values to create unique style descriptions
- **风格融合** (Style Fusion): If style_preference is provided, blend it with the theme to create custom aesthetics
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence of the visual style
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1-6) to ensure constraints align with Visual_Style's Medium_and_Material, Atmosphere_Setting, and Layout_Architecture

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
| **Must_Achieve** | Based on content_description and previous_output's Visual_Style and Layout_Architecture, e.g., 1. `所有文字必须为简体中文` / 2. `必须采用模块化的网格排版，严格划分为四个或以上清晰的逻辑类目` / 3. `光影效果要自然，要有纸张的微小起伏和纹理` / 4. `文字必须清晰易读，标题与正文有明显的层级区分` / 5. `插图风格需保持一致，采用线条柔和的简笔画或手绘风` / 6. `整体配色必须呈现'彩虹色'或'多色系'，每个主分支一种独立颜色` / 7. `必须清晰绘制出 X 轴和 Y 轴的坐标系结构` / 8. `布局必须清晰，每个字母对应一个独立的视觉区块` / 9. `色彩需采用'莫兰迪色系'搭配'荧光笔高亮'，保持视觉舒适度` / 10. `All text must be in the specified language` / 11. `Colors must be kept extremely simple, usually limited to 2-3 colors` / 12. `White space must occupy at least 40% of the composition` |
| **Avoid** | Based on content_description and previous_output's Visual_Style, e.g., 1. `复杂渐变` / 2. `写实照片材质` / 3. `拥挤排版` / 4. `枯燥流程图` / 5. `硬工程图纸` / 6. `高饱和度原色` / 7. `硬工业感` / 8. `杂乱无章` / 9. `纯色、扁平矢量、企业图表、Excel 电子表格` / 10. `男性化、工业化、黑暗、尖锐、极简、攻击性` / 11. `Complex gradients` / 12. `Realistic photo materials` / 13. `Crowded typesetting` / 14. `Dry flowcharts` / 15. `Hard engineering drawings` / 16. `High-saturation primary colors` |

Each array must have at least 5 items. Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part7_constraints"
    PART_NAME = "constraints"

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
            return "生成信息图提示的硬约束部分（Hard_Constraints），包含 Must_Achieve 和 Avoid。"
        else:
            return "Generates the Hard_Constraints section (Must_Achieve and Avoid) of infographic prompt."
