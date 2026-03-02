import json

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class CopyOP(OperatorABC):
    def __init__(self):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}")

    @staticmethod
    def get_desc(lang: str = "zh"):
        return "CopyOP"

    def run(
        self,
        storage: DataFlowStorage
    ) -> str:
        df: pd.DataFrame = storage.read("dataframe")
        storage.write(df)
        return ""
