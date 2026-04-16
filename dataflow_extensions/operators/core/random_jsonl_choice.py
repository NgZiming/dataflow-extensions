import hashlib
import json
import random

import pandas as pd

from typing import Optional, List, Any

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class RandomJsonlChoiceOperator(OperatorABC):
    """从 jsonl 文件中随机选择一定数量的 JSON 对象，填入 DataFrame 的指定输出字段。"""

    def __init__(
        self,
        jsonl_file_path: str,
        num_choices: int,
        seed: Optional[int] = None,
    ):
        """
        初始化 RandomJsonlChoiceOperator。

        Args:
            jsonl_file_path: jsonl 文件路径
            num_choices: 每次随机选择的 JSON 对象数量
            seed: 随机种子（可选），用于保证可重复性
        """
        self.logger = get_logger()
        self.jsonl_file_path = jsonl_file_path
        self.num_choices = num_choices
        self.seed = seed
        self._options: Optional[List[Any]] = None

        self.logger.info(
            f"Initializing {self.__class__.__name__} with jsonl_file = {jsonl_file_path}, num_choices = {num_choices}"
        )

        if num_choices <= 0:
            raise ValueError("num_choices must be a positive integer")

    @property
    def options(self) -> List[Any]:
        """懒加载 jsonl 文件内容"""
        if self._options is None:
            self._options = self._load_jsonl_file()
        return self._options

    def _load_jsonl_file(self) -> List[Any]:
        """加载 jsonl 文件内容到内存"""
        self.logger.info(f"Loading jsonl file from {self.jsonl_file_path}")
        options = []

        with open(self.jsonl_file_path, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if line:  # 跳过空行
                    try:
                        obj = json.loads(line)
                        options.append(obj)
                    except json.JSONDecodeError as e:
                        self.logger.warning(
                            f"Failed to parse line {line_num}: {e}"
                        )

        self.logger.info(
            f"Successfully loaded {len(options)} JSON objects from {self.jsonl_file_path}"
        )

        if len(options) == 0:
            raise ValueError(
                f"jsonl file {self.jsonl_file_path} is empty or contains no valid JSON objects"
            )

        if self.num_choices > len(options):
            self.logger.warning(
                f"num_choices ({self.num_choices}) is greater than available options ({len(options)}), "
                f"will select all {len(options)} options"
            )

        return options

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "从 jsonl 文件中随机选择一定数量的 JSON 对象，填入 DataFrame 的每一行指定字段。\n\n"
                "初始化参数：\n"
                "- jsonl_file_path: jsonl 文件路径\n"
                "- num_choices: 每次随机选择的 JSON 对象数量\n"
                "- seed: 随机种子（可选），用于保证可重复性\n\n"
                "运行参数：\n"
                "- output_key: 输出字段名，随机选择的 JSON 数组将填入该字段\n"
                "- input_hash_key: 用于确定性选择的输入字段名（可选）。如果该字段在 dataframe 中存在，\n"
                "  则使用其值进行 hash 来选择选项，保证相同输入总是得到相同输出\n\n"
                "示例：\n"
                "  jsonl_file_path = 'tasks.jsonl'\n"
                "  num_choices = 3\n"
                "  output_key = 'selected_tasks'\n"
                "  结果：每行的 selected_tasks 字段会被填入一个包含 3 个 JSON 对象的数组"
            )
        else:
            return (
                "Randomly select a specified number of JSON objects from a jsonl file and fill them into the specified field of each row in DataFrame.\n\n"
                "Initialization Parameters:\n"
                "- jsonl_file_path: Path to the jsonl file\n"
                "- num_choices: Number of JSON objects to select each time\n"
                "- seed: Random seed (optional), used to ensure reproducibility\n\n"
                "Run Parameters:\n"
                "- output_key: Output field name, the randomly selected JSON array will be filled into this field\n"
                "- input_hash_key: Input field name for deterministic selection (optional). If this field exists in the dataframe,\n"
                "  its value will be used for hash-based selection, ensuring the same input always yields the same output\n\n"
                "Example:\n"
                "  jsonl_file_path = 'tasks.jsonl'\n"
                "  num_choices = 3\n"
                "  output_key = 'selected_tasks'\n"
                "  Result: Each row's selected_tasks field will be filled with an array of 3 JSON objects"
            )

    def run(
        self,
        storage: DataFlowStorage,
        output_key: str,
        input_hash_key: Optional[str] = None,
    ) -> str:
        """
        运行随机选择操作。

        Args:
            storage: 数据存储对象
            output_key: 输出字段名，随机选择的 JSON 数组将填入该字段
            input_hash_key: 用于确定性选择的输入字段名（可选）。如果该字段在 dataframe 中存在，
                           则使用其值进行 hash 来选择选项，保证相同输入总是得到相同输出

        Returns:
            输出字段名
        """
        dataframe: pd.DataFrame = storage.read("dataframe")

        self.logger.info(
            f"Running {self.__class__.__name__} with output_key = {output_key}, "
            f"num_choices = {self.num_choices}, total options = {len(self.options)}"
        )

        # 为每一行选择选项
        selected_values = []

        # 确定实际选择的数量（不能超过可用选项数）
        actual_num_choices = min(self.num_choices, len(self.options))

        if input_hash_key is not None and input_hash_key in dataframe.columns:
            # 使用 input_hash_key 进行确定性选择
            self.logger.info(
                f"Using input_hash_key = {input_hash_key} for deterministic selection"
            )

            for idx, row in dataframe.iterrows():
                hash_value = row[input_hash_key]
                # 将 hash_key 的值转换为字符串并计算 hash
                hash_str = str(hash_value)
                hash_int = int(hashlib.md5(hash_str.encode("utf-8")).hexdigest(), 16)

                # 使用 hash 值进行随机抽样
                # 创建一个基于 hash 的随机数生成器
                rng = random.Random(hash_int)
                selected = rng.sample(self.options, actual_num_choices)
                selected_values.append(selected)
        else:
            # 使用随机选择
            if self.seed is not None:
                random.seed(self.seed)
                self.logger.info(f"Random seed set to {self.seed}")

            for _ in range(len(dataframe)):
                selected = random.sample(self.options, actual_num_choices)
                selected_values.append(selected)

            if input_hash_key is not None:
                self.logger.warning(
                    f"input_hash_key '{input_hash_key}' not found in dataframe, using random selection"
                )

        # 将选择的值填入 output_key 字段
        dataframe[output_key] = selected_values

        self.logger.info(
            f"Random jsonl choice completed. Total rows: {len(dataframe)}, "
            f"selected {actual_num_choices} items per row"
        )

        # 写入存储
        storage.write(dataframe)

        return output_key
