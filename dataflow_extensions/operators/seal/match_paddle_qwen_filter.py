import json

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage


@OPERATOR_REGISTRY.register()
class SealRecMatchFilter(OperatorABC):
    def __init__(self):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}")

    @staticmethod
    def get_desc(lang: str = "zh"):
        return "Seal Rec Match Filter"

    @staticmethod
    def clean_text(text: str) -> str:
        # 全角字符转为半角字符
        def full_to_half(text):
            res = ""
            for char in text:
                code = ord(char)
                if code == 0x3000:
                    code = 0x0020
                elif 0xFF01 <= code <= 0xFF5E:
                    code -= 0xFEE0
                res += chr(code)
            return res.strip()

        text = full_to_half(text).strip()
        # text = re.sub(r'[ \t]*([0-9\p{P}])[ \t]*', r'\1', text)
        text = text.replace(" ", "")
        return text

    @staticmethod
    def match(a: list[str], b: list[str]) -> bool:
        all = "".join(sorted(a))
        used: list[int] = []
        while all:
            found = False
            for idx, ll in enumerate(b):
                if idx in used:
                    continue
                if all.startswith(ll):
                    all = all[len(ll) :]
                    used.append(idx)
                    found = True
                    break
            if not found:
                break
        if all == "" and len(used) == len(b):
            return True
        return False

    @staticmethod
    def match_paddle_and_qwen235(paddle: list[str], qwen: list[str]) -> bool:
        return SealRecMatchFilter.match(paddle, qwen) or SealRecMatchFilter.match(
            qwen, paddle
        )

    def run(self, storage: DataFlowStorage) -> str:
        df: pd.DataFrame = storage.read("dataframe")
        rtn: list[dict] = []

        for x in df.to_dict(orient="records"):
            if "texts" not in x["parsed_json"]:
                continue

            qwen = [
                SealRecMatchFilter.clean_text(text.strip())
                for text in x["parsed_json"]["texts"]
                if text.strip()
            ]
            paddle = [
                SealRecMatchFilter.clean_text(text.strip())
                for text in x["paddle_output"].split("\n")
                if text.strip()
            ]

            if len(qwen) <= 0 or len(paddle) <= 0:
                continue

            if not SealRecMatchFilter.match_paddle_and_qwen235(paddle, qwen):
                continue

            x["paddle_output"] = paddle
            x["parsed_json"]["texts"] = qwen
            rtn.append(x)

        filtered_df = pd.DataFrame(rtn)
        self.logger.info(f"Filtering complete. Remaining rows: {len(filtered_df)}")
        storage.write(filtered_df)
        self.logger.info(
            f"Filtering completed. Total records passing filter: {len(filtered_df)}."
        )
        return ""
