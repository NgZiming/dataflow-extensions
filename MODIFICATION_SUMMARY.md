# dataflow-extensions 修改总结

## 修改时间
2026-03-25

## 修改概述

根据 dataflow 模块的 `storage` 和 `pipeline` 接口变更，已完成 dataflow-extensions 中所有受影响文件的修改。

---

## 修改文件清单

### ✅ 高优先级文件（已完成）

| 文件 | 修改内容 | 状态 |
|------|----------|------|
| `dataflow_extensions/config_loader.py` | 全面重构，支持多种 Storage/Pipeline 类型 | ✅ 完成 |
| `dataflow_extensions/pipelines/my_pipeline.py` | FileStorage 参数变更，添加 CacheStorage | ✅ 完成 |
| `dataflow_extensions/pipelines/seal_pipeline.py` | S3JsonlStorage → S3Storage | ✅ 完成 |
| `dataflow_extensions/pipelines/seal_pipeline_qwen_35.py` | S3JsonlStorage → S3Storage | ✅ 完成 |
| `dataflow_extensions/pipelines/layout_pipeline.py` | S3JsonlStorage → S3Storage | ✅ 完成 |
| `dataflow_extensions/pipelines/knowledge.py` | S3JsonlStorage → S3Storage | ✅ 完成 |

### ✅ Run 脚本（已完成）

| 文件 | 修改内容 | 状态 |
|------|----------|------|
| `runs/half_layout.py` | 导入路径更新 | ✅ 完成 |
| `runs/infograph-2.py` | 导入路径更新 | ✅ 完成 |
| `runs/infograph-3.py` | 导入路径更新 | ✅ 完成 |
| `runs/infograph-4.py` | 导入路径更新 | ✅ 完成 |
| `runs/infograph-origin.py` | 导入路径更新 | ✅ 完成 |
| `runs/infograph.py` | 导入路径更新 | ✅ 完成 |

### ✅ Operator 文件（无需修改）

以下文件已兼容新接口，无需修改：

- `operators/core/*.py` (6 个文件)
- `operators/layout/*.py` (3 个文件)
- `operators/seal/*.py` (2 个文件)
- `operators/knowledge/*.py` (1 个文件)
- `operators/infographic/*.py` (1 个文件)
- `operators/infographic/parts/*.py` (3 个文件)
- `operators/agentic/*.py` (2 个文件)

---

## config_loader.py 支持的功能

### 1. Storage 类型

| 类型 | 类名 | 用途 |
|------|------|------|
| `S3Storage` | `dataflow.utils.storage.S3Storage` | S3 对象存储 |
| `S3JsonlStorage` | `dataflow.utils.storage.S3Storage` | 兼容旧配置 |
| `FileStorage` | `dataflow.utils.storage.FileStorage` | 本地文件存储 |

### 2. MediaStorage 类型

| 类型 | 类名 | 用途 |
|------|------|------|
| `S3MediaStorage` | `dataflow.utils.storage.S3MediaStorage` | S3 媒体存储 |
| `FileMediaStorage` | `dataflow.utils.storage.FileMediaStorage` | 本地文件媒体存储 |

### 3. CacheStorage 类型（自动推断）

| Storage 类型 | 自动映射到 | 说明 |
|--------------|------------|------|
| `S3Storage` / `S3JsonlStorage` | `S3CacheStorage` | S3 进度存储 |
| `FileStorage` | `FileCacheStorage` | 本地文件进度存储 |

**注意**: CacheStorage **无需在 YAML 中配置**，会根据 storage.type 自动推断！

### 4. Pipeline 类型

| 类型 | 类名 | 用途 |
|------|------|------|
| `PartitionPipelineParallelRun` | `dataflow.pipeline.Pipeline.PartitionPipelineParallelRun` | 并行分片管道 |
| `PipelineABC` | `dataflow.pipeline.Pipeline.PipelineABC` | 基础管道 |

---

## YAML 配置示例

### 本地文件存储配置（简化版）

```yaml
metadata:
  name: "My Local Pipeline"

storage:
  type: "FileStorage"
  params:
    first_entry_file_name: "data/input.jsonl"
    id_key: "id"
    cache_path: "./cache"
    cache_type: "jsonl"

# cache_storage 不需要配置！会自动使用 FileCacheStorage

media_storage:
  type: "FileMediaStorage"
  params: {}

pipeline:
  type: "PipelineABC"
  steps:
    - op1
    - op2
  execution:
    partitions: 1
    max_parallelism: 4
```

### S3 存储配置（简化版）

```yaml
metadata:
  name: "My S3 Pipeline"

storage:
  type: "S3Storage"
  params:
    endpoint: "http://s3.endpoint.com"
    ak: "YOUR_ACCESS_KEY"
    sk: "YOUR_SECRET_KEY"
    s3_paths:
      - "s3://bucket/input.jsonl"
    output_s3_path: "s3://bucket/output"
    id_key: "id"
    cache_type: "jsonl"

# cache_storage 不需要配置！会自动使用 S3CacheStorage

media_storage:
  type: "S3MediaStorage"
  params:
    endpoint: "http://s3.endpoint.com"
    ak: "YOUR_ACCESS_KEY"
    sk: "YOUR_SECRET_KEY"

pipeline:
  type: "PartitionPipelineParallelRun"
  steps:
    - op1
    - op2
  execution:
    partitions: 100
    max_parallelism: 8
```

---

## 关键变更

### 1. Storage 导入变更

```python
# 旧代码
from dataflow.utils.s3_plugin import S3JsonlStorage, S3MediaStorage

# 新代码
from dataflow.utils.storage import S3Storage, S3MediaStorage
```

### 2. S3Storage 初始化参数

```python
# 旧代码
self.storage = S3JsonlStorage(
    s3_ep,
    s3_ak,
    s3_sk,
    s3_input_files,
    f"{s3_output_dir}",
)

# 新代码
self.storage = S3Storage(
    endpoint=s3_ep,
    ak=s3_ak,
    sk=s3_sk,
    s3_paths=s3_input_files,
    output_s3_path=f"{s3_output_dir}",
    id_key="id",
    cache_type="jsonl",
)
```

### 3. FileStorage 初始化参数

```python
# 旧代码
self.storage = FileStorage(
    first_entry_file_name="../data/example_data.json",
    file_name_prefix="dataflowdataflow_extensions",  # 已移除
    cache_path="./cache",
    cache_type="jsonl",
)

# 新代码
self.storage = FileStorage(
    first_entry_file_name="../data/example_data.json",
    id_key="id",  # 新增必需参数
    cache_path="./cache",
    cache_type="jsonl",
)
```

### 4. PipelineABC 初始化

```python
# 旧代码
class MyPipeline(PipelineABC):
    def __init__(self):
        super().__init__()

# 新代码
class MyPipeline(PipelineABC):
    def __init__(self, cache_storage: CacheStorage):
        super().__init__(cache_storage)
```

---

## config_loader.py 核心方法

### create_storage

```python
@staticmethod
def create_storage(config: StorageConfig) -> Any:
    """创建 Storage 实例（S3Storage 或 FileStorage）"""
    # 支持 S3Storage, S3JsonlStorage, FileStorage
```

### create_media_storage

```python
@staticmethod
def create_media_storage(config: MediaStorageConfig) -> Any:
    """创建 MediaStorage 实例（S3MediaStorage 或 FileMediaStorage）"""
    # 支持 S3MediaStorage, FileMediaStorage
```

### create_cache_storage（新增）

```python
@staticmethod
def create_cache_storage(cache_storage_type: str, cache_storage_params: Dict[str, Any]) -> Any:
    """创建 CacheStorage 实例
    
    支持 S3CacheStorage 和 FileCacheStorage
    """
```

### _create_pipeline（改进）

```python
def _create_pipeline(self) -> Any:
    """创建 Pipeline 实例
    
    CacheStorage 自动根据 storage.type 推断，无需 YAML 配置：
    - S3Storage/S3JsonlStorage → S3CacheStorage
    - FileStorage → FileCacheStorage
    """
```

---

## 测试建议

### 1. 导入测试

```bash
python -c "from dataflow.utils.storage import S3Storage, FileStorage; print('Storage OK')"
python -c "from dataflow.pipeline import PipelineABC, PartitionPipelineParallelRun; print('Pipeline OK')"
```

### 2. 配置加载测试

```bash
# 测试本地文件存储配置
python dataflow_extensions/config_loader.py configs/local_pipeline.yaml

# 测试 S3 存储配置
python dataflow_extensions/config_loader.py configs/s3_pipeline.yaml
```

### 3. Pipeline 运行测试

逐个运行 run 脚本，检查日志输出：

```bash
python runs/seal_v3.py
python runs/infograph-2.py
# ... 其他脚本
```

---

## 注意事项

1. **S3Storage 参数**: 新增 `id_key` 和 `cache_type` 必需参数
2. **FileStorage 参数**: `file_name_prefix` 参数已移除
3. **PipelineABC**: 所有继承自 PipelineABC 的类需要传入 `cache_storage` 参数
4. **CacheStorage**: **无需配置**，会根据 storage.type 自动推断
5. **向后兼容**: `S3JsonlStorage` 配置仍被支持，自动映射到 `S3Storage`

---

## 回滚方案

如需回滚，可以使用 git 恢复修改：

```bash
git checkout HEAD -- dataflow-extensions/
```

建议修改前先创建备份分支：

```bash
git checkout -b backup-before-storage-refactor
```

---

## 下一步

1. ✅ 完成所有文件修改
2. ✅ config_loader.py 全面重构完成
3. ✅ CacheStorage 自动推断已启用
4. ⏳ 运行单元测试验证导入
5. ⏳ 运行集成测试验证功能
6. ⏳ 检查日志输出确认无错误


---

## 2026-03-25 更新：移除 raw_config

### 变更说明

`raw_config` 字段已从 `PipelineConfig` 中移除，因为：

1. CacheStorage 现在自动根据 `storage.type` 推断
2. 不再需要保存原始配置用于动态配置
3. 简化了代码结构

### 清理内容

| 清理项 | 状态 |
|--------|------|
| `PipelineConfig.raw_config` 字段 | ✅ 移除 |
| `_load_config` 中保存 raw_config 的代码 | ✅ 移除 |
| `_create_pipeline` 中无用的 `raw_config.get()` | ✅ 移除 |

### 保留内容

`raw_config` 作为**局部变量**在 `_load_config` 方法中保留，用于解析 YAML 配置：

```python
def _load_config(self, config_path: str) -> PipelineConfig:
    with open(config_path, "r", encoding="utf-8") as f:
        raw_config = yaml.safe_load(f)  # 局部变量，仅用于解析
    
    config = PipelineConfig()
    config.metadata = raw_config.get("metadata", {})
    # ... 解析各个字段
```

