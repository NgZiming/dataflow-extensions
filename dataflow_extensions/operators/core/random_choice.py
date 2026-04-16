import hashlib
import json
import random

import pandas as pd

from typing import Optional, Union
from pathlib import Path

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class RandomChoiceOperator(OperatorABC):
    """从给定的 options 列表中随机选择一个值，填入 DataFrame 的指定输出字段。

    支持两种初始化方式：
    1. 直接传入 options 列表
    2. 传入 options_file 路径，从 JSON 文件读取选项
    """

    def __init__(
        self,
        options: Optional[list] = None,
        seed: Optional[int] = None,
        options_file: Optional[str] = None,
        json_key: Optional[str] = None,
    ):
        """
        初始化 RandomChoiceOperator。

        Args:
            options: 选项列表，每个元素可以是任意类型（str, dict, int 等）。
                     例如：["选项 A", "选项 B", "选项 C"] 或 [{"category": "A"}, {"category": "B"}]
            seed: 随机种子（可选），用于保证可重复性
            options_file: JSON 文件路径，从文件中读取 options。与 options 参数二选一。
            json_key: 如果 options_file 指向的 JSON 是嵌套结构，指定读取哪个 key 下的列表。
                      例如：{"scene_options": [...]}，则 json_key="scene_options"
        """
        self.logger = get_logger()
        self.seed = seed

        # 支持从文件读取 options
        if options_file is not None:
            self.logger.info(f"Loading options from file: {options_file}")
            try:
                with open(options_file, "r", encoding="utf-8") as f:
                    data = json.load(f)

                # 如果指定了 json_key，从嵌套结构中读取
                if json_key is not None:
                    if json_key not in data:
                        raise ValueError(
                            f"json_key '{json_key}' not found in {options_file}"
                        )
                    self.options = data[json_key]
                else:
                    # 假设 JSON 文件直接包含选项列表
                    if isinstance(data, list):
                        self.options = data
                    elif isinstance(data, dict) and "scene_options" in data:
                        # 默认读取 scene_options
                        self.options = data["scene_options"]
                    else:
                        raise ValueError(
                            "JSON file must contain a list or a dict with 'scene_options' key"
                        )

                self.logger.info(
                    f"Loaded {len(self.options)} options from {options_file}"
                )
            except FileNotFoundError:
                raise FileNotFoundError(f"Options file not found: {options_file}")
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON in {options_file}: {e}")
        elif options is not None:
            self.options = options
            self.logger.info(
                f"Initializing {self.__class__.__name__} with {len(options)} options"
            )
        else:
            raise ValueError(
                "Must provide either 'options' or 'options_file' parameter"
            )

        if not isinstance(self.options, list) or len(self.options) == 0:
            raise ValueError("options must be a non-empty list")

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "从给定的 options 列表中随机选择一个值，填入 DataFrame 的每一行指定字段。\n\n"
                "支持两种初始化方式：\n"
                "1. 直接传入 options 列表\n"
                "2. 传入 options_file 路径，从 JSON 文件读取选项\n\n"
                "初始化参数：\n"
                "- options: 选项列表，每个元素可以是任意类型（str, dict, int 等）\n"
                "- seed: 随机种子（可选），用于保证可重复性\n"
                "- options_file: JSON 文件路径，从文件中读取 options。与 options 参数二选一。\n"
                "- json_key: 如果 options_file 指向的 JSON 是嵌套结构，指定读取哪个 key 下的列表\n\n"
                "运行参数：\n"
                "- output_key: 输出字段名，随机选择的值将填入该字段\n"
                "- input_hash_key: 用于确定性选择的输入字段名（可选）。如果该字段在 dataframe 中存在，\n"
                "  则使用其值进行 hash 来选择选项，保证相同输入总是得到相同输出\n\n"
                "示例：\n"
                "  options = ['类别 A', '类别 B', '类别 C']\n"
                "  output_key = 'assigned_category'\n"
                "  结果：每行的 assigned_category 字段会被随机填入 A/B/C 中的一个\n\n"
                "从文件读取示例：\n"
                "  options_file = 'configs/scene_entity_pool.json'\n"
                "  json_key = 'scene_options'\n"
                "  output_key = 'scene_label'"
            )
        else:
            return (
                "Randomly select a value from the given options list and fill it into the specified field of each row in DataFrame.\n\n"
                "Initialization Parameters:\n"
                "- options: List of options, each element can be any type (str, dict, int, etc.)\n\n"
                "Run Parameters:\n"
                "- output_key: Output field name, the randomly selected value will be filled into this field\n"
                "- seed: Random seed (optional), used to ensure reproducibility\n\n"
                "Example:\n"
                "  options = ['Category A', 'Category B', 'Category C']\n"
                "  output_key = 'assigned_category'\n"
                "  Result: Each row's assigned_category field will be randomly filled with one of A/B/C"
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
            output_key: 输出字段名，随机选择的值将填入该字段
            input_hash_key: 用于确定性选择的输入字段名（可选）。如果该字段在 dataframe 中存在，
                           则使用其值进行 hash 来选择选项，保证相同输入总是得到相同输出

        Returns:
            输出字段名
        """
        dataframe: pd.DataFrame = storage.read("dataframe")

        self.logger.info(
            f"Running {self.__class__.__name__} with output_key = {output_key}, options count = {len(self.options)}"
        )

        # 为每一行选择选项
        selected_values = []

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
                # 根据 hash 值选择选项
                option_index = hash_int % len(self.options)
                selected_values.append(self.options[option_index])
        else:
            # 使用随机选择
            if self.seed is not None:
                random.seed(self.seed)
                self.logger.info(f"Random seed set to {self.seed}")

            selected_values = [
                random.choice(self.options) for _ in range(len(dataframe))
            ]
            if input_hash_key is not None:
                self.logger.warning(
                    f"input_hash_key '{input_hash_key}' not found in dataframe, using random selection"
                )

        # 将选择的值填入 output_key 字段
        dataframe[output_key] = selected_values

        self.logger.info(f"Random choice completed. Total rows: {len(dataframe)}")

        # 写入存储
        storage.write(dataframe)

        return output_key
