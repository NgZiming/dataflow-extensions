import json

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class JsonParseFilter(OperatorABC):
    def __init__(self):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}")

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "尝试以 json 格式解析输入字段，将解析结果放入输出字段，如果解析失败，就丢弃条目。\n"
                "输入参数：\n"
                "- input_key：输入字段名\n"
                "- output_key：输出字段名\n\n"
                "输出参数：\n"
                "- 返回输出字段名，以便后续算子引用\n\n"
                "使用场景：\n"
                "使用 LLM 生成 json 结果后，对结果进行解析。"
            )
        elif lang == "en":
            return (
                "尝试以 json 格式解析输入字段，将解析结果放入输出字段，如果解析失败，就丢弃条目。\n"
                "输入参数：\n"
                "- input_key：输入字段名\n"
                "- output_key：输出字段名\n\n"
                "输出参数：\n"
                "- 返回输出字段名，以便后续算子引用\n\n"
                "使用场景：\n"
                "使用 LLM 生成 json 结果后，对结果进行解析。"
            )
        else:
            return "JsonParseFilter"

    def run(
        self,
        storage: DataFlowStorage,
        input_key: str,
        output_key: str,
    ) -> str:
        self.input_key = input_key
        self.output_key = output_key

        df: pd.DataFrame = storage.read("dataframe")
        rtn: list[dict] = []

        for x in df.to_dict(orient="records"):
            if (
                input_key not in x
                or x[input_key] is None
                or not isinstance(x[input_key], str)
            ):
                continue
            json_string: str = x[input_key]
            json_string = (
                json_string.strip(" \n").removeprefix("```json").removesuffix("```")
            )
            try:
                d = json.loads(json_string)
                x[output_key] = d
                rtn.append(x)
            except:
                pass

        filtered_df = pd.DataFrame(rtn)
        self.logger.info(f"Filtering complete. Remaining rows: {len(filtered_df)}")
        storage.write(filtered_df)
        self.logger.info(
            f"Filtering completed. Total records passing filter: {len(filtered_df)}."
        )
        return output_key
