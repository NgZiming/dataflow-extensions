# Infographic Part Generators

8 个独立的算子，用于分段生成信息图提示的各个部分。

## 算子列表

| 算子 | 功能 | 输出字段 |
|------|------|---------|
| `InfographicPart1ConfigGenerator` | 生成全局配置（主题、画布、布局） | `part1_config` |
| `InfographicPart2VisualGenerator` | 生成视觉风格（材质、背景、氛围） | `part2_visual` |
| `InfographicPart3HeadlineGenerator` | 生成标题系统（文案、字体） | `part3_headline` |
| `InfographicPart4LabelGenerator` | 生成内容标签（字体、颜色） | `part4_label` |
| `InfographicPart5NodesGenerator` | 生成核心节点（4-8 个视觉元素） | `part5_nodes` |
| `InfographicPart6InteractionGenerator` | 生成交互特性（可选） | `part6_interaction` |
| `InfographicPart7ConstraintsGenerator` | 生成硬约束（Must_Achieve / Avoid） | `part7_constraints` |
| `InfographicPart8RenderingGenerator` | 生成渲染参数（质量词、负向提示） | `part8_rendering` |
| `InfographicPromptMerger` | 合并 8 个部分为完整 JSON | `generated_prompt` |

## 使用方式

### 方式 1: 在 Pipeline 中顺序使用

```python
from dataflow_extensions.operators.infographic.parts import (
    InfographicPart1ConfigGenerator,
    InfographicPart2VisualGenerator,
    InfographicPart3HeadlineGenerator,
    InfographicPart4LabelGenerator,
    InfographicPart5NodesGenerator,
    InfographicPart6InteractionGenerator,
    InfographicPart7ConstraintsGenerator,
    InfographicPart8RenderingGenerator,
    InfographicPromptMerger,
)

# 创建算子实例
part1 = InfographicPart1ConfigGenerator(llm_serving=llm)
part2 = InfographicPart2VisualGenerator(llm_serving=llm)
part3 = InfographicPart3HeadlineGenerator(llm_serving=llm)
part4 = InfographicPart4LabelGenerator(llm_serving=llm)
part5 = InfographicPart5NodesGenerator(llm_serving=llm)
part6 = InfographicPart6InteractionGenerator(llm_serving=llm)
part7 = InfographicPart7ConstraintsGenerator(llm_serving=llm)
part8 = InfographicPart8RenderingGenerator(llm_serving=llm)
merger = InfographicPromptMerger()

# 在 pipeline 中顺序执行
part1.run(storage, input_topic_key="topic", output_key="part1_config")
part2.run(storage, input_topic_key="topic", input_content_key="content_description", output_key="part2_visual")
part3.run(storage, input_topic_key="topic", output_key="part3_headline")
part4.run(storage, input_topic_key="topic", input_content_key="content_description", output_key="part4_label")
part5.run(storage, input_topic_key="topic", input_content_key="content_description", output_key="part5_nodes")
part6.run(storage, input_topic_key="topic", output_key="part6_interaction")
part7.run(storage, input_topic_key="topic", input_content_key="content_description", output_key="part7_constraints")
part8.run(storage, input_topic_key="topic", output_key="part8_rendering")
merger.run(storage, output_key="generated_prompt")
```

### 方式 2: 并行执行（如果 LLM 支持 batch）

```python
from concurrent.futures import ThreadPoolExecutor

# 创建所有算子
operators = [
    InfographicPart1ConfigGenerator(llm_serving=llm),
    InfographicPart2VisualGenerator(llm_serving=llm),
    # ... 其他算子
]

# 并行执行（需要确保 storage 线程安全）
with ThreadPoolExecutor(max_workers=8) as executor:
    futures = [executor.submit(op.run, storage, ...) for op in operators]
    results = [f.result() for f in futures]

# 最后合并
merger.run(storage)
```

## 优点

| 方面 | 单算子生成 | 8 个独立算子 |
|------|-----------|------------|
| 字段完整性 | 容易遗漏 | 每个模块独立，完整性高 |
| 错误处理 | 失败需重试全部 | 可单独重试失败模块 |
| 并行化 | 不支持 | 支持并行执行 |
| 灵活性 | 低 | 高（可选择性使用某些部分） |
| 调试 | 困难 | 容易（可检查每个部分） |

## 输出示例

```json
{
  "Infographic_Global_Configuration": {
    "Core_Theme": "人工智能在医疗诊断中的应用",
    "Canvas_Ratio": "16:9",
    "Language_Standards": "Simplified Chinese",
    "Visual_Aesthetics": "3D 等距 / 数据可视化 / 科技感",
    "Layout_Architecture": "Isometric Exploded View",
    "Visual_Logic": "从中央的 AI 核心向外辐射",
    "Visual_Illusion_Mechanism": null
  },
  "Visual_Style": {
    "Medium_and_Material": "3D Blender Render / Metallic Texture",
    "Background_Composition": "深蓝色渐变背景",
    "Decorative_Elements": "浮动的数据节点，半透明进度条",
    "Atmosphere_Setting": "专业 / 未来感 / 分析",
    "Print_Optimization_Attributes": null
  },
  ...
}
```

## 注意事项

1. **执行顺序** - 建议按 1-8 的顺序执行，最后调用 merger
2. **LLM 调用次数** - 每个算子独立调用 LLM，总共 8 次
3. **Storage 一致性** - 并行执行时确保 storage 线程安全
4. **部分失败** - 如果某个部分失败，merger 会自动跳过该部分
