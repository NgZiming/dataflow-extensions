import pandas as pd

from tqdm import tqdm

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.storage import DataFlowStorage
from dataflow.utils.registry import OPERATOR_REGISTRY


@OPERATOR_REGISTRY.register()
class ExactDeduplicateCountFilter(OperatorABC):
    def __init__(self):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}...")

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "对 input_key 中的内容进行精确去重，并在 output_key 上输出该内容出现的次数。\n\n"
                "初始化参数：\n"
                "- 无\n\n"
                "运行参数：\n"
                "- input_key: 用于去重和计数的字段名（可选，若未提供则自动选择）\n"
                "- output_key: 输出计数的字段名，默认为 'deduplicated_count'\n\n"
                "输出说明：每个样本的 output_key 字段值为该 input_key 内容在整个数据集中出现的总次数\n"
                "算法特点：\n"
                "- 精确匹配，完全相同的文本才视为重复\n"
                "- 自动字段选择：若未提供 input_key，按名称优先、类型统计、LLM建议、保守兜底策略选择字段"
            )
        else:
            return (
                "Exact deduplication on input_key content and output the occurrence count in output_key.\n\n"
                "Initialization Parameters:\n"
                "- None\n\n"
                "Run Parameters:\n"
                "- input_key: Field name for deduplication and counting (optional, auto-selected if not provided)\n"
                "- output_key: Field name for output count, default is 'deduplicated_count'\n\n"
                "Output Description: Each sample's output_key value is the total occurrence count of its input_key content in the entire dataset\n"
                "Algorithm Characteristics:\n"
                "- Exact matching: only identical texts are considered duplicates\n"
                "- Auto field selection: if input_key not provided, select by name priority, type stats, LLM hint, fallback strategy"
            )

    def run(
        self,
        storage: DataFlowStorage,
        input_key: str,
        output_key: str = "deduplicated_count",
    ):
        dataframe: pd.DataFrame = storage.read("dataframe")
        available_keys = list(dataframe.columns)

        if input_key not in available_keys:
            raise ValueError(f"input_key '{input_key}' not found in available keys: []")

        self.logger.info(
            f"Running {self.__class__.__name__} with input_key = {input_key} and output_key = {output_key}"
        )

        counts: dict[str, int] = {}
        rtn: list[dict] = []
        for x in tqdm(dataframe.to_dict(orient="records")):
            if input_key not in x:
                continue
            if x[input_key] not in counts:
                counts[x[input_key]] = 1
                rtn.append(x)
            else:
                counts[x[input_key]] += 1

        for x in tqdm(rtn):
            x[output_key] = counts[x[input_key]]

        dataframe = pd.DataFrame(rtn)
        # 写入存储
        output_file = storage.write(dataframe)
        self.logger.info(
            f"Counting completed. Total unique values: {len(counts)}, write_file: {output_file}"
        )

        return [output_key]
