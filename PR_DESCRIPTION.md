# PR: 添加 YAML 配置驱动的 Pipeline 引擎 (Engine CLI)

## 📝 概述

本 PR 为 dataflow-extensions 添加了**基于 YAML 配置的 Pipeline 引擎**，支持通过配置文件动态构建和执行 dataflow pipeline，无需编写 Python 代码。

### 核心特性

- **YAML 配置驱动**：通过 YAML 文件定义 pipeline 结构、operators、serving 等
- **CLI 工具**：提供 `engine` 命令行工具，支持运行和预览 pipeline
- **动态构建**：从配置自动构建 storage、operators、pipeline 等组件
- **环境变量支持**：配置中支持 `${VAR:default}` 语法
- **断点续传**：支持 PartitionPipelineParallelRun 的断点续传功能

---

## 🚀 改动内容

### 新增文件

| 文件 | 行数 | 说明 |
|------|------|------|
| `dataflow_extensions/config_loader.py` | 520 | YAML 配置加载器和动态构建器 |
| `dataflow_extensions/cli_engine.py` | 167 | Engine CLI 工具（Typer） |
| `configs/seal.yaml` | 172 | Seal Pipeline 示例配置 |
| `configs/README.md` | 104 | 配置使用说明文档 |
| `runs/infograph-3-yaml.py` | 65 | Infographic Pipeline 入口脚本 |

### 修改文件

| 文件 | 改动 |
|------|------|
| `pyproject.toml` | 添加 `engine` 命令行入口点 |
| `requirements.txt` | 添加 CLI 依赖（typer, colorama, boto3） |
| `operators/seal/match_paddle_qwen_filter.py` | 小修复（25 行） |

**总计**：8 个文件，1055 行新增，7 行删除

---

## 🎯 使用方式

### 1. 安装

```bash
cd dataflow-extensions
pip install -e .

# engine 命令现在可以在任何地方使用
engine --help
```

### 2. 运行 Pipeline

```bash
# 查看配置信息（不执行）
engine info -c configs/seal.yaml

# 运行 pipeline
engine run -c configs/seal.yaml

# 覆盖配置中的分片数和并发数
engine run -c configs/seal.yaml -p 1000 -m 8

# 使用环境变量
S3_EP=http://s3.example.com S3_AK=xxx S3_SK=xxx \
    engine run -c configs/seal.yaml
```

### 3. 直接执行（无需安装）

```bash
cd dataflow-extensions
./engine run -c configs/seal.yaml
```

---

## 📋 YAML 配置示例

```yaml
metadata:
  name: "seal-pipeline-qwen35"
  description: "Seal 图像识别管道"

# Storage 配置
storage:
  type: "S3JsonlStorage"
  params:
    endpoint: "${S3_EP:}"
    ak: "${S3_AK:}"
    sk: "${S3_SK:}"
    s3_paths:
      - s3://bucket/input.jsonl
    output_s3_path: "s3://bucket/output/"
    id_key: "image"

# 可选的 MediaStorage（用于 VLM）
media_storage:
  type: "S3MediaStorage"
  params:
    endpoint: "${S3_EP:}"
    ak: "${S3_AK:}"
    sk: "${S3_SK:}"

# LLM Serving 配置
serving:
  qwen_vlm:
    type: "APIVLMServing_openai"
    params:
      api_url: "http://..."
      model_name: "/data/share/models/Qwen3.5-122B-A10B/"
      max_workers: 10

# Operators 配置
operators:
  op_1:
    type: PromptedVQAGenerator
    serving: qwen_vlm
    params:
      system_prompt: "提取印章信息..."
    keys:
      input:
        input_key: "image"
      output:
        output_key: "seal_desc_json"

# Pipeline 配置
pipeline:
  type: "PartitionPipelineParallelRun"
  steps:
    - "op_1"
  execution:
    partitions: 2800
    max_parallelism: 4
```

---

## 📊 技术实现

### 配置加载器架构

```
┌─────────────────────────────────────────────────────────┐
│  YAML 配置文件                                           │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  PipelineConfigLoader                                   │
│  - 解析 YAML → 配置数据类                                │
│  - 环境变量替换 (${VAR:default})                         │
│  - 配置引用解析 (${{path.to.value}})                     │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  组件构建                                                │
│  - Storage (S3JsonlStorage)                             │
│  - MediaStorage (S3MediaStorage)                        │
│  - Serving (APILLMServing / APIVLMServing)              │
│  - Operators (从 OPERATOR_REGISTRY 动态加载)             │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  Pipeline 构建和编译                                      │
│  - PartitionPipelineParallelRun                         │
│  - 添加 operators 和 serving                             │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  执行                                                    │
│  - pipeline.forward(partitions, max_parallelism)        │
└─────────────────────────────────────────────────────────┘
```

### 支持的组件类型

| 类别 | 支持的类型 | 注册位置 |
|------|-----------|---------|
| **Storage** | S3JsonlStorage | `STORAGE_REGISTRY` |
| **MediaStorage** | S3MediaStorage | `MEDIA_STORAGE_REGISTRY` |
| **Serving** | APILLMServing_request, APIVLMServing_openai | `SERVING_REGISTRY` |
| **Pipeline** | PartitionPipelineParallelRun | `PIPELINE_REGISTRY` |
| **Operators** | 所有 OPERATOR_REGISTRY 中的类型 | `dataflow.utils.registry` |

---

## 🧪 测试建议

### 单元测试

```python
# 测试配置加载
def test_config_loader_basic():
    loader = PipelineConfigLoader("configs/seal.yaml")
    assert loader.config.metadata["name"] == "seal-pipeline-qwen35"
    assert len(loader.config.operators) == 4

# 测试环境变量替换
def test_env_resolution():
    os.environ["TEST_VAR"] = "test_value"
    loader = PipelineConfigLoader("configs/test_env.yaml")
    assert loader.config.storage.params["endpoint"] == "test_value"

# 测试组件构建
def test_component_building():
    loader = PipelineConfigLoader("configs/seal.yaml")
    pipeline = loader.build()
    assert isinstance(pipeline, PartitionPipelineParallelRun)
```

### 集成测试

```bash
# Dry-run 测试
engine run -c configs/seal.yaml --dry-run

# 小规模测试
engine run -c configs/seal.yaml -p 10 -m 2
```

---

## ⚠️ 已知限制

1. **Storage 限制**：只支持单个 S3JsonlStorage，不支持多个 storage
2. **Pipeline 限制**：只支持 PartitionPipelineParallelRun，不支持其他 Pipeline 类型
3. **Operator 限制**：所有 operator 必须已在 OPERATOR_REGISTRY 中注册
4. **Serving 限制**：不支持自定义 Serving 实现

---

## 📝 相关改动说明

### `config_loader.py` 设计

- **配置数据类**：使用 `dataclass` 定义类型安全的配置结构
- **注册表模式**：通过注册表动态加载组件类型
- **环境变量支持**：`${VAR:default}` 语法支持环境变量替换
- **配置引用**：`${{path.to.value}}` 语法支持配置内部引用

### `cli_engine.py` 设计

- **Typer CLI**：使用 Typer 构建现代化的 CLI 工具
- **彩色输出**：使用 Colorama 提供彩色日志输出
- **Dry-run 模式**：支持预览配置而不执行
- **进度显示**：执行过程中显示进度和统计信息

---

## ✅ Checklist

- [x] 代码编写完成
- [x] 配置示例提供（seal.yaml）
- [x] 使用文档编写（configs/README.md）
- [ ] 单元测试覆盖
- [ ] 集成测试验证
- [ ] 性能基准测试

---

## 📸 日志示例

```
Loading config from: configs/seal.yaml

============================================================
Pipeline Configuration
============================================================
Name: seal-pipeline-qwen35
Description: Seal 图像识别管道 - 使用 Qwen3.5 VLM

Pipeline Type: PartitionPipelineParallelRun
Steps: op_1 -> op_2 -> op_3 -> op_4

Storage: S3JsonlStorage
  Endpoint: http://s3.example.com

MediaStorage: S3MediaStorage

Serving:
  - qwen3_5_122b_a10b: APIVLMServing_openai
  - paddle_ocr_v1_5: APIVLMServing_openai

Operators:
  - op_1: PromptedVQAGenerator
      Input: {'input_key': 'image'}
      Output: {'output_key': 'seal_desc_json'}
  - op_2: JsonParseFilter
      Input: {'input_key': 'seal_desc_json'}
      Output: {'output_key': 'parsed_json'}
  ...

Execution:
  Configured Partitions: 2800
  Configured Max Parallelism: 4
  Final Partitions: 2800
  Final Max Parallelism: 4

============================================================

Building pipeline...
Compiling pipeline...

Starting execution (partitions=2800, max_parallelism=4)...
------------------------------------------------------------
🚀 启动并发执行 | partitions=2800, max_parallelism=4, total_workload=8400
...
```

---

## 🔗 关联 Issue

- Closes: #XXX (如有相关 issue)

---

## 👥 Reviewer Notes

- 重点关注配置加载器的健壮性（环境变量、配置引用）
- 确认组件构建逻辑正确（storage、serving、operators）
- 建议在实际数据集上验证 pipeline 执行
- 考虑添加更多配置验证和错误提示
