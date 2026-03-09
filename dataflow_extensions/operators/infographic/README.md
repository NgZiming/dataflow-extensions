# Infographic 算子包

包含信息图（Infographic）相关的算子，用于生成结构化的信息图设计提示。

## 算子列表

### InfographicPromptGenerator

**功能**: 根据主题和内容描述生成结构化的信息图设计提示（generated_prompt）

**特点**:
- 使用包含完整参考值的模版（基于 flowus_json 真实数据分析）
- 输出符合 flowus_json 标准格式的 JSON 对象
- 包含 8 个主要模块：信息图全局配置、视觉风格系统、标题艺术系统、内容标签系统、核心内容要素、交互与功能扩展、硬性指令约束、渲染参数与负向

**参数**:
| 参数名 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `llm_serving` | `LLMServingABC` | 必需 | LLM 服务对象 |
| `aspect_ratio` | `str` | `"3:4"` | 画布比例（可选：3:4, 16:9, 9:16, 1:1, 3:2） |
| `language` | `str` | `"简体中文"` | 语言规范（可选：简体中文、英语、双语） |
| `style_preference` | `str` | `""` | 风格偏好（可选），如 "科技/数据风格"、"少女风" |

**运行参数**:
| 参数名 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `input_key` | `str` | `"topic"` | 输入主题字段名 |
| `output_key` | `str` | `"generated_prompt"` | 输出生成 prompt 字段名 |

**输入字段**:
- `topic`: 信息图的主题（必需）
- `content_description`: 内容描述（可选）

**输出字段**:
- `generated_prompt`: 生成的结构化 JSON 对象

**使用示例**:

```python
from dataflow-extensions.dataflow_extensions.operators.infographic import InfographicPromptGenerator
from dataflow.core import LLMServingABC

# 创建算子实例
generator = InfographicPromptGenerator(
    llm_serving=your_llm_serving,
    aspect_ratio="3:4",
    language="简体中文",
    style_preference="科技/数据风格"
)

# 在 pipeline 中使用
# generator.run(storage, input_key="topic", output_key="generated_prompt")
```

**输出示例**:

```json
{
  "信息图全局配置": {
    "核心主题": "人工智能在医疗诊断中的应用",
    "画布比例": "16:9",
    "语言规范": "简体中文",
    "视觉美学": "3D 等距 / 数据可视化 / 科技感",
    "布局架构": "等轴测爆炸图布局 (Isometric Exploded View)",
    "视觉逻辑": "从中央的 AI 核心向外辐射，展示各个医疗诊断场景"
  },
  "视觉风格系统 (Visual_Style)": {
    "媒介材质": "3D Blender Render / 磨砂玻璃 / 金属质感",
    "背景/构图": "深蓝色渐变背景，科技感十足，主体元素悬浮在空间中",
    "装饰元素": "浮动的数据节点、半透明进度条、发光的医疗图标",
    "氛围设定": "专业 / 未来感 / 分析 / 精英美学"
  },
  ...
}
```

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

## 相关文件

- `infographic_prompt_generator.py` - 算子实现
- `../../../generated_prompt_complete.md` - 完整的 prompt 模版文档
