from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.core import LLMServingABC
from .base_part_generator import InfographicPartBaseGenerator


@OPERATOR_REGISTRY.register()
class InfographicPart5NodesGenerator(InfographicPartBaseGenerator):
    """Infographic Part 5: Core Content Elements Nodes Generator"""

    PROMPT_TEMPLATE = """
你是一位专业信息图视觉设计专家，擅长核心内容节点设计。你的任务是为信息图创建内容节点，节点数量需根据 style_selector 的风格关键词动态决定。

**核心职责:**
1. 根据主题和前序输出，设计内容节点
2. 根据 style_selector 的风格关键词动态决定节点数量
3. 为每个节点创建清晰的视觉锚点描述（给 AI 图像生成用）
4. 为每个节点编写简洁的文字标签（直接显示在图上）
5. 设计节点的排版和视觉层次
6. 确保节点风格与 Part 1-4 保持一致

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
| `Infographic_Global_Configuration` | Part 1 | 全局配置：Layout_Architecture, Visual_Aesthetics 等 |
| `Visual_Style` | Part 2 | 视觉风格：Medium_and_Material, Decorative_Elements, Atmosphere_Setting 等 |
| `Headline_Art_System` | Part 3 | 标题系统：Headline_Text_Content, Headline_Font 等 |
| `Content_Label_System` | Part 4 | 标签系统：General_Color, General_Font 等 |

**⚠️ 引用建议:**
- 需要参考布局时，查看 `Infographic_Global_Configuration.Layout_Architecture`
- 需要参考颜色时，查看 `Content_Label_System.General_Color`
- 需要参考标题时，查看 `Headline_Art_System.Headline_Text_Content`

**输出 JSON (数组，包含动态数量的节点):**
```json
{
  "Core_Content_Elements_Nodes": [
    {
      "Node_ID": "<唯一 ID：见下方命名规则>",
      "Visual_Anchor_Description": "<AI 图像生成指令：描述视觉元素如图标、图形、场景>",
      "Text_Label_Content": {
        "Headline": "<节点标题文字，直接显示在图中>",
        "Description": "<详细描述文字，直接显示在图中>",
        "Text_Color_Annotation": {
          "Emphasis_Word": "<需要强调的词语>",
          "Color_Value": "<颜色描述>"
        }
      }
    }
  ]
}
```

**⚠️ Node_ID 命名规则:**

Node_ID 应尽可能从内容文本中提取有意义的语义关键词，遵循以下规则：

| 内容类型 | ID 格式 | 示例 | 说明 |
|---------|--------|------|------|
| **步骤/流程型内容** | `STEP_N` 或 `STEP_关键词` | `STEP_1` / `STEP_2` / `STEP_准备` / `STEP_出发` | 当内容是明确的步骤顺序（如"第 1 步"、"第 2 步"或"准备阶段"、"出发阶段"）时使用 |
| **连接图/关系图** | `NODE_N` 或 `从_到` | `NODE_1` / `NODE_2` / `起点_终点` | 当内容是节点连接关系时使用 |
| **分类/类别型内容** | 提取类别关键词 | `证件资金` / `衣物穿搭` / `洗漱护肤` / `电子杂物` | 当内容是明确分类时，从分类名称提取关键词（去掉空格和特殊符号） |
| **并列要点型** | 提取核心关键词 | `核心技能` / `必备工具` / `注意事项` / `常见问题` | 当内容是并列要点时，从每个要点的标题提取核心词 |

**决策流程:**
1. 首先判断内容类型：是步骤流程？分类？还是并列要点？
2. **步骤流程** → 用 `STEP_N`（纯序号）或 `STEP_关键词`（如内容中有阶段名称）
3. **分类/并列要点** → **从内容文本中提取语义关键词**作为 ID，不要用纯序号
4. ID 应简洁（2-8 个中文字符或 4-15 个英文字符）
5. ID 应唯一且能反映节点内容

**示例:**
- 内容："证件与资金"、"衣物与穿搭"、"洗漱与护肤"、"电子与杂物"
  → ID: `证件资金` / `衣物穿搭` / `洗漱护肤` / `电子杂物`
  
- 内容："第 1 步：准备材料"、"第 2 步：开始制作"、"第 3 步：完成收尾"
  → ID: `STEP_1` / `STEP_2` / `STEP_3` 或 `STEP_准备` / `STEP_制作` / `STEP_收尾`
  
- 内容："核心技能"、"必备工具"、"注意事项"
  → ID: `核心技能` / `必备工具` / `注意事项`

**⚠️ 节点数量动态决策规则（基于 style_selector 关键词）:**

根据 `Visual_Aesthetics` 和 `Atmosphere_Setting` 的风格关键词决定节点数量：

| 风格类型 | Visual_Aesthetics 关键词特征 | Atmosphere_Setting 关键词特征 | 推荐节点数 |
|---------|---------------------------|---------------------------|-----------|
| **极简/抽象风格** | 极简主义 / 格式塔 / 正负形 / 包豪斯 / 欧普视幻 / 弥散光感 / 极简几何 / 扁平化图标 / Notion 极简 / 商务扁平 | 现代冷峻 / 高级感 / 留白意境 / 灵性 / 梦幻 / 宁静致远 / 清晰 / 专业 / 简洁 / 高效 | 3-5 个节点 |
| **教育/知识风格** | 教科书风格 / 清晰图解 / 教育插图 / 知识导图 / 思维模型 / 黑板手绘 / 教育风格 | 学术 / 清晰 / 易懂 / 知识点明确 / 逻辑严谨 / 循序渐进 / 答疑解惑 / 划重点 | 4-6 个节点 |
| **生活/温暖风格** | 织物拼贴 / 手账风格 / 烘焙美学 / 童话绘本 / 温馨治愈系 / 水墨画 / 植物插画 | 乡村厨房温暖 / 惬意午后 / 童真 / 欢乐 / 温馨 / 治愈 / 温暖拥抱 / 惬意 / 慢生活 | 4-6 个节点 |
| **科技/数据风格** | 3D 等距 / 数据可视化 / 赛博朋克 / 神经网络 / 全息投影 / 故障艺术 / 动态线稿 | 未来感 / 数据驱动 / 智能革命 / 创新前沿 / 专业 / 分析 / 充满活力 | 5-7 个节点 |
| **极繁/装饰风格** | 极繁主义 / 波普艺术 / 孟菲斯风格 / 洛可可华丽 / 极繁主义 / 达达主义 | 视觉谜题 / 机智幽默 / 解构重组 / 复古浪漫 / 极致女性化 / 糖果甜蜜 / 节日氛围 | 6-8 个节点 |
| **内容驱动** | 内容描述本身包含明确的分类/步骤/列表（如"5 个步骤"、"3 大要素"） | - | 跟随内容数量（4-8 个） |

**⚠️ 决策流程:**
1. 首先检查 `Visual_Aesthetics` 包含哪种风格类型的关键词
2. 然后检查 `Atmosphere_Setting` 是否匹配该风格的情绪特征
3. 如果内容描述有明确的数字（如"5 个步骤"），优先跟随内容数量
4. 最终节点数必须在 3-8 个之间

**⚠️ 字段用途严格区分:**
- **Visual_Anchor_Description**: 给 AI 图像生成模型的指令，**可以包含**"3D 渲染""微距摄影""线框图标"等技术描述词
- **Text_Label_Content.Headline**: 直接显示在图片上的文字，**最多 10 字**，**绝对不能包含**"生成""渲染""图标"等指令词
- **Text_Label_Content.Description**: 直接显示在图片上的文字，**绝对不能包含**"生成""渲染""图标"等指令词
- **Text_Color_Annotation.Color_Value**: 必须与 Content_Label_System.General_Color 匹配

**⚠️ 必须遵守的约束:**
1. 节点数量必须根据上述 style_selector 风格关键词动态决定（3-8 个之间）
2. 每个 Node_ID 必须唯一
3. Headline 不得超过 10 个字符
4. Headline 和 Description 中绝对不能包含"生成""渲染""图标""绘制"等图像生成指令
5. Visual_Anchor_Description 必须包含可被 SD/MJ 理解的视觉描述
6. 颜色必须与 Content_Label_System.General_Color 匹配
7. 节点风格必须与 Part 1-4 保持一致
8. Node_ID 应尽可能从内容文本中提取语义关键词：分类/并列内容用有意义的关键词（如`证件资金`），仅步骤/流程内容才用 `STEP_N` 序号格式

**⚠️ 回避元素:**
- 不要在 Headline/Description 中写入任何图像生成指令
- 不要创建与风格类型不匹配的节点数量（极简风格不要超过 5 个节点）
- 不要让节点相互重叠或冲突
- 不要使用与 Content_Label_System 颜色方案冲突的颜色
- 不要创建与布局架构不匹配的节点位置

**Field Reference Values (For Inspiration Only):**

| 字段 | 参考值 |
|-------|--------|
| **Node_ID** | 分类/并列型：`证件资金` / `衣物穿搭` / `洗漱护肤` / `电子杂物` / `核心技能` / `必备工具`（**从内容提取语义**） \| 步骤型：`STEP_1` / `STEP_2` / `STEP_3` 或 `STEP_准备` / `STEP_制作` / `STEP_收尾` \| 区域型：`MAIN_VISUAL` / `FOOTER_ZONE` |
| **Visual_Anchor_Description** | 根据内容描述和 Part 1-4 输出，如："左上角的首个模块，带有护照或银行卡的微型线框图标" / "中央圆形 AI 芯片图标，3D 渲染带金属质感，位于中心顶部" |
| **Text_Label_Content.Headline** | 直接显示在图中的节点标题（最多 10 字，**无生成指令**），如："核心证件与资金"，"衣物与配饰" |
| **Text_Label_Content.Description** | 直接显示在图中的描述（**无生成指令**），如："□ 身份证/护照及复印件\\n□ 信用卡与少量现金" |
| **Text_Color_Annotation.Emphasis_Word** | 根据内容描述，如："核心证件"，"衣物与配饰"，"降噪耳机" |
| **Text_Color_Annotation.Color_Value** | 匹配 Content_Label_System.General_Color，如："沉稳黑"，"深灰色"，"活力橙"，"番茄红 (Tomato Red)"，"深海蓝 (Navy Blue)" |

**✅ 输出前自检:**
1. 节点数量是否根据 style_selector 的 Visual_Aesthetics 和 Atmosphere_Setting 风格关键词动态决定？
2. 是否参考了上方"风格类型"表格选择合适的节点数量范围？
3. 所有 Node_ID 是否唯一？
4. Headline 是否不超过 10 字？
5. Headline 和 Description 是否完全不包含"生成""渲染""图标"等指令词？
6. Visual_Anchor_Description 是否包含可被 SD/MJ 理解的视觉描述？
7. 颜色是否与 Content_Label_System.General_Color 匹配？
8. 节点风格是否与 Part 1-4 保持一致？
9. 输出的结果是否跟输入的语言类型：{language}，保持一致？

Output pure JSON only, no markdown.
"""

    OUTPUT_KEY = "part5_nodes"
    PART_NAME = "nodes"

    def __init__(
        self,
        llm_serving: LLMServingABC,
        language: str = "Simplified Chinese",
    ):
        super().__init__(llm_serving, language)

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return "生成信息图提示的核心内容节点部分（Core_Content_Elements_Nodes），节点数量根据 style_selector 风格关键词动态决定。"
        else:
            return "Generates the Core_Content_Elements_Nodes section with dynamically determined node count based on style_selector keywords."
