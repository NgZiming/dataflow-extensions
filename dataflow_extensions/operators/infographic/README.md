# Infographic 算子包

包含信息图（Infographic）相关的算子，用于生成结构化的信息图设计提示。

## 算子列表
### FlowUsPromptGenerator

**功能**: 从 FlowUs JSON 模板目录中随机采样模板，使用 LLM 根据模板结构和行数据生成新的 prompt。

**输入参数**:
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `llm_serving` | `LLMServingABC` | 是 | LLM 服务对象 |
| `flowus_json_dir` | `str` | 是 | FlowUs JSON 模板目录路径 |
| `aspect_ratios_file` | `str` | 是 | 宽高比配置文件路径 |
| `seed` | `int` | 否 | 随机种子（设置后结果可复现） |

**运行参数**:
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `input_topic_key` | `str` | `"topic"` | 从 dataframe 行中读取主题的字段名 |
| `output_key` | `str` | `"generated_prompt"` | 输出字段名 |
| `language` | `str` | `"zh"` | 生成语言（zh/en） |

**输出字段**: `generated_prompt`（嵌套 dict 结构，包含 `generated_prompt`、`template_path`、`aspect_ratio`）

**特点**:
- 从目录随机选择 JSON 模板
- 从行的 `input_topic_key` 字段获取主题
- 保持模板 JSON 结构
- 支持中英文生成
- 批量处理模式（一次性发送所有请求）
- 模板和宽高比配置在初始化时加载，避免重复 IO

**使用示例**:
```python
from dataflow_extensions.operators.infographic import FlowUsPromptGenerator

# 创建算子实例（必填参数）
generator = FlowUsPromptGenerator(
    llm_serving=llm,
    flowus_json_dir="./data/flowus_json",
    aspect_ratios_file="metadata/aspect_ratios.json",
    seed=42,  # 可选
)

# 在 pipeline 中执行
generator.run(
    storage,
    input_topic_key="topic",
    output_key="generated_prompt",
    language="zh",
)
```

---


### InfographicStyleSelector

**功能**: 根据主题和内容描述选择合适的风格类别，并创意性扩展风格关键词

**输出字段**: `selected_style`

**特点**:
- 分析主题和内容，选择合适的风格类别
- 创意性扩展或自定义风格关键词
- 为后续 Part 提供风格参考

---

### InfographicPart12ConfigStyleGenerator (Part 1+2)

**功能**: 生成全局配置和视觉风格系统

**输出字段**: `part12_config_style`

**包含内容**:
- `Infographic_Global_Configuration`: 主题、画布、布局、视觉逻辑
- `Visual_Style`: 材质、背景、装饰元素、氛围

**特点**:
- 合并原 Part 1 和 Part 2，减少 API 调用
- 协同设计布局和视觉风格

---

### InfographicPart34TextSystemGenerator (Part 3+4)

**功能**: 生成文字系统（标题 + 标签）

**输出字段**: `part34_text_system`

**包含内容**:
- `Headline_Art_System`: 标题文案、艺术样式、字体、装饰
- `Content_Label_System`: 正文字体、颜色、背景框、强调逻辑

**特点**:
- 合并原 Part 3 和 Part 4，减少 API 调用
- 标题和标签字体协同设计

---

### InfographicPart5NodesGenerator (Part 5)

**功能**: 生成核心内容节点（动态数量）

**输出字段**: `part5_nodes`

**包含内容**:
- `Core_Content_Elements_Nodes`: 4-8 个节点数组

**特点**:
- 保持独立，因为内容生成最关键
- **动态节点数量**: 根据 `style_selector` 的风格关键词自动决定节点数量
  - 极简风格: 3-5 个节点
  - 教育/知识风格: 4-6 个节点
  - 生活/温暖风格: 4-6 个节点
  - 科技/数据风格: 5-7 个节点
  - 极繁/装饰风格: 6-8 个节点
  - 内容驱动: 跟随内容描述中的数量

---

### InfographicPart78FinalConstraintsGenerator (Part 7+8)

**功能**: 生成硬约束和渲染参数

**输出字段**: `part78_final_constraints`

**包含内容**:
- `Hard_Constraints`: Must_Achieve / Avoid 列表
- `Rendering_Parameters_and_Negatives`: 质量关键词、负向提示词

**特点**:
- 合并原 Part 7 和 Part 8，减少 API 调用
- 约束和渲染参数协同设计

---

### InfographicPromptMerger

**功能**: 合并 4 个部分为完整 JSON

**输出字段**: `generated_prompt`

## Pipeline 流程

```
style_selector → selected_style
     ↓
part12_config_style (Part 1+2)
     ↓
part34_text_system (Part 3+4)
     ↓
part5_nodes (Part 5)
     ↓
part78_final_constraints (Part 7+8)
     ↓
merger → generated_prompt
```

**总共 5 步，4 次 LLM 调用**（相比之前的 8 步，7 次调用）

## 风格参考

根据主题选择合适的风格：

| 主题类型 | 推荐视觉风格 | 关键词 |
|----------|--------------|--------|
| 设计/艺术 | 极简主义 / 格式塔心理学 | Minimalism, Gestalt, Negative Space |
| 个人成长 | 弥散光感 / 梦幻噪点 | Gradient Aura, Dreamy Noise |
| 少女风 | 娇媚美学 / 复古甜美 | Coquette, Girlcore, Lace, Bows |
| 科技/数据 | 3D 等距 / 数据可视化 | Isometric, Tech-Blue, Data Visualization |
| 经济/商业 | 黑板手绘 / 专业图表 | Chalkboard, Hand-drawn, Educational |
| 生活/美食 | 织物拼贴 / 温暖质感 | Textile Collage, Warm Texture |
| 音乐/活动 | 赛博朋克 / 霓虹发光 | Neon, Cyberpunk, Futuristic |
| 教育/知识 | 教科书风格 / 清晰图解 | Textbook, Clear Diagram |
| 心理/情感 | 情感主义 / 氛围感 | Emotional, Atmospheric Typography |
| 建筑/空间 | 线框图 / 结构逻辑 | Wireframe, Architectural Anatomy |

## 使用示例

```python
from dataflow_extensions.operators.infographic.parts import (
    InfographicStyleSelector,
    InfographicPart12ConfigStyleGenerator,
    InfographicPart34TextSystemGenerator,
    InfographicPart5NodesGenerator,
    InfographicPart78FinalConstraintsGenerator,
    InfographicPromptMerger,
)

# 创建算子实例
style_selector = InfographicStyleSelector(llm_serving=llm)
part12 = InfographicPart12ConfigStyleGenerator(llm_serving=llm)
part34 = InfographicPart34TextSystemGenerator(llm_serving=llm)
part5 = InfographicPart5NodesGenerator(llm_serving=llm)
part78 = InfographicPart78FinalConstraintsGenerator(llm_serving=llm)
merger = InfographicPromptMerger()

# 在 pipeline 中顺序执行
style_selector.run(storage, input_topic_key="topic", input_content_key="content", output_key="selected_style")
part12.run(storage, input_topic_key="topic", input_content_key="content", input_previous_outputs_key=["selected_style"], output_key="part12_config_style")
part34.run(storage, input_topic_key="topic", input_content_key="content", input_previous_outputs_key=["selected_style", "part12_config_style"], output_key="part34_text_system")
part5.run(storage, input_topic_key="topic", input_content_key="content", input_previous_outputs_key=["selected_style", "part12_config_style", "part34_text_system"], output_key="part5_nodes")
part78.run(storage, input_topic_key="topic", input_content_key="content", input_previous_outputs_key=["selected_style", "part12_config_style", "part34_text_system", "part5_nodes"], output_key="part78_final_constraints")
merger.run(storage, input_previous_outputs_key=["part12_config_style", "part34_text_system", "part5_nodes", "part78_final_constraints"], output_key="generated_prompt")
```

## 输出示例

```json
{
  "Infographic_Global_Configuration": {
    "Core_Theme": "人工智能在医疗诊断中的应用",
    "Canvas_Ratio": "16:9",
    "Language_Standards": "Simplified Chinese",
    "Visual_Aesthetics": "3D 等距 / 数据可视化 / 科技感",
    "Layout_Architecture": "Isometric Exploded View",
    "Visual_Logic": "从中央的 AI 核心向外辐射"
  },
  "Visual_Style": {
    "Medium_and_Material": "3D Blender Render / 磨砂玻璃 / 金属质感",
    "Background_Composition": "深蓝色渐变背景，科技感十足",
    "Decorative_Elements": "浮动的数据节点、半透明进度条、发光的医疗图标",
    "Atmosphere_Setting": "专业 / 未来感 / 分析 / 精英美学"
  },
  "Headline_Art_System": {
    "Headline_Text_Content": "AI 医疗诊断",
    "Art_Style": "科技感 3D 字体",
    "Headline_Font": "思源黑体 Bold，带霓虹光效",
    "Headline_Decoration": "标题下方有一条蓝色渐变线条",
    "Headline_Font_Size": "Level 1"
  },
  "Content_Label_System": {
    "General_Font": "思源黑体 Regular",
    "Base_Font_Size": "Level 3",
    "General_Color": "科技蓝，强调色用橙色",
    "Label_Background_Frame": "半透明玻璃面板",
    "Local_Emphasis_Logic": "关键数据用橙色高亮"
  },
  ...
}
```

## 相关文件

- `parts/` - 各个 Part 算子实现
- `parts/README.md` - Part 算子详细文档
- `../../../generated_prompt_complete.md` - 完整的 prompt 模版文档
