import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class SealJoinText(OperatorABC):
    def __init__(self):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}")

    @staticmethod
    def get_desc(lang: str = "zh"):
        return "Seal Join Text"

    def run(self, storage: DataFlowStorage, output_key: str) -> str:
        df: pd.DataFrame = storage.read("dataframe")
        rtn: list[dict] = []

        for x in df.to_dict(orient="records"):
            x[output_key] = "##".join(x["paddle_output"])
            x.pop("seal_desc_json", None)
            x.pop("parsed_json", None)
            x.pop("paddle_output", None)
            rtn.append(x)

        new_df = pd.DataFrame(rtn)
        storage.write(new_df)
        return output_key
