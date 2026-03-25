# dataflow-extensions 影响分析报告

## 概述

dataflow 模块的 `storage` 和 `pipeline` 接口发生了重大变更，本文件列出所有受影响的文件及其需要修改的内容。

---

## 核心变更总结

### 1. Storage 模块重构 🔄

| 变更项 | 旧位置 | 新位置 | 说明 |
|--------|--------|--------|------|
| `S3JsonlStorage` | `dataflow.utils.s3_plugin` | `dataflow.utils.storage` (现为 `S3Storage`) | 类名变更，继承自 `PartitionableStorage` |
| `S3MediaStorage` | `dataflow.utils.s3_plugin` | `dataflow.utils.storage` | 位置变更 |
| `S3CacheStorage` | `dataflow.utils.s3_plugin` | `dataflow.utils.storage` | 位置变更 |
| `FileStorage` | `dataflow.utils.storage` | `dataflow.utils.storage` | 保持不动，但接口变更 |
| `DataFlowStorage` | `dataflow.utils.storage` (alias) | `dataflow.utils.storage` (alias) | 保持不动，现在是 `PartitionableStorage` 的 alias |

### 2. Pipeline 模块变更 🔄

| 变更项 | 状态 | 说明 |
|--------|------|------|
| `PipelineABC` | ✅ 保留 | 位置：`dataflow.pipeline.Pipeline` |
| `PartitionPipelineParallelRun` | ✅ 保留 | 位置：`dataflow.pipeline.Pipeline` |
| `StreamBatchedPipelineABC` | ⚠️ 存在但未在 `__init__.py` 导出 | 位置：`dataflow.pipeline.Pipeline` |
| `S3CacheStorage` | ✅ 保留 | 位置：`dataflow.pipeline.plugin` |

---

## 受影响的文件清单

### 📁 管道定义文件 (Pipelines) - 7 个文件

| 文件 | 影响 | 需要修改 |
|------|------|----------|
| `dataflow_extensions/pipelines/my_pipeline.py` | `FileStorage` 初始化参数变更 | ✅ 需要 |
| `dataflow_extensions/pipelines/seal_pipeline.py` | `S3JsonlStorage` → `S3Storage` | ✅ 需要 |
| `dataflow_extensions/pipelines/seal_pipeline_qwen_35.py` | `S3JsonlStorage` → `S3Storage` | ✅ 需要 |
| `dataflow_extensions/pipelines/layout_pipeline.py` | `S3JsonlStorage` → `S3Storage` | ✅ 需要 |
| `dataflow_extensions/pipelines/knowledge.py` | `S3JsonlStorage` → `S3Storage` | ✅ 需要 |
| `dataflow_extensions/pipelines/repartition.py` | 注释掉的代码，可能不需要 | ⚠️ 可选 |
| `dataflow_extensions/config_loader.py` | `S3JsonlStorage` 引用 | ✅ 需要 |

### 📁 Operator 文件 - 18 个文件

| 文件 | 影响 | 需要修改 |
|------|------|----------|
| `operators/core/copy.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/core/dedup_count_filter.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/core/json_parse_filter.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/core/my_format_str_prompted_generator.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/core/my_prompted_generator.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/core/nested_extract.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/infographic/flowus_prompt_generator.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/infographic/parts/base_part_generator.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/infographic/parts/merger.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/infographic/parts/style_selector.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/knowledge/filter.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/seal/seal_join_texts.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/seal/match_paddle_qwen_filter.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/agentic/trajectory_validator.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/agentic/workflow_exploder.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/layout/piou_filter.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/layout/mineru.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |
| `operators/layout/paddle.py` | 使用 `DataFlowStorage` | ✅ 参数签名可能需要更新 |

### 📁 运行脚本 (Runs) - 9 个文件

| 文件 | 影响 | 需要修改 |
|------|------|----------|
| `runs/half_layout.py` | 导入 Pipeline | ⚠️ 检查导入 |
| `runs/infograph-2.py` | 导入 Pipeline | ⚠️ 检查导入 |
| `runs/infograph-3.py` | 导入 Pipeline | ⚠️ 检查导入 |
| `runs/infograph-3-yaml.py` | 导入 Pipeline | ⚠️ 检查导入 |
| `runs/infograph-4.py` | 导入 Pipeline | ⚠️ 检查导入 |
| `runs/infograph-origin.py` | 导入 Pipeline | ⚠️ 检查导入 |
| `runs/infograph.py` | 导入 Pipeline | ⚠️ 检查导入 |
| `runs/seal_v3.py` | 导入 Pipeline | ⚠️ 检查导入 |
| `runs/seal_v4.py` | 导入 Pipeline | ⚠️ 检查导入 |

---

## 详细修改指南

### 1. Storage 导入变更

**旧代码:**
```python
from dataflow.utils.s3_plugin import S3JsonlStorage, S3MediaStorage, S3CacheStorage
```

**新代码:**
```python
from dataflow.utils.storage import S3Storage, S3MediaStorage, S3CacheStorage
```

### 2. S3JsonlStorage → S3Storage

**旧代码:**
```python
self.storage = S3JsonlStorage(
    s3_ep,
    s3_ak,
    s3_sk,
    s3_input_files,
    f"{s3_output_dir}",
)
```

**新代码:**
```python
self.storage = S3Storage(
    endpoint=s3_ep,
    ak=s3_ak,
    sk=s3_sk,
    s3_paths=s3_input_files,
    output_s3_path=f"{s3_output_dir}",
    id_key="id",  # 新增必需参数
    cache_type="jsonl",  # 新增必需参数
)
```

### 3. FileStorage 初始化参数变更

**旧代码 (my_pipeline.py):**
```python
self.storage = FileStorage(
    first_entry_file_name="../data/example_data.json",
    file_name_prefix="dataflowdataflow_extensions",  # 参数不存在
    cache_path="./cache",
    cache_type="jsonl",
)
```

**新代码:**
```python
self.storage = FileStorage(
    first_entry_file_name="../data/example_data.json",
    id_key="id",  # 新增必需参数
    cache_path="./cache",
    cache_type="jsonl",
)
# file_name_prefix 参数已移除
```

### 4. Operator.run() 参数签名

**当前签名 (新接口):**
```python
def run(self, storage: DataFlowStorage, **kwargs) -> str:
```

**检查点:**
- 所有 Operator 的 `run` 方法必须接受 `storage` 作为第一个参数
- `storage` 现在是 `PartitionableStorage` 类型（通过 `DataFlowStorage` alias）
- 返回值应该是 `str`（输出 key）

### 5. PipelineABC 初始化

**旧代码:**
```python
class MyPipeline(PipelineABC):
    def __init__(self):
        super().__init__()  # 无参数
```

**新代码:**
```python
class MyPipeline(PipelineABC):
    def __init__(self, cache_storage: CacheStorage):
        super().__init__(cache_storage)  # 必需传入 cache_storage
```

### 6. StreamBatchedPipelineABC

该类存在于 `dataflow.pipeline.Pipeline` 但未在 `__init__.py` 导出。

**选项 1:** 在 `dataflow/pipeline/__init__.py` 中添加导出
```python
from .Pipeline import PipelineABC, PartitionPipelineParallelRun, StreamBatchedPipelineABC
```

**选项 2:** 修改导入路径
```python
from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
```

---

## 优先级排序

### 🔴 高优先级（必须修改）- 6 个 Pipeline 文件

1. `my_pipeline.py` - FileStorage 参数变更
2. `seal_pipeline.py` - S3JsonlStorage → S3Storage
3. `seal_pipeline_qwen_35.py` - S3JsonlStorage → S3Storage
4. `layout_pipeline.py` - S3JsonlStorage → S3Storage
5. `knowledge.py` - S3JsonlStorage → S3Storage
6. `config_loader.py` - STORAGE_REGISTRY 更新

### 🟡 中优先级（建议检查）- 18 个 Operator 文件

- 所有使用 `DataFlowStorage` 的 Operator 需要检查参数签名

### 🟢 低优先级（可选）- 9 个 Run 脚本

- 检查导入路径是否正确
- 运行测试确认功能正常

---

## 测试建议

1. **单元测试:**
   ```bash
   python -c "from dataflow.utils.storage import S3Storage, FileStorage; print('Storage OK')"
   python -c "from dataflow.pipeline import PipelineABC, PartitionPipelineParallelRun; print('Pipeline OK')"
   ```

2. **集成测试:**
   - 逐个运行 run 脚本
   - 检查日志输出
   - 验证断点续传功能

---

## 备注

- 本文档基于 2026-03-25 的代码状态生成
- 建议先在开发环境测试，确认无误后再部署到生产环境
- 保留 git 分支以便回滚
