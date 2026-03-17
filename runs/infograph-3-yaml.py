"""
Infographic Pipeline - 简化动态 YAML 配置版本

支持的组件：
- Storage: S3JsonlStorage (仅)
- Pipeline: PartitionPipelineParallelRun (仅)
- Serving: APILLMServing_request, APIVLMServing_openai, APILLMServing_openai

用法：
    python infograph-3-yaml.py --config configs/infograph_pipeline.yaml --partitions 100 --max-parallelism 4
"""

import os
import argparse

from dataflow_extensions.config_loader import PipelineConfigLoader


def main():
    parser = argparse.ArgumentParser(
        description="Infographic Pipeline from YAML Config (Simplified)"
    )
    parser.add_argument(
        "--config",
        type=str,
        default="configs/infograph_pipeline.yaml",
        help="Path to YAML config file",
    )
    parser.add_argument(
        "--partitions",
        type=int,
        default=None,
        help="Number of partitions (overrides config)",
    )
    parser.add_argument(
        "--max-parallelism",
        type=int,
        default=None,
        help="Max parallelism (overrides config)",
    )
    args = parser.parse_args()

    # 设置环境变量
    os.environ["DF_API_KEY"] = "EMPTY"

    # 加载配置
    loader = PipelineConfigLoader(args.config)

    # 动态构建 Pipeline
    pipeline = loader.build()

    # 编译管道
    pipeline.compile()

    # 执行管道（使用命令行参数覆盖配置）
    partitions = args.partitions or loader.config.execution.partitions
    max_parallelism = args.max_parallelism or loader.config.execution.max_parallelism

    pipeline.forward(partitions=partitions, max_parallelism=max_parallelism)

    print("Pipeline completed!")


if __name__ == "__main__":
    main()
