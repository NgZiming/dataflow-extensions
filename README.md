# dataflow-extensions

A DataFlow extension with operator + prompt + pipeline

Author: wuziming

## Quickstart

1. Enter project directory:

2. Install this project in editable mode (for local development):
    ```shell
    pip install .
    ```
3. Initialize a git repository (recommended for release & distribution):
    ```shell
    git init
    git add .
    git commit -m "Initial commit"
    ```

---

## 🚀 DataFlow Engine CLI - YAML 配置驱动的 Pipeline 引擎

### 概述

`dataflow-engine` 是一个命令行工具，支持通过 YAML 配置文件动态构建和执行 dataflow pipeline，无需编写 Python 代码。

### 核心特性

- **YAML 配置驱动**：通过配置文件定义 pipeline 结构、operators、serving 等
- **动态构建**：从配置自动构建 storage、operators、pipeline 等组件
- **环境变量支持**：配置中支持 `${VAR:default}` 语法
- **断点续传**：支持 PartitionPipelineParallelRun 的断点续传功能

### 安装

```bash
cd dataflow-extensions
pip install .

# dataflow-engine 命令现在可以在任何地方使用
dataflow-engine --help
```

### 使用方式

#### 1. 查看帮助

```bash
dataflow-engine --help
dataflow-engine run --help
dataflow-engine info --help
```

#### 2. 查看配置信息（不执行）

```bash
dataflow-engine info -c configs/seal.yaml
```

#### 3. 运行 Pipeline

```bash
# 使用配置文件中的默认参数
dataflow-engine run -c configs/seal.yaml

# 覆盖配置中的分片数和并发数
dataflow-engine run -c configs/seal.yaml -p 1000 -m 8

# 使用环境变量
S3_EP=http://s3.example.com S3_AK=xxx S3_SK=xxx \
    dataflow-engine run -c configs/seal.yaml
```

#### 4. 直接执行（无需安装）

```bash
cd dataflow-extensions
./engine run -c configs/seal.yaml
```

### YAML 配置示例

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

### 支持的组件类型

| 类别             | 支持的类型                                  |
| ---------------- | ------------------------------------------- |
| **Storage**      | S3JsonlStorage                              |
| **MediaStorage** | S3MediaStorage                              |
| **Serving**      | APILLMServing_request, APIVLMServing_openai |
| **Pipeline**     | PartitionPipelineParallelRun                |
| **Operators**    | 所有 dataflow OPERATOR_REGISTRY 中的类型    |

### 环境变量语法

在配置中使用 `${VAR:default}` 语法引用环境变量：

```yaml
storage:
  params:
    endpoint: "${S3_EP:http://localhost:9000}"  # 默认值：http://localhost:9000
    ak: "${S3_AK:}"  # 必须设置，无默认值
    sk: "${S3_SK:}"  # 必须设置，无默认值
```

---

## 📁 项目结构

```
dataflow-extensions/
├── README.md                      # 本文件
├── pyproject.toml                 # 项目配置
├── requirements.txt               # 依赖列表
├── configs/                       # YAML 配置文件
│   ├── seal.yaml                  # Seal Pipeline 示例
│   ├── infograph.yaml             # Infographic Pipeline 示例
│   └── README.md                  # 配置使用说明
├── dataflow_extensions/           # 核心代码
│   ├── __init__.py
│   ├── config_loader.py           # YAML 配置加载器
│   ├── cli_engine.py              # DataFlow Engine CLI 工具
│   ├── operators/                 # 自定义 Operators
│   └── prompts/                   # 自定义 Prompts
├── scripts/                       # 工具脚本
│   └── delete_s3_prefix.py        # S3 删除脚本
└── runs/                          # 示例入口脚本
    └── infograph-3-yaml.py        # Infographic Pipeline 入口
```

---

## 🧪 测试

### Dry-run 测试

```bash
# 只查看配置，不执行
dataflow-engine run -c configs/seal.yaml --dry-run
```

### 小规模测试

```bash
# 使用 10 个分片测试
dataflow-engine run -c configs/seal.yaml -p 10 -m 2
```

---

## 📝 日志示例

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

Serving:
  - qwen3_5_122b_a10b: APIVLMServing_openai

Operators:
  - op_1: PromptedVQAGenerator
      Input: {'input_key': 'image'}
      Output: {'output_key': 'seal_desc_json'}

Execution:
  Configured Partitions: 2800
  Configured Max Parallelism: 4

============================================================

Building pipeline...
Compiling pipeline...

Starting execution (partitions=2800, max_parallelism=4)...
------------------------------------------------------------
🚀 启动并发执行 | partitions=2800, max_parallelism=4, total_workload=8400
📋 依赖图构建完成 | 8400 个 workload, 5 个 operator 节点
📤 提交 4 个 workload | 运行中：4, 已完成：0/8400
✅ 完成 4 个 workload | 总计：4/8400 (0%)
...
✨ 并发执行完成 | 总计 8400 个 workload
```

---

## ⚠️ 已知限制

1. **Storage 限制**：只支持单个 S3JsonlStorage，不支持多个 storage
2. **Pipeline 限制**：只支持 PartitionPipelineParallelRun，不支持其他 Pipeline 类型
3. **Operator 限制**：所有 operator 必须已在 OPERATOR_REGISTRY 中注册
4. **Serving 限制**：不支持自定义 Serving 实现

---

## License

This project is licensed under the **Apache-2.0** license.
