import json
import re

import pandas as pd

from dataflow import get_logger
from dataflow.core import LLMServingABC
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage

from dataflow_extensions.prompts.knowledge.filter import KnowledgePrompt


@OPERATOR_REGISTRY.register()
class KnowledgeFilter(OperatorABC):
    def __init__(
        self,
        step: int,
        llm_serving: LLMServingABC,
        system_prompt: str = "You are a helpful agent.",
    ):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}")
        self.step = step
        self.prompt_temp = KnowledgePrompt(step)
        self.llm_serving = llm_serving
        self.system_prompt = system_prompt

    def run(self, storage: DataFlowStorage):
        df: pd.DataFrame = storage.read("dataframe")
        df_d: list[dict] = df.to_dict("records")
        messages: list[str] = []
        for d in df_d:
            if self.step == 0 or self.step == 1 or self.step == 2:
                user_message = self.prompt_temp.build_prompt({"text": d["content"]})
            elif self.step == 3:
                user_message = self.prompt_temp.build_prompt(
                    {
                        "text": d["content"],
                        "format": d[f"KnowledgeFilter_0"]["json"]["format"],
                    }
                )
            elif self.step == 4:
                user_message = self.prompt_temp.build_prompt(
                    {
                        "step1_output": json.dumps(
                            d["KnowledgeFilter_0"]["json"],
                            ensure_ascii=False,
                        ),
                        "step2_output": json.dumps(
                            d["KnowledgeFilter_1"]["json"],
                            ensure_ascii=False,
                        ),
                        "step3_output": json.dumps(
                            d["KnowledgeFilter_2"]["json"],
                            ensure_ascii=False,
                        ),
                        "step4_output": json.dumps(
                            d["KnowledgeFilter_3"]["json"],
                            ensure_ascii=False,
                        ),
                    }
                )
            else:
                raise Exception("invalid step")
            messages.append(user_message)

        resps = self.llm_serving.generate_from_input(messages, self.system_prompt)

        rtn: list[dict] = []
        for d, resp, msg in zip(df_d, resps, messages):

            thinking_start = resp.find("<thinking>")
            thinking_end = resp.find("</thinking>")
            if thinking_start == -1 or thinking_end == -1:
                continue

            thinking = resp[thinking_start + len("<thinking>") : thinking_end]

            json_data_string = resp[thinking_end + len("</thinking>") :]
            try:
                json_data = json.loads(json_data_string)
            except:
                json_data = None

            if json_data is None:
                continue

            d[f"KnowledgeFilter_{self.step}"] = {
                "json": json_data,
                "think": thinking,
                "prompt": msg,
            }
            rtn.append(d)

        new_df = pd.DataFrame(rtn)
        storage.write(new_df)

        return [f"KnowledgeFilter_{self.step}"]
