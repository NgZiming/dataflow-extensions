import hashlib
import random
from typing import Any, Dict, List, Optional

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class RandomFromInputOperator(OperatorABC):
    """从输入字段的 list/dict 中随机采样 N 个元素

    通用 operator，支持两种输入类型：
    1. list: 直接采样 list 中的元素
    2. dict: 对 dict 中每个 value（应为 list）分别采样

    适用于实体采样、标签采样、选项采样等场景。
    """

    def __init__(
        self,
        sample_size: int = 5,
        seed: Optional[int] = None,
    ):
        """
        初始化 RandomFromInputOperator。

        Args:
            sample_size: 采样的元素数量（如果 list 长度小于此值，则返回全部）
            seed: 随机种子（可选），用于保证可重复性
        """
        self.logger = get_logger()
        self.sample_size = sample_size
        self.seed = seed

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "从输入字段的 list/dict 中随机采样 N 个元素。\n\n"
                "支持两种输入类型：\n"
                "1. list: 直接采样 list 中的元素\n"
                "2. dict: 对 dict 中每个 value（应为 list）分别采样\n\n"
                "初始化参数：\n"
                "- sample_size: 采样的元素数量\n"
                "- seed: 随机种子（可选），用于保证可重复性\n\n"
                "运行参数：\n"
                "- input_key: 输入字段名，该字段应包含 list 或 dict\n"
                "- output_key: 输出字段名，采样结果将存入该字段\n"
                "- input_hash_key: 用于确定性采样的输入字段名（可选）。如果该字段在 dataframe 中存在，\n"
                "  则使用其值进行 hash 来生成随机种子，保证相同输入总是得到相同输出\n\n"
                "示例（从 dict 的每个 list value 中采样）：\n"
                "  input_key = 'entity'  # 包含 {'新闻网站': [...], '搜索引擎': [...], ...}\n"
                "  output_key = 'sampled_entities'\n"
                "  sample_size = 8\n"
                "  结果：每个分类采样 8 个实体\n\n"
                "示例（从 list 中采样）：\n"
                "  input_key = 'available_tags'\n"
                "  output_key = 'selected_tags'\n"
                "  sample_size = 3\n"
                "  结果：从标签列表中随机选择 3 个"
            )
        else:
            return (
                "Randomly sample N elements from input field (list or dict).\n\n"
                "Initialization Parameters:\n"
                "- sample_size: Number of elements to sample\n"
                "- seed: Random seed (optional)\n\n"
                "Run Parameters:\n"
                "- input_key: Input field name containing list or dict\n"
                "- output_key: Output field name for sampled results\n"
                "- input_hash_key: Field for deterministic sampling (optional)\n\n"
                "Example:\n"
                "  input_key = 'entity', output_key = 'sampled_entities', sample_size = 8"
            )

    def _sample(self, items: List[Any], seed: int) -> List[Any]:
        """从 list 中随机采样"""
        if not items:
            return []

        rng = random.Random(seed)

        if len(items) <= self.sample_size:
            return items.copy()

        return rng.sample(items, self.sample_size)

    def run(
        self,
        storage: DataFlowStorage,
        input_key: str,
        output_key: str,
        input_hash_key: Optional[str] = None,
    ) -> str:
        """
        运行采样操作。

        Args:
            storage: 数据存储对象
            input_key: 输入字段名，该字段应包含 list 或 dict
            output_key: 输出字段名，采样结果将存入该字段
            input_hash_key: 用于确定性采样的输入字段名（可选）。如果该字段在 dataframe 中存在，
                           则使用其值进行 hash 来生成随机种子

        Returns:
            输出字段名
        """
        dataframe: pd.DataFrame = storage.read("dataframe")

        self.logger.info(
            f"Running {self.__class__.__name__}: sampling {self.sample_size} items from '{input_key}' to '{output_key}'"
        )

        results = []

        for idx, row in dataframe.iterrows():
            input_data = row.get(input_key, {})

            # 获取种子
            if input_hash_key is not None and input_hash_key in row:
                # 使用 input_hash_key 生成确定性种子
                hash_value = str(row[input_hash_key])
                seed = int(hashlib.md5(hash_value.encode("utf-8")).hexdigest(), 16) % (
                    2**32
                )
            elif self.seed is not None:
                seed = self.seed
            else:
                seed = random.randint(0, 2**32 - 1)

            # 处理 dict 类型（如实体池）
            if isinstance(input_data, dict):
                sampled = {}
                for key, value_list in input_data.items():
                    if isinstance(value_list, list):
                        # 每个分类使用不同的种子（基于 key 哈希）
                        key_seed = (seed + hash(key)) % (2**32)
                        sampled[key] = self._sample(value_list, key_seed)
                    else:
                        sampled[key] = value_list
                results.append({output_key: sampled})

            # 处理 list 类型
            elif isinstance(input_data, list):
                sampled = self._sample(input_data, seed)
                results.append({output_key: sampled})

            else:
                self.logger.warning(
                    f"Row {idx}: {input_key} is not a list or dict, got {type(input_data)}"
                )
                results.append({output_key: []})

        # 将结果合并到原 DataFrame
        results_df = pd.DataFrame(results)
        dataframe = pd.concat([dataframe, results_df], axis=1)

        # 写入存储
        storage.write(dataframe)

        self.logger.info(f"Random sampling completed. Total rows: {len(dataframe)}")

        return output_key
