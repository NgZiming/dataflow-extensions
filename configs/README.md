# Pipeline 动态配置系统（简化版）

## 概述

- **Storage**: 有且仅有一个 `S3JsonlStorage`
- **MediaStorage**: 可选，有且仅有一个 `S3MediaStorage`
- **Pipeline**: 仅支持 `PartitionPipelineParallelRun`
- **Serving**: 支持 `APILLMServing_request`, `APIVLMServing_openai`

## 快速开始

### 1. 编写 YAML 配置

```yaml
metadata:
  name: "my-pipeline"

storage:
  type: "S3JsonlStorage"
  params:
    endpoint: "${S3_ENDPOINT}"
    ak: "${S3_AK}"
    sk: "${S3_SK}"
    s3_paths:
      - "s3://bucket/input.jsonl"
    output_s3_path: "s3://bucket/output/"

media_storage:
  type: "S3MediaStorage"
  params:
    endpoint: "${S3_ENDPOINT}"
    ak: "${S3_AK}"
    sk: "${S3_SK}"

serving:
  llm_main:
    type: "APIVLMServing_openai"
    params:
      api_url: "http://..."
      model_name: "..."
      max_workers: 10

operators:
  my_op1:
    type: "MyOperator1"
    serving: "llm_main"
    keys:
      input:
        topic: "prompt"
      output:
        result: "output_key"

pipeline:
  type: "PartitionPipelineParallelRun"
  steps:
    - "my_op1"
  execution:
    partitions: 100
    max_parallelism: 4
```

### 2. 运行 Pipeline

```python
from dataflow_extensions.config_loader import PipelineConfigLoader

loader = PipelineConfigLoader("configs/my_pipeline.yaml")
pipeline = loader.build()
pipeline.compile()
pipeline.forward(partitions=100, max_parallelism=4)
```

## 参数说明

### Storage 参数

| 参数 | 说明 |
|------|------|
| `endpoint` | S3 端点地址 |
| `ak` | S3 访问密钥 |
| `sk` | S3 秘密密钥 |
| `s3_paths` | 输入文件列表 |
| `output_s3_path` | 输出目录 |

### MediaStorage 参数

| 参数 | 说明 |
|------|------|
| `endpoint` | S3 端点地址 |
| `ak` | S3 访问密钥 |
| `sk` | S3 秘密密钥 |

## 环境变量

```bash
export S3_ENDPOINT="http://s3.endpoint.com"
export S3_AK="your-access-key"
export S3_SK="your-secret-key"
```

## 示例配置

- `infograph_pipeline.yaml`
- `seal_pipeline_qwen_35.yaml`
