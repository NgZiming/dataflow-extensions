from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart5NodesGenerator(InfographicPartBaseGenerator):
    """Infographic Part 5: Core Content Elements Nodes Generator"""

    PROMPT_TEMPLATE = """
You are a professional Infographic Visual Design Expert. Generate ONLY the JSON for "Core_Content_Elements_Nodes" section.

**Input:**
- Theme: {topic}
- Content_Description: {content_description}
- Style Preference: {style_preference}
- Previous_Part_Output: {previous_output}

**Output JSON (array of 4-8 nodes):**
```json
{
  "Core_Content_Elements_Nodes": [
    {
      "Node_ID": "<Unique ID>",
      "Visual_Anchor_Description": "<AI image generation instruction: describe visual elements like icons, graphics, scenes>",
      "Text_Label_Content": {
        "Headline": "<Node deadline text that displayed in image>",
        "Description": "<Detailed description text displayed in image>",
        "Text_Color_Annotation": {
          "Emphasis_Word": "<Words to emphasize>",
          "Color_Value": "<Color description>"
        }
      },
      "Typography_Fine_tuning": {
        "Font_Size": "<Level 1-4>",
        "Position_Leader_Line": "<Position and guide line description>"
      }
    }
  ]
}
```

**⚠️ Important: Creative Freedom**
Do NOT limit yourself to the Field Reference Values below. Use them as inspiration and starting points. Feel free to:
- **联想扩展** (Associate & Expand): Combine keywords from different reference values to create unique style descriptions
- **风格融合** (Style Fusion): If style_preference is provided, blend it with the theme to create custom aesthetics
- **创意发挥** (Creative Expression): Invent new descriptive terms that capture the essence of the visual style
- **保持连贯** (Stay Coherent): Ensure all fields work together harmoniously
- **参考前序输出** (Reference Previous Output): Use previous_output (Part 1-4) to ensure nodes match Visual_Style's Medium_and_Material, Content_Label_System's General_Color and Label_Background_Frame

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
| **Node_ID** | `CATEGORY_DOCS: 证件与资金` / `CATEGORY_CLOTHING: 衣物与穿搭` / `CATEGORY_CARE: 洗漱与护肤` / `CATEGORY_TECH: 电子与杂物` / `STEP_1` / `STEP_2` / `NODE_1` / `MAIN_VISUAL` / `ZONE_VISION` |
| **Visual_Anchor_Description** | Based on content_description and previous_output's Layout_Architecture and Medium_and_Material, e.g., "左上角的首个模块，带有护照或银行卡的微型线框图标" / "右上角的模块，带有一个衣架或折叠 T 恤的微型图标" / "中央圆形 AI 芯片图标，3D 渲染带金属质感，位于中心顶部" |
| **Text_Label_Content.Headline** | Short node title directly displayed in image (max 10 characters, NO generation instructions), e.g., "核心证件与资金", "衣物与配饰" |
| **Text_Label_Content.Description** | Description text directly displayed in image (NO generation instructions), e.g., "□ 身份证/护照及复印件\n□ 信用卡与少量现金" |
| **Text_Color_Annotation.Emphasis_Word** | Based on content_description, e.g., "核心证件", "衣物与配饰", "降噪耳机" |
| **Text_Color_Annotation.Color_Value** | Match with previous_output's General_Color: e.g., "沉稳黑", "深灰色", "活力橙", "番茄红 (Tomato Red)", "深海蓝 (Navy Blue)" |
| **Typography_Fine_tuning.Font_Size** | `Level 1` - Largest / `Level 2` - Second largest / `Level 3` - Medium / `Level 4` - Smallest |
| **Typography_Fine_tuning.Position_Leader_Line** | Based on previous_output's Layout_Architecture, e.g., "占据左上角最重要的视觉首位" / "位于右上角，列表项相对较多" / "Positioned bottom-right with curved leader line connecting to icon" |

Create 4-8 nodes based on content_description and previous_output. Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part5_nodes"
    PART_NAME = "nodes"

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
            return "生成信息图提示的核心内容节点部分（Core_Content_Elements_Nodes），包含 4-8 个节点。"
        else:
            return "Generates the Core_Content_Elements_Nodes section (4-8 nodes) of infographic prompt."
