import copy
import json

from typing import Any

import pandas as pd

from tqdm import tqdm

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class KeptSkillsOperator(OperatorABC):
    def __init__(self):
        self.logger = get_logger()

    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return ""
        return ""

    def run_data_frame(
        self,
        df: pd.DataFrame,
        input_skills_key: str,
        input_target_skills_key: str,
        output_skills_key: str,
    ):
        rtn = []
        for x in tqdm(df.to_dict(orient="records")):
            kept = []
            for skill in x[input_skills_key]:
                if skill["skill"] in x[input_target_skills_key]:
                    kept.append(skill)
            x[output_skills_key] = kept
            rtn.append(x)
        return pd.DataFrame(rtn)

    def run(
        self,
        storage: DataFlowStorage,
        input_skills_key: str,
        input_target_skills_key: str,
        output_skills_key: str,
    ) -> str:
        df = storage.read("dataframe")
        cleaned_df = self.run_data_frame(
            df,
            input_skills_key,
            input_target_skills_key,
            output_skills_key,
        )
        storage.write(cleaned_df)
        return output_skills_key
