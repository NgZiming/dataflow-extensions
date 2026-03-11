# Infographic Part Generators

4 个合并的算子，用于分段生成信息图提示的各个部分（相比之前的 8 个 Part，减少了 43% 的 API 请求）。

## 算子列表

| 算子 | 功能 | 输出字段 | 包含原 Part |
|------|------|---------|------------|
| `InfographicPart12ConfigStyleGenerator` | 生成全局配置 + 视觉风格 | `part12_config_style` | Part 1 + Part 2 |
| `InfographicPart34TextSystemGenerator` | 生成文字系统（标题 + 标签） | `part34_text_system` | Part 3 + Part 4 |
| `InfographicPart5NodesGenerator` | 生成核心节点（动态数量） | `part5_nodes` | Part 5 |
| `InfographicPart78FinalConstraintsGenerator` | 生成硬约束 + 渲染参数 | `part78_final_constraints` | Part 7 + Part 8 |
| `InfographicPromptMerger` | 合并 4 个部分为完整 JSON | `generated_prompt` | - |

## 动态节点数量

`InfographicPart5NodesGenerator` 会根据 `style_selector` 的风格关键词动态决定节点数量：

| 风格类型 | Visual_Aesthetics 关键词特征 | 推荐节点数 |
|---------|---------------------------|-----------|
| 极简/抽象风格 | 极简主义 / 格式塔 / 包豪斯 / 弥散光感 / Notion 极简 | 3-5 个 |
| 教育/知识风格 | 教科书风格 / 清晰图解 / 知识导图 / 黑板手绘 | 4-6 个 |
| 生活/温暖风格 | 织物拼贴 / 手账风格 / 童话绘本 / 水墨画 | 4-6 个 |
| 科技/数据风格 | 3D 等距 / 数据可视化 / 赛博朋克 / 神经网络 | 5-7 个 |
| 极繁/装饰风格 | 极繁主义 / 波普艺术 / 孟菲斯风格 / 洛可可华丽 | 6-8 个 |
| 内容驱动 | 内容描述包含明确的分类/步骤/列表 | 跟随内容数量 |

## 使用方式

### 方式 1: 在 Pipeline 中顺序使用

```python
from dataflow_extensions.operators.infographic.parts import (
    InfographicPart12ConfigStyleGenerator,
    InfographicPart34TextSystemGenerator,
    InfographicPart5NodesGenerator,
    InfographicPart78FinalConstraintsGenerator,
    InfographicPromptMerger,
)

# 创建算子实例
part12 = InfographicPart12ConfigStyleGenerator(llm_serving=llm)
part34 = InfographicPart34TextSystemGenerator(llm_serving=llm)
part5 = InfographicPart5NodesGenerator(llm_serving=llm)
part78 = InfographicPart78FinalConstraintsGenerator(llm_serving=llm)
merger = InfographicPromptMerger()

# 在 pipeline 中顺序执行
part12.run(storage, input_topic_key="topic", input_content_key="content", output_key="part12_config_style")
part34.run(storage, input_topic_key="topic", input_content_key="content", output_key="part34_text_system")
part5.run(storage, input_topic_key="topic", input_content_key="content", output_key="part5_nodes")
part78.run(storage, input_topic_key="topic", input_content_key="content", output_key="part78_final_constraints")
merger.run(storage, output_key="generated_prompt")
```

### 方式 2: 并行执行（如果 LLM 支持 batch）

```python
from concurrent.futures import ThreadPoolExecutor

# 创建所有算子
operators = [
    InfographicPart12ConfigStyleGenerator(llm_serving=llm),
    InfographicPart34TextSystemGenerator(llm_serving=llm),
    InfographicPart5NodesGenerator(llm_serving=llm),
    InfographicPart78FinalConstraintsGenerator(llm_serving=llm),
]

# 并行执行（需要确保 storage 线程安全）
with ThreadPoolExecutor(max_workers=4) as executor:
    futures = [executor.submit(op.run, storage, ...) for op in operators]
    results = [f.result() for f in futures]

# 最后合并
merger.run(storage)
```

## 优点

| 方面 | 8 个独立 Part | 4 个合并 Part |
|------|-----------|------------|
| API 请求次数 | 8 次 | 4 次（减少 43%） |
| 字段完整性 | 容易遗漏 | 合并部分协同设计，完整性高 |
| 错误处理 | 失败需重试单个 | 可单独重试失败模块 |
| 并行化 | 支持 | 支持并行执行 |
| 灵活性 | 高 | 高（可选择性使用某些部分） |
| 调试 | 容易 | 容易（可检查每个部分） |
| 协同设计 | 各 Part 独立 | 合并 Part 可协同设计（如标题和标签字体协调） |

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
    "Medium_and_Material": "3D Blender Render / Metallic Texture",
    "Background_Composition": "深蓝色渐变背景",
    "Decorative_Elements": "浮动的数据节点，半透明进度条",
    "Atmosphere_Setting": "专业 / 未来感 / 分析"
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
  "Core_Content_Elements_Nodes": [
    {
      "Node_ID": "NODE_1",
      "Visual_Anchor_Description": "中央圆形 AI 芯片图标，3D 渲染带金属质感",
      "Text_Label_Content": {
        "Headline": "AI 核心",
        "Description": "深度学习模型\n数据处理单元"
      }
    }
  ],
  "Hard_Constraints": {
    "Must_Achieve": ["所有文字必须为简体中文", "必须采用模块化的网格排版"],
    "Avoid": ["复杂渐变", "写实照片材质", "拥挤排版"]
  },
  "Rendering_Parameters_and_Negatives": {
    "Image_Quality": "Isometric, Tech-Blue, Data Visualization, 8K",
    "Negative_Prompts": "cluttered, realistic photo, 3d render, complex textures"
  }
}
```

## 注意事项

1. **执行顺序** - 建议按 12 → 34 → 5 → 78 的顺序执行，最后调用 merger
2. **LLM 调用次数** - 每个算子独立调用 LLM，总共 4 次（相比之前的 7-8 次）
3. **Storage 一致性** - 并行执行时确保 storage 线程安全
4. **部分失败** - 如果某个部分失败，merger 会自动跳过该部分
5. **前序输出** - 每个 Part 会根据需要引用前序 Part 的输出（通过 `previous_output` 参数）
